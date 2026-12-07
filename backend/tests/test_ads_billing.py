"""Phase 3: Ads billing — narx versiyasi, hamyon, atomik yechish, takroriy/bot hodisa, metrikalar."""
from decimal import Decimal

from django.core.cache import cache
from django.test import TestCase

from b2b_ads import billing
from b2b_ads.models import AdPricing, AdWallet, AdWalletTransaction, EduCenterCampaign
from b2b_ads.services import live_campaigns, submit_lead, track_event
from panel.models import FeatureFlag

from .factories import make_subject, make_user
from .test_ads_manager import API, client_for, make_center


def _enable(*keys):
    FeatureFlag.get_all_cached()
    FeatureFlag.objects.filter(key__in=keys).update(is_enabled=True)


class AdsBillingTests(TestCase):
    def setUp(self):
        cache.clear()
        make_subject('Tarix', 'tarix')
        self.adv, _ = make_user('adv')
        self.center = make_center(self.adv)
        self.admin, _ = make_user('boss', role='superadmin')
        self.students = [make_user(f'st{i}')[0] for i in range(5)]
        AdPricing.objects.create(billing_model='cpc', price=Decimal('500'), min_campaign_budget=Decimal('1000'))
        AdPricing.objects.create(billing_model='cpm', price=Decimal('2000'), min_campaign_budget=Decimal('1000'))
        AdPricing.objects.create(billing_model='cpl', price=Decimal('3000'), min_campaign_budget=Decimal('1000'))

    def _campaign(self, model, budget='1000', daily=None):
        c = EduCenterCampaign(center=self.center, center_name='M', title='Kurs', description='d',
                              banner_url='/x.png', review_status='draft')
        billing.configure_campaign_billing(c, model, budget, daily)
        c.review_status = 'approved'
        c.save()
        return c

    def _fund(self, amount):
        billing.adjust_wallet(self.center, amount, self.admin, 'test')

    def test_billing_model_requires_flag_and_pricing_snapshot(self):
        c = EduCenterCampaign(center=self.center, center_name='M', title='K', review_status='draft')
        with self.assertRaises(billing.BillingError):
            billing.configure_campaign_billing(c, 'cpc', '5000')
        _enable('ads_cpc_enabled')
        with self.assertRaises(billing.BillingError):
            billing.configure_campaign_billing(c, 'cpc', '500')  # minimal budjetdan kam
        billing.configure_campaign_billing(c, 'cpc', '5000')
        self.assertEqual(c.unit_price, Decimal('500'))
        AdPricing.objects.create(billing_model='cpc', price=Decimal('900'))
        c.save()
        c.refresh_from_db()
        self.assertEqual(c.unit_price, Decimal('500'))  # yangi narx eski snapshotga ta'sir qilmaydi

    def test_click_charged_once_and_only_after_impression(self):
        _enable('ads_cpc_enabled')
        c = self._campaign('cpc', '5000')
        self._fund(5000)
        s = self.students[0]
        track_event(c, 'click', s.id)  # ko'rsatilmagan reklamaga bosish — billable emas
        self.assertEqual(AdWalletTransaction.objects.filter(kind='charge').count(), 0)
        s2 = self.students[1]
        track_event(c, 'impression', s2.id)
        track_event(c, 'click', s2.id)
        track_event(c, 'click', s2.id)  # takroriy
        self.assertEqual(AdWalletTransaction.objects.filter(kind='charge').count(), 1)
        c.refresh_from_db()
        self.assertEqual(c.budget_spent, Decimal('500'))
        self.assertEqual(AdWallet.objects.get(center=self.center).balance, Decimal('4500'))

    def test_budget_exhausted_stops_delivery_and_never_overspends(self):
        _enable('ads_cpc_enabled')
        c = self._campaign('cpc', '1000')
        self._fund(10000)
        for st in self.students:
            track_event(c, 'impression', st.id)
            track_event(c, 'click', st.id)
        c.refresh_from_db()
        self.assertEqual(c.budget_spent, Decimal('1000'))
        self.assertEqual(c.lifecycle_status(), 'exhausted')
        self.assertFalse(live_campaigns().filter(pk=c.pk).exists())

    def test_wallet_never_negative(self):
        _enable('ads_cpc_enabled')
        c = self._campaign('cpc', '10000')
        self._fund(700)
        for st in self.students:
            track_event(c, 'impression', st.id)
            track_event(c, 'click', st.id)
        self.center.ad_wallet.refresh_from_db()
        self.assertEqual(self.center.ad_wallet.balance, Decimal('200'))
        self.assertEqual(AdWalletTransaction.objects.filter(kind='charge').count(), 1)

    def test_daily_limit(self):
        _enable('ads_cpc_enabled')
        c = self._campaign('cpc', '10000', daily='1000')
        self._fund(10000)
        for st in self.students:
            track_event(c, 'impression', st.id)
            track_event(c, 'click', st.id)
        c.refresh_from_db()
        self.assertEqual(c.spent_today, Decimal('1000'))
        self.assertFalse(live_campaigns().filter(pk=c.pk).exists())

    def test_cpm_charges_per_impression_not_clicks(self):
        _enable('ads_cpm_enabled')
        c = self._campaign('cpm', '1000')
        self._fund(1000)
        st = self.students[0]
        track_event(c, 'impression', st.id)
        track_event(c, 'click', st.id)
        tx = AdWalletTransaction.objects.get(kind='charge')
        self.assertEqual(tx.billable_event, 'impression')
        self.assertEqual(-tx.amount, Decimal('2'))
        c.refresh_from_db()
        m = billing.billing_metrics(c)
        self.assertEqual(m['cpm'], '2000.00')
        self.assertIsNone(m['cpc'])

    def test_cpl_duplicate_phone_not_charged(self):
        _enable('ads_cpl_enabled')
        c1 = self._campaign('cpl', '10000')
        c2 = self._campaign('cpl', '10000')
        self._fund(10000)
        p0 = self.students[0].profile
        kw = dict(full_name='Ali Valiyev', phone_number='+998901234567', consent=True, guardian_confirmed=True)
        submit_lead(p0, c1.id, **kw)
        submit_lead(self.students[1].profile, c2.id, **kw)  # shu markaz, shu telefon
        self.assertEqual(AdWalletTransaction.objects.filter(kind='charge', billable_event='lead').count(), 1)
        self.assertTrue(c2.leads.filter(status='DUPLICATE').exists())

    def test_refund_restores_wallet_and_budget_once(self):
        _enable('ads_cpc_enabled')
        c = self._campaign('cpc', '5000')
        self._fund(1000)
        st = self.students[0]
        track_event(c, 'impression', st.id)
        track_event(c, 'click', st.id)
        tx = AdWalletTransaction.objects.get(kind='charge')
        billing.refund_charge(tx, self.admin, 'bot')
        with self.assertRaises(billing.BillingError):
            billing.refund_charge(tx, self.admin, 'bot')
        self.center.ad_wallet.refresh_from_db()
        c.refresh_from_db()
        self.assertEqual(self.center.ad_wallet.balance, Decimal('1000'))
        self.assertEqual(c.budget_spent, Decimal('0'))

    def test_deposit_flow_and_admin_only_approval(self):
        import io
        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image
        buf = io.BytesIO()
        Image.new('RGB', (8, 8), 'white').save(buf, format='PNG')
        shot = SimpleUploadedFile('c.png', buf.getvalue(), content_type='image/png')
        a = client_for(self.adv)
        r = a.post(API + 'billing/', {'amount': '50000', 'screenshot': shot}, format='multipart')
        self.assertEqual(r.status_code, 201, r.content)
        dep_id = r.json()['id']
        self.assertEqual(a.post(f'/api/v1/ads-admin/deposits/{dep_id}/approve/').status_code, 403)
        boss = client_for(self.admin)
        self.assertEqual(boss.post(f'/api/v1/ads-admin/deposits/{dep_id}/approve/').status_code, 200)
        boss.post(f'/api/v1/ads-admin/deposits/{dep_id}/approve/')  # takroriy
        data = a.get(API + 'billing/').json()
        self.assertEqual(Decimal(data['balance']), Decimal('50000'))
        self.assertEqual([t['kind'] for t in data['transactions']], ['deposit'])

    def test_other_advertiser_cannot_see_wallet(self):
        other, _ = make_user('adv2')
        make_center(other, name='B')
        self._fund(1000)
        data = client_for(other).get(API + 'billing/').json()
        self.assertEqual(Decimal(data['balance']), Decimal('0'))


class MoneyAdminMFATests(TestCase):
    """Pul amallari server tomonda panel MFA talab qiladi (frontend gate'ga ishonilmaydi)."""

    def test_superadmin_without_mfa_blocked_when_required(self):
        from django.test import override_settings
        admin, _ = make_user('boss2', role='superadmin')
        c = client_for(admin)
        with override_settings(ADMIN_MFA_REQUIRED=True):
            self.assertEqual(c.get('/api/v1/ads-admin/deposits/').status_code, 403)
            self.assertEqual(c.get('/api/v1/partners/admin/programs/').status_code, 403)
            self.assertEqual(c.get('/api/mock-events/').status_code, 403)
        with override_settings(ADMIN_MFA_REQUIRED=False):
            self.assertEqual(c.get('/api/v1/ads-admin/deposits/').status_code, 200)


class PanelMFAEnforcementTests(TestCase):
    """Barcha superadmin API'lari server tomonda panel MFA talab qiladi; MFA endpointlarining
    o'zi esa MFA'siz ochiq (aks holda admin MFA'ni o'ta olmay qulflanadi)."""

    def test_panel_api_requires_mfa_and_mfa_endpoints_stay_open(self):
        from django.test import override_settings
        from django.utils import timezone
        from accounts.models import AdminMFADevice
        admin, _ = make_user('boss3', role='superadmin')
        c = client_for(admin)
        with override_settings(ADMIN_MFA_REQUIRED=True):
            r = c.get('/api/panel/advertisers/')
            self.assertEqual(r.status_code, 403)
            self.assertEqual(r.json().get('code'), 'MFA_REQUIRED')
            self.assertEqual(c.get('/api/analytics/business/').status_code, 403)
            self.assertNotEqual(c.get('/api/panel/mfa/status/').status_code, 403)
            AdminMFADevice.objects.update_or_create(
                user=admin, defaults={'secret': 'x', 'is_confirmed': True, 'last_verified_at': timezone.now()})
            self.assertEqual(c.get('/api/panel/advertisers/').status_code, 200)
            AdminMFADevice.objects.filter(user=admin).update(
                last_verified_at=timezone.now() - timezone.timedelta(hours=13))
            self.assertEqual(c.get('/api/panel/advertisers/').status_code, 403)  # 12 soatdan eski


class SelfTrafficAndDisputeTests(TestCase):
    """14.3 self-click, 8.15 lead dispute, fraud monitoring."""
    setUp = AdsBillingTests.setUp
    _campaign = AdsBillingTests._campaign
    _fund = AdsBillingTests._fund

    def test_owner_and_admin_traffic_not_billed(self):
        _enable('ads_cpc_enabled')
        c = self._campaign('cpc', '5000')
        self._fund(5000)
        for u in (self.adv, self.admin):
            track_event(c, 'impression', u.id)
            track_event(c, 'click', u.id)
        self.assertEqual(AdWalletTransaction.objects.filter(kind='charge').count(), 0)
        c.refresh_from_db()
        self.assertEqual(c.clicks_count, 2)  # statistikada qoladi

    def _billed_lead(self):
        _enable('ads_cpl_enabled')
        c = self._campaign('cpl', '10000')
        self._fund(10000)
        res = submit_lead(self.students[0].profile, c.id, full_name='Ali Valiyev', phone_number='+998901234567',
                          consent=True, guardian_confirmed=True)
        return c.leads.get(pk=res['lead_id'])

    def test_dispute_accept_refunds_once_and_reject_needs_note(self):
        lead = self._billed_lead()
        a = client_for(self.adv)
        self.assertEqual(a.post(f"{API}leads/{lead.id}/dispute/", {'reason': 'x'}, format='json').status_code, 400)
        r = a.post(f"{API}leads/{lead.id}/dispute/", {'reason': "Raqam mavjud emas"}, format='json')
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(a.post(f"{API}leads/{lead.id}/dispute/", {'reason': "Yana bir marta"}, format='json').status_code, 400)
        boss = client_for(self.admin)
        did = r.json()['id']
        self.assertEqual(a.post(f'/api/v1/ads-admin/disputes/{did}/accept/').status_code, 403)
        self.assertEqual(boss.post(f'/api/v1/ads-admin/disputes/{did}/reject/').status_code, 400)
        self.assertEqual(boss.post(f'/api/v1/ads-admin/disputes/{did}/accept/').json()['status'], 'accepted')
        boss.post(f'/api/v1/ads-admin/disputes/{did}/accept/')
        self.assertEqual(AdWalletTransaction.objects.filter(kind='refund').count(), 1)
        self.assertEqual(AdWallet.objects.get(center=self.center).balance, Decimal('10000'))
        lead.refresh_from_db()
        self.assertEqual(lead.status, 'INVALID')

    def test_other_advertiser_cannot_dispute(self):
        lead = self._billed_lead()
        other, _ = make_user('adv9')
        make_center(other, name='Z')
        r = client_for(other).post(f"{API}leads/{lead.id}/dispute/", {'reason': 'Begona lid'}, format='json')
        self.assertEqual(r.status_code, 404)

    def test_fraud_report_flags_clicks_without_impression(self):
        c = EduCenterCampaign.objects.create(
            center=self.center, center_name='M', title='F', review_status='approved')
        for st in self.students[:3]:
            track_event(c, 'click', st.id)  # ko'rsatishsiz
        data = client_for(self.admin).get('/api/v1/ads-admin/fraud/').json()
        row = next(r for r in data['campaigns'] if r['campaign_id'] == c.id)
        self.assertEqual(row['invalid_clicks'], 3)
        self.assertIn('clicks_without_impression', row['flags'])


class DeliverableBalanceCheckTests(TestCase):
    """P0 regression: deliverable_q() must require balance >= unit_charge, not just > 0."""
    setUp = AdsBillingTests.setUp
    _campaign = AdsBillingTests._campaign
    _fund = AdsBillingTests._fund

    def test_insufficient_balance_hides_campaign(self):
        _enable('ads_cpc_enabled')
        c = self._campaign('cpc', '5000')
        self._fund(1)  # 1 UZS — CPC unit_price=500, yetarli emas
        self.assertFalse(live_campaigns().filter(pk=c.pk).exists())

    def test_exact_balance_shows_campaign(self):
        _enable('ads_cpc_enabled')
        c = self._campaign('cpc', '5000')
        self._fund(500)  # CPC unit_price=500, aynan yetadi
        self.assertTrue(live_campaigns().filter(pk=c.pk).exists())

    def test_cpm_needs_per_impression_price(self):
        _enable('ads_cpm_enabled')
        c = self._campaign('cpm', '5000')
        self._fund(1)  # CPM unit_price=2000, bitta impression=2 UZS, 1 < 2
        self.assertFalse(live_campaigns().filter(pk=c.pk).exists())
        self._fund(1)  # endi 2 UZS, bitta impression=2 UZS, yetadi
        self.assertTrue(live_campaigns().filter(pk=c.pk).exists())

    def test_no_billing_model_always_deliverable(self):
        c = EduCenterCampaign.objects.create(
            center=self.center, center_name='Free', title='Bepul', review_status='approved')
        self.assertTrue(live_campaigns().filter(pk=c.pk).exists())


class DuplicateLeadNoRewardTests(TestCase):
    """P1 regression: duplicate phone lead must not earn coins."""
    setUp = AdsBillingTests.setUp
    _campaign = AdsBillingTests._campaign
    _fund = AdsBillingTests._fund

    def test_duplicate_phone_lead_earns_zero_coins(self):
        _enable('ads_cpl_enabled')
        c1 = self._campaign('cpl', '10000')
        c2 = self._campaign('cpl', '10000')
        self._fund(20000)
        p0 = self.students[0].profile
        p1 = self.students[1].profile
        kw = dict(full_name='Ali', phone_number='+998901234567', consent=True, guardian_confirmed=True)

        r1 = submit_lead(p0, c1.id, **kw)
        self.assertEqual(r1['coins_earned'], 50)
        p0.refresh_from_db()
        coins_after_first = p0.coins

        r2 = submit_lead(p1, c2.id, **kw)  # shu markaz, shu telefon
        self.assertEqual(r2['coins_earned'], 0)
        p1.refresh_from_db()
        self.assertEqual(p1.coins, 0)  # hech tanga qo'shilmagan

        lead2 = c2.leads.get(student_profile=p1)
        self.assertEqual(lead2.status, 'DUPLICATE')
        self.assertEqual(lead2.coins_rewarded, 0)
