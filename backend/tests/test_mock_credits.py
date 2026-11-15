"""PRO MAX Mock kreditlari va "PRO mock ochmaydi" qarori (bizness.md 6.4, 21.2-21.3)."""
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework_simplejwt.tokens import RefreshToken

from panel.models import FeatureFlag
from premium.entitlements import (available_mock_credits, plan_on_sale, pro_unlocks_all_mocks,
                                  redeem_mock_credit, refund_mock_credit, unlock_test)
from premium.models import (MockCreditPeriod, MockCreditRedemption, MockCreditTransaction, Payment,
                            SubscriptionPlan)
from tests.factories import make_question, make_subject, make_test_set, make_user


def _premium_test(title, **kw):
    subject = make_subject()
    t = make_test_set(subject=subject, questions=[make_question(subject=subject, body=title)], title=title)
    t.is_premium = True
    for k, v in kw.items():
        setattr(t, k, v)
    t.save()
    return t


class MockCreditTests(TestCase):
    def setUp(self):
        self.user, self.profile = make_user('promax')
        self.pro_max = SubscriptionPlan.objects.create(
            plan_type='pro_max', name='PRO MAX', price=89000, duration_days=30, monthly_mock_credits=8)
        self.pro = SubscriptionPlan.objects.create(plan_type='lessons', name='PRO', price=29900, duration_days=30)

    def _approve(self, plan):
        p = Payment.objects.create(profile=self.profile, plan=plan, amount=plan.price, status='approved')
        p.apply_to_profile()
        self.profile.refresh_from_db()
        return p

    def test_pro_max_grants_eight_credits_once(self):
        p = self._approve(self.pro_max)
        self.assertEqual(available_mock_credits(self.profile), 8)
        p.apply_to_profile()  # takroriy approve / webhook
        self.assertEqual(MockCreditPeriod.objects.filter(payment=p).count(), 1)
        self.assertEqual(MockCreditTransaction.objects.filter(kind='grant').count(), 1)

    def test_renewal_credits_do_not_stack_or_roll_over(self):
        self._approve(self.pro_max)
        self._approve(self.pro_max)
        # Ikkinchi davr birinchisi tugagach boshlanadi — hozir faqat 8 ta.
        self.assertEqual(available_mock_credits(self.profile), 8)
        first = MockCreditPeriod.objects.order_by('starts_at').first()
        first.credits_used = 3
        first.save()
        later = timezone.now() + timedelta(days=31)
        from premium.entitlements import _usable_periods
        periods = list(_usable_periods(self.profile.pk, now=later))
        self.assertEqual([p.credits_left for p in periods], [8])  # qolgan 5 tasi o'tmadi

    def test_redeem_is_idempotent_per_test_and_never_negative(self):
        self._approve(self.pro_max)
        t = _premium_test('A')
        r1 = redeem_mock_credit(self.profile, t)
        r2 = redeem_mock_credit(self.profile, t)
        self.assertEqual(r1.pk, r2.pk)
        self.assertEqual(available_mock_credits(self.profile), 7)
        for i in range(10):
            redeem_mock_credit(self.profile, _premium_test(f'T{i}'))
        self.assertEqual(available_mock_credits(self.profile), 0)
        self.assertEqual(MockCreditRedemption.objects.count(), 8)
        period = MockCreditPeriod.objects.get()
        self.assertEqual(period.credits_used, 8)

    def test_live_special_mock_needs_admin_permission(self):
        self._approve(self.pro_max)
        live = _premium_test('Respublika', is_live_mock=True)
        self.assertIsNone(redeem_mock_credit(self.profile, live))
        live.mock_credit_allowed = True
        live.save()
        self.assertIsNotNone(redeem_mock_credit(self.profile, live))

    def test_no_credits_without_payment_or_after_expiry(self):
        t = _premium_test('B')
        self.assertIsNone(redeem_mock_credit(self.profile, t))
        self._approve(self.pro_max)
        MockCreditPeriod.objects.update(ends_at=timezone.now() - timedelta(seconds=1))
        self.assertIsNone(redeem_mock_credit(self.profile, t))

    def test_refund_returns_credit_and_relocks_test(self):
        self._approve(self.pro_max)
        t = _premium_test('C')
        r = redeem_mock_credit(self.profile, t)
        self.assertTrue(refund_mock_credit(r, actor=None, note='texnik xato'))
        self.assertFalse(refund_mock_credit(r, actor=None))  # ikki marta qaytmaydi
        self.assertEqual(available_mock_credits(self.profile), 8)
        self.assertEqual(unlock_test(self.profile, t, unlocked_ids=set()), (True, True))  # yana kredit kerak
        self.assertEqual(available_mock_credits(self.profile), 7)

    def test_new_pro_does_not_unlock_mocks_but_legacy_does(self):
        self._approve(self.pro)
        self.assertFalse(pro_unlocks_all_mocks(self.profile))
        self.profile.legacy_pro_mock_until = timezone.now() + timedelta(days=5)
        self.profile.save()
        self.assertTrue(pro_unlocks_all_mocks(self.profile))

    def test_start_endpoint_spends_credit_once(self):
        self._approve(self.pro_max)
        t = _premium_test('D')
        self.client.defaults['HTTP_AUTHORIZATION'] = f'Bearer {RefreshToken.for_user(self.user).access_token}'
        r = self.client.post(f'/api/tests/{t.id}/start/')
        self.assertEqual(r.status_code, 200, r.content)
        self.client.post(f'/api/tests/{t.id}/start/')
        self.assertEqual(available_mock_credits(self.profile), 7)

    def test_start_endpoint_blocks_pro_without_credit(self):
        self._approve(self.pro)
        t = _premium_test('E')
        self.client.defaults['HTTP_AUTHORIZATION'] = f'Bearer {RefreshToken.for_user(self.user).access_token}'
        r = self.client.post(f'/api/tests/{t.id}/start/')
        self.assertEqual(r.status_code, 403)

    def test_pro_max_not_on_sale_until_flags_enabled(self):
        self.assertFalse(plan_on_sale(self.pro_max))
        self.assertTrue(plan_on_sale(self.pro))
        FeatureFlag.get_all_cached()
        FeatureFlag.objects.filter(key__in=['pro_max_enabled', 'mock_credit_system_enabled']).update(is_enabled=True)
        self.assertTrue(plan_on_sale(self.pro_max))
