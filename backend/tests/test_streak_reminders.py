"""Streak decay + Telegram reminders (audit GR-01): a broken streak drops to 0, only
learners whose streak really ends today get "streak at risk", re-engagement fires on
days 3/7/21 only, and users who blocked the bot are not messaged again."""
from datetime import timedelta
from unittest import mock

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone

from accounts.models import Profile
from shop.models import InventoryItem
from shop.services import decay_stale_streaks
from telegrambot.services import streak_reminder
from tests_app.models import Attempt

from .factories import make_freeze_item, make_test_set, make_user

SEND = 'telegrambot.services.streak_reminder.send_mascot_message'


class DecayTests(TestCase):
    def setUp(self):
        self.today = timezone.localdate()

    def _profile(self, name, days_ago, streak=5):
        _, p = make_user(name, streak=streak, last_active_date=self.today - timedelta(days=days_ago))
        return p

    def test_gap_without_freezes_resets_to_zero(self):
        p = self._profile('gone', 20)
        self.assertEqual(decay_stale_streaks(self.today), 1)
        p.refresh_from_db()
        self.assertEqual(p.streak, 0)

    def test_active_yesterday_or_today_is_kept(self):
        a, b = self._profile('y', 1), self._profile('t', 0)
        self.assertEqual(decay_stale_streaks(self.today), 0)
        for p in (a, b):
            p.refresh_from_db()
            self.assertEqual(p.streak, 5)

    def test_enough_freezes_keep_streak_without_spending_them(self):
        p = self._profile('frozen', 3)  # 2 missed days
        InventoryItem.objects.create(profile=p, item=make_freeze_item(), quantity=2)
        self.assertEqual(decay_stale_streaks(self.today), 0)
        p.refresh_from_db()
        self.assertEqual(p.streak, 5)
        self.assertEqual(InventoryItem.objects.get(profile=p).quantity, 2)

    def test_return_after_decay_restarts_at_one_without_spending_freezes(self):
        p = self._profile('back', 10)
        decay_stale_streaks(self.today)
        InventoryItem.objects.create(profile=p, item=make_freeze_item(), quantity=20)
        p.refresh_from_db()
        p.update_streak()
        p.refresh_from_db()
        self.assertEqual(p.streak, 1)
        self.assertEqual(InventoryItem.objects.get(profile=p).quantity, 20)


@mock.patch(SEND, return_value={'ok': True})
class ReminderTests(TestCase):
    def setUp(self):
        cache.clear()
        self.today = timezone.localdate()

    def _tg(self, name, days_ago, streak=5, tg=None, completed_test=True, **kw):
        _, p = make_user(name, streak=streak, telegram_id=str(tg or abs(hash(name)) % 10**9),
                         last_active_date=self.today - timedelta(days=days_ago), **kw)
        if completed_test:
            Attempt.objects.create(profile=p, test=make_test_set(title=f'{name}-t'), is_completed=True)
        return p

    def _recipients(self, send):
        return {c.args[0] for c in send.call_args_list}

    def test_streak_saver_only_for_learners_active_yesterday(self, send):
        yesterday = self._tg('y', 1)
        gone = self._tg('gone', 30)
        res = streak_reminder.send_unified_streak_reminders(mode='streak')
        self.assertEqual(res['sent_streak'], 1)
        self.assertEqual(self._recipients(send), {yesterday.telegram_id})
        gone.refresh_from_db()
        self.assertEqual(gone.streak, 0)  # decayed, no false "at risk" message

    def test_reengage_on_day_3_7_21_only(self, send):
        hits = [self._tg(f'd{d}', d) for d in (3, 7, 21)]
        misses = [self._tg(f'm{d}', d) for d in (4, 30)]
        res = streak_reminder.send_unified_streak_reminders(mode='reengage')
        self.assertEqual(res['sent_reengage'], 3)
        self.assertEqual(self._recipients(send), {p.telegram_id for p in hits})
        self.assertTrue(all(p.telegram_id not in self._recipients(send) for p in misses))

    def test_blocked_user_is_skipped_after_403(self, send):
        p = self._tg('blocker', 1)
        send.return_value = {'ok': False, 'error_code': 403}
        streak_reminder.send_unified_streak_reminders(mode='streak')
        self.assertEqual(send.call_count, 1)
        Profile.objects.filter(pk=p.pk).update(streak=5, last_active_date=self.today - timedelta(days=3))
        send.reset_mock()
        streak_reminder.send_unified_streak_reminders(mode='reengage')
        send.assert_not_called()

    def test_activation_stops_after_a_week(self, send):
        fresh = self._tg('fresh', 0, streak=0, completed_test=False)
        old = self._tg('old', 0, streak=0, completed_test=False)
        fresh.user.date_joined = timezone.now() - timedelta(days=2)
        fresh.user.save()
        old.user.date_joined = timezone.now() - timedelta(days=30)
        old.user.save()
        streak_reminder.send_unified_streak_reminders(mode='activation')
        self.assertEqual(self._recipients(send), {fresh.telegram_id})

    def test_dry_run_changes_nothing(self, send):
        gone = self._tg('gone', 30)
        streak_reminder.send_unified_streak_reminders(mode='all', dry_run=True)
        send.assert_not_called()
        gone.refresh_from_db()
        self.assertEqual(gone.streak, 5)
