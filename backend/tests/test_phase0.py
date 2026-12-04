"""Phase 0 tests: scheduled calibration, item quality in stats API, time_spent_sec on QuizSessionAnswer."""
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from intelligence.models import ModelParameterSet
from sprint.models import QuizSession, QuizSessionAnswer

from .factories import make_question, make_subject, make_topic, make_user
from .test_learner_twin import TwinTestBase


class ItemQualityReportTests(TwinTestBase):
    def test_insufficient_data_returns_zero(self):
        from intelligence.management.commands.intel_scheduled_calibration import item_quality_report
        report = item_quality_report()
        self.assertEqual(report['items_analyzed'], 0)


class StatsAPIItemQualityTests(TestCase):
    def setUp(self):
        self.admin_user, _ = make_user(username='boss', role='superadmin')
        self.client = APIClient()
        self.client.force_authenticate(self.admin_user)

    def test_stats_includes_item_quality_and_calibration(self):
        now = timezone.now()
        ModelParameterSet.objects.create(
            name='item_quality', version='item-quality-1.0.0',
            metrics={'items_analyzed': 50, 'responses': 1000, 'misfit_count': 3,
                     'misfit_items': [{'item_id': 1, 'outfit': 1.5}],
                     'low_discrimination_count': 2,
                     'low_discrimination_items': [{'item_id': 2, 'p_value': 0.97, 'n': 20, 'issue': 'too_easy'}],
                     'difficulty_range': {'min': -2.0, 'max': 2.0, 'mean': 0.1}},
            trained_at=now,
        )
        ModelParameterSet.objects.create(
            name='irt', version='irt-1.0.0', params={'b': {}}, trained_at=now,
        )
        resp = self.client.get('/api/panel/intelligence/stats/')
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIsNotNone(data['item_quality'])
        self.assertEqual(data['item_quality']['misfit_count'], 3)
        self.assertIsNotNone(data['calibration'])
        self.assertFalse(data['calibration']['stale'])

    def test_stats_without_calibration_returns_null(self):
        resp = self.client.get('/api/panel/intelligence/stats/')
        data = resp.json()
        self.assertIsNone(data['item_quality'])
        self.assertIsNone(data['calibration'])


class QuizSessionAnswerTimeSpentTests(TestCase):
    def setUp(self):
        self.user, self.profile = make_user()
        self.q = make_question(subject=make_subject(), topic=make_topic(make_subject('T2', 't2'), 'Test'))

    def _session(self):
        return QuizSession.objects.create(
            user=self.user, mode=QuizSession.MODE_SPRINT,
            question_ids=[self.q.id],
            expires_at=timezone.now() + timezone.timedelta(minutes=5),
        )

    def test_time_spent_sec_field_exists(self):
        session = self._session()
        correct = self.q.choices.filter(is_correct=True).first()
        answer = QuizSessionAnswer.objects.create(
            session=session, question=self.q, selected_option=correct,
            is_correct=True, time_spent_sec=12,
        )
        answer.refresh_from_db()
        self.assertEqual(answer.time_spent_sec, 12)

    def test_time_spent_sec_nullable(self):
        session = self._session()
        correct = self.q.choices.filter(is_correct=True).first()
        answer = QuizSessionAnswer.objects.create(
            session=session, question=self.q, selected_option=correct,
            is_correct=True,
        )
        answer.refresh_from_db()
        self.assertIsNone(answer.time_spent_sec)
