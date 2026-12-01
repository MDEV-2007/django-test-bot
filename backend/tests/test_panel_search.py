from django.test import TestCase
from rest_framework.test import APIClient

from premium.models import Payment, SubscriptionPlan

from .factories import make_test_set, make_user

URL = '/api/panel/search/'


class PanelSearchTests(TestCase):
    def setUp(self):
        self.admin, _ = make_user('srch_admin', role='superadmin')
        self.student, self.profile = make_user('srch_ali')
        self.client = APIClient()

    def _search(self, q):
        self.client.force_authenticate(self.admin)
        return {g['key']: g['items'] for g in self.client.get(URL, {'q': q}).json()['groups']}

    def test_requires_superadmin(self):
        self.assertEqual(self.client.get(URL, {'q': 'ali'}).status_code, 401)
        self.client.force_authenticate(self.student)
        self.assertEqual(self.client.get(URL, {'q': 'ali'}).status_code, 403)

    def test_finds_by_text_and_links_to_panel_pages(self):
        test_set = make_test_set(title='Tarix srch sinovi')
        groups = self._search('srch')
        self.assertIn(f'/panel/users/{self.student.id}', [i['href'] for i in groups['users']])
        self.assertEqual(groups['tests'][0]['href'], f'/panel/tests/{test_set.id}')

    def test_number_matches_payment_id(self):
        plan = SubscriptionPlan.objects.create(plan_type='lessons', name='PRO', price=29900, duration_days=30)
        payment = Payment.objects.create(profile=self.profile, plan=plan, amount=29900, status='pending')
        groups = self._search(f'#{payment.id}')
        self.assertIn(f'/panel/payments/{payment.id}', [i['href'] for i in groups['payments']])

    def test_short_query_returns_nothing(self):
        self.assertEqual(self._search('a'), {})
