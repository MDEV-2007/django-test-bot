"""Phase 4: markaz hamkorlik dasturi, sponsor Mock, anonim B2B insights."""
from decimal import Decimal

from django.core.cache import cache
from django.test import TestCase

from accounts.referrals import apply_referral
from mockevents import services as ev_services
from mockevents.models import EventLedgerEntry
from panel.models import FeatureFlag
from partners import services
from partners.models import PartnerAttribution, PartnerCommission
from premium.models import Payment, SubscriptionPlan

from .factories import make_user
from .test_ads_manager import API, client_for, make_center
from .test_mock_events import _live_mock


def _enable(*keys):
    FeatureFlag.get_all_cached()
    FeatureFlag.objects.filter(key__in=keys).update(is_enabled=True)


class PartnerProgramTests(TestCase):
    def setUp(self):
        cache.clear()
        self.owner, _ = make_user('markaz_egasi')
        self.center = make_center(self.owner)
        self.admin, _ = make_user('boss', role='superadmin')
        self.plan = SubscriptionPlan.objects.create(plan_type='lessons', name='PRO', price=29900, duration_days=30)
        _enable('partner_program_enabled')
        self.program = services.apply_for_program(self.center)

    def _pay(self, profile, amount=29900):
        p = Payment.objects.create(profile=profile, plan=self.plan, amount=amount, status='approved')
        p.apply_to_profile()
        p.apply_to_profile()
        return p

    def test_unapproved_program_does_not_attribute(self):
        _, student = make_user('s0')
        apply_referral(student, self.program.code)
        self.assertFalse(PartnerAttribution.objects.exists())

    def test_attribution_commission_once_and_no_coin_bonus(self):
        services.approve_program(self.program, self.admin, 10)
        _, student = make_user('s1')
        coins = student.coins
        self.assertIsNone(apply_referral(student, self.program.code.lower()))
        student.refresh_from_db()
        self.assertEqual(student.coins, coins)
        self.assertTrue(PartnerAttribution.objects.filter(profile=student).exists())
        self._pay(student)
        c = PartnerCommission.objects.get()
        self.assertEqual(c.amount, Decimal('2990.00'))

    def test_owner_cannot_attribute_self_and_flag_gates(self):
        services.approve_program(self.program, self.admin, 10)
        apply_referral(self.owner.profile, self.program.code)
        self.assertFalse(PartnerAttribution.objects.exists())
        FeatureFlag.objects.filter(key='partner_program_enabled').update(is_enabled=False)
        _, s = make_user('s2')
        apply_referral(s, self.program.code)
        self.assertFalse(PartnerAttribution.objects.exists())
        self.assertEqual(self.client.get(f'/api/v1/partners/resolve/{self.program.code}/').status_code, 404)

    def test_disclosure_shown_publicly(self):
        services.approve_program(self.program, self.admin, 12)
        data = self.client.get(f'/api/v1/partners/resolve/{self.program.code}/').json()
        self.assertIn('12%', data['disclosure'])
        self.assertIn('komissiya', data['disclosure'])
        services.approve_program(self.program, self.admin, 10)
        data = self.client.get(f'/api/v1/partners/resolve/{self.program.code}/').json()
        self.assertIn(' 10% ', data['disclosure'])  # "1E+1%" emas

    def test_commission_lifecycle_and_admin_only(self):
        services.approve_program(self.program, self.admin, 10)
        _, s = make_user('s3')
        apply_referral(s, self.program.code)
        self._pay(s)
        c = PartnerCommission.objects.get()
        url = f'/api/v1/partners/admin/commissions/{c.pk}/'
        self.assertEqual(client_for(self.owner).post(url + 'approve/').status_code, 403)
        boss = client_for(self.admin)
        self.assertEqual(boss.post(url + 'paid/', {'reference': 'X'}).status_code, 400)  # avval tasdiq
        boss.post(url + 'approve/')
        self.assertEqual(boss.post(url + 'paid/', {'reference': ''}).status_code, 400)
        self.assertEqual(boss.post(url + 'paid/', {'reference': 'PP-7'}).json()['status'], 'paid')

    def test_advertiser_sees_only_own_program_summary(self):
        services.approve_program(self.program, self.admin, 10)
        data = client_for(self.owner).get('/api/v1/partners/me/').json()
        self.assertEqual(data['program']['code'], self.program.code)
        other, _ = make_user('o')
        make_center(other, name='B')
        self.assertIsNone(client_for(other).get('/api/v1/partners/me/').json()['program'])


class SponsorAndInsightsTests(TestCase):
    def setUp(self):
        cache.clear()
        self.admin, _ = make_user('boss', role='superadmin')
        self.owner, _ = make_user('homiy')
        self.center = make_center(self.owner)

    def test_sponsorship_recorded_once_and_in_report(self):
        event = ev_services.event_for_test(_live_mock())
        event.event_type, event.sponsor, event.sponsorship_amount = 'sponsored', self.center, Decimal('500000')
        event.save()
        with self.assertRaises(ev_services.EventError):
            ev_services.record_sponsorship_received(event, self.admin, '')
        ev_services.record_sponsorship_received(event, self.admin, 'SP-1')
        ev_services.record_sponsorship_received(event, self.admin, 'SP-1')
        self.assertEqual(EventLedgerEntry.objects.filter(kind='sponsorship').count(), 1)
        report = ev_services.event_report(event)
        self.assertEqual(report['sponsor'], self.center.name)
        self.assertEqual(Decimal(report['net_result']), Decimal('500000'))

    def test_insights_flag_and_small_groups_hidden(self):
        a = client_for(self.owner)
        self.assertEqual(a.get(API + 'insights/').status_code, 403)
        _enable('b2b_insights_enabled')
        cache.clear()
        data = a.get(API + 'insights/').json()
        self.assertEqual(data['regional_interest'], [])  # kichik guruhlar ko'rsatilmaydi
        self.assertIsNone(data['platform_benchmarks'])  # raqobatchilar kam
        self.assertNotIn('students', str(data).lower().replace('approx_active_students', ''))
