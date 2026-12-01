from django.contrib.auth.models import User
from rest_framework.request import Request
from rest_framework.test import APIClient, APIRequestFactory
from django.test import TestCase

from panel.api_utils import page_of

from .factories import make_user


class PageOfTests(TestCase):
    def test_pages_instead_of_dropping_rows(self):
        for i in range(7):
            User.objects.create(username=f'pg_{i}')
        qs = User.objects.filter(username__startswith='pg_').order_by('username')
        req = Request(APIRequestFactory().get('/', {'page': 3}))
        rows, meta = page_of(req, qs, 3)
        self.assertEqual(meta, {'page': 3, 'num_pages': 3})
        self.assertEqual([u.username for u in rows], ['pg_6'])

    def test_card_lists_report_their_pages(self):
        admin, _ = make_user('pg_admin', role='superadmin')
        client = APIClient()
        client.force_authenticate(admin)
        for url in ('/api/panel/surveys/', '/api/panel/community/', '/api/panel/campaigns/leads/', '/api/panel/mocks/'):
            data = client.get(url, {'page': 1}).json()
            self.assertEqual((data['page'], data['num_pages']), (1, 1), url)
