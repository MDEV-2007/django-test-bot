"""Ildizbek learning analytics: KPIs, insights, mistake analytics, recommendations.

The data-integrity rules are the point of these tests: no value without enough data,
no delta without a complete comparison window, no insight without a significant test,
no lesson or price that does not exist.
"""
from datetime import timedelta

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Profile
from analytics import learning, stats
from analytics.recommendations import outcomes, recommendations
from core.models import SystemFeatureFlags
from intelligence import twin
from intelligence.models import LearnerSkillEvent, LearnerSkillState, Recommendation
from intelligence.nba import record_feedback
from learning.models import Lesson, VideoLesson
from panel.models import FeatureFlag
from premium.models import SubscriptionPlan
from tests_app.models import Attempt, AttemptAnswer

from .factories import make_question, make_subject, make_test_set, make_topic, make_user


def enable_twin(on=True):
    flags = SystemFeatureFlags.load()
    flags.enable_learner_twin = on
    flags.save()


class Base(TestCase):
    def setUp(self):
        cache.clear()
        self.now = timezone.now()
        self.user, self.profile = make_user('kpi_student')
        self.subject = make_subject()
        self.topic = make_topic(self.subject, 'Amir Temur')
        self.questions = [make_question(subject=self.subject, topic=self.topic, body=f'Q{i}') for i in range(45)]
        self.test_set = make_test_set(subject=self.subject, questions=self.questions[:5])

    def age(self, days):
        User.objects.filter(pk=self.user.pk).update(date_joined=self.now - timedelta(days=days))
        self.profile = Profile.objects.select_related('user').get(pk=self.profile.pk)

    def answer(self, question, ok, at, time_sec=None, profile=None):
        a = Attempt.objects.create(profile=profile or self.profile, test=self.test_set, is_completed=True,
                                   completed_at=at, score=100.0 if ok else 0.0)
        return AttemptAnswer.objects.create(attempt=a, question=question, is_correct=ok, answered_at=at,
                                            selected_choice=question.choices.get(is_correct=ok),
                                            time_spent_sec=time_sec)

    def kpi(self, key):
        return next(k for k in learning.compute_kpis(self.profile, now=self.now)['kpis'] if k['key'] == key)


class KpiTests(Base):
    def test_new_learner_gets_no_numbers(self):
        out = learning.compute_kpis(self.profile, now=self.now)['kpis']
        for k in out:
            self.assertIsNone(k['value'], k['key'])
            self.assertIsNone(k['delta'], k['key'])
            self.assertIn(k['status'], ('insufficient', 'unavailable'))
            self.assertTrue(k['reason'])

    def test_hint_metrics_are_unavailable_not_zero(self):
        self.age(30)
        for key in ('hint_usage', 'independent_solving'):
            k = self.kpi(key)
            self.assertEqual((k['status'], k['value']), ('unavailable', None))
            self.assertIn('hint', k['reason'].lower())

    def test_engagement_with_delta_only_when_previous_week_complete(self):
        self.age(20)
        for d in (1, 2, 3):
            self.answer(self.questions[d], True, self.now - timedelta(days=d))
        self.answer(self.questions[9], True, self.now - timedelta(days=10))
        k = self.kpi('engagement')
        self.assertEqual(k['value'], round(3 / 7 * 100, 1))
        self.assertEqual(k['previous']['value'], round(1 / 7 * 100, 1))
        self.assertEqual(k['delta'], round(3 / 7 * 100 - 1 / 7 * 100, 1))
        self.assertEqual(k['reliability'], 'high')  # a full count of days, not a sample
        self.age(10)  # previous week starts before sign-up: no comparison
        self.assertIsNone(self.kpi('engagement')['delta'])

    def test_first_attempt_accuracy_counts_only_first_answers(self):
        self.age(30)
        # Answered (wrong) before the window: its later answers are not first attempts.
        self.answer(self.questions[0], False, self.now - timedelta(days=20))
        for i, q in enumerate(self.questions[:25]):
            self.answer(q, i % 5 != 0, self.now - timedelta(days=2))
        k = self.kpi('first_attempt_accuracy')
        self.assertEqual(k['n'], 24)
        self.assertEqual(k['value'], round(sum(i % 5 != 0 for i in range(1, 25)) / 24 * 100, 1))
        self.assertIsNone(k['previous'])  # 1 first answer in the previous week < 20
        self.assertIsNone(k['delta'])

    def test_first_attempt_below_minimum_is_insufficient(self):
        self.age(30)
        for q in self.questions[:19]:
            self.answer(q, True, self.now - timedelta(days=1))
        k = self.kpi('first_attempt_accuracy')
        self.assertEqual((k['status'], k['value'], k['n']), ('insufficient', None, 19))

    def test_solving_time_is_a_median_without_outliers(self):
        self.age(30)
        for i, q in enumerate(self.questions[:20]):
            self.answer(q, True, self.now - timedelta(days=1), time_sec=30 + i % 3)
        self.answer(self.questions[20], True, self.now - timedelta(days=1), time_sec=5000)
        self.answer(self.questions[21], True, self.now - timedelta(days=1), time_sec=0)
        k = self.kpi('avg_solving_time')
        self.assertEqual((k['n'], k['value']), (20, 31))

    def test_weekly_progress_from_twin_events(self):
        enable_twin()
        self.age(30)
        for i in range(10):
            LearnerSkillEvent.objects.create(
                profile=self.profile, topic=self.topic, model_version=twin.TWIN_VERSION, source='test',
                source_id=i + 1, question_id=self.questions[i].pk, is_correct=True,
                p_before=0.30 + i * 0.02, p_after=0.32 + i * 0.02, observed_at=self.now - timedelta(days=1))
        k = self.kpi('weekly_progress')
        self.assertEqual((k['status'], k['value'], k['n']), ('ok', 20.0, 10))
        enable_twin(False)
        self.assertEqual(self.kpi('weekly_progress')['status'], 'unavailable')

    def test_consistency_needs_a_full_28_day_window(self):
        self.age(20)
        self.answer(self.questions[0], True, self.now - timedelta(days=1))
        self.assertEqual(self.kpi('consistency')['status'], 'insufficient')
        self.age(40)
        self.assertEqual(self.kpi('consistency')['value'], round(1 / 28 * 100, 1))

    def test_other_learners_answers_are_not_counted(self):
        self.age(30)
        _, other = make_user('begona')
        for q in self.questions[:25]:
            self.answer(q, True, self.now - timedelta(days=1), time_sec=20, profile=other)
        self.assertEqual(self.kpi('first_attempt_accuracy')['n'], 0)
        self.assertEqual(self.kpi('avg_solving_time')['n'], 0)


class SeriesTests(Base):
    def test_weekly_accuracy_has_gaps_not_guesses(self):
        self.age(20)
        for q in self.questions[:12]:
            self.answer(q, True, self.now - timedelta(days=1))
        for q in self.questions[12:15]:
            self.answer(q, False, self.now - timedelta(days=9))
        weekly = learning.compute_series(self.profile, now=self.now)['weekly']
        self.assertEqual(len(weekly), learning.SERIES_WEEKS)
        self.assertEqual((weekly[-1]['accuracy'], weekly[-1]['first_attempts']), (100.0, 12))
        self.assertEqual((weekly[-2]['accuracy'], weekly[-2]['first_attempts']), (None, 3))
        self.assertTrue(weekly[0]['before_signup'])
        self.assertFalse(weekly[-1]['before_signup'])

    def test_daily_activity_counts(self):
        self.answer(self.questions[0], True, self.now - timedelta(minutes=5))
        self.answer(self.questions[1], False, self.now - timedelta(minutes=4))
        activity = learning.compute_series(self.profile, now=self.now)['activity']
        self.assertEqual(len(activity), learning.ACTIVITY_DAYS)
        self.assertEqual(activity[-1]['answers'], 2)
        self.assertEqual(sum(d['answers'] for d in activity), 2)


class StatsTests(TestCase):
    def test_two_proportion(self):
        self.assertGreater(stats.two_proportion_p(20, 40, 20, 40), 0.9)
        self.assertLess(stats.two_proportion_p(35, 40, 10, 40), 0.001)
        self.assertIsNone(stats.two_proportion_p(0, 0, 1, 2))

    def test_mann_whitney(self):
        self.assertGreater(stats.mann_whitney_p([1, 2, 3] * 10, [1, 2, 3] * 10), 0.9)
        self.assertLess(stats.mann_whitney_p(list(range(30)), list(range(100, 130))), 0.001)

    def test_median(self):
        self.assertEqual(stats.median([3, 1, 2]), 2)
        self.assertEqual(stats.median([1, 2, 3, 4]), 2.5)
        self.assertIsNone(stats.median([]))


class InsightTests(Base):
    def at_hour(self, hour, days_ago):
        local = timezone.localtime(self.now - timedelta(days=days_ago))
        return local.replace(hour=hour, minute=0, second=0, microsecond=0)

    def test_best_time_needs_significance_and_is_labelled_correlation(self):
        self.age(90)
        for i in range(30):
            self.answer(self.questions[i], True, self.at_hour(20, 2 + i % 20))
            self.answer(self.questions[i], i < 5, self.at_hour(9, 2 + i % 20))
        found = {i['key']: i for i in learning.compute_insights(self.profile, now=self.now)['insights']}
        best = found['best_time']
        self.assertEqual(best['kind'], 'correlation')
        self.assertIn('sabab emas', best['text'])
        self.assertLess(best['basis']['p_value'], stats.ALPHA)
        self.assertEqual(best['basis']['n'], {'evening': 30, 'other': 30})

    def test_no_insight_without_a_real_difference_or_enough_data(self):
        self.age(90)
        for i in range(30):
            self.answer(self.questions[i], i % 2 == 0, self.at_hour(20, 2 + i % 20))
            self.answer(self.questions[i], i % 2 == 0, self.at_hour(9, 2 + i % 20))
        keys = [i['key'] for i in learning.compute_insights(self.profile, now=self.now)['insights']]
        self.assertNotIn('best_time', keys)
        _, fresh = make_user('yangi')
        self.assertEqual(learning.compute_insights(fresh, now=self.now)['insights'], [])

    def test_hint_trend_is_reported_unavailable(self):
        self.assertEqual(learning.compute_insights(self.profile, now=self.now)['unavailable'][0]['key'], 'hint_trend')


class MistakeAnalyticsTests(Base):
    def test_small_samples_are_insufficient_and_explanations_never_scored(self):
        self.answer(self.questions[0], False, self.now - timedelta(days=1))
        out = learning.mistake_analytics(self.profile, now=self.now)
        self.assertEqual(out['categories']['status'], 'insufficient')
        self.assertEqual(out['after_mistake']['status'], 'insufficient')
        self.assertEqual(out['explanation_effect']['status'], 'insufficient')
        self.assertIsNone(out['explanation_effect']['value'])

    def test_categories_with_shares(self):
        for q in self.questions[:6]:
            self.answer(q, False, self.now - timedelta(days=1))
        cats = learning.mistake_analytics(self.profile, now=self.now)['categories']
        self.assertEqual((cats['status'], cats['n']), ('ok', 6))
        self.assertAlmostEqual(sum(c['share'] for c in cats['items']), 100, delta=0.5)

    def test_after_mistake_rate(self):
        for i in range(12):
            for j, ok in enumerate((False, True)):
                LearnerSkillEvent.objects.create(
                    profile=self.profile, topic=self.topic, model_version=twin.TWIN_VERSION, source='test',
                    source_id=i * 2 + j + 1, question_id=self.questions[i].pk, is_correct=ok, p_before=0.4,
                    p_after=0.4, observed_at=self.now - timedelta(days=1, minutes=60 - i * 4 - j))
        out = learning.mistake_analytics(self.profile, now=self.now)['after_mistake']
        self.assertEqual((out['status'], out['n'], out['value']), ('ok', 12, 100.0))


class RecommendationTests(Base):
    def setUp(self):
        super().setUp()
        enable_twin()
        LearnerSkillState.objects.create(profile=self.profile, topic=self.topic, model_version=twin.TWIN_VERSION,
                                         p_mastery=0.3, confidence=0.7, attempts=9, correct=3,
                                         last_practiced_at=self.now)
        self.profile.target_subject = self.subject
        self.profile.save()

    def lesson(self, premium=True):
        lesson = Lesson.objects.create(topic=self.topic, title='Temur davlati', content='...', is_published=True)
        VideoLesson.objects.create(lesson=lesson, title='Video', video_url='https://example.com/v',
                                   is_premium=premium)
        return lesson

    def first(self):
        return next(i for i in recommendations(self.profile)['items'] if i['topic'])

    def test_item_explains_reason_gap_duration_and_links(self):
        item = self.first()
        self.assertEqual((item['subject']['id'], item['topic']['id']), (self.subject.pk, self.topic.pk))
        self.assertEqual(item['action_type'], 'practice')
        self.assertIn("O'zlashtirish kam", item['gap']['text'])
        self.assertTrue(item['reason'])
        self.assertGreater(item['duration_min'], 0)
        self.assertIn(f'topic_id={self.topic.pk}', item['practice_href'])

    def test_missing_lesson_is_flagged_not_invented(self):
        content = self.first()['content']
        self.assertEqual((content['lessons'], content['content_needed'], content['upgrade']), ([], True, None))

    def test_locked_media_and_price_only_from_a_plan_on_sale(self):
        self.lesson()
        content = self.first()['content']
        self.assertTrue(content['lessons'][0]['media'][0]['locked'])
        self.assertIsNone(content['upgrade'])  # no plan exists -> no price, no buy link
        SubscriptionPlan.objects.create(plan_type='lessons', name='PRO', price=49000, duration_days=30)
        upgrade = self.first()['content']['upgrade']
        self.assertEqual((upgrade['name'], upgrade['price'], upgrade['href']), ('PRO', '49000.00', '/premium'))
        FeatureFlag.ensure_all_defaults_exist()
        FeatureFlag.objects.filter(key='premium_enabled').update(is_enabled=False)
        cache.clear()  # FeatureFlag rows are cached
        self.assertIsNone(self.first()['content']['upgrade'])

    def test_premium_learner_sees_unlocked_media(self):
        self.lesson()
        Profile.objects.filter(pk=self.profile.pk).update(is_premium=True, premium_expires_at=None)
        self.profile.refresh_from_db()
        content = self.first()['content']
        self.assertFalse(content['lessons'][0]['media'][0]['locked'])
        self.assertIsNone(content['upgrade'])

    def test_logged_once_and_outcome_tracked_after_acceptance(self):
        rid = self.first()['id']
        self.assertEqual(self.first()['id'], rid)
        self.assertEqual(Recommendation.objects.filter(profile=self.profile, target_topic=self.topic).count(), 1)
        self.assertEqual(outcomes(self.profile), [])
        record_feedback(self.profile, rid, 'accepted')
        self.assertEqual(outcomes(self.profile)[0]['status'], 'pending')
        LearnerSkillEvent.objects.create(
            profile=self.profile, topic=self.topic, model_version=twin.TWIN_VERSION, source='test', source_id=99,
            question_id=self.questions[0].pk, is_correct=True, p_before=0.3, p_after=0.45,
            observed_at=timezone.now() + timedelta(seconds=1))
        row = outcomes(self.profile)[0]
        self.assertEqual((row['status'], row['before'], row['after'], row['delta']), ('measured', 30, 45, 15.0))


class ApiTests(Base):
    def setUp(self):
        super().setUp()
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        FeatureFlag.ensure_all_defaults_exist()

    def gate(self, on, admin_only=False):
        FeatureFlag.objects.filter(key='learning_analytics').update(is_enabled=on, admin_only=admin_only)
        cache.clear()

    def test_gate_and_shape(self):
        for url in ('/api/analytics/learning/', '/api/analytics/learning/recommendations/'):
            self.assertEqual(self.client.get(url).status_code, 403, url)
            self.assertIn(APIClient().get(url).status_code, (401, 403))
        self.gate(True)
        body = self.client.get('/api/analytics/learning/').json()
        self.assertEqual({k['key'] for k in body['kpis']},
                         {'engagement', 'weekly_progress', 'first_attempt_accuracy', 'independent_solving',
                          'hint_usage', 'consistency', 'avg_solving_time'})
        self.assertIn('insights', body)
        self.assertIn('mistakes', body)
        self.assertEqual(len(body['series']['weekly']), 8)
        self.assertEqual(self.client.get('/api/analytics/learning/recommendations/').status_code, 200)

    def test_admin_only_beta(self):
        self.gate(False, admin_only=True)
        self.assertEqual(self.client.get('/api/analytics/learning/').status_code, 403)
        User.objects.filter(pk=self.user.pk).update(is_superuser=True)
        self.user.refresh_from_db()
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.get('/api/analytics/learning/').status_code, 200)
