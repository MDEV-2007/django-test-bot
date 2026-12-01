from django.test import TestCase
from rest_framework.test import APIClient

from premium.models import Payment, SubscriptionPlan
from tests_app.models import QuestionReport

from .factories import make_question, make_user

URL = '/api/panel/inbox/'


class PanelInboxTests(TestCase):
    def setUp(self):
        self.admin, _ = make_user('inbox_admin', role='superadmin')
        self.student, self.student_profile = make_user('inbox_student')
        self.client = APIClient()

    def test_requires_superadmin(self):
        self.assertEqual(self.client.get(URL).status_code, 401)
        self.client.force_authenticate(self.student)
        self.assertEqual(self.client.get(URL).status_code, 403)

    def test_counts_only_items_waiting_for_review(self):
        plan = SubscriptionPlan.objects.create(plan_type='lessons', name='PRO', price=29900, duration_days=30)
        Payment.objects.create(profile=self.student_profile, plan=plan, amount=29900, status='pending')
        Payment.objects.create(profile=self.student_profile, plan=plan, amount=29900, status='approved')
        question = make_question()
        QuestionReport.objects.create(question=question, profile=self.student_profile, reason='wrong_answer')
        QuestionReport.objects.create(question=question, profile=self.student_profile, reason='wrong_answer',
                                      status=QuestionReport.STATUS_FIXED)

        self.client.force_authenticate(self.admin)
        data = self.client.get(URL).json()
        items = {i['key']: i for i in data['items']}

        self.assertEqual(items['payments']['count'], 1)
        self.assertIsNotNone(items['payments']['oldest'])
        self.assertEqual(items['question_reports']['count'], 1)
        self.assertEqual(items['ad_deposits']['count'], 0)
        self.assertIsNone(items['ad_deposits']['oldest'])
        self.assertEqual(data['total'], 2)
        self.assertEqual(len(items), 8)
