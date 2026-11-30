"""Arena yakuni serverda: oxirgi arena javobi siklni yopadi, 3 soniyalik animatsiyadan keyingi
advance-stage so'rovi shart emas. Takroriy so'rovlar natijani qaytaradi, qayta to'lamaydi.
Avvalgi kunlarning yopilmay qolgan sikllariga tegilmaydi."""
from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone

from learning_loop.models import DailyLearningLoop
from sprint.models import QuizSession, QuizSessionAnswer
from sprint.services import create_quiz_session
from tests_app.models import AnswerOption
from tests.factories import make_question, make_subject, make_topic, make_user
from tests.loop_helpers import answer_loop_questions, stage_question_ids
from tests.test_audit_loop_battle_stress import auth


class ArenaCompletionTests(TestCase):
    def setUp(self):
        # Javob throttle'i (quiz_answer) user pk bo'yicha keshda: pk testlar orasida qaytadan
        # ishlatiladi, shuning uchun hisob boshqa testlarga o'tmasin.
        cache.clear()
        self.addCleanup(cache.clear)
        subject = make_subject()
        topic = make_topic(subject=subject, title='Somoniylar')
        self.questions = [make_question(subject=subject, topic=topic, body=f'savol {i}') for i in range(20)]
        self.user, self.profile = make_user('arena_student')
        auth(self.client, self.user)

    def _advance(self, stage):
        return self.client.post('/api/v1/loop/advance-stage/', {'from_stage': stage, 'payload': {}},
                                content_type='application/json')

    def _to_arena(self, answer_sprint=True):
        current = self.client.get('/api/v1/loop/current/').json()
        self._advance('STAGE_1_WARMUP')
        if answer_sprint:
            answer_loop_questions(self.client, 'sprint', stage_question_ids(current, 'sprint'))
        if self._advance('STAGE_2_SPRINT').json()['current_stage'] == 'STAGE_3_CLEANUP':
            self._advance('STAGE_3_CLEANUP')
        return stage_question_ids(current, 'arena')

    def _loop(self):
        return DailyLearningLoop.objects.get(user=self.user, date=timezone.localdate(), cycle_number=1)

    def _coins(self):
        self.profile.refresh_from_db()
        return self.profile.coins

    def test_last_arena_answer_completes_the_cycle_without_advance(self):
        arena_ids = self._to_arena()
        coins0 = self._coins()
        responses = answer_loop_questions(self.client, 'arena', arena_ids)
        *before, last = [r.json() for r in responses]
        self.assertTrue(all(not r['stage_completed'] for r in before))
        self.assertEqual({r['current_stage'] for r in before}, {'STAGE_4_ARENA'})
        self.assertTrue(last['stage_completed'])
        self.assertEqual(last['current_stage'], 'STAGE_5_COMPLETED')

        loop = self._loop()
        self.assertEqual(loop.current_stage, DailyLearningLoop.STAGE_5_COMPLETED)
        self.assertIsNotNone(loop.completed_at)
        self.assertTrue(loop.is_chest_claimed)
        self.assertGreater(loop.reward_coins, 0)
        self.assertEqual(last['rewards_awarded']['coins'], loop.reward_coins)
        self.assertEqual(self._coins() - coins0, loop.reward_coins)

    def test_late_advance_and_retries_replay_without_paying_again(self):
        arena_ids = self._to_arena()
        answer_loop_questions(self.client, 'arena', arena_ids)
        coins_after = self._coins()
        reward = self._loop().reward_coins
        for _ in range(3):
            res = self._advance('STAGE_4_ARENA')
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.json()['current_stage'], 'STAGE_5_COMPLETED')
            self.assertEqual(res.json()['rewards_awarded']['coins'], reward)
        # Yopilgan siklda arena javobi endi qabul qilinmaydi.
        opt = AnswerOption.objects.filter(question_id=arena_ids[0], is_correct=True).first()
        res = self.client.post('/api/v1/loop/answer/', {'stage': 'arena', 'question_id': arena_ids[0],
                                                        'option_id': opt.id}, content_type='application/json')
        self.assertEqual(res.status_code, 409)
        self.assertEqual(self._coins(), coins_after)
        self.assertEqual(DailyLearningLoop.objects.filter(user=self.user).count(), 1)

    def test_partial_arena_does_not_complete(self):
        arena_ids = self._to_arena()
        answer_loop_questions(self.client, 'arena', arena_ids[:-1])
        loop = self._loop()
        self.assertEqual(loop.current_stage, DailyLearningLoop.STAGE_4_ARENA)
        self.assertIsNone(loop.completed_at)

    def test_completion_without_enough_sprint_effort_pays_nothing(self):
        arena_ids = self._to_arena(answer_sprint=False)
        coins0 = self._coins()
        last = answer_loop_questions(self.client, 'arena', arena_ids)[-1].json()
        self.assertTrue(last['stage_completed'])
        loop = self._loop()
        self.assertFalse(loop.is_chest_claimed)
        self.assertEqual(loop.reward_coins, 0)
        self.assertEqual(self._coins(), coins0)

    def test_previous_days_unfinished_arena_is_not_touched(self):
        # Prodda topilgan holat: hamma arena savoliga javob berilgan, lekin sikl STAGE_4 da qolgan.
        ids = [q.id for q in self.questions[:5]]
        session = create_quiz_session(self.user, QuizSession.MODE_LOOP_ARENA, ids, ttl=timedelta(hours=30))
        for qid in ids:
            opt = AnswerOption.objects.filter(question_id=qid, is_correct=True).first()
            QuizSessionAnswer.objects.create(session=session, question_id=qid, selected_option=opt, is_correct=True)
        old = DailyLearningLoop.objects.create(
            user=self.user, date=timezone.localdate() - timedelta(days=1), cycle_number=1,
            current_stage=DailyLearningLoop.STAGE_4_ARENA, arena_session=session,
        )
        coins0 = self._coins()

        arena_ids = self._to_arena()
        answer_loop_questions(self.client, 'arena', arena_ids)
        self._advance('STAGE_4_ARENA')

        old.refresh_from_db()
        self.assertEqual(old.current_stage, DailyLearningLoop.STAGE_4_ARENA)
        self.assertIsNone(old.completed_at)
        self.assertFalse(old.is_chest_claimed)
        self.assertEqual(self._coins() - coins0, self._loop_today().reward_coins)

    def _loop_today(self):
        return DailyLearningLoop.objects.get(user=self.user, date=timezone.localdate(), cycle_number=1)
