"""Ildiz AI (tutor app): gate, context engine, plan engine, chat, isolation, Twin integration.

No real AI calls: ask_groq / ask_groq_stream are mocked with deterministic outputs.
"""
import json
from datetime import timedelta
from unittest import mock

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from core.models import SystemFeatureFlags
from intelligence import twin
from intelligence.models import LearnerSkillEvent, LearnerSkillState
from panel.models import FeatureFlag
from tests_app.models import Attempt, AttemptAnswer, RevisionItem
from tutor import chat, plans
from tutor.context import build_context, render_for_prompt
from tutor.models import LearningPlan, LearningPlanTask, TutorConversation, TutorMemory, TutorMessage, TutorProfile

from .factories import make_question, make_subject, make_test_set, make_topic, make_user


def enable_tutor(on=True, admin_only=False):
    FeatureFlag.ensure_all_defaults_exist()
    FeatureFlag.objects.filter(key='ildiz_ai_tutor').update(is_enabled=on, admin_only=admin_only)


def enable_twin(on=True):
    flags = SystemFeatureFlags.load()
    flags.enable_learner_twin = on
    flags.save()


def groq_stream(*chunks, complete=True):
    """Mock for ask_groq_stream: yields chunks; marks the stream finished like a real [DONE]."""
    def fake(*a, stream_status=None, **k):
        if complete and stream_status is not None:
            stream_status["complete"] = True
        return iter(chunks)
    return fake


def read_sse(response):
    body = b''.join(response.streaming_content).decode()
    events = [json.loads(line[6:]) for line in body.split('\n\n')
              if line.startswith('data: ') and line[6:] != '[DONE]']
    return ''.join(e.get('delta', '') for e in events), [e['plan'] for e in events if 'plan' in e]


class TutorBase(TestCase):
    def setUp(self):
        cache.clear()
        enable_tutor()
        self.user, self.profile = make_user('stx9q')
        self.user.first_name = 'Alisher'
        self.user.save()
        self.subject = make_subject()
        self.profile.target_subject = self.subject
        self.profile.save()
        self.topic = make_topic(self.subject, 'Amir Temur')
        self.topic2 = make_topic(self.subject, 'Xronologiya')
        self.q = [make_question(subject=self.subject, topic=self.topic, body=f'Q{i}') for i in range(4)]
        self.q2 = make_question(subject=self.subject, topic=self.topic2, body='Q-x')
        self.test_set = make_test_set(subject=self.subject, questions=[*self.q, self.q2], title='Temuriylar testi')
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def attempt(self, results, profile=None, score=50.0):
        a = Attempt.objects.create(profile=profile or self.profile, test=self.test_set, is_completed=True,
                                   completed_at=timezone.now(), score=score,
                                   correct_answers=sum(1 for _, ok in results if ok),
                                   wrong_answers=sum(1 for _, ok in results if not ok))
        for question, ok in results:
            AttemptAnswer.objects.create(attempt=a, question=question, selected_choice=question.choices.get(is_correct=ok),
                                         is_correct=ok, answered_at=timezone.now())
        return a

    def weak_state(self, topic=None, p=0.3, conf=0.6):
        return LearnerSkillState.objects.create(profile=self.profile, topic=topic or self.topic,
                                                model_version=twin.TWIN_VERSION, p_mastery=p, confidence=conf,
                                                attempts=8, correct=3, last_practiced_at=timezone.now())


class GateTests(TutorBase):
    def test_disabled_flag_blocks_every_endpoint(self):
        enable_tutor(False)
        self.assertEqual(self.client.get('/api/tutor/status/').json(), {'enabled': False})
        for url in ('/api/tutor/plans/today/', '/api/tutor/context/', '/api/tutor/memory/'):
            self.assertEqual(self.client.get(url).status_code, 403, url)
        self.assertEqual(self.client.post('/api/tutor/chat/stream/', {'message': 'salom'}, format='json').status_code, 403)

    def test_admin_only_beta_is_superadmin_only(self):
        enable_tutor(False, admin_only=True)
        self.assertEqual(self.client.get('/api/tutor/plans/today/').status_code, 403)
        self.user.is_superuser = True
        self.user.save()
        self.assertEqual(self.client.get('/api/tutor/plans/today/').status_code, 200)

    def test_anonymous_rejected(self):
        self.assertIn(APIClient().get('/api/tutor/plans/today/').status_code, (401, 403))


class ContextTests(TutorBase):
    def test_recent_mistakes_list_question_answers_and_skip_flagged(self):
        self.attempt([(self.q[0], True), (self.q[1], False)])
        flagged = self.attempt([(self.q[2], False)])
        flagged.is_cheating_flagged = True
        flagged.save()
        sec = {s['key']: s for s in build_context(self.profile, self.subject)}['mistakes']
        self.assertEqual(sec['kind'], 'verified')
        self.assertEqual([i['question_id'] for i in sec['data']['items']], [self.q[1].id])
        correct = self.q[1].choices.get(is_correct=True).text
        self.assertIn('Q1', sec['text'])
        self.assertIn(f"to'g'ri javob: \"{correct}\"", sec['text'])
        self.assertNotIn('Q2', sec['text'])

    def test_sections_are_labelled_and_contain_verified_results(self):
        enable_twin()
        self.attempt([(self.q[0], True), (self.q[1], False)], score=50.0)
        self.weak_state()
        sections = {s['key']: s for s in build_context(self.profile, self.subject)}
        self.assertEqual(sections['assessments']['kind'], 'verified')
        self.assertIn('Temuriylar testi', sections['assessments']['text'])
        self.assertIn('50%', sections['assessments']['text'])
        self.assertEqual(sections['knowledge']['kind'], 'estimate')
        self.assertIn('Amir Temur', sections['knowledge']['text'])
        self.assertEqual(sections['next_action']['kind'], 'recommendation')

    def test_prompt_has_no_identifiers_and_no_other_students_data(self):
        _, other = make_user('vali')
        other_set = make_test_set(subject=self.subject, questions=[self.q[0]], title='Begona test')
        Attempt.objects.create(profile=other, test=other_set, is_completed=True, completed_at=timezone.now(), score=99)
        TutorMemory.objects.create(profile=other, text='boshqaning siri')
        text = render_for_prompt(build_context(self.profile, self.subject))
        for leaked in ('Alisher', 'stx9q', 'Begona test', 'boshqaning siri', '99%'):
            self.assertNotIn(leaked, text)

    def test_knowledge_falls_back_to_all_subjects(self):
        enable_twin()
        self.weak_state()
        other_subject = make_subject('Matematika', 'matematika')
        knowledge = {s['key']: s for s in build_context(self.profile, other_subject)}['knowledge']
        self.assertIn('Amir Temur', knowledge['text'])

    def test_missing_data_is_stated_not_invented(self):
        text = render_for_prompt(build_context(self.profile, self.subject))
        self.assertIn("Hali yakunlangan test yo'q", text)
        self.assertIn("Bilim modeli hozir o'chirilgan", text)

    def test_broken_source_does_not_break_context(self):
        with mock.patch('tutor.context._twin_section', side_effect=RuntimeError('boom')):
            keys = [s['key'] for s in build_context(self.profile, self.subject)]
        self.assertNotIn('knowledge', keys)
        self.assertIn('assessments', keys)


class IntentTests(TestCase):
    def test_intents(self):
        cases = {
            "Menga ertangi kun uchun reja tuzib ber": ('plan', 'daily'),
            "Yangi reja tuz.": ('plan', 'daily'),
            "Rejamni o'zgartir.": ('plan', 'daily'),
            "Haftalik reja kerak": ('plan', 'weekly'),
            "Bir oyda CEFR B2 ga tayyorlanishim uchun reja kerak": ('plan', 'exam'),
            "Bugun nima qilishim kerak?": (None, None),
            "Bugungi rejamni bajarib bo'ldim": (None, None),
            "Matematikadan qiynalyapman": (None, None),
            "Qadimgi Rim davrlarini jadval ko'rinishida tuzib ber": (None, None),
            "Haftalik dars jadvali tuzib ber": ('plan', 'weekly'),
        }
        for text, (intent, plan_type) in cases.items():
            got, arg = chat.detect_intent(text)
            self.assertEqual(got, intent, text)
            if plan_type:
                self.assertEqual(arg['plan_type'], plan_type, text)
        _, arg = chat.detect_intent("Bir oyda CEFR B2 ga tayyorlanishim uchun reja kerak")
        self.assertEqual((arg['exam_target'], arg['exam_days']), ('CEFR B2', 30))
        self.assertEqual(chat.detect_intent("Menga ertangi kun uchun reja tuzib ber")[1]['day_offset'], 1)
        self.assertEqual(chat.detect_intent("Eslab qol: men vizual misollarni yaxshi tushunaman"),
                         ('remember', 'men vizual misollarni yaxshi tushunaman'))


class ValidatorTests(TestCase):
    def ok(self, **over):
        raw = {'title': 'Bugun', 'objective': 'Grammatika', 'tasks': [
            {'id': 1, 'priority': 'high', 'duration_minutes': 15}, {'id': 0, 'priority': 'low', 'duration_minutes': 10}]}
        raw.update(over)
        return raw

    def test_valid(self):
        title, obj, tasks = plans.validate_ai_plan(json.dumps(self.ok()), 2, budget=30)
        self.assertEqual((title, tasks), ('Bugun', [(1, 'high', 15), (0, 'low', 10)]))

    def test_rejections(self):
        bad = [
            'not json', '[]', self.ok(title=''), self.ok(title=5),
            self.ok(tasks=[{'id': 7, 'priority': 'high', 'duration_minutes': 10}]),
            self.ok(tasks=[{'id': 0, 'priority': 'high', 'duration_minutes': 10}] * 2),
            self.ok(tasks=[{'id': 0, 'priority': 'urgent', 'duration_minutes': 10}]),
            self.ok(tasks=[{'id': 0, 'priority': 'high', 'duration_minutes': '10'}]),
            self.ok(tasks=[{'id': True, 'priority': 'high', 'duration_minutes': 10}]),
            self.ok(tasks=[{'id': 0, 'priority': 'high', 'duration_minutes': 90},
                           {'id': 1, 'priority': 'high', 'duration_minutes': 90}]),
            self.ok(tasks=[]),
        ]
        for raw in bad:
            with self.assertRaises(plans.PlanError, msg=str(raw)):
                plans.validate_ai_plan(raw, 2, budget=30)

    def test_markup_is_stripped(self):
        title, _, _ = plans.validate_ai_plan(self.ok(title='<script>x</script>Reja'), 2, budget=30)
        self.assertNotIn('<', title)


class PlanEngineTests(TutorBase):
    def test_daily_rule_plan_uses_revision_queue_and_twin(self):
        enable_twin()
        self.weak_state()
        RevisionItem.objects.create(profile=self.profile, question=self.q[3], subject=self.subject)
        plan = plans.generate_plan(self.profile, 'daily', use_ai=False)
        types = [t.task_type for t in plan.tasks.all()]
        self.assertEqual(plan.status, 'proposed')
        self.assertEqual(plan.generated_by, 'rules')
        self.assertEqual(types[0], 'revision')
        self.assertIn('practice', types)
        practice = plan.tasks.get(task_type='practice')
        self.assertEqual(practice.topic, self.topic)
        self.assertIn(f'topic_id={self.topic.id}', plans.task_href(practice))
        self.assertLessEqual(sum(t.duration_minutes for t in plan.tasks.all()), 30)

    def test_budget_respected(self):
        TutorProfile.objects.create(profile=self.profile, daily_minutes=5)
        RevisionItem.objects.create(profile=self.profile, question=self.q[3], subject=self.subject)
        self.weak_state()
        plan = plans.generate_plan(self.profile, 'daily', use_ai=False)
        self.assertEqual([t.task_type for t in plan.tasks.all()], ['revision'])

    def test_ai_orders_validated_candidates(self):
        self.weak_state()
        RevisionItem.objects.create(profile=self.profile, question=self.q[3], subject=self.subject)
        ai = json.dumps({'title': 'Temur kuni', 'objective': 'Zaif mavzuni mustahkamlash',
                         'tasks': [{'id': 1, 'priority': 'high', 'duration_minutes': 12},
                                   {'id': 0, 'priority': 'medium', 'duration_minutes': 8}]})
        with mock.patch('core.ai_client.ask_groq', return_value=ai) as m:
            plan = plans.generate_plan(self.profile, 'daily')
        sent = json.dumps(m.call_args[0][0], ensure_ascii=False)
        self.assertNotIn('Alisher', sent)
        self.assertEqual(plan.generated_by, 'ai')
        self.assertEqual(plan.title, 'Temur kuni')
        self.assertEqual([(t.task_type, t.duration_minutes) for t in plan.tasks.all()],
                         [('practice', 12), ('revision', 8)])

    def test_malformed_ai_output_falls_back_to_rules(self):
        self.weak_state()
        for raw in ('garbage', json.dumps({'title': 'x', 'tasks': [{'id': 42, 'priority': 'high', 'duration_minutes': 9}]}), None):
            with mock.patch('core.ai_client.ask_groq', return_value=raw):
                plan = plans.generate_plan(self.profile, 'daily')
            self.assertEqual(plan.generated_by, 'rules')
            self.assertTrue(plan.tasks.exists())
        with mock.patch('core.ai_client.ask_groq', side_effect=RuntimeError('provider down')):
            self.assertEqual(plans.generate_plan(self.profile, 'daily').generated_by, 'rules')

    def test_new_proposal_archives_older_proposal(self):
        p1 = plans.generate_plan(self.profile, 'daily', use_ai=False)
        p2 = plans.generate_plan(self.profile, 'daily', use_ai=False)
        p1.refresh_from_db()
        self.assertEqual((p1.status, p2.status), ('archived', 'proposed'))

    def test_weekly_and_exam_shapes(self):
        self.weak_state()
        self.weak_state(self.topic2, p=0.4)
        weekly = plans.generate_plan(self.profile, 'weekly', use_ai=False)
        dates = sorted({t.scheduled_date for t in weekly.tasks.all()})
        self.assertEqual(len(dates), 7)
        self.assertEqual(weekly.tasks.get(scheduled_date=dates[-1]).task_type, 'checkpoint')
        today = timezone.localdate()
        exam = plans.generate_plan(self.profile, 'exam', exam_target='CEFR B2', exam_date=today + timedelta(days=30),
                                   use_ai=False)
        self.assertEqual(exam.period_end, today + timedelta(days=30))
        self.assertGreaterEqual(exam.tasks.filter(task_type='checkpoint').count(), 4)
        self.assertIn('kafolat', exam.objective)
        with self.assertRaises(plans.PlanError):
            plans.generate_plan(self.profile, 'exam', exam_date=today + timedelta(days=400), use_ai=False)

    def test_carry_over_of_missed_task(self):
        yesterday = timezone.localdate() - timedelta(days=1)
        old = plans.generate_plan(self.profile, 'daily', today=yesterday, use_ai=False)
        plans.accept_plan(self.profile, old.id)
        plan = plans.generate_plan(self.profile, 'daily', use_ai=False)
        self.assertTrue(plan.tasks.filter(source='carry_over').exists())


class PlanApiTests(TutorBase):
    def test_generate_accept_today_flow(self):
        self.weak_state()
        r = self.client.post('/api/tutor/plans/generate/', {'plan_type': 'daily'}, format='json')
        self.assertEqual(r.status_code, 201, r.content)
        plan_id = r.json()['id']
        self.assertIsNone(self.client.get('/api/tutor/plans/today/').json()['plan'])
        self.assertEqual(self.client.get('/api/tutor/plans/today/').json()['proposed_plan_id'], plan_id)
        self.assertEqual(self.client.post(f'/api/tutor/plans/{plan_id}/accept/').status_code, 200)
        today = self.client.get('/api/tutor/plans/today/').json()
        self.assertEqual(today['plan']['id'], plan_id)
        self.assertEqual(today['progress']['completed'], 0)
        self.assertTrue(today['tasks'][0]['href'].startswith('/'))

    def test_replacing_active_plan_needs_consent_and_keeps_completed_tasks(self):
        p1 = plans.generate_plan(self.profile, 'daily', use_ai=False)
        plans.accept_plan(self.profile, p1.id)
        t = p1.tasks.first()
        self.client.patch(f'/api/tutor/tasks/{t.id}/', {'status': 'completed'}, format='json')
        p2 = plans.generate_plan(self.profile, 'daily', use_ai=False)
        r = self.client.post(f'/api/tutor/plans/{p2.id}/accept/')
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()['code'], 'active_plan_exists')
        r = self.client.post(f'/api/tutor/plans/{p2.id}/accept/', {'replace': True}, format='json')
        self.assertEqual(r.status_code, 200)
        p1.refresh_from_db()
        self.assertEqual(p1.status, 'archived')
        self.assertTrue(p2.tasks.filter(status='completed', source='kept', title=t.title).exists())
        self.assertEqual(LearningPlan.objects.filter(profile=self.profile, status='active').count(), 1)

    def test_task_transitions_and_edits(self):
        p = plans.generate_plan(self.profile, 'daily', use_ai=False)
        t = p.tasks.first()
        # Status changes need an accepted plan.
        self.assertEqual(self.client.patch(f'/api/tutor/tasks/{t.id}/', {'status': 'started'}, format='json').status_code, 400)
        plans.accept_plan(self.profile, p.id)
        r = self.client.patch(f'/api/tutor/tasks/{t.id}/', {'status': 'started'}, format='json')
        self.assertEqual(r.json()['status'], 'started')
        self.assertEqual(r.json()['learning_state'], 'started')
        r = self.client.patch(f'/api/tutor/tasks/{t.id}/', {'status': 'completed', 'duration_minutes': 20}, format='json')
        self.assertEqual((r.json()['status'], r.json()['duration_minutes']), ('completed', 20))
        for bad in ({'status': 'mastered'}, {'duration_minutes': 500}, {'priority': 'x'},
                    {'scheduled_date': '2099-01-01'}):
            self.assertEqual(self.client.patch(f'/api/tutor/tasks/{t.id}/', bad, format='json').status_code, 400, bad)
        self.assertEqual(self.client.delete(f'/api/tutor/tasks/{t.id}/').status_code, 400)  # completed stays

    def test_mass_assignment_ignored(self):
        p = plans.generate_plan(self.profile, 'daily', use_ai=False)
        _, other = make_user('vali')
        t = p.tasks.first()
        self.client.patch(f'/api/tutor/tasks/{t.id}/', {'plan': 999, 'title': 'hack', 'source': 'x'}, format='json')
        t.refresh_from_db()
        self.assertNotEqual(t.title, 'hack')
        r = self.client.patch('/api/tutor/settings/', {'daily_minutes': 45, 'profile': other.pk,
                                                       'last_reminder_date': '2020-01-01'}, format='json')
        self.assertEqual(r.json()['daily_minutes'], 45)
        tp = TutorProfile.objects.get(profile=self.profile)
        self.assertIsNone(tp.last_reminder_date)
        self.assertFalse(TutorProfile.objects.filter(profile=other).exists())

    def test_other_students_objects_are_404(self):
        other_user, other = make_user('vali')
        p = plans.generate_plan(other, 'daily', use_ai=False)
        t = p.tasks.first()
        note = TutorMemory.objects.create(profile=other, text='x')
        self.assertEqual(self.client.get(f'/api/tutor/plans/{p.id}/').status_code, 404)
        self.assertEqual(self.client.post(f'/api/tutor/plans/{p.id}/accept/').status_code, 404)
        self.assertEqual(self.client.post(f'/api/tutor/plans/{p.id}/archive/').status_code, 404)
        self.assertEqual(self.client.patch(f'/api/tutor/tasks/{t.id}/', {'priority': 'low'}, format='json').status_code, 404)
        self.assertEqual(self.client.delete(f'/api/tutor/tasks/{t.id}/').status_code, 404)
        self.assertEqual(self.client.delete(f'/api/tutor/memory/{note.id}/').status_code, 404)
        self.assertEqual(self.client.get('/api/tutor/plans/').json()['results'], [])
        self.assertTrue(TutorMemory.objects.filter(pk=note.pk).exists())

    def test_generation_rate_limit(self):
        from premium.entitlements import AI_LIMITS
        with mock.patch.dict(AI_LIMITS['free'], {'plans_per_day': 2}):
            codes = [self.client.post('/api/tutor/plans/generate/', {'plan_type': 'daily'}, format='json').status_code
                     for _ in range(3)]
        self.assertEqual(codes, [201, 201, 429])

    def test_history_list_and_archive(self):
        p = plans.generate_plan(self.profile, 'weekly', use_ai=False)
        self.assertEqual(self.client.post(f'/api/tutor/plans/{p.id}/archive/').json()['status'], 'cancelled')
        rows = self.client.get('/api/tutor/plans/?status=cancelled').json()['results']
        self.assertEqual([r['id'] for r in rows], [p.id])

    def test_admin_stats_requires_superadmin_and_is_aggregated(self):
        self.assertEqual(self.client.get('/api/tutor/admin/stats/').status_code, 403)
        admin, _ = make_user('boss')
        admin.is_superuser = True
        admin.save()
        c = APIClient()
        c.force_authenticate(admin)
        TutorMessage.objects.create(profile=self.profile, role='user', text='maxfiy savol')
        r = c.get('/api/tutor/admin/stats/')
        if r.status_code == 200:
            self.assertNotIn('maxfiy savol', r.content.decode())
            self.assertEqual(r.json()['engagement']['active_tutor_users'], 1)
        else:  # panel MFA enforced in this environment
            self.assertEqual(r.status_code, 403)


class LearningLoopIntegrationTests(TutorBase):
    """Assessment -> Twin (existing write path) -> context -> plan -> evidence on the task."""

    def test_full_cycle(self):
        enable_twin()
        a = self.attempt([(self.q[0], False), (self.q[1], False), (self.q[2], False), (self.q2, True)])
        twin.record_attempt(a.id)                       # the existing, only write path
        state = LearnerSkillState.objects.get(profile=self.profile, topic=self.topic)
        knowledge = {s['key']: s for s in build_context(self.profile, self.subject)}['knowledge']
        self.assertIn('Amir Temur', knowledge['text'])

        plan = plans.generate_plan(self.profile, 'daily', use_ai=False)
        plans.accept_plan(self.profile, plan.id)
        task = plan.tasks.filter(topic=self.topic).first()
        self.assertIsNotNone(task, [t.title for t in plan.tasks.all()])
        events_before = LearnerSkillEvent.objects.count()

        # Ticking the task creates no learning evidence and no Twin write.
        plans.update_task(self.profile, task.id, {'status': 'started'})
        task.refresh_from_db()
        self.assertIsNone(plans.task_evidence(self.profile, task))
        plans.update_task(self.profile, task.id, {'status': 'completed'})
        self.assertEqual(LearnerSkillEvent.objects.count(), events_before)
        state.refresh_from_db()
        p_before = state.p_mastery

        # Real practice through the assessment module is what produces evidence.
        b = self.attempt([(self.q[0], True), (self.q[1], True), (self.q[3], True)])
        twin.record_attempt(b.id)
        twin.record_attempt(b.id)                       # idempotent: no double counting
        self.assertEqual(LearnerSkillEvent.objects.count(), events_before + 3)
        task.refresh_from_db()
        ev = plans.task_evidence(self.profile, task)
        self.assertEqual((ev['answers'], ev['correct']), (3, 3))
        self.assertEqual(plans.learning_state(task, ev), 'improvement_observed')
        state.refresh_from_db()
        self.assertGreater(state.p_mastery, p_before)
        # Context picks up the new state after the cache is busted by the plan write.
        cache.clear()
        self.assertIn('Amir Temur', render_for_prompt(build_context(self.profile, self.subject)))


class ChatTests(TutorBase):
    def post(self, message, conversation=None):
        body = {'message': message, 'subject': self.subject.slug}
        if conversation is not None:
            body['conversation'] = conversation
        return self.client.post('/api/tutor/chat/stream/', body, format='json')

    def test_llm_reply_with_context_and_history(self):
        self.attempt([(self.q[0], True)], score=77.0)
        conv = TutorConversation.objects.create(profile=self.profile, title='t')
        TutorMessage.objects.create(profile=self.profile, conversation=conv, role='user', text='oldingi savol')
        TutorMessage.objects.create(profile=self.profile, conversation=conv, role='assistant', text='oldingi javob')
        with mock.patch('core.ai_client.ask_groq_stream', side_effect=groq_stream('Natijangiz ', '77%.')) as m:
            text, _ = read_sse(self.post('Oxirgi test natijam qanday?', conversation=conv.id))
        self.assertEqual(text, 'Natijangiz 77%.')
        messages = m.call_args[0][0]
        self.assertEqual(messages[0]['role'], 'system')
        self.assertIn('77%', messages[0]['content'])
        self.assertIn('[TASDIQLANGAN', messages[0]['content'])
        self.assertNotIn('Alisher', json.dumps(messages, ensure_ascii=False))
        self.assertEqual([x['content'] for x in messages[1:]], ['oldingi savol', 'oldingi javob', 'Oxirgi test natijam qanday?'])
        self.assertEqual(list(TutorMessage.objects.filter(profile=self.profile).values_list('role', flat=True)),
                         ['user', 'assistant', 'user', 'assistant'])
        from panel.models import AIUsageLog
        self.assertTrue(AIUsageLog.objects.filter(endpoint='tutor_chat', success=True).exists())

    def test_provider_failure_falls_back(self):
        with mock.patch('core.ai_client.ask_groq_stream', return_value=iter([])), \
                mock.patch('learning.services.build_mentor_reply', return_value='Zaxira javob'):
            text, _ = read_sse(self.post('Temur haqida'))
        self.assertEqual(text, 'Zaxira javob')
        from panel.models import AIUsageLog
        self.assertTrue(AIUsageLog.objects.filter(endpoint='tutor_chat', success=False).exists())

    def test_plan_intent_returns_structured_proposal_without_chat_llm(self):
        self.weak_state()
        with mock.patch('core.ai_client.ask_groq_stream') as stream, \
                mock.patch('core.ai_client.ask_groq', return_value=None):
            text, plans_out = read_sse(self.post('Yangi reja tuz'))
        stream.assert_not_called()
        self.assertEqual(len(plans_out), 1)
        self.assertEqual(plans_out[0]['status'], 'proposed')
        self.assertTrue(plans_out[0]['tasks'])
        self.assertTrue(TutorMessage.objects.filter(profile=self.profile, plan_id=plans_out[0]['id']).exists())

    def test_remember_intent_and_memory_management(self):
        text, _ = read_sse(self.post('Eslab qol: kuniga 40 daqiqa o\'qiyman'))
        self.assertIn('Eslab qoldim', text)
        mem = self.client.get('/api/tutor/memory/').json()['memories']
        self.assertEqual(mem[0]['text'], "kuniga 40 daqiqa o'qiyman")
        self.assertEqual(self.client.delete(f"/api/tutor/memory/{mem[0]['id']}/").status_code, 200)
        self.assertEqual(self.client.get('/api/tutor/memory/').json()['memories'], [])

    def test_history_endpoint_and_clear_are_own_only(self):
        _, other = make_user('vali')
        TutorMessage.objects.create(profile=other, role='user', text='begona')
        TutorMessage.objects.create(profile=self.profile, role='user', text='meniki')
        self.assertEqual([m['text'] for m in self.client.get('/api/tutor/chat/history/').json()['messages']], ['meniki'])
        self.client.delete('/api/tutor/chat/history/')
        self.assertTrue(TutorMessage.objects.filter(profile=other).exists())
        self.assertFalse(TutorMessage.objects.filter(profile=self.profile).exists())

    def test_input_validation_and_rate_limit(self):
        self.assertEqual(self.client.post('/api/tutor/chat/stream/', {'message': ''}, format='json').status_code, 400)
        self.assertEqual(self.client.post('/api/tutor/chat/stream/', {'message': 'x' * 2001}, format='json').status_code, 400)
        with mock.patch('learning.services._mentor_rate_limited', return_value=True):
            self.assertEqual(self.post('salom').status_code, 429)

    def test_old_history_is_purged(self):
        old = TutorMessage.objects.create(profile=self.profile, role='user', text='eski')
        TutorMessage.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=chat.HISTORY_RETENTION_DAYS + 1))
        chat.save_message(self.profile, 'user', 'yangi')
        self.assertFalse(TutorMessage.objects.filter(pk=old.pk).exists())


class ConversationTests(TutorBase):
    def stream(self, message, conversation=None):
        body = {'message': message}
        if conversation is not None:
            body['conversation'] = conversation
        return self.client.post('/api/tutor/chat/stream/', body, format='json')

    def first_event(self, response):
        body = b''.join(response.streaming_content).decode()
        return json.loads(body.split(chr(10) * 2)[0][6:])

    def test_threads_are_separate_and_listed(self):
        with mock.patch('core.ai_client.ask_groq_stream', side_effect=groq_stream('javob')) as m:
            first = self.first_event(self.stream('Birinchi   suhbat savoli'))['conversation']
            self.assertEqual(first['title'], 'Birinchi suhbat savoli')
            again = self.first_event(self.stream('davomi', conversation=first['id']))['conversation']
            self.assertEqual(again['id'], first['id'])
            # Second call saw the first thread's turns as history.
            self.assertEqual([x['content'] for x in m.call_args[0][0][1:]], ['Birinchi   suhbat savoli', 'javob', 'davomi'])
            second = self.first_event(self.stream('Boshqa mavzu'))['conversation']
            # A new thread starts with no history from the other one.
            self.assertEqual([x['content'] for x in m.call_args[0][0][1:]], ['Boshqa mavzu'])
        listed = self.client.get('/api/tutor/chat/conversations/').json()['conversations']
        self.assertEqual([c['id'] for c in listed], [second['id'], first['id']])
        self.assertEqual(listed[1]['message_count'], 4)
        hist = self.client.get(f"/api/tutor/chat/history/?conversation={first['id']}").json()['messages']
        self.assertEqual(len(hist), 4)

    def test_delete_and_isolation(self):
        other_user, other = make_user('vali')
        theirs = TutorConversation.objects.create(profile=other, title='begona')
        TutorMessage.objects.create(profile=other, conversation=theirs, role='user', text='sir')
        self.assertEqual(self.client.get(f'/api/tutor/chat/history/?conversation={theirs.id}').status_code, 404)
        self.assertEqual(self.client.delete(f'/api/tutor/chat/conversations/{theirs.id}/').status_code, 404)
        self.assertEqual(self.stream('salom', conversation=theirs.id).status_code, 404)
        self.assertTrue(TutorConversation.objects.filter(pk=theirs.id).exists())
        mine = TutorConversation.objects.create(profile=self.profile, title='meniki')
        TutorMessage.objects.create(profile=self.profile, conversation=mine, role='user', text='x')
        self.assertEqual(self.client.delete(f'/api/tutor/chat/conversations/{mine.id}/').status_code, 200)
        self.assertFalse(TutorMessage.objects.filter(profile=self.profile).exists())

    def test_legacy_messages_grouped_once_per_learner(self):
        import importlib
        from django.apps import apps as django_apps
        migration = importlib.import_module('tutor.migrations.0002_conversations')
        for text in ('a', 'b', 'c'):
            TutorMessage.objects.create(profile=self.profile, role='user', text=text)
        migration.group_legacy_messages(django_apps, None)
        convs = TutorConversation.objects.filter(profile=self.profile)
        self.assertEqual(convs.count(), 1)
        self.assertEqual(convs.get().messages.count(), 3)

    def test_thread_cap(self):
        for i in range(chat.MAX_CONVERSATIONS):
            TutorConversation.objects.create(profile=self.profile, title=str(i))
        chat.start_conversation(self.profile, 'yangi')
        self.assertEqual(TutorConversation.objects.filter(profile=self.profile).count(), chat.MAX_CONVERSATIONS)
        self.assertTrue(TutorConversation.objects.filter(profile=self.profile, title='yangi').exists())


class PrivacyTests(TutorBase):
    def test_account_deletion_wipes_tutor_free_text(self):
        from accounts.deletion import delete_account
        conv = TutorConversation.objects.create(profile=self.profile, title='shaxsiy')
        TutorMessage.objects.create(profile=self.profile, conversation=conv, role='user', text='x')
        TutorMemory.objects.create(profile=self.profile, text='y')
        TutorProfile.objects.create(profile=self.profile, goal='z')
        delete_account(self.user, password='pw-for-tests-1234', confirm="O'CHIRISH")
        self.assertFalse(TutorMessage.objects.filter(profile=self.profile).exists())
        self.assertFalse(TutorConversation.objects.filter(profile=self.profile).exists())
        self.assertFalse(TutorMemory.objects.filter(profile=self.profile).exists())
        self.assertFalse(TutorProfile.objects.filter(profile=self.profile).exists())


class ReminderTests(TutorBase):
    def test_reminders_are_opt_in_and_once_per_day(self):
        from django.core.management import call_command
        from core.models import Notification
        p = plans.generate_plan(self.profile, 'daily', use_ai=False)
        plans.accept_plan(self.profile, p.id)
        call_command('send_plan_reminders')
        self.assertFalse(Notification.objects.filter(profile=self.profile).exists())
        TutorProfile.objects.filter(profile=self.profile).update(reminders_enabled=True)
        call_command('send_plan_reminders')
        call_command('send_plan_reminders')
        self.assertEqual(Notification.objects.filter(profile=self.profile, title="Bugungi o'quv reja").count(), 1)


# ─── Phase 2: context additions ─────────────────────────────────────────────

class ContextAdditionsTests(TutorBase):
    def section(self, key):
        return next((x for x in build_context(self.profile, self.subject) if x['key'] == key), None)

    def test_exam_countdown(self):
        TutorProfile.objects.create(profile=self.profile, exam_target='DTM',
                                    exam_date=timezone.localdate() + timedelta(days=40))
        self.assertIn('imtihongacha 40 kun qoldi', self.section('settings')['text'])

    def test_forgetting_risk_only_for_decayed_known_topics(self):
        enable_twin()
        self.weak_state(p=0.9, conf=0.8)  # practised just now: no risk
        self.assertIsNone(self.section('forgetting'))
        LearnerSkillState.objects.filter(profile=self.profile).update(
            last_practiced_at=timezone.now() - timedelta(days=120))
        cache.clear()
        s = self.section('forgetting')
        self.assertEqual(s['kind'], 'estimate')
        self.assertIn('Amir Temur', s['text'])
        self.assertEqual(s['data']['items'][0]['was'], 90)


# ─── Phase 3: mistake intelligence ──────────────────────────────────────────

class MistakeClassificationTests(TutorBase):
    def wrong(self, question, days_ago=0):
        a = self.attempt([(question, False)])
        Attempt.objects.filter(pk=a.pk).update(completed_at=timezone.now() - timedelta(days=days_ago))
        return AttemptAnswer.objects.select_related('attempt', 'question__topic').get(attempt=a)

    def classify(self, answer):
        from intelligence.diagnosis import classify_mistakes
        return classify_mistakes(self.profile, [answer])[0]

    def test_previously_correct_question_is_strong_forgetting(self):
        old = self.attempt([(self.q[0], True)])
        Attempt.objects.filter(pk=old.pk).update(completed_at=timezone.now() - timedelta(days=10))
        c = self.classify(self.wrong(self.q[0]))
        self.assertEqual((c['category'], c['strength']), ('forgotten', 'strong'))

    def test_correct_answer_after_the_mistake_does_not_count(self):
        ans = self.wrong(self.q[0], days_ago=10)
        self.attempt([(self.q[0], True)])
        self.assertEqual(self.classify(ans)['category'], 'unknown')

    def test_decayed_known_topic_is_forgetting_hypothesis(self):
        s = self.weak_state(p=0.9, conf=0.8)
        LearnerSkillState.objects.filter(pk=s.pk).update(last_practiced_at=timezone.now() - timedelta(days=120))
        c = self.classify(self.wrong(self.q[0]))
        self.assertEqual((c['category'], c['strength']), ('forgotten', 'hypothesis'))

    def test_same_wrong_choice_twice_is_confusion(self):
        self.wrong(self.q[1], days_ago=3)
        c = self.classify(self.wrong(self.q[1]))
        self.assertEqual(c['category'], 'confused_concepts')
        self.assertIn('2 marta', c['evidence'])

    def test_weak_and_strong_topics(self):
        self.weak_state(p=0.3, conf=0.6)
        self.assertEqual(self.classify(self.wrong(self.q[0]))['category'], 'not_understood')
        self.weak_state(topic=self.topic2, p=0.95, conf=0.8)
        self.assertEqual(self.classify(self.wrong(self.q2))['category'], 'careless')

    def test_low_confidence_or_no_data_is_unknown_never_a_guess(self):
        self.weak_state(p=0.3, conf=0.1)
        c = self.classify(self.wrong(self.q[0]))
        self.assertEqual(c['category'], 'unknown')
        self.assertNotIn(c['category'], ('rule_misapplied', 'misread_question'))

    def test_revision_flag_and_practice_link(self):
        ans = self.wrong(self.q[0])
        RevisionItem.objects.create(profile=self.profile, question=self.q[0], subject=self.subject)
        c = self.classify(ans)
        self.assertTrue(c['in_revision'])
        self.assertEqual(c['practice_href'],
                         f'/sprint?autostart=true&subject={self.subject.pk}&topic_id={self.topic.pk}&count=5')

    def test_context_labels_cause_as_probable(self):
        self.weak_state(p=0.3, conf=0.6)
        self.wrong(self.q[0])
        s = next(x for x in build_context(self.profile, self.subject) if x['key'] == 'mistakes')
        self.assertIn('ehtimoliy sabab (taxmin): Mavzuni tushunmaslik', s['text'])
        self.assertEqual(s['data']['items'][0]['category'], 'not_understood')

    def test_other_learners_answers_are_ignored(self):
        _, other = make_user('boshqa')
        old = self.attempt([(self.q[0], True)], profile=other)
        Attempt.objects.filter(pk=old.pk).update(completed_at=timezone.now() - timedelta(days=10))
        self.assertEqual(self.classify(self.wrong(self.q[0]))['category'], 'unknown')


# ─── Phase 3: teaching modes ────────────────────────────────────────────────

def read_events(response):
    body = b''.join(response.streaming_content).decode()
    return [json.loads(line[6:]) for line in body.split('\n\n') if line.startswith('data: ') and line[6:] != '[DONE]']


class ModeTests(TutorBase):
    def post(self, message, mode=None):
        body = {'message': message, 'subject': self.subject.slug}
        if mode is not None:
            body['mode'] = mode
        return self.client.post('/api/tutor/chat/stream/', body, format='json')

    def test_each_mode_adds_its_block_and_temperature(self):
        for mode, marker in (('teacher', "O'qituvchi"), ('socratic', 'Sokratik'), ('exam', 'Imtihon murabbiyi'),
                             ('quick', 'Tezkor yordam')):
            with mock.patch('core.ai_client.ask_groq_stream', side_effect=groq_stream('ok')) as m:
                read_events(self.post('Temur kim?', mode))
            system = m.call_args[0][0][0]['content']
            self.assertIn(f'USLUB — {marker}', system, mode)
            self.assertEqual(m.call_args[1]['temperature'], chat.MODE_TEMPERATURE[mode])

    def test_default_has_no_mode_block_and_bad_mode_is_rejected(self):
        with mock.patch('core.ai_client.ask_groq_stream', side_effect=groq_stream('ok')) as m:
            read_events(self.post('salom bormi'))
        system = m.call_args[0][0][0]['content']
        for block in chat.MODES.values():
            self.assertNotIn(block, system)
        # No mode = auto teaching strategy (tutor.teaching); no data -> the simple one.
        self.assertIn('USLUB — Sodda', system)
        self.assertEqual(self.post('salom', 'hacker').status_code, 400)

    def test_quick_mode_uses_short_history(self):
        conv = TutorConversation.objects.create(profile=self.profile, title='t')
        for i in range(6):
            TutorMessage.objects.create(profile=self.profile, conversation=conv, role='user', text=f'm{i}')
        with mock.patch('core.ai_client.ask_groq_stream', side_effect=groq_stream('ok')) as m:
            body = {'message': 'yana', 'mode': 'quick', 'conversation': conv.id}
            read_events(self.client.post('/api/tutor/chat/stream/', body, format='json'))
        self.assertEqual(len(m.call_args[0][0]), 1 + chat.QUICK_HISTORY_TURNS + 1)

    def test_exam_mode_returns_data_built_practice_links(self):
        self.weak_state(p=0.3, conf=0.6)
        self.attempt([(self.q[0], False)])
        with mock.patch('core.ai_client.ask_groq_stream', side_effect=groq_stream('Tahlil')):
            events = read_events(self.post('Xatolarimni tahlil qil', 'exam'))
        links = next(e['practice'] for e in events if 'practice' in e)
        self.assertTrue(links[0]['href'].endswith(f'topic_id={self.topic.pk}&count=5'))
        self.assertIn('/tests', [x['href'] for x in links])
        self.assertTrue(all(x['href'].startswith('/') for x in links))

    def test_analytics_cards_follow_flag_and_wording(self):
        self.attempt([(self.q[0], False)])
        with mock.patch('core.ai_client.ask_groq_stream', side_effect=groq_stream('ok')):
            events = read_events(self.post('Progressimni ko\'rsat'))
        self.assertFalse(any('cards' in e for e in events))  # flag off
        FeatureFlag.objects.filter(key='learning_analytics').update(is_enabled=True, admin_only=False)
        cache.clear()
        with mock.patch('core.ai_client.ask_groq_stream', side_effect=groq_stream('ok')) as m:
            events = read_events(self.post('Progressimni ko\'rsat, xatolarim qanaqa, nima o\'qiy?'))
        cards = next(e['cards'] for e in events if 'cards' in e)
        self.assertEqual([c['kind'] for c in cards], ['progress', 'mistakes', 'recommend'])
        self.assertIn('kpis', cards[0]['data'])
        self.assertIn('categories', cards[1]['data'])
        self.assertIn('items', cards[2]['data'])
        self.assertIn('JAVOB OSTIDA KARTALAR', m.call_args[0][0][0]['content'])
        with mock.patch('core.ai_client.ask_groq_stream', side_effect=groq_stream('ok')):
            events = read_events(self.post('Temur kim?'))
        self.assertFalse(any('cards' in e for e in events))

    def test_card_wording_variants(self):
        kinds = lambda t: [k for k, rx in chat.ANALYTICS_CARDS if rx.search(t)]
        self.assertEqual(kinds('ozim haqimdagi statistika'), ['progress'])
        self.assertEqual(kinds("Natijalarimni ko'rsat"), ['progress'])
        self.assertEqual(kinds('Xatolarimni tahlil qil'), ['mistakes'])
        self.assertEqual(kinds("Bugun nima o'qisam bo'ladi?"), ['recommend'])
        self.assertEqual(kinds('Temur kim?'), [])

    def test_cards_fallback_reply_comes_from_card_data(self):
        FeatureFlag.objects.filter(key='learning_analytics').update(is_enabled=True, admin_only=False)
        cache.clear()
        with mock.patch('core.ai_client.ask_groq_stream', side_effect=RuntimeError('down')):
            text = ''.join(e.get('delta', '') for e in read_events(self.post('Progressimni ko\'rsat')))
        self.assertIn("ma'lumot yetarli emas", text)
        self.assertNotIn('Manba:', text)

    def test_other_modes_send_no_practice_event(self):
        with mock.patch('core.ai_client.ask_groq_stream', side_effect=groq_stream('ok')):
            events = read_events(self.post('Temur kim?', 'teacher'))
        self.assertFalse(any('practice' in e for e in events))

    def test_cut_off_stream_is_marked_and_logged(self):
        with mock.patch('core.ai_client.ask_groq_stream', side_effect=groq_stream('Yarim', complete=False)):
            text = ''.join(e.get('delta', '') for e in read_events(self.post('Temur kim?')))
        self.assertTrue(text.startswith('Yarim'))
        self.assertIn('uzilib qoldi', text)
        self.assertIn('uzilib qoldi', TutorMessage.objects.filter(role='assistant').last().text)
        from panel.models import AIUsageLog
        self.assertTrue(AIUsageLog.objects.filter(endpoint='tutor_chat', success=False,
                                                  error_message__startswith='partial stream').exists())
