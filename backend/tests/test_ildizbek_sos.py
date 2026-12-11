"""Ildizbek explains community SOS questions without leaking the answer key mid-test."""
from datetime import timedelta
from io import StringIO
from unittest import mock

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from learning.models import CommunityPost, CommunityPostReport
from panel.models import FeatureFlag
from tutor import sos

from .factories import make_question, make_subject, make_user

ASK = 'core.ai_client.ask_groq'
REPLY = "A to'g'ri: Temur 1336-yilda tug'ilgan."


class SosBase(TestCase):
    def setUp(self):
        cache.clear()
        FeatureFlag.ensure_all_defaults_exist()
        self.set_flag(enabled=True, admin_only=False)
        self.subject = make_subject()
        self.question = make_question(subject=self.subject, body="Temur qachon tug'ilgan?",
                                      correct='1336', wrong='1405')
        self.author, _ = make_user('sos_author')
        self.voter, _ = make_user('sos_voter')
        self.other, _ = make_user('sos_other')
        c = APIClient()
        c.force_authenticate(self.author)
        res = c.post('/api/learning/feed/sos/', {'question_id': self.question.id, 'source': 'test'}, format='json')
        self.post = CommunityPost.objects.get(pk=res.json()['post']['id'])
        self.age(minutes=20)
        self.client_for(self.voter).post(f'/api/learning/feed/{self.post.id}/vote-poll/',
                                         {'selected_option': 'B'}, format='json')

    def set_flag(self, enabled, admin_only):
        FeatureFlag.objects.filter(key=sos.FLAG).update(is_enabled=enabled, admin_only=admin_only)
        cache.clear()

    def age(self, minutes):
        CommunityPost.objects.filter(pk=self.post.pk).update(created_at=timezone.now() - timedelta(minutes=minutes))

    def client_for(self, user):
        c = APIClient()
        c.force_authenticate(user)
        return c

    def answered(self):
        with mock.patch(ASK, return_value=REPLY):
            sos.answer(self.post.pk)
        self.post.refresh_from_db()


class ManualSosTests(SosBase):
    def test_manual_sos_is_never_explained(self):
        poll = dict(self.post.poll_data)
        poll.pop('source_question_id')
        CommunityPost.objects.filter(pk=self.post.pk).update(poll_data=poll)
        self.post.refresh_from_db()
        self.assertFalse(sos.eligible(self.post))


class VisibilityTests(SosBase):
    def test_voter_sees_explanation_others_see_lock(self):
        self.answered()
        self.assertEqual(self.post.public_poll_data(self.voter)['ai_explanation']['text'], REPLY)
        self.assertEqual(self.post.public_poll_data(self.other)['ai_explanation'], {'locked': True})
        # raw feedback votes never leave the server
        self.assertNotIn('votes', self.post.public_poll_data(self.voter)['ai_explanation'])

    def test_author_waits_for_reveal_time(self):
        self.answered()
        self.assertEqual(self.post.public_poll_data(self.author)['ai_explanation'], {'locked': True})
        self.post.poll_data['author_reveal_at'] = (timezone.now() - timedelta(minutes=1)).isoformat()
        self.post.save(update_fields=['poll_data'])
        self.assertEqual(self.post.public_poll_data(self.author)['ai_explanation']['text'], REPLY)

    def test_voter_without_explanation_can_ask(self):
        self.post.refresh_from_db()
        self.assertEqual(self.post.public_poll_data(self.voter)['ai_explanation'], {'missing': True})
        self.assertNotIn('ai_explanation', self.post.public_poll_data(self.other))

    def test_flag_off_hides_it_everywhere(self):
        self.answered()
        self.set_flag(enabled=False, admin_only=False)
        self.assertNotIn('ai_explanation', self.post.public_poll_data(self.voter))

    def test_vote_response_carries_explanation(self):
        self.answered()
        res = self.client_for(self.other).post(f'/api/learning/feed/{self.post.id}/vote-poll/',
                                               {'selected_option': 'A'}, format='json')
        self.assertEqual(res.json()['ai_explanation']['text'], REPLY)


class AnswerTests(SosBase):
    def test_written_once(self):
        with mock.patch(ASK, return_value=REPLY) as ask:
            sos.answer(self.post.pk)
            sos.answer(self.post.pk)
        self.assertEqual(ask.call_count, 1)
        prompt = str(ask.call_args.args[0])
        self.assertIn("Temur qachon tug'ilgan?", prompt)
        self.assertNotIn('sos_author', prompt)  # nothing personal in a public answer
        self.assertIn("QO'SHMA", ask.call_args.args[0][0]['content'])  # no facts beyond the question and official note
        self.assertEqual(ask.call_args.kwargs['temperature'], 0.1)

    def test_llm_failure_writes_nothing(self):
        with mock.patch(ASK, return_value=None), self.assertRaises(sos.SosError):
            sos.answer(self.post.pk)
        self.post.refresh_from_db()
        self.assertNotIn('ai_explanation', self.post.poll_data)

    def test_reported_or_hidden_posts_are_skipped(self):
        CommunityPostReport.objects.create(post=self.post, reporter=self.other, reason='spam')
        with mock.patch(ASK, return_value=REPLY) as ask, self.assertRaises(sos.SosError):
            sos.answer(self.post.pk)
        ask.assert_not_called()

    @override_settings(ILDIZBEK_SOS_DAILY=0)
    def test_daily_limit(self):
        with mock.patch(ASK, return_value=REPLY), self.assertRaises(sos.SosLimit):
            sos.answer(self.post.pk)


class QueueTests(SosBase):
    def run_queue(self, *args):
        out = StringIO()
        with mock.patch(ASK, return_value=REPLY):
            call_command('answer_sos_questions', *args, stdout=out)
        self.post.refresh_from_db()
        return out.getvalue()

    def test_answers_after_15_minutes(self):
        self.run_queue()
        self.assertEqual(self.post.poll_data['ai_explanation']['text'], REPLY)

    def test_young_posts_wait(self):
        self.age(minutes=5)
        self.run_queue()
        self.assertNotIn('ai_explanation', self.post.poll_data)

    def test_beta_flag_does_not_run_queue_without_force(self):
        self.set_flag(enabled=False, admin_only=True)
        self.run_queue()
        self.assertNotIn('ai_explanation', self.post.poll_data)
        self.run_queue('--force')
        self.assertIn('ai_explanation', self.post.poll_data)


class ApiTests(SosBase):
    def url(self, tail=''):
        return f'/api/tutor/sos/{self.post.id}/{tail}'

    def test_voter_asks_and_rates(self):
        c = self.client_for(self.voter)
        with mock.patch(ASK, return_value=REPLY):
            res = c.post(self.url())
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()['ai_explanation']['text'], REPLY)
        res = c.post(self.url('feedback/'), {'helpful': True}, format='json')
        self.assertEqual((res.json()['ai_explanation']['helpful'], res.json()['ai_explanation']['user_feedback']),
                         (1, True))
        c.post(self.url('feedback/'), {'helpful': False}, format='json')  # changes, not adds
        self.post.refresh_from_db()
        self.assertEqual(self.post.public_poll_data(self.voter)['ai_explanation']['not_helpful'], 1)
        self.assertEqual(self.post.public_poll_data(self.voter)['ai_explanation']['helpful'], 0)

    def test_non_voter_cannot_ask(self):
        with mock.patch(ASK, return_value=REPLY) as ask:
            res = self.client_for(self.other).post(self.url())
        self.assertEqual(res.status_code, 403)
        ask.assert_not_called()

    def test_flag_off(self):
        self.set_flag(enabled=False, admin_only=False)
        self.assertEqual(self.client_for(self.voter).post(self.url()).status_code, 403)
