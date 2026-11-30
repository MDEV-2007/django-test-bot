"""Ochiq mavzu sahifalari API: loginsiz ishlaydi, faqat mashq savollari chiqadi — jonli mock va
arxiv savollari (javob kaliti bilan) hech qachon oshkor bo'lmaydi."""
from django.core.cache import cache
from django.test import TestCase

from core.models import TopicCheatSheet
from tests_app.models import Question
from tests.factories import make_question, make_subject, make_topic
from tests.test_audit_loop_battle_stress import make_live_mock


class PublicTopicTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        subject = make_subject()
        self.topic = make_topic(subject=subject, title='Temuriylar davlati')
        self.practice = [make_question(subject=subject, topic=self.topic, body=f'mashq {i}') for i in range(6)]
        self.secret = make_question(subject=subject, topic=self.topic, body='MOCK SIRI', correct='SIRLI_JAVOB')
        make_live_mock(subject, [self.secret])
        archived = make_question(subject=subject, topic=self.topic, body='ARXIV')
        Question.objects.filter(pk=archived.pk).update(is_archived=True)
        make_topic(subject=subject, title='Kam savolli')  # < 5 savol — chiqmaydi

    def test_topic_list_is_public_and_skips_thin_topics(self):
        res = self.client.get('/api/public/topics/')
        self.assertEqual(res.status_code, 200)
        self.assertEqual([(t['slug'], t['question_count']) for t in res.json()['topics']],
                         [(self.topic.slug, 6)])

    def test_topic_page_shows_practice_questions_only(self):
        TopicCheatSheet.objects.create(topic=self.topic, core_pills=[{'term': '1370', 'definition': 'Balx'}])
        data = self.client.get(f'/api/public/topics/{self.topic.slug}/').json()
        bodies = [q['body'] for q in data['questions']]
        self.assertEqual(len(bodies), 6)
        self.assertNotIn('MOCK SIRI', ' '.join(bodies))
        self.assertNotIn('ARXIV', ' '.join(bodies))
        self.assertNotIn('SIRLI_JAVOB', str(data))
        self.assertEqual(data['facts'], [{'term': '1370', 'definition': 'Balx'}])
        self.assertTrue(all(q['correct'] for q in data['questions']))

    def test_unknown_or_thin_topic_is_404(self):
        self.assertEqual(self.client.get('/api/public/topics/yoq-mavzu/').status_code, 404)
        self.assertEqual(self.client.get('/api/public/topics/kam-savolli/').status_code, 404)

    def test_slug_with_parentheses_works(self):
        from learning.models import Topic
        topic = Topic.objects.create(title="O'zbekiston tarixi (IV-XV)", slug='ozbekiston-tarixi-(iv-xv)',
                                     subject=self.topic.subject)
        for i in range(5):
            make_question(subject=self.topic.subject, topic=topic, body=f'qavs {i}')
        self.assertEqual(self.client.get('/api/public/topics/ozbekiston-tarixi-(iv-xv)/').status_code, 200)

    def test_internal_http_fetch_needs_the_forwarded_proto_header(self):
        """Next server ichkaridan http://web:8000 ga uradi. Prodda SECURE_SSL_REDIRECT bor: sarlavhasiz
        so'rov https://web:8000 ga yo'naltirilib yiqiladi (2026-11-30 deployda /mavzular bo'sh chiqdi)."""
        from django.test import override_settings
        with override_settings(SECURE_SSL_REDIRECT=True,
                               SECURE_PROXY_SSL_HEADER=('HTTP_X_FORWARDED_PROTO', 'https')):
            self.assertEqual(self.client.get('/api/public/topics/').status_code, 301)
            ok = self.client.get('/api/public/topics/', HTTP_X_FORWARDED_PROTO='https')
            self.assertEqual(ok.status_code, 200)


class PublicSubjectTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.math = make_subject(name='Matematika', slug='matematika')
        self.bio = make_subject(name='Biologiya', slug='biologiya')
        for i in range(6):
            make_question(subject=self.math, body=f'math {i}')
        for i in range(2):
            make_question(subject=self.bio, body=f'bio {i}')  # < 5 — chiqmaydi
        secret = make_question(subject=self.math, body='MOCK MATH', correct='SIRLI')
        make_live_mock(self.math, [secret])
        explained = make_question(subject=self.math, body='izohli')
        Question.objects.filter(pk=explained.pk).update(explanation='Chunki 2+2=4')

    def test_subjects_list_only_subjects_with_enough_public_questions(self):
        data = self.client.get('/api/public/subjects/').json()['subjects']
        self.assertEqual([(s['slug'], s['question_count']) for s in data], [('matematika', 7)])

    def test_subject_page_puts_explained_questions_first_and_hides_mocks(self):
        data = self.client.get('/api/public/subjects/matematika/').json()
        self.assertEqual(data['name'], 'Matematika')
        self.assertEqual(data['questions'][0]['explanation'], 'Chunki 2+2=4')
        self.assertNotIn('MOCK MATH', str(data))
        self.assertNotIn('SIRLI', str(data))
        self.assertEqual(self.client.get('/api/public/subjects/biologiya/').status_code, 404)


class PublicTestSetTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        from tests.factories import make_test_set
        from tests_app.models import TestSet
        subject = make_subject(name='Ona tili', slug='ona-tili')
        qs = [make_question(subject=subject, body=f'ona {i}') for i in range(6)]
        self.free = make_test_set(subject=subject, questions=qs, title="Ona tili — Milliy sertifikat namunaviy mock")
        TestSet.objects.filter(pk=self.free.pk).update(is_published=True, is_premium=False)
        premium = make_test_set(subject=subject, questions=qs, title='Premium mock')
        TestSet.objects.filter(pk=premium.pk).update(is_published=True, is_premium=True)
        draft = make_test_set(subject=subject, questions=[make_question(subject=subject, body=f'q{i}') for i in range(6)],
                              title='Qoralama')
        TestSet.objects.filter(pk=draft.pk).update(is_published=False, is_premium=False)
        self.premium_id = premium.pk

    def test_only_free_published_sets_are_listed(self):
        data = self.client.get('/api/public/testsets/').json()['testsets']
        self.assertEqual([t['title'] for t in data], ["Ona tili — Milliy sertifikat namunaviy mock"])
        self.assertTrue(data[0]['slug'].startswith(f'{self.free.pk}-ona-tili'))

    def test_detail_by_id_prefix_and_premium_is_404(self):
        data = self.client.get(f'/api/public/testsets/{self.free.pk}-anything/').json()
        self.assertEqual(data['question_count'], 6)
        self.assertEqual(len(data['questions']), 6)
        self.assertEqual(self.client.get(f'/api/public/testsets/{self.premium_id}-x/').status_code, 404)
        self.assertEqual(self.client.get('/api/public/testsets/abc/').status_code, 404)

    def test_slug_keeps_number_ranges_and_cuts_at_word_boundary(self):
        from types import SimpleNamespace
        from learning.public_api import _testset_slug
        self.assertEqual(_testset_slug(SimpleNamespace(id=7, title='Jahon tarixi (14–21-mavzular)')),
                         '7-jahon-tarixi-14-21-mavzular')
        long = _testset_slug(SimpleNamespace(id=1, title='Ozbekiston tarixi ' * 10))
        self.assertLessEqual(len(long), 82)
        self.assertTrue(long.endswith('-tarixi') or long.endswith('-ozbekiston'), long)
