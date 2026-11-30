"""Learner Digital Twin: observation adapter, BKT state writes, idempotency, rebuild, hook."""
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from core.models import SystemFeatureFlags
from intelligence import twin
from intelligence.models import LearnerSkillEvent, LearnerSkillState, ModelParameterSet
from intelligence.models_math import bkt, confidence
from intelligence.observations import test_observations as collect_observations
from tests_app.models import Attempt, AttemptAnswer

from .factories import make_question, make_subject, make_test_set, make_topic, make_user


def enable_twin(on=True):
    flags = SystemFeatureFlags.load()
    flags.enable_learner_twin = on
    flags.save()


class TwinTestBase(TestCase):
    def setUp(self):
        self.user, self.profile = make_user()
        self.subject = make_subject()
        self.topic = make_topic(self.subject, 'Amir Temur')
        self.other_topic = make_topic(self.subject, 'Xronologiya')
        self.q = [make_question(subject=self.subject, topic=self.topic, body=f'Q{i}') for i in range(3)]
        self.q_other = make_question(subject=self.subject, topic=self.other_topic, body='QO')
        self.q_untagged = make_question(subject=self.subject, body='QU')
        self.test_set = make_test_set(subject=self.subject, questions=[*self.q, self.q_other, self.q_untagged])

    def attempt(self, results, profile=None, completed=True):
        """results: [(question, True/False/None)], None = skipped."""
        attempt = Attempt.objects.create(
            profile=profile or self.profile, test=self.test_set, is_completed=completed,
            completed_at=timezone.now() if completed else None,
        )
        for question, ok in results:
            choice = None if ok is None else question.choices.get(is_correct=ok)
            AttemptAnswer.objects.create(attempt=attempt, question=question, selected_choice=choice,
                                         is_correct=bool(ok), answered_at=timezone.now())
        return attempt


class ObservationTests(TwinTestBase):
    def test_filters_and_order(self):
        written = make_question(subject=self.subject, topic=self.topic, body='W')
        written.question_type = 'open_written'
        written.save()
        a = self.attempt([(self.q[0], True), (self.q[1], None), (self.q_untagged, True),
                          (written, True), (self.q[2], False)])
        self.attempt([(self.q[0], True)], completed=False)

        obs = collect_observations(profile_id=self.profile.id)
        self.assertEqual([(o.question_id, o.correct) for o in obs],
                         [(self.q[0].id, True), (self.q[2].id, False)])
        self.assertEqual(collect_observations(attempt_id=a.id), obs)

    def test_requires_a_filter(self):
        with self.assertRaises(ValueError):
            collect_observations()


class ApplyTests(TwinTestBase):
    def test_state_matches_bkt_trace_and_events_chain(self):
        self.attempt([(self.q[0], True), (self.q[1], False), (self.q[2], True), (self.q_other, True)])
        applied = twin.apply_observations(collect_observations(profile_id=self.profile.id))

        self.assertEqual(applied, 4)
        state = LearnerSkillState.objects.get(profile=self.profile, topic=self.topic)
        expected = bkt.trace([(True, 1.0), (False, 1.0), (True, 1.0)], bkt.BKTParams())
        self.assertAlmostEqual(state.p_mastery, expected[-1])
        self.assertEqual((state.attempts, state.correct), (3, 2))
        self.assertEqual((state.evidence_alpha, state.evidence_beta), (3.0, 2.0))
        self.assertAlmostEqual(state.confidence, confidence.confidence(3.0, 2.0))
        self.assertEqual(state.model_version, twin.TWIN_VERSION)

        events = list(LearnerSkillEvent.objects.filter(topic=self.topic).order_by('id'))
        self.assertEqual([e.p_after for e in events], expected)
        self.assertEqual(events[0].p_before, bkt.BKTParams().p_init)
        self.assertEqual(events[1].p_before, events[0].p_after)

    def test_two_correct_answers_give_low_confidence(self):
        self.attempt([(self.q[0], True), (self.q[1], True)])
        twin.apply_observations(collect_observations(profile_id=self.profile.id))
        state = LearnerSkillState.objects.get(profile=self.profile, topic=self.topic)
        self.assertAlmostEqual(state.confidence, 0.30, places=2)

    def test_idempotent(self):
        self.attempt([(self.q[0], True), (self.q[1], False)])
        obs = collect_observations(profile_id=self.profile.id)
        twin.apply_observations(obs)
        before = LearnerSkillState.objects.get(topic=self.topic).p_mastery

        self.assertEqual(twin.apply_observations(obs), 0)
        self.assertEqual(LearnerSkillEvent.objects.count(), 2)
        self.assertEqual(LearnerSkillState.objects.get(topic=self.topic).p_mastery, before)

    def test_stored_parameters_are_used(self):
        params = {'p_init': 0.5, 'p_learn': 0.0, 'p_guess': 0.25, 'p_slip': 0.05}
        ModelParameterSet.objects.create(name=bkt.MODEL_NAME, version=bkt.MODEL_VERSION, params=params)
        self.attempt([(self.q[0], True)])
        twin.apply_observations(collect_observations(profile_id=self.profile.id))
        expected = bkt.update(0.5, True, bkt.BKTParams(**params))
        self.assertAlmostEqual(LearnerSkillState.objects.get(topic=self.topic).p_mastery, expected)


class RecordAndRebuildTests(TwinTestBase):
    def test_record_attempt_respects_flag(self):
        a = self.attempt([(self.q[0], True)])
        self.assertEqual(twin.record_attempt(a.id), 0)
        self.assertFalse(LearnerSkillState.objects.exists())

        enable_twin()
        self.assertEqual(twin.record_attempt(a.id), 1)
        self.assertTrue(LearnerSkillState.objects.filter(topic=self.topic).exists())

    def test_rebuild_equals_live_and_isolates_learners_and_versions(self):
        _, other = make_user(username='other')
        enable_twin()
        for results in ([(self.q[0], True), (self.q[1], False)], [(self.q[2], True), (self.q_other, False)]):
            twin.record_attempt(self.attempt(results).id)
        twin.record_attempt(self.attempt([(self.q[0], True)], profile=other).id)
        old = LearnerSkillState.objects.create(profile=self.profile, topic=self.topic,
                                               model_version='bkt-0.9.0', p_mastery=0.9, confidence=0.5)
        live = dict(LearnerSkillState.objects.filter(profile=self.profile, model_version=twin.TWIN_VERSION)
                    .values_list('topic_id', 'p_mastery'))

        self.assertEqual(twin.rebuild(self.profile.id), 4)
        rebuilt = dict(LearnerSkillState.objects.filter(profile=self.profile, model_version=twin.TWIN_VERSION)
                       .values_list('topic_id', 'p_mastery'))
        self.assertEqual(rebuilt, live)
        self.assertTrue(LearnerSkillState.objects.filter(pk=old.pk).exists())
        self.assertEqual(LearnerSkillEvent.objects.filter(profile=other).count(), 1)

    def test_command(self):
        self.attempt([(self.q[0], True)])
        call_command('intel_rebuild_twin', '--profile', str(self.profile.id), stdout=mock.Mock())
        self.assertEqual(LearnerSkillEvent.objects.count(), 1)
        call_command('intel_rebuild_twin', '--all', stdout=mock.Mock())
        self.assertEqual(LearnerSkillEvent.objects.count(), 1)
        with self.assertRaises(CommandError):
            call_command('intel_rebuild_twin')


class FinishHookTests(TwinTestBase):
    def _finish(self):
        client = APIClient()
        client.force_authenticate(user=self.user)
        attempt = Attempt.objects.create(profile=self.profile, test=self.test_set)
        for question in self.q:
            AttemptAnswer.objects.create(attempt=attempt, question=question)
            client.post(f'/api/tests/attempts/{attempt.id}/answer/', {
                'question_id': question.id, 'q_idx': 1,
                'choice_id': question.choices.get(is_correct=True).id,
            }, format='json')
        with mock.patch('core.background.submit', side_effect=lambda fn, *a, **k: fn(*a, **k)), \
                self.captureOnCommitCallbacks(execute=True):
            response = client.post(f'/api/tests/attempts/{attempt.id}/finish/')
        self.assertEqual(response.status_code, 200)

    def test_finish_updates_twin_when_enabled(self):
        enable_twin()
        self._finish()
        state = LearnerSkillState.objects.get(profile=self.profile, topic=self.topic)
        self.assertEqual((state.attempts, state.correct), (3, 3))

    def test_finish_writes_nothing_when_disabled(self):
        self._finish()
        self.assertFalse(LearnerSkillState.objects.exists())


class KnowledgeMapTests(TwinTestBase):
    def _home(self):
        client = APIClient()
        client.force_authenticate(user=self.user)
        response = client.get('/api/dashboard/home/')
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_absent_when_flag_off(self):
        self.attempt([(self.q[0], True)])
        twin.rebuild(self.profile.id)
        self.assertNotIn('knowledge_map', self._home())

    def test_estimate_label_and_measured_value(self):
        enable_twin()
        twin.record_attempt(self.attempt([(self.q[0], True), (self.q[1], True)]).id)  # 2 answers
        for _ in range(8):  # Xronologiya: 8 consistent correct answers, one per attempt
            twin.record_attempt(self.attempt([(self.q_other, True)]).id)

        km = self._home()['knowledge_map']
        self.assertEqual(km['model_version'], twin.TWIN_VERSION)
        by_title = {i['title']: i for i in km['items']}
        temur, chrono = by_title['Amir Temur'], by_title['Xronologiya']
        self.assertTrue(temur['is_estimate'])
        self.assertAlmostEqual(temur['confidence'], 0.30, places=2)
        self.assertFalse(chrono['is_estimate'])
        self.assertEqual(km['items'][0]['title'], 'Xronologiya')  # most evidence first
        state = LearnerSkillState.objects.get(profile=self.profile, topic=self.other_topic)
        self.assertEqual(chrono['mastery'], round(state.p_mastery * 100))

    def test_scoped_to_subject_and_learner(self):
        from .factories import make_subject as mk_subject
        enable_twin()
        other_subject = mk_subject('Matematika', 'matematika')
        math_topic = make_topic(other_subject, 'Algebra')
        math_q = make_question(subject=other_subject, topic=math_topic, body='M')
        _, someone = make_user(username='someone')
        twin.record_attempt(self.attempt([(self.q[0], True), (math_q, True)]).id)
        twin.record_attempt(self.attempt([(self.q_other, True)], profile=someone).id)

        items = twin.knowledge_map(self.profile, self.subject)['items']
        self.assertEqual([i['title'] for i in items], ['Amir Temur'])
        self.assertEqual(len(twin.knowledge_map(self.profile)['items']), 2)
