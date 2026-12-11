"""remind_pending_payments (audit MO-01): ops chat hears about payments waiting > N minutes,
at most once per repeat window; fresh or reviewed payments do not trigger it."""
from datetime import timedelta
from io import StringIO
from unittest import mock

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from premium.models import Payment, SubscriptionPlan

from .factories import make_user

SEND = 'config.ops_alerts.send_ops_message'


class RemindPendingPaymentsTests(TestCase):
    def setUp(self):
        cache.clear()
        _, self.profile = make_user('payer')
        self.plan = SubscriptionPlan.objects.create(plan_type='lessons', name='PRO', price=29900, duration_days=30)

    def _payment(self, minutes_ago, status='pending'):
        p = Payment.objects.create(profile=self.profile, plan=self.plan, amount=29900, status=status)
        Payment.objects.filter(pk=p.pk).update(created_at=timezone.now() - timedelta(minutes=minutes_ago))

    def _run(self, *args):
        call_command('remind_pending_payments', *args, stdout=StringIO())

    @mock.patch(SEND, return_value=True)
    def test_late_pending_payment_alerts_once(self, send):
        self._payment(40)
        self._run()
        self._run()
        send.assert_called_once()
        self.assertIn('1 ta', send.call_args.args[0])

    @mock.patch(SEND, return_value=True)
    def test_fresh_or_reviewed_payments_do_not_alert(self, send):
        self._payment(5)
        self._payment(300, status='approved')
        self._run()
        send.assert_not_called()

    @mock.patch(SEND, return_value=False)
    def test_failed_send_retries_next_run(self, send):
        self._payment(40)
        self._run()
        self._run()
        self.assertEqual(send.call_count, 2)

    @mock.patch(SEND, return_value=True)
    def test_dry_run_sends_nothing(self, send):
        self._payment(40)
        self._run('--dry-run')
        send.assert_not_called()
