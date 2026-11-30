"""AI qoralama izohlar: qoralama o'quvchiga ko'rinmaydi, faqat panelda tasdiqlangach izohga aylanadi."""
from io import StringIO
from unittest import mock

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase

from tests_app import explanation_drafts as drafts
from tests_app.models import Question
from tests.factories import make_question, make_subject, make_user
from tests.test_audit_loop_battle_stress import auth

GOOD = "Amir Temur 1336-yilda Keshda tug'ilgan. Shu sababli to'g'ri javob — 1336-yil, Kesh shahri."


class ExplanationDraftTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        subject = make_subject()
        self.q1 = make_question(subject=subject, body='Amir Temur qachon tug\'ilgan?', correct='1336')
        self.q2 = make_question(subject=subject, body='Ikkinchi savol', correct='A')
        self.done = make_question(subject=subject, body='Izohi bor', correct='B')
        Question.objects.filter(pk=self.done.pk).update(explanation='Bor izoh')
        self.admin, _ = make_user('drafts_admin', role='superadmin')

    def test_generate_writes_pending_drafts_only_for_questions_without_explanation(self):
        written, skipped = drafts.generate(10, ask=lambda *a, **k: GOOD)
        self.assertEqual((written, skipped), (2, 0))
        self.q1.refresh_from_db()
        self.assertEqual((self.q1.explanation, self.q1.explanation_draft_status), ('', drafts.PENDING))
        self.assertEqual(self.q1.explanation_draft, GOOD)
        self.done.refresh_from_db()
        self.assertEqual(self.done.explanation_draft_status, '')
        # Ikkinchi yurish: qoralamasi borlar qayta yozilmaydi.
        self.assertEqual(drafts.generate(10, ask=lambda *a, **k: GOOD), (0, 0))

    def test_bad_ai_output_is_skipped_and_stops_when_ai_is_down(self):
        self.assertIsNone(drafts.clean_draft('juda qisqa'))
        self.assertIsNone(drafts.clean_draft('Бу кирилл ' * 10))
        self.assertEqual(drafts.generate(10, ask=lambda *a, **k: None, max_failures=1), (0, 1))
        self.assertFalse(Question.objects.filter(explanation_draft_status=drafts.PENDING).exists())

    def test_panel_review_approve_with_edit_and_reject(self):
        drafts.generate(10, ask=lambda *a, **k: GOOD)
        student, _ = make_user('drafts_student')
        auth(self.client, student)
        self.assertEqual(self.client.get('/api/panel/explanation-drafts/').status_code, 403)

        auth(self.client, self.admin)
        data = self.client.get('/api/panel/explanation-drafts/').json()
        self.assertEqual(data['pending'], 2)
        self.assertEqual({i['question_id'] for i in data['items']}, {self.q1.id, self.q2.id})

        url = f'/api/panel/explanation-drafts/{self.q1.id}/'
        res = self.client.post(url, {'action': 'approve', 'text': 'Tahrirlangan izoh.'}, content_type='application/json')
        self.assertEqual(res.json(), {'ok': True})
        self.q1.refresh_from_db()
        self.assertEqual((self.q1.explanation, self.q1.explanation_draft_status), ('Tahrirlangan izoh.', ''))

        self.client.post(f'/api/panel/explanation-drafts/{self.q2.id}/', {'action': 'reject'},
                         content_type='application/json')
        self.q2.refresh_from_db()
        self.assertEqual(self.q2.explanation_draft_status, drafts.REJECTED)
        self.assertEqual(drafts.generate(10, ask=lambda *a, **k: GOOD), (0, 0))  # rad etilgani qaytmaydi
        self.assertEqual(self.client.post(url, {'action': 'approve'}, content_type='application/json').status_code, 404)

    def test_command_uses_the_ai_client(self):
        out = StringIO()
        with mock.patch('core.ai_client.ask_groq', return_value=GOOD):
            call_command('draft_explanations', '--limit', '1', stdout=out)
        self.assertIn('Qoralama yozildi: 1', out.getvalue())

    def test_live_revision_explanation_lands_in_the_panel_queue_once(self):
        from tests_app.models import RevisionItem
        student, _ = make_user('drafts_rev_student')
        auth(self.client, student)
        item = RevisionItem.objects.create(profile=student.profile, question=self.q1)
        wrong = self.q1.choices.filter(is_correct=False).first()
        url = f'/api/tests/revision/{item.id}/check/'
        with mock.patch('tests_app.api.ask_groq', return_value=GOOD) as ask:
            res = self.client.post(url, {'choice_id': wrong.id}, content_type='application/json')
            self.assertEqual(res.json()['explanation'], GOOD)
            self.q1.refresh_from_db()
            self.assertEqual((self.q1.explanation, self.q1.explanation_draft, self.q1.explanation_draft_status),
                             ('', GOOD, drafts.PENDING))
            cache.clear()  # kesh tugagandan keyin ham qoralama ishlatiladi, AI qayta chaqirilmaydi
            res = self.client.post(url, {'choice_id': wrong.id}, content_type='application/json')
            self.assertEqual(res.json()['explanation'], GOOD)
            self.assertEqual(ask.call_count, 1)
