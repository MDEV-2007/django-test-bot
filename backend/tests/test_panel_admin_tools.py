"""Panel ichidagi tarif, reklama narxi va tashkilotchi boshqaruvi (Django admin'siz)."""
from decimal import Decimal

from django.test import TestCase

from b2b_ads.models import AdPricing
from mockevents.models import MockOrganizer
from panel.models import AuditLog
from premium.models import SubscriptionPlan

from .factories import make_user
from .test_ads_manager import client_for


class PanelAdminToolsTests(TestCase):
    def setUp(self):
        self.admin, _ = make_user('boss', role='superadmin')
        self.student, _ = make_user('oquvchi')
        self.plan = SubscriptionPlan.objects.create(plan_type='lessons', name='PRO', price=29900, duration_days=30)
        self.boss = client_for(self.admin)

    def test_only_superadmin(self):
        s = client_for(self.student)
        self.assertEqual(s.get('/api/premium/admin/plans/').status_code, 403)
        self.assertEqual(s.patch(f'/api/premium/admin/plans/{self.plan.id}/', {'price': 1}, format='json').status_code, 403)
        self.assertEqual(s.post('/api/v1/ads-admin/pricing/', {'billing_model': 'cpc', 'price': 1}, format='json').status_code, 403)

    def test_plan_edit_validates_and_audits(self):
        url = f'/api/premium/admin/plans/{self.plan.id}/'
        self.assertEqual(self.boss.patch(url, {'price': -5}, format='json').status_code, 400)
        self.assertEqual(self.boss.patch(url, {'monthly_mock_credits': 8}, format='json').status_code, 400)  # PRO MAX emas
        r = self.boss.patch(url, {'price': '34900', 'features_list': 'A\n\n B '}, format='json')
        self.assertEqual(r.status_code, 200)
        self.plan.refresh_from_db()
        self.assertEqual((self.plan.price, self.plan.features_list), (Decimal('34900'), 'A\nB'))
        self.assertEqual(self.plan.duration_days, 30)
        self.assertTrue(AuditLog.objects.filter(model_name='SubscriptionPlan', object_id=str(self.plan.id)).exists())

    def test_ad_pricing_versions_and_organizer_create(self):
        r = self.boss.post('/api/v1/ads-admin/pricing/', {'billing_model': 'cpl', 'price': '3000',
                                                          'min_campaign_budget': '50000'}, format='json')
        self.assertEqual(r.status_code, 201)
        pid = r.json()['id']
        self.boss.post(f'/api/v1/ads-admin/pricing/{pid}/deactivate/')
        self.assertFalse(AdPricing.objects.get(pk=pid).is_active)
        self.assertEqual(self.boss.post('/api/mock-events/organizers/', {'name': 'X', 'owner_username': 'yoq'},
                                        format='json').status_code, 400)
        r = self.boss.post('/api/mock-events/organizers/', {'name': 'Markaz', 'owner_username': 'oquvchi',
                                                            'default_share_percent': '15'}, format='json')
        self.assertEqual(r.status_code, 201)
        self.assertEqual(MockOrganizer.objects.get().status, 'approved')
