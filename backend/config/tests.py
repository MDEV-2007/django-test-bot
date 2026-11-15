from unittest import mock

from django.test import SimpleTestCase, TestCase, override_settings

from config.ops_alerts import format_sentry_message, summarize_sentry_payload

URL = '/api/ops/sentry-webhook/{}/'
OPS = dict(OPS_TELEGRAM_BOT_TOKEN='bot-token', OPS_TELEGRAM_CHAT_ID='42',
           OPS_SENTRY_WEBHOOK_TOKEN='s3cret-token')


@override_settings(**OPS)
class SentryWebhookTests(TestCase):
    def post(self, token, payload, **headers):
        import json
        return self.client.post(URL.format(token), data=json.dumps(payload),
                                content_type='application/json', **headers)

    @mock.patch('config.ops_alerts.requests.post')
    def test_wrong_token_is_404_and_sends_nothing(self, post):
        resp = self.post('nope', {'message': 'x'})
        self.assertEqual(resp.status_code, 404)
        post.assert_not_called()

    @override_settings(OPS_SENTRY_WEBHOOK_TOKEN='')
    @mock.patch('config.ops_alerts.requests.post')
    def test_unconfigured_token_rejects_everything(self, post):
        resp = self.post('anything', {'message': 'x'})
        self.assertEqual(resp.status_code, 404)
        post.assert_not_called()

    def test_get_is_not_allowed(self):
        self.assertEqual(self.client.get(URL.format('s3cret-token')).status_code, 405)

    @mock.patch('config.ops_alerts.requests.post')
    def test_legacy_plugin_payload_is_forwarded(self, post):
        post.return_value.status_code = 200
        resp = self.post('s3cret-token', {
            'project_name': 'ilmildizi-backend', 'message': 'ZeroDivisionError: division by zero',
            'level': 'error', 'culprit': 'tests_app.views in submit',
            'url': 'https://sentry.io/organizations/x/issues/1/',
        })
        self.assertEqual(resp.status_code, 204)
        text = post.call_args.kwargs['data']['text']
        self.assertIn('ZeroDivisionError', text)
        self.assertIn('ilmildizi-backend', text)
        self.assertIn('tests_app.views in submit', text)
        self.assertEqual(post.call_args.kwargs['data']['chat_id'], '42')

    @mock.patch('config.ops_alerts.requests.post')
    def test_internal_integration_event_alert_is_forwarded(self, post):
        post.return_value.status_code = 200
        resp = self.post('s3cret-token', {
            'action': 'triggered',
            'data': {'event': {'title': 'KeyError: user', 'level': 'error',
                               'culprit': 'accounts.api', 'web_url': 'https://sentry.io/e/1'},
                     'triggered_rule': 'New issue'},
        }, HTTP_SENTRY_HOOK_RESOURCE='event_alert')
        self.assertEqual(resp.status_code, 204)
        text = post.call_args.kwargs['data']['text']
        self.assertIn('KeyError: user', text)
        self.assertIn('https://sentry.io/e/1', text)

    @mock.patch('config.ops_alerts.requests.post')
    def test_issue_state_changes_other_than_created_are_ignored(self, post):
        resp = self.post('s3cret-token', {'action': 'resolved', 'data': {'issue': {'title': 'x'}}},
                         HTTP_SENTRY_HOOK_RESOURCE='issue')
        self.assertEqual(resp.status_code, 204)
        post.assert_not_called()

    @mock.patch('config.ops_alerts.requests.post')
    def test_telegram_failure_still_acks_sentry(self, post):
        import requests
        post.side_effect = requests.ConnectionError()
        resp = self.post('s3cret-token', {'message': 'boom'})
        self.assertEqual(resp.status_code, 204)

    @mock.patch('config.ops_alerts.requests.post')
    def test_bad_json_is_400(self, post):
        resp = self.client.post(URL.format('s3cret-token'), data='{not json',
                                content_type='application/json')
        self.assertEqual(resp.status_code, 400)
        post.assert_not_called()


class SentrySummaryTests(SimpleTestCase):
    def test_long_titles_are_clipped(self):
        summary = summarize_sentry_payload({'message': 'x' * 1000})
        self.assertLessEqual(len(summary['title']), 300)

    def test_empty_payload_still_formats(self):
        text = format_sentry_message(summarize_sentry_payload({}))
        self.assertIn('Sentry alert', text)
