"""Telegram side effects of rewards run after commit, off the request thread (audit T1a,
ASSESSMENT_REWARD_FLOW_2026-11-25.md).

Before: Profile.add_xp sent up to 3 overtake alerts synchronously while holding the
Profile row lock, and finish_api sent the teacher notification inside its transaction —
both also fired when the transaction later rolled back.
"""
from unittest.mock import patch

from django.db import transaction
from django.test import TestCase
from rest_framework.test import APIClient

from .factories import make_attempt, make_question, make_subject, make_test_set, make_user


def _run_inline(fn, *args, **kwargs):
    fn(*args, **kwargs)
    return True


@patch('core.background.submit', side_effect=_run_inline)
@patch('telegrambot.retention.check_and_send_overtake_alerts')
class OvertakeAlertAfterCommitTests(TestCase):
    def setUp(self):
        _, self.profile = make_user('t1a_student')

    def test_alert_waits_for_commit(self, alerts, _submit):
        with self.captureOnCommitCallbacks(execute=True):
            self.profile.add_xp(100)
            alerts.assert_not_called()  # not under the row lock / inside the transaction
        alerts.assert_called_once()
        _, old_xp, new_xp = alerts.call_args.args
        self.assertEqual((old_xp, new_xp), (0, 100))

    def test_no_alert_when_rolled_back(self, alerts, _submit):
        with self.captureOnCommitCallbacks(execute=True):
            try:
                with transaction.atomic():
                    self.profile.add_xp(100)
                    raise RuntimeError('roll back')
            except RuntimeError:
                pass
        alerts.assert_not_called()

    def test_no_alert_for_zero_or_negative_xp(self, alerts, _submit):
        with self.captureOnCommitCallbacks(execute=True):
            self.profile.add_xp(0)
        alerts.assert_not_called()


@patch('tests_app.api._dispatch_ai_feedback')
@patch('tests_app.api.background.submit', side_effect=_run_inline)
@patch('telegrambot.client.send_message', return_value={'ok': True})
class TeacherNotificationAfterCommitTests(TestCase):
    def setUp(self):
        teacher_user, _ = make_user('t1a_teacher', role='teacher', telegram_id=555001)
        self.student, profile = make_user('t1a_pupil')
        subject = make_subject()
        q = make_question(subject=subject, body='t1a q')
        test = make_test_set(subject=subject, questions=[q])
        test.created_by = teacher_user
        test.save(update_fields=['created_by'])
        self.attempt = make_attempt(profile, test, [q])
        self.client = APIClient()
        self.client.force_authenticate(self.student)

    def test_teacher_notified_once_after_commit(self, send, _submit, _feedback):
        with self.captureOnCommitCallbacks(execute=True):
            r = self.client.post(f'/api/tests/attempts/{self.attempt.id}/finish/', {}, format='json')
            self.assertEqual(r.status_code, 200)
            send.assert_not_called()
        send.assert_called_once()
        self.assertEqual(send.call_args.args[0], 555001)
        self.assertIn('test topshirdi', send.call_args.args[1])

    def test_repeat_finish_does_not_notify_again(self, send, _submit, _feedback):
        url = f'/api/tests/attempts/{self.attempt.id}/finish/'
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(url, {}, format='json')
        with self.captureOnCommitCallbacks(execute=True):
            self.assertTrue(self.client.post(url, {}, format='json').json().get('already_completed'))
        send.assert_called_once()
