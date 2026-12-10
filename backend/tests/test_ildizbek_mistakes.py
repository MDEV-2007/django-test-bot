"""Ildizbek 2.0 Phase 4: time-pressure and weak-prerequisite hypotheses (only with data),
practice links when the learner asks about mistakes."""
import json
from unittest import mock

from tests_app.models import AttemptAnswer

from .factories import make_user
from intelligence.diagnosis import classify_mistakes

from .test_tutor import TutorBase, groq_stream


class _Mistakes(TutorBase):
    def wrong(self, question):
        a = self.attempt([(question, False)])
        return AttemptAnswer.objects.select_related('attempt', 'question__topic').get(attempt=a)

    def classify(self, answer):
        return classify_mistakes(self.profile, [answer])[0]


class TimePressureTests(_Mistakes):
    def timed_peers(self, question, seconds, n=5):
        for i in range(n):
            _, other = make_user(f'peer{question.id}_{i}')
            a = self.attempt([(question, True)], profile=other)
            AttemptAnswer.objects.filter(attempt=a).update(time_spent_sec=seconds)

    def test_rushed_answer_is_time_pressure(self):
        self.timed_peers(self.q[2], 60)
        ans = self.wrong(self.q[2])
        AttemptAnswer.objects.filter(pk=ans.pk).update(time_spent_sec=8)
        ans.refresh_from_db()
        c = self.classify(ans)
        self.assertEqual((c['category'], c['strength']), ('time_pressure', 'hypothesis'))
        self.assertIn('8 soniyada', c['evidence'])

    def test_too_few_timed_answers_infers_nothing(self):
        self.timed_peers(self.q[2], 60, n=2)
        ans = self.wrong(self.q[2])
        AttemptAnswer.objects.filter(pk=ans.pk).update(time_spent_sec=8)
        ans.refresh_from_db()
        self.assertEqual(self.classify(ans)['category'], 'unknown')


class PrerequisiteTests(_Mistakes):
    def test_weak_prerequisite_only_from_taxonomy(self):
        self.weak_state(topic=self.topic2, p=0.2, conf=0.7)  # 'Xronologiya' weak
        ans = self.wrong(self.q[0])                          # topic 'Amir Temur'
        self.assertEqual(self.classify(ans)['category'], 'unknown')  # no taxonomy data: no inference
        adapter = {'prerequisites': {'Amir Temur': ['Xronologiya']}, 'mastery': {}}
        with mock.patch('intelligence.adapters.adapter_for', return_value=adapter):
            c = self.classify(ans)
        self.assertEqual(c['category'], 'weak_prerequisite')
        self.assertIn('Xronologiya', c['evidence'])


class MistakePracticeLinkTests(TutorBase):
    def test_asking_about_mistakes_sends_practice_links(self):
        self.attempt([(self.q[0], False)])
        with mock.patch('core.ai_client.ask_groq_stream', side_effect=groq_stream('ok')):
            body = b''.join(self.client.post('/api/tutor/chat/stream/', {'message': 'Xatolarimni tushuntir'},
                                             format='json').streaming_content).decode()
        events = [json.loads(x[6:]) for x in body.split('\n\n') if x.startswith('data: {')]
        practice = next(e['practice'] for e in events if 'practice' in e)
        self.assertTrue(any('topic_id=' in p['href'] for p in practice))
