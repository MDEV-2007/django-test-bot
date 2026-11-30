"""Loopni davom ettirish: GET /loop/current/ serverda yozilgan javoblarni savollar tartibida
qaytaradi (klient birinchi javobsiz savoldan davom etadi). Javoblar yo'qolmaydi, takror
hisoblanmaydi, javob kaliti oshkor bo'lmaydi, yopilgan sikl qayta ochilmaydi."""
from django.core.cache import cache
from django.test import TestCase

from learning_loop.models import DailyLearningLoop
from tests.factories import make_question, make_subject, make_topic, make_user
from tests.loop_helpers import answer_loop_questions, stage_question_ids
from tests.test_audit_loop_battle_stress import auth


class LoopResumeTests(TestCase):
    def setUp(self):
        cache.clear()  # quiz_answer throttle'i user pk bo'yicha — boshqa testlarga o'tmasin
        self.addCleanup(cache.clear)
        subject = make_subject()
        topic = make_topic(subject=subject, title='Xonliklar')
        for i in range(20):
            make_question(subject=subject, topic=topic, body=f'savol {i}')
        self.user, _ = make_user('resume_student')
        auth(self.client, self.user)

    def _current(self):
        return self.client.get('/api/v1/loop/current/').json()

    def _advance(self, stage):
        return self.client.post('/api/v1/loop/advance-stage/', {'from_stage': stage, 'payload': {}},
                                content_type='application/json')

    def test_reopened_sprint_returns_answers_in_question_order(self):
        current = self._current()
        self.assertEqual(current['stage_data']['sprint']['answered'], [])
        self._advance('STAGE_1_WARMUP')
        ids = stage_question_ids(current, 'sprint')
        answer_loop_questions(self.client, 'sprint', ids[:5], wrong_ids={ids[1]})

        again = self._current()  # oyna qayta ochildi
        self.assertEqual(again['loop']['current_stage'], 'STAGE_2_SPRINT')
        self.assertEqual(stage_question_ids(again, 'sprint'), ids)  # tartib o'zgarmaydi
        answered = again['stage_data']['sprint']['answered']
        self.assertEqual([a['id'] for a in answered], ids[:5])
        self.assertEqual([a['is_correct'] for a in answered], [True, False, True, True, True])
        self.assertTrue(all(set(a) == {'id', 'is_correct'} for a in answered))

    def test_resumed_sprint_counts_each_answer_once(self):
        current = self._current()
        self._advance('STAGE_1_WARMUP')
        ids = stage_question_ids(current, 'sprint')
        answer_loop_questions(self.client, 'sprint', ids[:5])
        # Qayta ochgandan keyin eski klient yana boshidan yuborsa ham — dublikat.
        dup = answer_loop_questions(self.client, 'sprint', ids[:2], wrong_ids=set(ids[:2]))
        self.assertTrue(all(r.json()['duplicate'] for r in dup))
        answer_loop_questions(self.client, 'sprint', ids[5:])
        self.assertEqual(len(self._current()['stage_data']['sprint']['answered']), len(ids))

        self._advance('STAGE_2_SPRINT')
        loop = DailyLearningLoop.objects.get(user=self.user)
        self.assertEqual(loop.sprint_total, len(ids))
        self.assertEqual(loop.sprint_score, len(ids))

    def test_reopened_arena_returns_its_answers(self):
        current = self._current()
        self._advance('STAGE_1_WARMUP')
        answer_loop_questions(self.client, 'sprint', stage_question_ids(current, 'sprint'))
        self._advance('STAGE_2_SPRINT')
        arena = stage_question_ids(current, 'arena')
        answer_loop_questions(self.client, 'arena', arena[:2])
        again = self._current()
        self.assertEqual(again['loop']['current_stage'], 'STAGE_4_ARENA')
        self.assertEqual([a['id'] for a in again['stage_data']['arena']['answered']], arena[:2])

    def test_completed_cycle_is_not_reopened(self):
        current = self._current()
        self._advance('STAGE_1_WARMUP')
        answer_loop_questions(self.client, 'sprint', stage_question_ids(current, 'sprint'))
        self._advance('STAGE_2_SPRINT')
        answer_loop_questions(self.client, 'arena', stage_question_ids(current, 'arena'))

        again = self._current()
        self.assertEqual(again['loop']['current_stage'], 'STAGE_5_COMPLETED')
        self.assertEqual(again['loop']['cycle_number'], 1)
        for stage in ('STAGE_1_WARMUP', 'STAGE_2_SPRINT', 'STAGE_3_CLEANUP'):
            self.assertEqual(self._advance(stage).status_code, 409)
        res = answer_loop_questions(self.client, 'sprint', stage_question_ids(current, 'sprint')[:1])[0]
        self.assertEqual(res.status_code, 409)
        self.assertEqual(DailyLearningLoop.objects.get(user=self.user).current_stage,
                         DailyLearningLoop.STAGE_5_COMPLETED)
