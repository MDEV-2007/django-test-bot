"""Transient outbound-API failures must be recovered quietly, not reported as errors.

Two production Sentry events:

* Groq `400 json_validate_failed` — in JSON mode the model sometimes writes JSON that
  Groq's validator rejects (an unescaped quote or raw newline inside a string). It was
  logged at error level and the AI test feedback was lost.
* Telegram `ConnectionResetError(104)` in sendPhoto — the shared keep-alive session
  reused a connection Telegram had already closed. It was logged with logger.exception.
"""
import io
import json
import tempfile
from unittest.mock import patch

import requests
from django.core.cache import cache
from django.test import TestCase, override_settings
from urllib3.exceptions import ProtocolError

from core import ai_client
from telegrambot import client as tg_client


def _http_response(status, body=''):
    response = requests.Response()
    response.status_code = status
    response._content = body.encode()
    response.raw = io.BytesIO(b'')
    return response


def _ok_response(content):
    return _http_response(200, json.dumps({'choices': [{'message': {'content': content}}]}))


def _json_failed(failed_generation):
    return _http_response(400, json.dumps({'error': {
        'message': "Failed to generate JSON. Please adjust your prompt.",
        'type': 'invalid_request_error',
        'code': 'json_validate_failed',
        'failed_generation': failed_generation,
    }}))


@override_settings(GROQ_API_KEY='test-key', OLLAMA_API_URL='',
                   GROQ_MODEL='openai/gpt-oss-120b',
                   GROQ_FALLBACK_MODELS=['qwen/qwen3.8-27b'])
class GroqJsonValidateFailedTests(TestCase):
    json_mode = {'type': 'json_object'}

    def setUp(self):
        cache.clear()

    def _ask(self):
        return ai_client.ask_groq([{'role': 'user', 'content': 'x'}],
                                  response_format=self.json_mode)

    def test_recovers_failed_generation_with_raw_newline(self):
        # A raw newline inside a string: invalid strict JSON, readable with strict=False.
        bad = '{\n  "umumiy_xulosa": "Siz tarixga qiziqasiz,\nlekin ba\'zi faktlar"\n}'
        with patch('core.ai_client.requests.post', return_value=_json_failed(bad)) as post, \
                patch.object(ai_client.logger, 'error') as log_error:
            result = self._ask()

        self.assertEqual(post.call_count, 1)
        self.assertEqual(json.loads(result)['umumiy_xulosa'],
                         "Siz tarixga qiziqasiz,\nlekin ba'zi faktlar")
        log_error.assert_not_called()
        self.assertFalse(ai_client._is_model_dead('openai/gpt-oss-120b'))

    def test_unrecoverable_generation_tries_next_model(self):
        truncated = '{\n  "umumiy_xulosa": "Siz tarixga bo\'lgan qiziqishingizni'
        responses = [_json_failed(truncated), _ok_response('{"umumiy_xulosa": "ok"}')]
        with patch('core.ai_client.requests.post', side_effect=responses) as post, \
                patch.object(ai_client.logger, 'error') as log_error:
            result = self._ask()

        self.assertEqual(json.loads(result), {'umumiy_xulosa': 'ok'})
        self.assertEqual([c.kwargs['json']['model'] for c in post.call_args_list],
                         ['openai/gpt-oss-120b', 'qwen/qwen3.8-27b'])
        log_error.assert_not_called()
        self.assertFalse(ai_client._is_model_dead('openai/gpt-oss-120b'),
                         "a bad generation is not a missing model")

    def test_all_models_fail_returns_none_without_error_log(self):
        with patch('core.ai_client.requests.post',
                   return_value=_json_failed('{"a": "unterminated')), \
                patch.object(ai_client.logger, 'error') as log_error:
            self.assertIsNone(self._ask())
        log_error.assert_not_called()


def _reset_error():
    reset = ConnectionResetError(104, 'Connection reset by peer')
    return requests.exceptions.ConnectionError(ProtocolError('Connection aborted.', reset))


def _tg_ok():
    response = _http_response(200, '{"ok": true, "result": {}}')
    return response


@override_settings(TELEGRAM_BOT_TOKEN='123:abc')
class TelegramSendPhotoRetryTests(TestCase):
    def setUp(self):
        cache.clear()
        self.photo = tempfile.NamedTemporaryFile(suffix='.jpg', delete=False)
        self.photo.write(b'JPEGDATA')
        self.photo.close()

    def test_reset_is_retried_with_file_rewound(self):
        seen = []

        def post(url, data=None, files=None, timeout=None):
            seen.append(files['photo'][1].read())
            if len(seen) == 1:
                raise _reset_error()
            return _tg_ok()

        with patch.object(tg_client.SESSION, 'post', side_effect=post), \
                patch('telegrambot.client.time.sleep'):
            result = tg_client.send_photo(1, self.photo.name, caption='salom')

        self.assertTrue(result['ok'])
        self.assertEqual(seen, [b'JPEGDATA', b'JPEGDATA'],
                         "the retry must resend the whole file, not an exhausted pointer")

    def test_exhausted_retries_log_warning_not_exception(self):
        with patch.object(tg_client.SESSION, 'post', side_effect=_reset_error()) as post, \
                patch('telegrambot.client.time.sleep'), \
                patch.object(tg_client.logger, 'exception') as log_exc, \
                patch.object(tg_client.logger, 'warning') as log_warn:
            result = tg_client.send_photo(1, self.photo.name, caption='salom')

        self.assertFalse(result['ok'])
        self.assertEqual(post.call_count, tg_client.PHOTO_ATTEMPTS)
        log_exc.assert_not_called()
        log_warn.assert_called_once()

    def test_mascot_falls_back_to_text_after_photo_fails(self):
        from telegrambot import mascot

        calls = []

        def post(url, data=None, files=None, timeout=None):
            calls.append(url.rsplit('/', 1)[-1])
            if files:
                raise _reset_error()
            return _tg_ok()

        with patch.object(tg_client.SESSION, 'post', side_effect=post), \
                patch('telegrambot.client.time.sleep'):
            result = mascot.send_mascot_message(1, 'missing', 'Salom')

        self.assertTrue(result['ok'])
        self.assertEqual(calls[-1], 'sendMessage')
        self.assertIsNone(cache.get(tg_client._DOWN_KEY),
                          "a reset connection must not open the circuit breaker")

    def test_api_call_resends_once_on_reset_without_tripping_breaker(self):
        with patch.object(tg_client.SESSION, 'post',
                          side_effect=[_reset_error(), _tg_ok()]) as post:
            self.assertTrue(tg_client.api_call('sendMessage', chat_id=1, text='hi')['ok'])
        self.assertEqual(post.call_count, 2)
        self.assertIsNone(cache.get(tg_client._DOWN_KEY))
