"""Learning loop voronka hodisalari: loop_open, loop_warmup_continue, loop_exit.

Har hodisa sikl (DailyLearningLoop) va o'quvchiga bog'lanadi va takroran yozilmaydi;
sikl va bosqich klientdan emas, serverdan olinadi."""
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone

from analytics.growth import loop_funnel
from analytics.models import ProductEvent
from analytics.tracking import track_loop_event
from learning_loop.models import DailyLearningLoop
from tests.factories import make_question, make_subject, make_topic, make_user
from tests.loop_helpers import answer_loop_questions, stage_question_ids
from tests.test_audit_loop_battle_stress import auth


class _LoopBase(TestCase):
    def setUp(self):
        # Javob throttle'i (quiz_answer) user pk bo'yicha keshda: pk testlar orasida qaytadan
        # ishlatiladi, shuning uchun hisob boshqa testlarga o'tmasin.
        cache.clear()
        self.addCleanup(cache.clear)
        subject = make_subject()
        topic = make_topic(subject=subject, title='Temuriylar')
        for i in range(20):
            make_question(subject=subject, topic=topic, body=f'savol {i}')
        self.user, self.profile = make_user('funnel_student')
        auth(self.client, self.user)

    def _event(self, event):
        return self.client.post('/api/v1/loop/event/', {'event': event}, content_type='application/json')

    def _advance(self, stage):
        return self.client.post('/api/v1/loop/advance-stage/', {'from_stage': stage, 'payload': {}},
                                content_type='application/json')

    def _events(self, name):
        return ProductEvent.objects.filter(profile=self.profile, name=name)


class LoopEventTests(_LoopBase):
    def test_open_without_a_loop_records_nothing_and_creates_no_loop(self):
        res = self._event('open')
        self.assertEqual(res.status_code, 200)
        self.assertFalse(res.json()['recorded'])
        self.assertFalse(DailyLearningLoop.objects.filter(user=self.user).exists())
        self.assertFalse(self._events('loop_open').exists())

    def test_open_is_recorded_once_per_cycle_and_bound_to_it(self):
        self.client.get('/api/v1/loop/current/')
        loop = DailyLearningLoop.objects.get(user=self.user)
        for _ in range(3):
            self.assertEqual(self._event('open').status_code, 200)
        events = list(self._events('loop_open'))
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].props, {'loop_id': loop.pk, 'cycle': 1, 'stage': 'STAGE_1_WARMUP'})

    def test_exit_is_recorded_once_per_stage_with_the_server_stage(self):
        self.client.get('/api/v1/loop/current/')
        self._event('exit')
        self._event('exit')
        self._advance('STAGE_1_WARMUP')
        self._event('exit')
        stages = sorted(e.props['stage'] for e in self._events('loop_exit'))
        self.assertEqual(stages, ['STAGE_1_WARMUP', 'STAGE_2_SPRINT'])

    def test_warmup_continue_is_written_by_the_server_once(self):
        self.client.get('/api/v1/loop/current/')
        self.assertEqual(self._advance('STAGE_1_WARMUP').status_code, 200)
        self.assertEqual(self._advance('STAGE_1_WARMUP').status_code, 409)  # takroriy so'rov
        self.assertEqual(self._events('loop_warmup_continue').count(), 1)

    def test_new_cycle_gets_its_own_open_event(self):
        current = self.client.get('/api/v1/loop/current/').json()
        self._event('open')
        self._advance('STAGE_1_WARMUP')
        answer_loop_questions(self.client, 'sprint', stage_question_ids(current, 'sprint'))
        self._advance('STAGE_2_SPRINT')
        answer_loop_questions(self.client, 'arena', stage_question_ids(current, 'arena'))
        self._advance('STAGE_4_ARENA')
        self.assertEqual(self.client.post('/api/v1/loop/restart-cycle/').status_code, 200)
        self._event('open')
        self.assertEqual(sorted(e.props['cycle'] for e in self._events('loop_open')), [1, 2])

    def test_bad_event_and_anonymous_are_rejected(self):
        self.assertEqual(self._event('loop_open').status_code, 400)
        self.client.defaults.pop('HTTP_AUTHORIZATION')
        self.assertEqual(self._event('open').status_code, 401)

    def test_generic_event_endpoint_does_not_accept_loop_events(self):
        res = self.client.post('/api/analytics/event/', {'name': 'loop_open'}, content_type='application/json')
        self.assertEqual(res.status_code, 400)

    def test_unknown_loop_event_name_raises(self):
        with self.assertRaises(ValueError):
            track_loop_event(self.profile, None, 'paywall_view')


class LoopFunnelTests(_LoopBase):
    def test_funnel_is_empty_until_open_tracking_starts(self):
        self.client.get('/api/v1/loop/current/')
        self.assertEqual(loop_funnel(timezone.now())['steps'], [])

    def test_funnel_counts_each_step_per_user(self):
        current = self.client.get('/api/v1/loop/current/').json()
        self._event('open')
        self._advance('STAGE_1_WARMUP')
        answer_loop_questions(self.client, 'sprint', stage_question_ids(current, 'sprint')[:3])
        self._event('exit')

        other, _ = make_user('funnel_other')
        auth(self.client, other)
        self.client.get('/api/v1/loop/current/')  # faqat dashboard: oyna ochilmagan

        steps = {s['key']: s['users'] for s in loop_funnel(timezone.now())['steps']}
        self.assertEqual(steps['created'], 2)
        self.assertEqual(steps['opened'], 1)
        self.assertEqual(steps['warmup_continue'], 1)
        self.assertEqual(steps['sprint_started'], 1)
        self.assertEqual(steps['sprint_done'], 0)
        self.assertEqual(steps['completed'], 0)
        self.assertEqual(loop_funnel(timezone.now())['exits'], [{'stage': 'STAGE_2_SPRINT', 'count': 1}])
