"""Section 6: Analytics data trust — verify every metric source, formula, and empty-state safety."""
from django.test import TestCase
from django.utils import timezone

from analytics.services import compute_cefr_skills, compute_mastery, compute_skill_radar, dashboard_data
from tests_app.models import Attempt, AttemptAnswer

from .factories import make_question, make_subject, make_test_set, make_user


class EmptyProfileAnalyticsTests(TestCase):
    """New user with zero attempts must get safe defaults, never fake values."""

    def setUp(self):
        _, self.profile = make_user('newbie')

    def test_dashboard_data_empty_user(self):
        data = dashboard_data(self.profile, use_cache=False)
        self.assertEqual(data['accuracy'], 0)
        self.assertEqual(data['total_tests'], 0)
        self.assertEqual(data['avg_score'], 0)
        self.assertEqual(data['time_minutes'], 0)
        self.assertLessEqual(data['readiness_estimate'], 1)
        self.assertEqual(data['accuracy_breakdown'], {'correct': 0, 'wrong': 0, 'skipped': 0})
        self.assertEqual(len(data['daily']), 14)
        self.assertTrue(all(d['count'] == 0 for d in data['daily']))
        self.assertEqual(len(data['monthly']), 6)
        self.assertEqual(data['subject_dist'], [])
        self.assertEqual(data['recent'], [])

    def test_mastery_empty_user(self):
        m = compute_mastery(self.profile)
        self.assertEqual(m['subjects'], [])
        self.assertEqual(m['topics'], [])
        self.assertEqual(m['weak'], [])
        self.assertEqual(m['strong'], [])

    def test_skill_radar_empty_user(self):
        r = compute_skill_radar(self.profile)
        self.assertFalse(r['has_data'])
        self.assertIsNone(r['overall'])
        for axis in r['axes'].values():
            if axis['value'] is not None:
                self.assertTrue(axis['is_proxy'])

    def test_cefr_empty_user(self):
        c = compute_cefr_skills(self.profile)
        self.assertFalse(c['has_data'])
        self.assertEqual(c['skills'], [])
        self.assertIsNone(c['writing']['avg_score'])


def _completed_attempt(profile, subject, correct_count=1, wrong_count=1):
    """Helper: create a completed attempt with known correct/wrong counts."""
    q_correct = [make_question(subject=subject, body=f'CQ{i}') for i in range(correct_count)]
    q_wrong = [make_question(subject=subject, body=f'WQ{i}') for i in range(wrong_count)]
    test_set = make_test_set(subject=subject, questions=q_correct + q_wrong)
    attempt = Attempt.objects.create(
        profile=profile, test=test_set, is_completed=True,
        score=round(correct_count / (correct_count + wrong_count) * 100),
        correct_answers=correct_count, wrong_answers=wrong_count, skipped_answers=0,
        completed_at=timezone.now(),
    )
    for q in q_correct:
        AttemptAnswer.objects.create(attempt=attempt, question=q, is_correct=True)
    for q in q_wrong:
        AttemptAnswer.objects.create(attempt=attempt, question=q, is_correct=False)
    return attempt


class SingleAttemptAnalyticsTests(TestCase):
    """User with one completed test should get accurate metrics."""

    def setUp(self):
        self.subject = make_subject()
        self.user, self.profile = make_user('active')
        _completed_attempt(self.profile, self.subject, correct_count=1, wrong_count=1)

    def test_accuracy_is_correct(self):
        data = dashboard_data(self.profile, use_cache=False)
        self.assertEqual(data['total_tests'], 1)
        self.assertEqual(data['accuracy'], 50)
        self.assertEqual(data['accuracy_breakdown']['correct'], 1)
        self.assertEqual(data['accuracy_breakdown']['wrong'], 1)

    def test_mastery_has_subject(self):
        m = compute_mastery(self.profile)
        self.assertEqual(len(m['subjects']), 1)
        self.assertEqual(m['subjects'][0]['name'], self.subject.name)
        self.assertEqual(m['subjects'][0]['mastery'], 50)

    def test_skill_radar_has_data(self):
        r = compute_skill_radar(self.profile)
        self.assertTrue(r['has_data'])
        self.assertIsNotNone(r['axes']['accuracy']['value'])
        self.assertEqual(r['axes']['accuracy']['value'], 50)


class ProxyAxisLabelsTests(TestCase):
    """Verify proxy axes are explicitly labeled."""

    def test_proxy_axes_marked(self):
        _, profile = make_user('checker')
        r = compute_skill_radar(profile)
        for name, axis in r['axes'].items():
            self.assertIn('is_proxy', axis)
            self.assertIn('basis', axis)
            self.assertIsInstance(axis['basis'], str)
            self.assertTrue(len(axis['basis']) > 5)
        self.assertTrue(r['axes']['logic']['is_proxy'])
        self.assertTrue(r['axes']['consistency']['is_proxy'])
        self.assertFalse(r['axes']['accuracy']['is_proxy'])
        self.assertFalse(r['axes']['subject_mastery']['is_proxy'])
