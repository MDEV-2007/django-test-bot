"""Next Best Action v1 rules, logging/reuse, feedback endpoint, dashboard wiring."""
from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APIClient

from intelligence import nba, twin
from intelligence.models import LearnerSkillState, Recommendation
from tests_app.models import RevisionItem

from .factories import make_question, make_topic, make_user
from .test_learner_twin import TwinTestBase, enable_twin


class NBATestBase(TwinTestBase):
    def setUp(self):
        super().setUp()
        enable_twin()

    def state(self, topic, p, conf, attempts=5):
        return LearnerSkillState.objects.create(
            profile=self.profile, topic=topic, model_version=twin.TWIN_VERSION, p_mastery=p,
            confidence=conf, attempts=attempts, last_practiced_at=timezone.now())


class RuleTests(NBATestBase):
    def test_due_revision_comes_first(self):
        RevisionItem.objects.create(profile=self.profile, question=self.q[0], subject=self.subject)
        self.state(self.topic, 0.2, 0.2)
        a = nba.decide(self.profile, self.subject)
        self.assertEqual((a['action_type'], a['context']['due_count']), ('revision', 1))

    def test_not_yet_due_revision_is_ignored(self):
        RevisionItem.objects.create(profile=self.profile, question=self.q[0], subject=self.subject,
                                    box=1, due_at=timezone.now() + timedelta(days=1))
        self.assertNotEqual(nba.decide(self.profile, self.subject)['action_type'], 'revision')

    def test_uncertain_topic_gets_diagnostic(self):
        self.state(self.topic, 0.3, 0.25, attempts=2)
        self.state(self.other_topic, 0.2, 0.7)
        a = nba.decide(self.profile, self.subject)
        self.assertEqual((a['action_type'], a['target_topic']), ('diagnostic', self.topic))

    def test_measured_weak_topic_gets_practice(self):
        self.state(self.topic, 0.5, 0.6)
        self.state(self.other_topic, 0.3, 0.7)
        a = nba.decide(self.profile, self.subject)
        self.assertEqual((a['action_type'], a['target_topic']), ('practice', self.other_topic))

    def test_new_topic_then_mixed(self):
        self.state(self.topic, 0.9, 0.8)
        a = nba.decide(self.profile, self.subject)
        self.assertEqual((a['action_type'], a['target_topic']), ('new_topic', self.other_topic))
        self.state(self.other_topic, 0.9, 0.8)
        self.assertEqual(nba.decide(self.profile, self.subject)['action_type'], 'mixed')

    def test_new_learner_gets_first_topic_with_questions(self):
        make_topic(self.subject, 'Bo\'sh mavzu')  # no questions -> never proposed
        a = nba.decide(self.profile, self.subject)
        self.assertEqual(a['action_type'], 'new_topic')
        self.assertTrue(a['target_topic'].questions.exists())

    def test_skipped_topic_is_not_reproposed_for_a_day(self):
        self.state(self.topic, 0.3, 0.7)
        self.state(self.other_topic, 0.4, 0.7)
        Recommendation.objects.create(profile=self.profile, action_type='practice', target_topic=self.topic,
                                      reason='x', expected_duration_s=1, model_version=nba.MODEL_VERSION,
                                      skipped_at=timezone.now())
        self.assertEqual(nba.decide(self.profile, self.subject)['target_topic'], self.other_topic)

    def test_subject_scoping(self):
        from .factories import make_subject
        other = make_subject('Matematika', 'matematika')
        algebra = make_topic(other, 'Algebra')
        make_question(subject=other, topic=algebra)
        self.state(algebra, 0.1, 0.9)
        self.state(self.topic, 0.5, 0.9)
        self.assertEqual(nba.decide(self.profile, self.subject)['target_topic'], self.topic)
        self.assertEqual(nba.decide(self.profile)['target_topic'], algebra)


class LoggingAndFeedbackTests(NBATestBase):
    def test_identical_unanswered_recommendation_is_reused(self):
        first = nba.next_best_action(self.profile, self.subject)
        second = nba.next_best_action(self.profile, self.subject)
        self.assertEqual(first['id'], second['id'])
        self.assertEqual(Recommendation.objects.count(), 1)
        rec = Recommendation.objects.get()
        self.assertEqual((rec.model_version, rec.subject_id_snapshot), (nba.MODEL_VERSION, self.subject.pk))

    def test_feedback_endpoint_first_answer_wins_and_is_owner_only(self):
        rec_id = nba.next_best_action(self.profile, self.subject)['id']
        client = APIClient()
        client.force_authenticate(user=self.user)
        url = f'/api/dashboard/recommendations/{rec_id}/feedback/'
        self.assertEqual(client.post(url, {'outcome': 'nope'}, format='json').status_code, 400)
        self.assertEqual(client.post(url, {'outcome': 'accepted'}, format='json').status_code, 200)
        client.post(url, {'outcome': 'skipped'}, format='json')
        rec = Recommendation.objects.get(pk=rec_id)
        self.assertIsNotNone(rec.accepted_at)
        self.assertIsNone(rec.skipped_at)

        stranger, _ = make_user(username='stranger')
        client.force_authenticate(user=stranger)
        self.assertEqual(client.post(url, {'outcome': 'skipped'}, format='json').status_code, 404)

    def test_answered_recommendation_is_not_reused(self):
        first = nba.next_best_action(self.profile, self.subject)
        nba.record_feedback(self.profile, first['id'], 'accepted')
        self.assertNotEqual(nba.next_best_action(self.profile, self.subject)['id'], first['id'])


class DashboardWiringTests(NBATestBase):
    def _home(self):
        client = APIClient()
        client.force_authenticate(user=self.user)
        return client.get('/api/dashboard/home/').json()

    def test_next_action_in_home_when_enabled(self):
        data = self._home()
        self.assertEqual(data['next_action']['action_type'], 'new_topic')
        self.assertEqual(data['next_action']['model_version'], nba.MODEL_VERSION)
        self.assertIn('suggested_topic', data)  # old field kept for compatibility

    def test_absent_when_disabled(self):
        enable_twin(False)
        data = self._home()
        self.assertNotIn('next_action', data)
        self.assertFalse(Recommendation.objects.exists())


class IntelligenceEventTests(NBATestBase):
    def test_shown_once_and_feedback_events_are_versioned(self):
        from analytics.models import ProductEvent
        rec = nba.next_best_action(self.profile, self.subject)
        nba.next_best_action(self.profile, self.subject)  # reused -> no second "shown"
        nba.record_feedback(self.profile, rec['id'], 'accepted')
        nba.record_feedback(self.profile, rec['id'], 'skipped')  # ignored, first answer wins
        names = list(ProductEvent.objects.order_by('id').values_list('name', flat=True))
        self.assertEqual(names, ['recommendation_shown', 'recommendation_accepted'])
        self.assertEqual(ProductEvent.objects.first().props['v'], 1)


class DiagnosisTests(NBATestBase):
    def test_repeated_errors_become_a_checked_hypothesis(self):
        from intelligence.diagnosis import error_hypotheses
        twin.record_attempt(self.attempt([(self.q[0], False), (self.q[1], False), (self.q[2], False),
                                          (self.q_other, True)]).id)
        from datetime import timedelta
        LearnerSkillState.objects.filter(topic=self.other_topic).update(  # newer uncertain topic
            confidence=0.2, last_practiced_at=timezone.now() + timedelta(hours=1))
        hyp = error_hypotheses(self.profile, self.subject)
        self.assertEqual((hyp[0]['topic_id'], hyp[0]['evidence'], hyp[0]['status']), (self.topic.id, 3, 'hypothesis'))
        a = nba.decide(self.profile, self.subject, revision=False)
        self.assertEqual((a['action_type'], a['target_topic']), ('diagnostic', self.topic))
