"""Characterization tests for tests_app/services/rasch.py.

They pin the CURRENT certificate-scoring behaviour (values captured from the code on
2026-11-30) so the Learning Intelligence work cannot change mock results by accident.
A failing test here means scoring changed: that needs an explicit decision, not a
test update.
"""
import math

from django.core.cache import cache
from django.test import SimpleTestCase, TestCase

from tests_app.models import Attempt, AttemptAnswer
from tests_app.services.rasch import (
    calculate_item_difficulties, estimate_theta, evaluate_attempt_rasch,
    get_certificate_grade, theta_to_scaled_score,
)

from .factories import make_question, make_subject, make_test_set, make_user


class EstimateThetaTests(SimpleTestCase):
    def test_without_difficulties_uses_clipped_raw_logit(self):
        self.assertEqual(estimate_theta([], 3, 10), -0.847)
        self.assertEqual(estimate_theta([], 0, 10), -4.595)  # p clipped to 0.01

    def test_extreme_scores_are_capped(self):
        self.assertEqual(estimate_theta([0, 0], 0, 2), -3.8)
        self.assertEqual(estimate_theta([0, 0], 2, 2), 3.8)

    def test_known_values(self):
        self.assertEqual(estimate_theta([0, 0, 0, 0], 2, 4), 0.0)
        self.assertEqual(estimate_theta([-1, 0, 1, 2], 2, 4), 0.5)
        self.assertEqual(estimate_theta([-1, 0, 1, 2], 3, 4), 1.894)

    def test_theta_solves_expected_score_equation(self):
        bs = [-1.2, -0.3, 0.4, 1.1, 2.0]
        theta = estimate_theta(bs, 3, len(bs))
        expected = sum(1 / (1 + math.exp(-(theta - b))) for b in bs)
        self.assertAlmostEqual(expected, 3, places=2)

    def test_monotone_in_correct_count(self):
        bs = [-1, 0, 1, 2]
        thetas = [estimate_theta(bs, r, 4) for r in (1, 2, 3)]
        self.assertEqual(thetas, sorted(thetas))


class ScaleAndGradeTests(SimpleTestCase):
    def test_scaled_score(self):
        cases = {0: 48.0, 1.5: 59.0, 3: 70.0, -1.9: 24.0, -3.8: 0.0, -4: 0.0, 5: 70.0}
        for theta, score in cases.items():
            self.assertEqual(theta_to_scaled_score(theta), score, theta)
        self.assertEqual(theta_to_scaled_score(1, correct_count=0), 0.0)

    def test_certificate_bands(self):
        cases = {70: 'A+', 65: 'A+', 64.9: 'A', 60: 'A', 55: 'B+', 50: 'B',
                 46: 'C+', 42: 'C', 41.9: '—', 0: '—'}
        for score, grade in cases.items():
            self.assertEqual(get_certificate_grade(score)[0], grade, score)


class ItemDifficultyTests(TestCase):
    def setUp(self):
        cache.clear()
        self.subject = make_subject()
        self.questions = [make_question(subject=self.subject, body=f'Savol {i}') for i in range(3)]
        self.test_set = make_test_set(subject=self.subject, questions=self.questions)

    def _attempt(self, username, correct_flags):
        _, profile = make_user(username=username)
        attempt = Attempt.objects.create(
            profile=profile, test=self.test_set, is_completed=True,
            correct_answers=sum(correct_flags), wrong_answers=len(correct_flags) - sum(correct_flags),
        )
        for q, ok in zip(self.questions, correct_flags):
            AttemptAnswer.objects.create(attempt=attempt, question=q, is_correct=ok)
        return attempt

    def test_fewer_than_five_takers_uses_priors(self):
        self._attempt('u0', [True, True, True])
        # default difficulty 'medium' + single_choice => -0.1
        self.assertEqual(calculate_item_difficulties(self.test_set),
                         {q.id: -0.1 for q in self.questions})

    def test_smoothed_logit_with_five_takers(self):
        # q0 correct 4/5, q1 1/5, q2 0/5
        for i, flags in enumerate([(1, 1, 0), (1, 0, 0), (1, 0, 0), (1, 0, 0), (0, 0, 0)]):
            self._attempt(f'u{i}', [bool(f) for f in flags])
        b = calculate_item_difficulties(self.test_set)
        q0, q1, q2 = (q.id for q in self.questions)
        self.assertEqual(b[q0], -1.224)
        self.assertEqual(b[q1], 1.224)
        self.assertEqual(b[q2], 2.303)

    def test_zero_correct_attempt_scores_zero(self):
        attempt = self._attempt('u0', [False, False, False])
        result = evaluate_attempt_rasch(attempt)
        self.assertEqual((result['theta'], result['scaled_score'], result['grade']), (-4.0, 0.0, '—'))
