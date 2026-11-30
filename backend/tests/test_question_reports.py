"""Savol xatosi xabarlari va savol ishonchi (manba, kim tekshirgan)."""
from django.core.cache import cache
from django.test import TestCase

from tests_app.models import Question, QuestionReport
from tests.factories import make_question, make_subject, make_user
from tests.test_audit_loop_battle_stress import auth


class QuestionReportTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.question = make_question(subject=make_subject(), body='Amir Temur qachon tug\'ilgan?')
        self.student, self.profile = make_user('report_student')
        self.admin, _ = make_user('report_admin', role='superadmin')

    def _report(self, reason='wrong_answer', message='Javob 1336 bo\'lishi kerak', qid=None):
        auth(self.client, self.student)
        return self.client.post(f'/api/tests/questions/{qid or self.question.id}/report/',
                                {'reason': reason, 'message': message}, content_type='application/json')

    def test_student_reports_once_while_open(self):
        self.assertEqual(self._report().status_code, 201)
        again = self._report(reason='typo')
        self.assertEqual(again.status_code, 200)
        self.assertTrue(again.json()['duplicate'])
        self.assertEqual(QuestionReport.objects.filter(question=self.question).count(), 1)

    def test_invalid_reason_unknown_or_archived_question(self):
        self.assertEqual(self._report(reason='spam').status_code, 400)
        self.assertEqual(self._report(qid=999999).status_code, 404)
        Question.objects.filter(pk=self.question.pk).update(is_archived=True)
        self.assertEqual(self._report().status_code, 404)

    def test_message_is_trimmed(self):
        self._report(message='x' * 2000)
        self.assertEqual(len(QuestionReport.objects.get().message), 500)

    def test_panel_lists_and_resolves_with_verification(self):
        self._report()
        auth(self.client, self.student)
        self.assertEqual(self.client.get('/api/panel/question-reports/').status_code, 403)

        auth(self.client, self.admin)
        items = self.client.get('/api/panel/question-reports/').json()['items']
        self.assertEqual([(i['question_id'], i['count']) for i in items], [(self.question.id, 1)])

        res = self.client.post(f'/api/panel/question-reports/{self.question.id}/resolve/',
                               {'status': 'fixed', 'source': "Tarix 7-sinf, 2022, 45-bet", 'verify': True},
                               content_type='application/json')
        self.assertEqual(res.json(), {'ok': True, 'closed': 1})
        self.question.refresh_from_db()
        self.assertEqual(self.question.source, "Tarix 7-sinf, 2022, 45-bet")
        self.assertEqual(self.question.verified_by, self.admin)
        self.assertIsNotNone(self.question.verified_at)
        self.assertEqual(self.client.get('/api/panel/question-reports/').json()['items'], [])

        # Yopilgandan keyin o'quvchi yana xabar qila oladi.
        self.assertEqual(self._report().status_code, 201)

    def test_resolve_needs_a_valid_status(self):
        auth(self.client, self.admin)
        res = self.client.post(f'/api/panel/question-reports/{self.question.id}/resolve/', {'status': 'open'},
                               content_type='application/json')
        self.assertEqual(res.status_code, 400)
