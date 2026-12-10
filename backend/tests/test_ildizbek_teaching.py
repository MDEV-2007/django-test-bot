"""Ildizbek 2.0 Phase 2: strategy choice, interactive lesson state machine and knowledge
checks that reach the Learner Twin exactly once through the Sprint pipeline."""
import json
from unittest import mock

from django.core.cache import cache

from intelligence import twin
from intelligence.models import LearnerSkillEvent, LearnerSkillState
from panel.models import FeatureFlag
from premium.entitlements import AI_LIMITS
from tutor import teaching
from tutor.models import TutorLesson, TutorMemory

from .factories import make_topic, make_user
from .test_tutor import TutorBase, enable_twin, groq_stream


class StrategyRuleTests(TutorBase):
    def test_rules(self):
        c = teaching.choose_strategy
        self.assertEqual(c()[0], 'simple')
        self.assertEqual(c(style='examples')[0], 'example')
        self.assertEqual(c(p_mastery=0.3, confidence=0.6, recall=0.3)[0], 'step_by_step')
        self.assertEqual(c(p_mastery=0.5, confidence=0.6, recall=0.5)[0], 'guided')
        self.assertEqual(c(p_mastery=0.9, confidence=0.7, recall=0.88)[0], 'socratic')
        self.assertEqual(c(p_mastery=0.85, confidence=0.7, recall=0.5)[0], 'revision')
        self.assertEqual(c(mistake='confused_concepts')[0], 'example')
        self.assertEqual(c(mode='socratic')[0], 'socratic')
        # Low confidence is not treated as measured.
        self.assertEqual(c(p_mastery=0.1, confidence=0.2, recall=0.1)[0], 'simple')

    def test_failed_strategy_is_skipped(self):
        key, reason = teaching.choose_strategy(p_mastery=0.3, confidence=0.6, recall=0.3, failed=['step_by_step'])
        self.assertNotEqual(key, 'step_by_step')
        self.assertIn('ish bermadi', reason)

    def test_remembered_strategy_wins(self):
        teaching.remember_strategy(self.profile, 'Amir Temur', 'analogy')
        self.assertEqual(teaching.remembered_strategy(self.profile, 'Amir Temur'), 'analogy')
        note = TutorMemory.objects.get(profile=self.profile, kind='strategy')
        self.assertEqual(note.source, 'system')

    def test_chat_auto_strategy_event_and_prompt(self):
        enable_twin()
        self.weak_state(p=0.3, conf=0.6)
        captured = {}

        def fake(messages, **k):
            captured['system'] = messages[0]['content']
            return groq_stream('Javob')(**k)
        with mock.patch('core.ai_client.ask_groq_stream', side_effect=fake):
            body = b''.join(self.client.post('/api/tutor/chat/stream/', {'message': 'Amir Temur haqida tushuntir'},
                                             format='json').streaming_content).decode()
        events = [json.loads(x[6:]) for x in body.split('\n\n') if x.startswith('data: {')]
        strategy = next(e['strategy'] for e in events if 'strategy' in e)
        self.assertEqual((strategy['key'], strategy['topic']), ('step_by_step', 'Amir Temur'))
        self.assertIn('Bosqichma-bosqich', captured['system'])


class LessonBase(TutorBase):
    def setUp(self):
        super().setUp()
        FeatureFlag.objects.filter(key='ildizbek_lessons').update(is_enabled=True, admin_only=False)
        cache.clear()

    def start(self, **body):
        with mock.patch('core.ai_client.ask_groq', return_value='Tushuntirish matni'):
            return self.client.post('/api/tutor/lessons/', {'topic_id': self.topic.id, **body}, format='json')

    def check(self, lesson_id):
        return self.client.post(f'/api/tutor/lessons/{lesson_id}/check/').json()

    def answer(self, lesson_id, question, correct):
        from tests_app.models import AnswerOption
        option = AnswerOption.objects.get(question_id=question['id'], is_correct=correct).id
        return self.client.post(f'/api/tutor/lessons/{lesson_id}/answer/', {'option_id': option}, format='json')

    def next(self, lesson_id):
        with mock.patch('core.ai_client.ask_groq', return_value='Yangi tushuntirish'):
            return self.client.post(f'/api/tutor/lessons/{lesson_id}/next/').json()


class LessonFlowTests(LessonBase):
    def test_flag_off_blocks(self):
        FeatureFlag.objects.filter(key='ildizbek_lessons').update(is_enabled=False)
        cache.clear()
        self.assertEqual(self.client.get('/api/tutor/lessons/').status_code, 403)

    def test_full_lesson_completes(self):
        r = self.start()
        self.assertEqual(r.status_code, 201)
        lesson = r.json()
        self.assertEqual((lesson['state'], lesson['step'], lesson['explanation']),
                         ('in_progress', 1, 'Tushuntirish matni'))
        for step in range(1, 4):
            q = self.check(lesson['id'])
            self.assertEqual(q['state'], 'awaiting_answer')
            self.assertNotIn('is_correct', json.dumps(q['question']))  # answer key stays on the server
            out = self.answer(lesson['id'], q['question'], correct=True).json()
            self.assertTrue(out['result']['is_correct'])
            if step < 3:
                self.assertEqual(out['state'], 'feedback')
                self.assertEqual(self.next(lesson['id'])['step'], step + 1)
        self.assertEqual(out['state'], 'completed')
        self.assertEqual(out['checks'], {'total': 3, 'correct': 3})
        self.assertIn('Dars yakunlandi', out['feedback'])
        self.assertNotIn('Keyingi qism', out['feedback'])
        self.assertIn(f"topic_id={self.topic.id}", out['practice_href'])

    def test_wrong_answers_switch_strategy_then_need_revision(self):
        lesson = self.start().json()
        first = lesson['strategy']['key']
        q = self.check(lesson['id'])
        out = self.answer(lesson['id'], q['question'], correct=False).json()
        self.assertEqual(out['state'], 'feedback')
        self.assertNotEqual(out['strategy']['key'], first)
        self.assertEqual(self.next(lesson['id'])['step'], 1)  # same part, explained another way
        q = self.check(lesson['id'])
        out = self.answer(lesson['id'], q['question'], correct=False).json()
        self.assertEqual(out['state'], 'needs_revision')
        self.assertIn('/sprint?', out['revision_href'])

    def test_resume_after_reload(self):
        lesson = self.start().json()
        q = self.check(lesson['id'])
        again = self.client.get(f"/api/tutor/lessons/{lesson['id']}/").json()
        self.assertEqual((again['state'], again['question']['id']), ('awaiting_answer', q['question']['id']))

    def test_other_learner_cannot_touch_lesson(self):
        lesson = self.start().json()
        other, _ = make_user('lesson_other')
        self.client.force_authenticate(other)
        self.assertEqual(self.client.get(f"/api/tutor/lessons/{lesson['id']}/").status_code, 404)
        self.assertEqual(self.client.post(f"/api/tutor/lessons/{lesson['id']}/check/").status_code, 404)

    def test_daily_lesson_limit(self):
        with mock.patch.dict(AI_LIMITS['free'], {'lessons_per_day': 1}):
            self.assertEqual(self.start().status_code, 201)
            self.assertEqual(self.start().status_code, 429)

    def test_topic_without_questions_is_refused(self):
        empty = make_topic(self.subject, 'Savolsiz mavzu')
        with mock.patch('core.ai_client.ask_groq', return_value='x'):
            r = self.client.post('/api/tutor/lessons/', {'topic_id': empty.id}, format='json')
        self.assertEqual(r.status_code, 400)
        # Refused before the quota: a lesson that cannot start costs nothing.
        with mock.patch.dict(AI_LIMITS['free'], {'lessons_per_day': 1}), \
                mock.patch('core.ai_client.ask_groq', return_value='x'):
            self.client.post('/api/tutor/lessons/', {'topic_id': empty.id}, format='json')
            self.assertEqual(self.start().status_code, 201)

    def test_auto_topic_skips_nba_target_without_questions(self):
        from tutor import lessons
        empty = make_topic(self.subject, 'Savolsiz mavzu')
        with mock.patch('intelligence.nba.decide', return_value={'target_topic': empty}):
            self.assertEqual(lessons.lesson_topic(self.profile, None, self.subject), self.topic)

    def test_no_ai_uses_material_fallback(self):
        with mock.patch('core.ai_client.ask_groq', return_value=None):
            lesson = self.client.post('/api/tutor/lessons/', {'topic_id': self.topic.id}, format='json').json()
        self.assertEqual(lesson['explanation_by'], 'rules')
        self.assertTrue(lesson['explanation'])


class LessonEvidenceTests(LessonBase):
    def test_check_answer_reaches_twin_once(self):
        enable_twin()
        lesson = self.start().json()
        q = self.check(lesson['id'])
        with mock.patch('core.background.submit', side_effect=lambda fn, *a: fn(*a)), \
                self.captureOnCommitCallbacks(execute=True):
            self.answer(lesson['id'], q['question'], correct=True)
        with mock.patch('core.background.submit', side_effect=lambda fn, *a: fn(*a)), \
                self.captureOnCommitCallbacks(execute=True):
            # Same answer again: the lesson already moved on, nothing is recorded twice.
            self.assertEqual(self.answer(lesson['id'], q['question'], correct=True).status_code, 400)
        events = LearnerSkillEvent.objects.filter(profile=self.profile, source='sprint')
        self.assertEqual(events.count(), 1)
        self.assertTrue(LearnerSkillState.objects.filter(profile=self.profile, topic=self.topic,
                                                         model_version=twin.TWIN_VERSION).exists())

    def test_explanation_text_is_never_evidence(self):
        enable_twin()
        with self.captureOnCommitCallbacks(execute=True):
            self.start()
        self.assertFalse(LearnerSkillEvent.objects.filter(profile=self.profile).exists())


class SubjectChoiceTests(LessonBase):
    def test_status_lists_own_subjects_first(self):
        from tests_app.models import Subject
        other = Subject.objects.create(name='Geografiya X', slug='geografiya-x')
        subjects = self.client.get('/api/tutor/status/').json()['subjects']
        self.assertEqual(subjects[0], {'id': self.subject.id, 'name': self.subject.name,
                                       'slug': self.subject.slug, 'mine': True})
        self.assertIn({'id': other.id, 'name': 'Geografiya X', 'slug': 'geografiya-x', 'mine': False}, subjects)

    def test_lesson_uses_the_chosen_subject(self):
        from tests_app.models import Subject
        other = Subject.objects.create(name='Fizika X', slug='fizika-x')
        with mock.patch('core.ai_client.ask_groq', return_value='x'):
            r = self.client.post('/api/tutor/lessons/', {'subject': other.slug}, format='json')
        self.assertEqual(r.status_code, 400)  # no topics with questions there: not silently Tarix
        self.assertIn('Fizika X fanida', r.json()['error'])
