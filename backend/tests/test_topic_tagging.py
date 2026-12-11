"""Topic list seeding, AI topic suggestions (propose-only) and panel review."""
from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase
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


class AutotagTests(TestCase):
    """Owner-approved no-review path: apply only when two runs (different list orders) agree."""

    def setUp(self):
        self.subject = make_subject('Tarix', 'tarix')
        self.topics = [make_topic(self.subject, f'Mavzu {i}') for i in range(5)]
        self.q = make_question(subject=self.subject, body='Savol')

    def ask_for(self, topic):
        """Fake AI that always means `topic`, whatever order the list is in."""
        def ask(messages, **kw):
            listing = messages[1]['content']
            for line in listing.splitlines():
                if line.endswith(topic.title):
                    return {'topic': int(line.split('.')[0])}
            return {}
        return ask

    def test_trial_saves_nothing(self):
        rows = topic_suggest.autotag(self.subject, 5, ask=self.ask_for(self.topics[2]), pace=0)
        self.assertEqual([(r[1], r[2], r[3]) for r in rows], [(self.topics[2], self.topics[2], False)])
        self.q.refresh_from_db()
        self.assertIsNone(self.q.topic)
        self.assertFalse(TopicSuggestion.objects.exists())

    def test_agreement_applies_and_is_marked_auto(self):
        topic_suggest.autotag(self.subject, 5, apply=True, ask=self.ask_for(self.topics[3]), pace=0)
        self.q.refresh_from_db()
        self.assertEqual(self.q.topic, self.topics[3])
        s = TopicSuggestion.objects.get()
        self.assertTrue(s.model_name.startswith(topic_suggest.AUTO_PREFIX))
        self.assertEqual((s.status, s.reviewed_by), ('accepted', None))

    def test_second_run_sees_shuffled_list_and_disagreement_is_not_applied(self):
        prompts, wanted = [], iter([self.topics[0], self.topics[1]])

        def ask(messages, **kw):
            prompts.append(messages[1]['content'])
            return self.ask_for(next(wanted))(messages)
        rows = topic_suggest.autotag(self.subject, 5, apply=True, ask=ask, pace=0)
        self.assertNotEqual(prompts[0].split('Test')[0], prompts[1].split('Test')[0])  # list order differs
        self.assertEqual((rows[0][1], rows[0][2], rows[0][3]), (self.topics[0], self.topics[1], False))
        self.q.refresh_from_db()
        self.assertIsNone(self.q.topic)

    def test_revert_undoes_only_unchanged_auto_tags(self):
        other = make_question(subject=self.subject, body='Ikkinchi')
        topic_suggest.autotag(self.subject, 5, apply=True, ask=self.ask_for(self.topics[1]), pace=0)
        Question.objects.filter(pk=other.pk).update(topic=self.topics[4])  # changed by a teacher since
        self.assertEqual(topic_suggest.revert_autotags(self.subject), 1)
        self.q.refresh_from_db()
        other.refresh_from_db()
        self.assertEqual((self.q.topic, other.topic), (None, self.topics[4]))
        self.assertFalse(TopicSuggestion.objects.exists())

    def test_command_trial_output(self):
        out = StringIO()
        with mock.patch('intelligence.topic_suggest.suggest_for', return_value=self.topics[0]), \
                mock.patch('intelligence.topic_suggest.time.sleep'):
            call_command('intel_autotag_topics', '--subject', 'Tarix', '--limit', '5', stdout=out)
        self.assertIn('  1. AGREE   | q', out.getvalue())
        self.assertIn('1 questions, 1 agreed, would apply (trial, add --apply): 1', out.getvalue())


class TaxonomyFilesTests(SimpleTestCase):
    def test_every_list_is_valid(self):
        import json
        from pathlib import Path
        files = sorted(Path(__file__).resolve().parents[1].joinpath('intelligence', 'data').glob('taxonomy_*.json'))
        self.assertEqual(len(files), 6)
        for f in files:
            data = json.loads(f.read_text(encoding='utf-8'))
            keys = [t['key'] for t in data['topics']]
            titles = [t['title'] for t in data['topics']]
            self.assertEqual(len(keys), len(set(keys)), f.name)
            self.assertEqual(len(titles), len(set(titles)), f.name)
            self.assertTrue(all(len(f"{data['version']}-{k}") <= 30 for k in keys), f.name)


class AutotagQuotaTests(TestCase):
    def setUp(self):
        self.subject = make_subject('Tarix', 'tarix')
        make_topic(self.subject, 'Mavzu A')
        for i in range(6):
            make_question(subject=self.subject, body=f'S{i}')

    def test_stops_after_three_questions_with_no_answer(self):
        ask = mock.Mock(return_value={})
        rows = topic_suggest.autotag(self.subject, 6, ask=ask, pace=0)
        self.assertEqual(len(rows), 3)
        self.assertEqual(ask.call_count, 6)

    def test_uses_dedicated_tagging_model_when_configured(self):
        q = topic_suggest.candidates(self.subject).first()
        with self.settings(GROQ_TAGGING_MODEL='tagging-model'), \
                mock.patch('core.ai_client.ask_groq_json', return_value={'topic': 1}) as ask_json:
            topic_suggest.suggest_for(q, topic_suggest.topics_for(self.subject))
        self.assertEqual(ask_json.call_args.kwargs['model'], 'tagging-model')
        with self.settings(GROQ_TAGGING_MODEL=''):
            self.assertNotEqual(topic_suggest._model_label(), 'tagging-model')


class UmbrellaRetagTests(TestCase):
    """Questions on the old coarse Tarix topic get re-tagged; revert restores that topic."""

    def setUp(self):
        self.subject = make_subject('Tarix', 'tarix')
        self.umbrella = make_topic(self.subject, "O'zbekiston tarixi (IV-XV asrlar)")
        self.temur = make_topic(self.subject, 'Amir Temur davlati')
        self.q = make_question(subject=self.subject, topic=self.umbrella, body='Temur savoli')
        self.blank = make_question(subject=self.subject, body='<p> </p>')

    def test_umbrella_never_offered_and_its_questions_are_candidates(self):
        self.assertEqual(topic_suggest.topics_for(self.subject), [self.temur])
        self.assertIn(self.q, topic_suggest.candidates(self.subject))

    def test_retag_then_revert_restores_umbrella_and_blank_is_skipped(self):
        ask = mock.Mock(return_value={'topic': 1})
        rows = topic_suggest.autotag(self.subject, 5, apply=True, ask=ask, pace=0)
        self.assertEqual([r[0] for r in rows], [self.q])  # blank question not sent to AI
        self.q.refresh_from_db()
        self.assertEqual(self.q.topic, self.temur)
        topic_suggest.revert_autotags(self.subject)
        self.q.refresh_from_db()
        self.assertEqual(self.q.topic, self.umbrella)


class CefrSkillTaggingTests(TestCase):
    def test_section_skill_maps_to_topic_and_reverts(self):
        from tests_app.models import ExamSection, TestSet
        subject = make_subject('Ingliz tili', 'ingliz-tili')
        call_command('intel_seed_topics', 'intelligence/data/taxonomy_ingliz_tili.json', stdout=StringIO())
        test_set = TestSet.objects.create(title='CEFR', subject=subject)
        section = ExamSection.objects.create(test_set=test_set, skill='reading', title='Part 1')
        q = make_question(subject=subject, body='Read and choose')
        Question.objects.filter(pk=q.pk).update(section=section)

        out = StringIO()
        call_command('intel_tag_cefr_skills', stdout=out)
        self.assertIn('would apply (trial, add --apply): 1', out.getvalue())
        q.refresh_from_db()
        self.assertIsNone(q.topic)

        call_command('intel_tag_cefr_skills', '--apply', stdout=StringIO())
        q.refresh_from_db()
        self.assertEqual(q.topic.title, "Reading (o'qib tushunish)")
        self.assertEqual(topic_suggest.revert_autotags(subject), 1)


class ModelRotationTests(TestCase):
    def test_moves_to_next_model_when_first_stops_answering(self):
        subject = make_subject('Tarix', 'tarix')
        topic = make_topic(subject, 'Mavzu A')
        for i in range(6):
            make_question(subject=subject, body=f'R{i} savol matni')
        used = []

        def fake_json(messages, model=None, **kw):
            used.append(model)
            return {} if model == 'm1' else {'topic': 1}
        with self.settings(GROQ_TAGGING_MODEL='m1, m2'), \
                mock.patch('core.ai_client.ask_groq_json', side_effect=fake_json):
            rows = topic_suggest.autotag(subject, 6, apply=True, pace=0)
        self.assertEqual(used[:6], ['m1'] * 6)
        self.assertEqual(set(used[6:]), {'m2'})
        self.assertEqual(sum(r[3] for r in rows), 3)
        self.assertTrue(TopicSuggestion.objects.filter(model_name='auto:m2').exists())
        self.assertEqual(Question.objects.filter(topic=topic).count(), 3)


class NightlyTests(TestCase):
    def test_tags_and_rebuilds(self):
        subject = make_subject('Tarix', 'tarix')
        topic = make_topic(subject, 'Mavzu A')
        make_question(subject=subject, body='Tungi savol matni')
        out = StringIO()
        with mock.patch('intelligence.topic_suggest.suggest_for', return_value=topic), \
                mock.patch('intelligence.topic_suggest.time.sleep'):
            call_command('intel_nightly', '--subjects', 'Tarix, Yo\'q fan', '--limit', '5', stdout=out)
        self.assertIn('Tarix [', out.getvalue())
        self.assertIn('1 applied', out.getvalue())
        self.assertIn("Yo'q fan: no such subject", out.getvalue())


class IntelligenceStatsTests(TestCase):
    def test_superadmin_gets_all_sections_students_refused(self):
        admin, _ = make_user(username='boss', role='superadmin')
        student, _ = make_user(username='pupil')
        client = APIClient()
        client.force_authenticate(user=student)
        self.assertEqual(client.get('/api/panel/intelligence/stats/').status_code, 403)
        client.force_authenticate(user=admin)
        data = client.get('/api/panel/intelligence/stats/').json()
        for key in ('twin', 'recommendations', 'learning_gain', 'revision', 'experiments', 'tagging', 'models'):
            self.assertIn(key, data)


class TaggingQuotaIsolationTests(TestCase):
    """Nightly tagging must not spend the daily quota of models learners fall back to (AI-01)."""

    def test_learner_models_are_skipped_when_others_exist(self):
        from intelligence import topic_suggest
        with self.settings(GROQ_TAGGING_MODEL='qwen/qwen3.8-27b,openai/gpt-oss-20b', GROQ_MODEL='openai/gpt-oss-120b',
                           GROQ_FALLBACK_MODELS=['qwen/qwen3.8-27b', 'openai/gpt-oss-120b']):
            self.assertEqual(topic_suggest._models(), ['openai/gpt-oss-20b'])

    def test_all_shared_keeps_list(self):
        from intelligence import topic_suggest
        with self.settings(GROQ_TAGGING_MODEL='openai/gpt-oss-120b', GROQ_MODEL='openai/gpt-oss-120b',
                           GROQ_FALLBACK_MODELS=['openai/gpt-oss-120b']):
            self.assertEqual(topic_suggest._models(), ['openai/gpt-oss-120b'])
