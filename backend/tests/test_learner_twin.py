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


class PracticeSourceTests(TwinTestBase):
    """Step 5: Sprint first answers and revision reviews feed the Twin."""

    def setUp(self):
        super().setUp()
        enable_twin()
        self.inline = mock.patch('core.background.submit', side_effect=lambda fn, *a, **k: fn(*a, **k))
        self.inline.start()
        self.addCleanup(self.inline.stop)

    def _sprint(self, mode, answers, revenge=()):
        from sprint.services import create_quiz_session, submit_quiz_answer
        session = create_quiz_session(self.user, mode, [q.id for q, _ in answers])
        with self.captureOnCommitCallbacks(execute=True):
            for q, ok in answers:
                submit_quiz_answer(self.user, mode, session.id, q.id, q.choices.get(is_correct=ok).id)
            for q in revenge:
                submit_quiz_answer(self.user, mode, session.id, q.id,
                                   q.choices.get(is_correct=True).id, revenge=True)

    def test_sprint_first_answers_update_twin_but_revenge_does_not(self):
        self._sprint('sprint', [(self.q[0], False), (self.q[1], True), (self.q_untagged, True)],
                     revenge=[self.q[0]])
        events = LearnerSkillEvent.objects.filter(source='sprint').order_by('id')
        self.assertEqual([(e.question_id, e.is_correct) for e in events],
                         [(self.q[0].id, False), (self.q[1].id, True)])
        state = LearnerSkillState.objects.get(profile=self.profile, topic=self.topic)
        self.assertAlmostEqual(state.p_mastery, bkt.trace([(False, 1.0), (True, 1.0)], bkt.BKTParams())[-1])

    def test_blitz_and_loop_sprint_count_loop_arena_does_not(self):
        self._sprint('blitz', [(self.q[0], True)])
        self._sprint('loop_sprint', [(self.q[1], True)])
        self._sprint('loop_arena', [(self.q[2], True)])
        self.assertEqual(sorted(LearnerSkillEvent.objects.values_list('question_id', flat=True)),
                         sorted([self.q[0].id, self.q[1].id]))

    def test_sprint_nothing_written_when_flag_off(self):
        enable_twin(False)
        self._sprint('sprint', [(self.q[0], True)])
        self.assertFalse(LearnerSkillEvent.objects.exists())

    def _revision_check(self, item, ok):
        client = APIClient()
        client.force_authenticate(user=self.user)
        with self.captureOnCommitCallbacks(execute=True):
            return client.post(f'/api/tests/revision/{item.id}/check/',
                               {'choice_id': item.question.choices.get(is_correct=ok).id}, format='json')

    def test_revision_review_is_logged_and_feeds_twin(self):
        from tests_app.models import RevisionAttempt, RevisionItem
        item = RevisionItem.objects.create(profile=self.profile, question=self.q[0], subject=self.subject)
        self.assertEqual(self._revision_check(item, True).status_code, 200)
        self._revision_check(item, False)

        reviews = list(RevisionAttempt.objects.filter(revision_item=item).order_by('id'))
        self.assertEqual([(r.is_correct, r.box_before) for r in reviews], [(True, 0), (False, 1)])
        events = LearnerSkillEvent.objects.filter(source='revision').order_by('id')
        self.assertEqual([(e.source_id, e.is_correct) for e in events],
                         [(reviews[0].id, True), (reviews[1].id, False)])

    def test_rebuild_merges_sources_in_time_order(self):
        from tests_app.models import RevisionItem
        twin.record_attempt(self.attempt([(self.q[0], True)]).id)
        self._sprint('sprint', [(self.q[1], False)])  # wrong sprint answer parks it in the deck
        item = RevisionItem.objects.get(profile=self.profile, question=self.q[1])
        self._revision_check(item, True)
        live = LearnerSkillState.objects.get(profile=self.profile, topic=self.topic).p_mastery

        self.assertEqual(twin.rebuild(self.profile.id), 3)
        events = LearnerSkillEvent.objects.filter(topic=self.topic).order_by('id')
        self.assertEqual([e.source for e in events], ['test', 'sprint', 'revision'])
        self.assertAlmostEqual(LearnerSkillState.objects.get(topic=self.topic).p_mastery, live)


class MentorTwinContextTests(TwinTestBase):
    def test_mentor_context_uses_twin_without_personal_data(self):
        from learning.services import _build_mentor_context
        enable_twin()
        twin.record_attempt(self.attempt([(self.q[0], False), (self.q[1], False), (self.q[2], False)]
                                         + [(self.q_other, True)]).id)
        _, snippet, weak = _build_mentor_context('salom yordam bering', self.profile, self.subject)
        self.assertEqual(weak, 'Amir Temur')
        self.assertIn("bilim holati", snippet)
        self.assertNotIn(self.user.username, snippet)

    def test_no_twin_falls_back(self):
        from learning.services import _build_mentor_context
        _, snippet, weak = _build_mentor_context('salom yordam bering', self.profile, self.subject)
        self.assertEqual((snippet, weak), ('', ''))


class MentorVerifiedSourceTests(TwinTestBase):
    def test_published_lesson_or_verified_explanation_with_source(self):
        from learning.models import Lesson
        from learning.services import _build_mentor_context, mentor_sources
        from tests_app.models import Question
        Lesson.objects.create(topic=self.topic, title='Temur yurishlari', content='Temur yurishlari haqida',
                              is_published=False)
        lesson, snippet, _ = _build_mentor_context('temur yurishlari qanday', self.profile, self.subject)
        self.assertIsNone(lesson)  # unpublished lesson is not verified material
        Question.objects.filter(pk=self.q[0].pk).update(body='Temur yurishlari qachon?',
                                                         explanation='Temur 1370-yilda taxtga chiqdi.')
        lesson, snippet, _ = _build_mentor_context('temur yurishlari qanday', self.profile, self.subject)
        self.assertIn('tasdiqlangan izoh', snippet)
        self.assertEqual(mentor_sources(lesson, snippet), f'Manba: IlmIldizi savol #{self.q[0].pk} izohi.')
        self.assertIn('AI bilimiga', mentor_sources(None, ''))


class MasteryRewardTests(TwinTestBase):
    def setUp(self):
        super().setUp()
        enable_twin()
        ModelParameterSet.objects.create(name=bkt.MODEL_NAME, version=bkt.MODEL_VERSION,
                                         params={'p_init': 0.5, 'p_learn': 0.5, 'p_guess': 0.1, 'p_slip': 0.05})

    def _master(self, reward_flag):
        flags = SystemFeatureFlags.load()
        flags.enable_mastery_rewards = reward_flag
        flags.save()
        with self.captureOnCommitCallbacks(execute=True):
            for _ in range(3):
                twin.record_attempt(self.attempt([(q, True) for q in self.q]).id)
        self.profile.refresh_from_db()
        return self.profile.xp

    def test_xp_once_when_topic_mastered_and_flag_on(self):
        from analytics.models import ProductEvent
        xp = self._master(True)
        self.assertEqual(xp, twin.MASTERY_REWARD_XP)
        self.assertEqual(ProductEvent.objects.filter(name='mastery_rewarded').count(), 1)
        with self.captureOnCommitCallbacks(execute=True):
            twin.rebuild(self.profile.id)  # replays never pay out
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.xp, twin.MASTERY_REWARD_XP)

    def test_no_xp_when_flag_off(self):
        self.assertEqual(self._master(False), 0)


class ReportTests(TwinTestBase):
    def test_attempt_report_breakdown_change_and_next_step(self):
        from intelligence.reports import attempt_report
        enable_twin()
        a = self.attempt([(self.q[0], True), (self.q[1], False), (self.q_other, True), (self.q[2], None)])
        twin.record_attempt(a.id)
        rep = attempt_report(a)
        by = {r['title']: r for r in rep['topics']}
        self.assertEqual((by['Amir Temur']['correct'], by['Amir Temur']['total']), (1, 2))
        self.assertIn('mastery_before', by['Amir Temur'])
        self.assertIn('mastery_after', by['Amir Temur'])
        self.assertTrue(rep['twin_updated'])
        self.assertIn(rep['next_action']['action_type'], ('revision', 'diagnostic', 'practice', 'new_topic', 'mixed'))

    def test_profile_endpoint(self):
        client = APIClient()
        client.force_authenticate(user=self.user)
        self.assertEqual(client.get('/api/dashboard/knowledge/').json(), {'enabled': False})  # Twin off
        enable_twin()
        twin.record_attempt(self.attempt([(self.q[0], True), (self.q_other, False)]).id)
        data = client.get('/api/dashboard/knowledge/').json()
        self.assertEqual(len(data['items']), 2)
        self.assertEqual(len(data['history']), 2)
        self.assertEqual(data['history'][0]['source'], 'test')


class SpacedReviewCountTests(TwinTestBase):
    """Forgetting slows only with correct answers on separate days (audit LI-02)."""

    def _events(self, days_ago_list):
        now = timezone.now()
        for i, d in enumerate(days_ago_list):
            LearnerSkillEvent.objects.create(
                profile=self.profile, topic=self.topic, model_version=twin.TWIN_VERSION, source='test',
                source_id=i + 1, question_id=self.q[0].id, is_correct=True, p_before=0.5, p_after=0.6,
                observed_at=now - timezone.timedelta(days=d))
        return LearnerSkillState.objects.create(
            profile=self.profile, topic=self.topic, model_version=twin.TWIN_VERSION, p_mastery=0.9,
            confidence=0.8, attempts=len(days_ago_list), correct=len(days_ago_list),
            last_practiced_at=now - timezone.timedelta(days=5))

    def test_same_day_answers_are_not_reviews(self):
        self.assertEqual(twin.successful_review_days(self._events([5] * 10)), 0)

    def test_spaced_days_count_and_slow_forgetting(self):
        crammed = self._events([5] * 4)
        crammed_recall = twin.recall_mastery(crammed, timezone.now())
        LearnerSkillEvent.objects.all().delete()
        crammed.delete()
        spaced = self._events([20, 12, 8, 5])
        self.assertEqual(twin.successful_review_days(spaced), 3)
        self.assertGreater(twin.recall_mastery(spaced, timezone.now()), crammed_recall)
