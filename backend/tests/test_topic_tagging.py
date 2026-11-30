"""Topic list seeding, AI topic suggestions (propose-only) and panel review."""
from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from rest_framework.test import APIClient

from intelligence import topic_suggest
from intelligence.models import TopicSuggestion
from learning.models import Topic
from tests_app.models import Question

from .factories import make_question, make_subject, make_test_set, make_topic, make_user

TAXONOMY = 'intelligence/data/taxonomy_tarix.json'


class SeedTopicsTests(TestCase):
    def setUp(self):
        self.subject = make_subject('Tarix', 'tarix')
        make_topic(self.subject, 'Ibtidoiy jamoa va tosh-bronza davri')
        make_topic(self.subject, 'Antik davlatlar va Qadimgi Rim')

    def _seed(self, *args):
        out = StringIO()
        call_command('intel_seed_topics', TAXONOMY, *args, stdout=out)
        return out.getvalue()

    def test_creates_24_reuses_2_and_is_idempotent(self):
        self.assertIn('created 24, reused 2', self._seed())
        self.assertEqual(Topic.objects.filter(subject=self.subject).count(), 26)
        self.assertIn('created 0, reused 2, already present 24', self._seed())
        self.assertEqual(Topic.objects.filter(subject=self.subject).count(), 26)

    def test_dry_run_saves_nothing(self):
        self._seed('--dry-run')
        self.assertEqual(Topic.objects.filter(subject=self.subject).count(), 2)

    def test_missing_reuse_topic_fails(self):
        Topic.objects.filter(title='Antik davlatlar va Qadimgi Rim').delete()
        with self.assertRaises(CommandError):
            self._seed()
        self.assertEqual(Topic.objects.filter(subject=self.subject).count(), 1)  # rolled back


class SuggestTests(TestCase):
    def setUp(self):
        self.subject = make_subject('Tarix', 'tarix')
        self.t1 = make_topic(self.subject, 'Amir Temur davlati')
        self.t2 = make_topic(self.subject, 'Qadimgi Sharq')
        self.q = make_question(subject=self.subject, body='Amir Temur qachon tug\'ilgan?')
        make_test_set(subject=self.subject, questions=[self.q], title='7-sinf DMT — 8-qism')

    def test_valid_number_creates_pending_suggestion_without_touching_question(self):
        ask = mock.Mock(return_value={'topic': 1})
        self.assertEqual(topic_suggest.generate(self.subject, 5, ask=ask, pace=0), (1, 0))
        s = TopicSuggestion.objects.get()
        self.assertEqual((s.suggested_topic, s.status), (self.t1, 'pending'))
        self.q.refresh_from_db()
        self.assertIsNone(self.q.topic)
        prompt = ask.call_args[0][0][1]['content']
        self.assertIn('1. Amir Temur davlati', prompt)
        self.assertIn('7-sinf DMT — 8-qism', prompt)

    def test_requests_are_paced_for_the_rate_limit(self):
        for i in range(3):
            make_question(subject=self.subject, body=f'P{i}')
        sleep = mock.Mock()
        topic_suggest.generate(self.subject, 4, ask=mock.Mock(return_value={'topic': 2}), sleep=sleep)
        self.assertEqual(sleep.call_args_list, [mock.call(topic_suggest.PACE_SECONDS)] * 3)

    def test_invalid_or_unsure_answers_are_dropped(self):
        for reply in ({'topic': None}, {'topic': 9}, {'topic': True}, {}, 'x'):
            self.assertIsNone(topic_suggest.suggest_for(self.q, [self.t1, self.t2], ask=lambda *a, **k: reply))

    def test_stops_after_consecutive_failures_and_skips_ai_graded_and_tagged(self):
        written = make_question(subject=self.subject, body='W')
        written.question_type = 'open_written'
        written.save()
        make_question(subject=self.subject, topic=self.t2, body='tagged')
        for i in range(5):
            make_question(subject=self.subject, body=f'Q{i}')
        ask = mock.Mock(return_value={})
        self.assertEqual(topic_suggest.generate(self.subject, 10, ask=ask, max_failures=3, pace=0), (0, 3))
        self.assertNotIn(written, topic_suggest.candidates(self.subject))
        self.assertEqual(topic_suggest.candidates(self.subject).count(), 6)


class PanelReviewTests(TestCase):
    def setUp(self):
        self.subject = make_subject('Tarix', 'tarix')
        self.t1 = make_topic(self.subject, 'Amir Temur davlati')
        self.t2 = make_topic(self.subject, 'Qadimgi Sharq')
        self.q = make_question(subject=self.subject, body='Savol')
        self.s = TopicSuggestion.objects.create(question=self.q, suggested_topic=self.t1)
        self.admin, _ = make_user(username='boss', role='superadmin')
        self.client = APIClient()
        self.client.force_authenticate(user=self.admin)

    def _review(self, **data):
        return self.client.post(f'/api/panel/topic-suggestions/{self.s.id}/', data, format='json')

    def test_list_shows_subject_progress_and_pending(self):
        data = self.client.get(f'/api/panel/topic-suggestions/?subject_id={self.subject.id}').json()
        self.assertEqual([i['question_id'] for i in data['items']], [self.q.id])
        self.assertEqual(len(data['topics']), 2)
        row = next(r for r in data['subjects'] if r['id'] == self.subject.id)
        self.assertEqual((row['untagged'], row['pending']), (1, 1))

    def test_accept_with_override_sets_topic(self):
        self.assertEqual(self._review(action='accept', topic_id=self.t2.id).status_code, 200)
        self.q.refresh_from_db()
        self.s.refresh_from_db()
        self.assertEqual((self.q.topic, self.s.status, self.s.final_topic, self.s.reviewed_by),
                         (self.t2, 'accepted', self.t2, self.admin))
        self.assertEqual(self._review(action='reject').status_code, 400)  # already reviewed

    def test_reject_leaves_question_untagged_and_not_reproposed(self):
        self._review(action='reject')
        self.q.refresh_from_db()
        self.assertIsNone(self.q.topic)
        self.assertNotIn(self.q, topic_suggest.candidates(self.subject))

    def test_topic_from_another_subject_is_refused(self):
        other = make_topic(make_subject('Matematika', 'matematika'), 'Algebra')
        self.assertEqual(self._review(action='accept', topic_id=other.id).status_code, 400)
        self.q.refresh_from_db()
        self.assertIsNone(self.q.topic)

    def test_accept_never_overwrites_existing_topic(self):
        Question.objects.filter(pk=self.q.pk).update(topic=self.t2)
        self._review(action='accept')
        self.q.refresh_from_db()
        self.assertEqual(self.q.topic, self.t2)

    def test_students_are_refused(self):
        student, _ = make_user(username='pupil')
        client = APIClient()
        client.force_authenticate(user=student)
        self.assertEqual(client.get('/api/panel/topic-suggestions/').status_code, 403)
        self.assertEqual(client.post(f'/api/panel/topic-suggestions/{self.s.id}/', {'action': 'accept'},
                                     format='json').status_code, 403)

    def test_generate_requires_topics(self):
        empty = make_subject('Rus tili', 'rus-tili')
        r = self.client.post('/api/panel/topic-suggestions/generate/', {'subject_id': empty.id}, format='json')
        self.assertEqual(r.status_code, 400)
