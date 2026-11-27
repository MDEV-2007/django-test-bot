"""Answers vs. finish on one attempt (audit R1, ASSESSMENT_REWARD_FLOW_2026-11-25.md).

The answer endpoints and finish_api take the same Attempt row lock, so an answer can
never be written onto an attempt that has already been graded. These tests check the
sequential contract (SQLite and PostgreSQL); the real parallel race lives in
test_concurrency_postgres.py.
"""
from django.test import TestCase
from rest_framework.test import APIClient

from tests_app.models import AttemptAnswer

from .factories import make_attempt, make_question, make_subject, make_test_set, make_user


class AnswerAfterFinishTests(TestCase):
    def setUp(self):
        self.user, self.profile = make_user('lock_student')
        subject = make_subject()
        self.q = make_question(subject=subject, body='lock q')
        self.test = make_test_set(subject=subject, questions=[self.q])
        self.attempt = make_attempt(self.profile, self.test, [self.q])
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.wrong = self.q.choices.get(is_correct=False)
        self.right = self.q.choices.get(is_correct=True)

    def _finish_with_wrong_answer(self):
        r = self.client.post(f'/api/tests/attempts/{self.attempt.id}/answer/',
                             {'question_id': self.q.id, 'choice_id': self.wrong.id}, format='json')
        self.assertEqual(r.status_code, 200)
        r = self.client.post(f'/api/tests/attempts/{self.attempt.id}/finish/', {}, format='json')
        self.assertEqual(r.status_code, 200)

    def _assert_answer_unchanged(self):
        a = AttemptAnswer.objects.get(attempt=self.attempt, question=self.q)
        self.assertEqual(a.selected_choice_id, self.wrong.id)
        self.assertFalse(a.is_correct)

    def test_classic_answer_after_finish_is_rejected(self):
        self._finish_with_wrong_answer()
        r = self.client.post(f'/api/tests/attempts/{self.attempt.id}/answer/',
                             {'question_id': self.q.id, 'choice_id': self.right.id}, format='json')
        self.assertEqual(r.status_code, 409)
        self._assert_answer_unchanged()

    def test_exam_answer_after_finish_is_rejected(self):
        self._finish_with_wrong_answer()
        r = self.client.post(f'/api/tests/attempts/{self.attempt.id}/exam/answer/',
                             {'question_id': self.q.id, 'choice_id': self.right.id}, format='json')
        self.assertEqual(r.status_code, 409)
        self._assert_answer_unchanged()

    def test_bubble_answer_after_finish_is_rejected(self):
        self._finish_with_wrong_answer()
        r = self.client.post(f'/api/tests/attempts/{self.attempt.id}/bubble-answer/',
                             {'q_idx': 1, 'letter': 'A'}, format='json')
        self.assertEqual(r.status_code, 409)
        self.attempt.refresh_from_db()
        self.assertFalse(self.attempt.titul_answers)

    def test_second_finish_returns_already_completed_and_pays_once(self):
        self._finish_with_wrong_answer()
        xp, coins = self.profile.__class__.objects.values_list('xp', 'coins').get(pk=self.profile.pk)
        r = self.client.post(f'/api/tests/attempts/{self.attempt.id}/finish/', {}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json().get('already_completed'))
        self.assertEqual(self.profile.__class__.objects.values_list('xp', 'coins').get(pk=self.profile.pk),
                         (xp, coins))

    def test_answer_still_works_before_finish(self):
        r = self.client.post(f'/api/tests/attempts/{self.attempt.id}/exam/answer/',
                             {'question_id': self.q.id, 'choice_id': self.right.id}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertTrue(AttemptAnswer.objects.get(attempt=self.attempt, question=self.q).is_correct)
