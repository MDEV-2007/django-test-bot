"""bizness.md 18 — biznes KPI endpointi: faqat superadmin, manbasiz KPI None (N/A)."""
from decimal import Decimal

from django.test import TestCase

from premium.models import Payment, SubscriptionPlan

from .factories import make_user
from .test_ads_manager import client_for


class BusinessKpiTests(TestCase):
    def test_admin_only_and_real_values(self):
        admin, _ = make_user('boss', role='superadmin')
        student_user, student = make_user('st')
        self.assertEqual(client_for(student_user).get('/api/analytics/business/').status_code, 403)
        plan = SubscriptionPlan.objects.create(plan_type='pro_max', name='PM', price=89000, duration_days=30,
                                               monthly_mock_credits=8)
        p = Payment.objects.create(profile=student, plan=plan, amount=89000, status='approved')
        p.apply_to_profile()
        Payment.objects.filter(pk=p.pk).update(reviewed_at=p.created_at)
        data = client_for(admin).get('/api/analytics/business/').json()
        self.assertEqual(data['premium']['active_pro_max'], 1)
        self.assertEqual(Decimal(data['premium']['subscription_revenue_30d']), Decimal('89000'))
        self.assertIsNone(data['premium']['subscription_refunds'])
        self.assertIsNone(data['premium']['renewal_rate'])  # oldingi davr to'lovchilari yo'q
        self.assertEqual(set(data), {'generated_at', 'window_days', 'premium', 'mock', 'ads', 'b2b', 'definitions'})
