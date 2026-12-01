"""Learning Loop picks its topic from the Learner Twin when the Twin is on."""
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from intelligence import twin
from intelligence.models import LearnerSkillState
from learning_loop.models import DailyLearningLoop
from learning_loop.views import _topic_with_questions

from .factories import make_question, make_subject, make_topic, make_user
from .test_learner_twin import enable_twin


class LoopTwinTopicTests(TestCase):
    def setUp(self):
        self.user, self.profile = make_user(username='looper')
        self.subject = make_subject()
        # "big" has the most questions, so the old rule would always start with it.
        self.big = make_topic(self.subject, 'Katta mavzu')
        self.weak = make_topic(self.subject, 'Zaif mavzu')
        self.empty = make_topic(self.subject, "Savolsiz mavzu")
        for i in range(4):
            make_question(subject=self.subject, topic=self.big, body=f'B{i}')
        for i in range(2):
            make_question(subject=self.subject, topic=self.weak, body=f'W{i}')
        self.profile.target_subject = self.subject
        self.profile.save()

    def state(self, topic, p, conf):
        LearnerSkillState.objects.create(profile=self.profile, topic=topic, model_version=twin.TWIN_VERSION,
                                         p_mastery=p, confidence=conf, attempts=6,
                                         last_practiced_at=timezone.now())

    def test_twin_weak_topic_is_chosen_when_enabled(self):
        enable_twin()
        self.state(self.big, 0.9, 0.8)
        self.state(self.weak, 0.3, 0.8)
        self.assertEqual(_topic_with_questions(self.subject, user=self.user), self.weak)

    def test_excluded_topic_is_not_repeated(self):
        enable_twin()
        self.state(self.weak, 0.3, 0.8)
        self.assertEqual(_topic_with_questions(self.subject, exclude_id=self.weak.id, user=self.user), self.big)

    def test_flag_off_keeps_old_rotation(self):
        self.state(self.weak, 0.3, 0.8)
        self.assertEqual(_topic_with_questions(self.subject, user=self.user), self.big)

    def test_topic_without_questions_is_never_picked(self):
        enable_twin()
        self.state(self.empty, 0.1, 0.9)
        self.assertNotEqual(_topic_with_questions(self.subject, user=self.user), self.empty)

    def test_todays_first_loop_uses_twin(self):
        enable_twin()
        self.state(self.big, 0.95, 0.8)
        self.state(self.weak, 0.2, 0.8)
        client = APIClient()
        client.force_authenticate(user=self.user)
        self.assertEqual(client.get('/api/v1/loop/current/').status_code, 200)
        self.assertEqual(DailyLearningLoop.objects.get(user=self.user).topic, self.weak)


class LoopDifficultyTests(LoopTwinTopicTests):
    def test_questions_near_learner_level_come_first(self):
        import random
        from intelligence.models import ModelParameterSet
        from intelligence.selection import order_by_difficulty
        from learning_loop.views import _pick_sprint_questions
        enable_twin()
        self.state(self.big, 0.5, 0.8)  # theta 0 -> target b ≈ -0.85
        ids = list(self.big.questions.order_by('id').values_list('id', flat=True))
        b = {str(ids[0]): 2.5, str(ids[1]): -0.9, str(ids[2]): 0.0, str(ids[3]): -3.0}
        ModelParameterSet.objects.create(name='irt', version='irt-1.0.0', params={'b': b})
        order = order_by_difficulty(self.profile, self.big, ids, random.Random(1))
        self.assertEqual(order[0], ids[1])
        self.assertEqual(order[-1], ids[0])
        picked = _pick_sprint_questions(self.big, self.subject, 2, random.Random(1), user=self.user)
        self.assertEqual(picked[0].id, ids[1])

    def test_no_params_keeps_random_choice(self):
        import random
        from intelligence.selection import order_by_difficulty
        enable_twin()
        self.assertIsNone(order_by_difficulty(self.profile, self.big, [1, 2], random.Random(1)))


class ArenaDifficultyTests(LoopTwinTopicTests):
    def test_rounds_near_players_level_when_calibrated(self):
        from intelligence.models import ModelParameterSet
        from intelligence.selection import arena_questions
        from tests_app.models import Question
        enable_twin()
        ids = list(self.big.questions.order_by('id').values_list('id', flat=True))
        ModelParameterSet.objects.create(name='irt', version='irt-1.0.0',
                                         params={'b': {str(ids[0]): 0.1, str(ids[1]): 3.0,
                                                       str(ids[2]): -0.2, str(ids[3]): -3.0}})
        picked = arena_questions(Question.objects.filter(id__in=ids), 2, [1000, 1000])
        self.assertEqual({q.id for q in picked}, {ids[0], ids[2]})

    def test_random_fallback_without_params(self):
        from intelligence.selection import arena_questions
        from tests_app.models import Question
        self.assertEqual(len(arena_questions(Question.objects.all(), 3, [1000])), 3)


class LoopCycleTests(LoopTwinTopicTests):
    def test_uncertain_topic_gets_diagnostic_spread(self):
        import random
        from intelligence.models import ModelParameterSet
        from intelligence.selection import _spread, order_by_difficulty
        self.assertEqual(_spread(list(range(8)))[:3], [4, 2, 6])
        enable_twin()
        self.state(self.big, 0.5, 0.1)  # uncertain
        ids = list(self.big.questions.order_by('id').values_list('id', flat=True))
        b = {str(i): v for i, v in zip(ids, (-2.0, -0.5, 0.5, 2.0))}
        ModelParameterSet.objects.create(name='irt', version='irt-1.0.0', params={'b': b})
        order = order_by_difficulty(self.profile, self.big, ids, random.Random(1))
        first_two = sorted(b[str(i)] for i in order[:2])
        self.assertLess(first_two[0], 0)
        self.assertGreater(first_two[1], 0)  # one easier and one harder item, not two alike

    def test_completed_payload_has_summary_and_next_goal(self):
        from learning_loop.models import DailyLearningLoop
        from learning_loop.views import _loop_summary
        enable_twin()
        self.state(self.weak, 0.3, 0.8)
        loop = DailyLearningLoop.objects.create(user=self.user, topic=self.big, subject=self.subject)
        summary = _loop_summary(loop, self.user, self.big, self.subject)
        self.assertEqual(summary['topic'], self.big.title)
        self.assertIn(summary['next_goal']['action_type'], ('diagnostic', 'practice', 'new_topic', 'mixed'))
        self.assertNotEqual(summary['next_goal']['topic'], self.big.title)
