"""3-second rush penalty ("Tavakkal bosish") in finish_api (audit B1,
ASSESSMENT_REWARD_FLOW_2026-11-25.md).

The golden tests pin non-stress results so the reordering of the penalty cannot change
them. The stress tests cover the bug: in bubble-sheet mode the penalty used to recompute
the score from the draft answers and overwrite the titul score. Agreed rule (2026-11-25):
a rushed answer earns no credit on either sheet.
"""
from unittest.mock import patch

from django.test import TestCase
from rest_framework.test import APIClient

from tests_app.models import Attempt, Question, StressExamConfig, SubQuestion

from .factories import make_attempt, make_question, make_subject, make_test_set, make_user


class RushPenaltyTestBase(TestCase):
    def setUp(self):
        self.user, self.profile = make_user('rush_student')
        self.subject = make_subject()
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def start(self, questions, stress=False):
        test = make_test_set(subject=self.subject, questions=questions)
        attempt = make_attempt(self.profile, test, questions)
        if stress:
            Attempt.objects.filter(pk=attempt.pk).update(is_stress_mode=True)
        return attempt

    def answer(self, attempt, question, correct=True, seconds=10, **extra):
        body = {'question_id': question.id, 'time_spent_sec': seconds, **extra}
        if question.question_type == 'single_choice':
            body['choice_id'] = question.choices.get(is_correct=correct).id
        r = self.client.post(f'/api/tests/attempts/{attempt.id}/answer/', body, format='json')
        self.assertEqual(r.status_code, 200, r.content)

    def finish(self, attempt):
        with patch('tests_app.api._dispatch_ai_feedback'):
            r = self.client.post(f'/api/tests/attempts/{attempt.id}/finish/', {}, format='json')
        self.assertEqual(r.status_code, 200, r.content)
        return r.json()

    def open_question(self, body='Ochiq savol'):
        q = Question.objects.create(body=body, question_type='open_written', subject=self.subject)
        SubQuestion.objects.create(question=q, label='a', text='a?', reference_answer='A')
        SubQuestion.objects.create(question=q, label='b', text='b?', reference_answer='B')
        return q

    def assertResult(self, res, attempt, score, correct, wrong, skipped, rushed):
        self.assertEqual((res['score'], res['correct'], res['wrong'], res['skipped'], res['rushed_answers_count']),
                         (score, correct, wrong, skipped, rushed))
        attempt.refresh_from_db()
        self.assertEqual((attempt.score, attempt.correct_answers, attempt.wrong_answers, attempt.skipped_answers),
                         (score, correct, wrong, skipped))


@patch('core.rewards.random.random', return_value=1.0)  # no lucky bonus
class GoldenNonStressTests(RushPenaltyTestBase):
    """Values computed with the pre-fix code; they must not change."""

    def test_mcq_two_rushed_correct(self, _rnd):
        qs = [make_question(subject=self.subject, body=f'g{i}') for i in range(10)]
        attempt = self.start(qs)
        for i in range(7):
            self.answer(attempt, qs[i], correct=True, seconds=1 if i < 2 else 10)
        self.answer(attempt, qs[7], correct=False)
        res = self.finish(attempt)
        self.assertResult(res, attempt, score=50.0, correct=5, wrong=3, skipped=2, rushed=2)
        self.assertEqual(res['xp_awarded'], 0)  # under 60%

    def test_rushed_fully_correct_sub_question_answer(self, _rnd):
        qs = [make_question(subject=self.subject, body=f's{i}') for i in range(4)]
        ow = self.open_question()
        attempt = self.start([*qs, ow])
        for q in qs:
            self.answer(attempt, q)
        self.answer(attempt, ow, seconds=1, subanswers={'a': 'A', 'b': 'B'})
        with patch('tests_app.api.grade_open_answers',
                   return_value=[{'is_correct': True, 'note': ''}, {'is_correct': True, 'note': ''}]):
            res = self.finish(attempt)
        self.assertResult(res, attempt, score=80.0, correct=4, wrong=1, skipped=0, rushed=1)
        self.assertEqual(res['xp_awarded'], 4 * 50)

    def test_rushed_partial_sub_question_answer_keeps_half_point(self, _rnd):
        qs = [make_question(subject=self.subject, body=f'p{i}') for i in range(4)]
        ow = self.open_question()
        attempt = self.start([*qs, ow])
        for q in qs:
            self.answer(attempt, q)
        self.answer(attempt, ow, seconds=1, subanswers={'a': 'A', 'b': 'x'})
        with patch('tests_app.api.grade_open_answers',
                   return_value=[{'is_correct': True, 'note': ''}, {'is_correct': False, 'note': ''}]):
            res = self.finish(attempt)
        self.assertResult(res, attempt, score=90.0, correct=5, wrong=0, skipped=0, rushed=0)


@patch('core.rewards.random.random', return_value=1.0)
class StressBubbleSheetRushTests(RushPenaltyTestBase):
    def setUp(self):
        super().setUp()
        cfg = StressExamConfig.load()
        cfg.require_bubble_sheet = True
        cfg.save()
        self.qs = [make_question(subject=self.subject, body=f'st{i}') for i in range(2)]
        self.attempt = self.start(self.qs, stress=True)

    def bubble(self, letters):
        r = self.client.post(f'/api/tests/attempts/{self.attempt.id}/bubble-answer/',
                             {'answers': letters}, format='json')
        self.assertEqual(r.status_code, 200, r.content)

    def test_rushed_answer_gets_no_titul_credit_and_score_is_titul_only(self, _rnd):
        # Draft: q1 correct but rushed, q2 wrong. Titul: both bubbles correct ('A' is the
        # correct option: make_question creates it first).
        self.answer(self.attempt, self.qs[0], correct=True, seconds=1)
        self.answer(self.attempt, self.qs[1], correct=False)
        self.bubble({'1': 'A', '2': 'A'})
        res = self.finish(self.attempt)
        # Before the fix: score 0.0 (from draft points) with correct=1 (from titul).
        self.assertResult(res, self.attempt, score=50.0, correct=1, wrong=1, skipped=0, rushed=1)
        self.attempt.refresh_from_db()
        stats = self.attempt.stress_stats
        self.assertEqual(stats['titul_score'], self.attempt.score)
        self.assertEqual(stats['titul_correct'], 1)

    def test_no_rush_titul_score_unchanged(self, _rnd):
        self.answer(self.attempt, self.qs[0], correct=True)
        self.answer(self.attempt, self.qs[1], correct=False)
        self.bubble({'1': 'A', '2': 'A'})
        res = self.finish(self.attempt)
        self.assertResult(res, self.attempt, score=100.0, correct=2, wrong=0, skipped=0, rushed=0)


class LuckyBonusAccuracyGateTests(RushPenaltyTestBase):
    """Audit B2: the 25% lucky bonus follows the same 60% gate as base XP and coins."""

    def _finish_with(self, n_correct, n_total):
        qs = [make_question(subject=self.subject, body=f'lb{i}') for i in range(n_total)]
        attempt = self.start(qs)
        for i, q in enumerate(qs):
            self.answer(attempt, q, correct=i < n_correct)
        with patch('core.rewards.random.random', return_value=0.0):  # bonus roll always hits
            return self.finish(attempt)

    def test_no_bonus_below_60_percent(self):
        res = self._finish_with(1, 2)
        self.assertFalse(res['meets_accuracy'])
        self.assertIsNone(res['lucky_bonus'])
        self.profile.refresh_from_db()
        self.assertEqual((self.profile.xp, self.profile.coins), (0, 0))

    def test_bonus_still_rolls_at_or_above_60_percent(self):
        res = self._finish_with(2, 2)
        self.assertTrue(res['meets_accuracy'])
        self.assertIsNotNone(res['lucky_bonus'])
