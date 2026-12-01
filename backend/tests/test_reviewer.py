"""Subject reviewer role: own subjects only."""
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from intelligence.models import TopicSuggestion
from tests_app import explanation_drafts as drafts
from tests_app.models import Question

from .factories import make_question, make_subject, make_topic, make_user


class ReviewerTests(TestCase):
    def setUp(self):
        self.tarix = make_subject('Tarix', 'tarix')
        self.math = make_subject('Matematika', 'matematika')
        self.topic = make_topic(self.tarix, 'Amir Temur davlati')
        self.q = make_question(subject=self.tarix, body='Temur savoli')
        self.s = TopicSuggestion.objects.create(question=self.q, suggested_topic=self.topic)
        self.mq = make_question(subject=self.math, body='Math savoli')
        Question.objects.filter(pk__in=[self.q.pk, self.mq.pk]).update(
            explanation_draft='AI qoralama izohi', explanation_draft_status=drafts.PENDING)
        self.user, _ = make_user(username='ustoz')
        call_command('intel_reviewer', 'add', 'ustoz', 'Tarix', stdout=StringIO())
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_queue_shows_only_own_subject(self):
        data = self.client.get('/api/review/').json()
        self.assertEqual([i['id'] for i in data['topic_items']], [self.s.id])
        self.assertEqual([i['question_id'] for i in data['explanation_items']], [self.q.id])

    def test_reviewer_decides_own_subject_but_not_others(self):
        self.assertEqual(self.client.post(f'/api/review/topic/{self.s.id}/', {'action': 'accept'},
                                          format='json').status_code, 200)
        self.q.refresh_from_db()
        self.assertEqual(self.q.topic, self.topic)
        self.assertEqual(self.client.post(f'/api/review/explanation/{self.q.id}/', {'action': 'approve'},
                                          format='json').status_code, 200)
        self.assertEqual(self.client.post(f'/api/review/explanation/{self.mq.id}/', {'action': 'approve'},
                                          format='json').status_code, 404)
        self.mq.refresh_from_db()
        self.assertEqual(self.mq.explanation, '')

    def test_non_reviewer_is_refused(self):
        other, _ = make_user(username='pupil')
        self.client.force_authenticate(user=other)
        self.assertEqual(self.client.get('/api/review/').status_code, 403)

    def test_remove(self):
        call_command('intel_reviewer', 'remove', 'ustoz', 'Tarix', stdout=StringIO())
        self.assertEqual(self.client.get('/api/review/').status_code, 403)
