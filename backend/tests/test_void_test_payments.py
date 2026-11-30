"""void_test_payments: ko'rish rejimi hech narsani o'zgartirmaydi; --apply to'lovlarni rad etadi
va tasdiqlangan to'lov bergan Premiumni qaytaradi."""
from datetime import timedelta
from decimal import Decimal
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from premium.models import Payment, SubscriptionPlan
from tests.factories import make_user


class VoidTestPaymentsTests(TestCase):
    def setUp(self):
        self.plan = SubscriptionPlan.objects.create(name='PRO', plan_type='lessons', price=Decimal('90000'),
                                                    duration_days=30)
        self.user, self.profile = make_user('void_student')
        self.approved = Payment.objects.create(profile=self.profile, plan=self.plan, amount=Decimal('90000'),
                                               status='approved')
        self.pending = Payment.objects.create(profile=self.profile, plan=self.plan, amount=Decimal('90000'),
                                              status='pending')
        teacher, tprofile = make_user('void_teacher', role='teacher')
        self.teacher_payment = Payment.objects.create(profile=tprofile, plan=self.plan, amount=Decimal('1'),
                                                      status='pending')
        type(self.profile).objects.filter(pk=self.profile.pk).update(
            is_premium=True, premium_expires_at=timezone.now() + timedelta(days=20))

    def _run(self, *args):
        out = StringIO()
        call_command('void_test_payments', *args, stdout=out)
        return out.getvalue()

    def test_dry_run_changes_nothing(self):
        out = self._run()
        self.assertIn("Ko'rish rejimi", out)
        self.assertEqual(set(Payment.objects.values_list('status', flat=True)), {'approved', 'pending'})
        self.profile.refresh_from_db()
        self.assertTrue(self.profile.is_premium)

    def test_apply_rejects_student_payments_and_revokes_premium(self):
        self._run('--apply')
        self.approved.refresh_from_db()
        self.pending.refresh_from_db()
        self.teacher_payment.refresh_from_db()
        self.assertEqual((self.approved.status, self.pending.status), ('rejected', 'rejected'))
        self.assertIn('pul olinmagan', self.approved.admin_note)
        self.assertEqual(self.teacher_payment.status, 'pending')  # faqat o'quvchilar
        self.profile.refresh_from_db()
        self.assertFalse(self.profile.is_premium)
        self.assertIsNone(self.profile.premium_expires_at)
        self.assertIn("Bekor qilinadigan to'lov yo'q", self._run('--apply'))
