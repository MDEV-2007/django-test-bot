"""CSP report endpoint: accepts browser reports anonymously, rejects junk and oversize."""
import json

from django.core.cache import cache
from django.test import TestCase


class CspReportTests(TestCase):
    def setUp(self):
        cache.clear()

    def post(self, body, content_type='application/csp-report'):
        return self.client.post('/api/csp-report/', body, content_type=content_type)

    def test_report_is_logged(self):
        body = json.dumps({'csp-report': {'violated-directive': 'script-src', 'blocked-uri': 'https://evil.example',
                                          'document-uri': 'https://ilmildizi.uz/dashboard'}})
        with self.assertLogs('csp', 'WARNING') as logs:
            self.assertEqual(self.post(body).status_code, 204)
        self.assertIn('script-src', logs.output[0])

    def test_junk_and_oversize_rejected(self):
        self.assertEqual(self.post('not json').status_code, 400)
        self.assertEqual(self.post('[1]').status_code, 400)
        self.assertEqual(self.post('x' * 9000).status_code, 413)
        self.assertEqual(self.client.get('/api/csp-report/').status_code, 405)
