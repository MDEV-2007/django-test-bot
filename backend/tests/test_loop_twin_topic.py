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
