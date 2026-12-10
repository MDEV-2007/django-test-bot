"""Outbound APIs must fail fast when they are unreachable.

Some hosts (PythonAnywhere's free tier, corporate firewalls) only allow outbound traffic
to whitelisted domains. Everything else fails at the proxy — but only after the full
connect timeout, and then again on every single request. That turned a blocked Groq host
into ~20s of dead wait per page, and with the Ollama fallback behind it up to 80s.

A circuit breaker fixes this: the first network-level failure short-circuits subsequent
calls for a cooldown, so callers drop onto their rule-based fallback immediately.
"""
import io
from unittest.mock import patch

import requests
from django.core.cache import cache
from django.test import TestCase, override_settings

from core import ai_client
from telegrambot import client as tg_client


class AIClientBreakerTests(TestCase):
    def setUp(self):
        cache.clear()

    @override_settings(GROQ_API_KEY='test-key', OLLAMA_API_URL='')
    def test_unreachable_provider_is_only_called_once(self):
        boom = requests.exceptions.ConnectionError('proxy blocked')
        with patch('core.ai_client.requests.post', side_effect=boom) as post:
            first = ai_client.ask_groq([{'role': 'user', 'content': 'salom'}])
            second = ai_client.ask_groq([{'role': 'user', 'content': 'salom'}])
            third = ai_client.ask_groq([{'role': 'user', 'content': 'salom'}])

        self.assertIsNone(first)
        self.assertIsNone(second)
        self.assertIsNone(third)
        self.assertEqual(post.call_count, 1,
                         "after the first network failure the provider must be skipped")

    @override_settings(GROQ_API_KEY='test-key', OLLAMA_API_URL='')
    def test_http_errors_do_not_open_the_circuit(self):
        """A 429/500 means the host is reachable — keep trying, don't disable it."""
        response = requests.Response()
        response.status_code = 429
        with patch('core.ai_client.requests.post', return_value=response) as post:
            ai_client.ask_groq([{'role': 'user', 'content': 'a'}])
            ai_client.ask_groq([{'role': 'user', 'content': 'b'}])
        self.assertEqual(post.call_count, 2)

    @override_settings(GROQ_API_KEY='test-key', OLLAMA_API_URL='')
    def test_uses_a_short_connect_timeout(self):
        """A blocked host must be given up on in seconds, not the full read window."""
        with patch('core.ai_client.requests.post') as post:
            post.return_value.json.return_value = {
                'choices': [{'message': {'content': 'ok'}}]}
            ai_client.ask_groq([{'role': 'user', 'content': 'a'}], timeout=20)

        connect, read = post.call_args.kwargs['timeout']
        self.assertLessEqual(connect, 5)
        self.assertEqual(read, 20)


def _http_response(status, body=''):
    response = requests.Response()
    response.status_code = status
    response._content = body.encode()
    response.raw = io.BytesIO(b'')  # `with resp:` closes raw on exit
    return response


def _ok_response(content='ok'):
    response = _http_response(200, '{"choices": [{"message": {"content": "%s"}}]}' % content)
    return response


@override_settings(GROQ_API_KEY='test-key', OLLAMA_API_URL='',
                   GROQ_MODEL='qwen/qwen3.6-27b',
                   GROQ_FALLBACK_MODELS=['qwen/qwen3.8-27b', 'openai/gpt-oss-120b'])
class GroqModelFallbackTests(TestCase):
    """Prod: `.env` had GROQ_MODEL=qwen/qwen3.6-27b, which Groq does not serve. Every
    request paid a 404 round-trip before the fallback, doubling latency and burning the
    fallback model's rate limit (404 followed by 429 in the logs)."""

    not_found = '{"error":{"code":"model_not_found"}}'

    def setUp(self):
        cache.clear()

    def _models(self, post):
        return [c.kwargs['json']['model'] for c in post.call_args_list]

    def test_missing_model_falls_back_and_is_remembered(self):
        responses = [_http_response(404, self.not_found), _ok_response('a'), _ok_response('b')]
        with patch('core.ai_client.requests.post', side_effect=responses) as post:
            first = ai_client.ask_groq([{'role': 'user', 'content': 'x'}])
            second = ai_client.ask_groq([{'role': 'user', 'content': 'y'}])

        self.assertEqual(first, 'a')
        self.assertEqual(second, 'b')
        self.assertEqual(self._models(post),
                         ['qwen/qwen3.6-27b', 'qwen/qwen3.8-27b', 'qwen/qwen3.8-27b'],
                         "the dead model must not be requested again")

    def test_walks_whole_fallback_chain(self):
        responses = [_http_response(404, self.not_found),
                     _http_response(400, '{"error":{"code":"model_decommissioned"}}'),
                     _ok_response('c')]
        with patch('core.ai_client.requests.post', side_effect=responses) as post:
            self.assertEqual(ai_client.ask_groq([{'role': 'user', 'content': 'x'}]), 'c')
        self.assertEqual(self._models(post),
                         ['qwen/qwen3.6-27b', 'qwen/qwen3.8-27b', 'openai/gpt-oss-120b'])

    def test_rate_limit_is_reported_and_does_not_mark_model_dead(self):
        errors = []
        with patch('core.ai_client.requests.post',
                   return_value=_http_response(429, 'rate limited')) as post:
            result = ai_client.ask_groq([{'role': 'user', 'content': 'x'}],
                                        on_error=lambda *a: errors.append(a))
        self.assertIsNone(result)
        self.assertEqual(post.call_count, 1)
        self.assertEqual(errors, [('groq', 429, 'rate limited')])
        self.assertFalse(ai_client._is_model_dead('qwen/qwen3.6-27b'))

    def test_stream_falls_back_on_missing_model(self):
        stream_ok = _http_response(200)
        stream_ok.iter_lines = lambda **kw: iter(
            ['data: {"choices":[{"delta":{"content":"salom"}}]}', 'data: [DONE]'])
        with patch('core.ai_client.requests.post',
                   side_effect=[_http_response(404, self.not_found), stream_ok]) as post:
            out = ''.join(ai_client.ask_groq_stream([{'role': 'user', 'content': 'x'}]))
        self.assertEqual(out, 'salom')
        self.assertEqual(self._models(post), ['qwen/qwen3.6-27b', 'qwen/qwen3.8-27b'])

    def test_stream_status_tells_finished_from_cut_off(self):
        def response(lines):
            r = _http_response(200)
            r.iter_lines = lambda **kw: iter(lines)
            return r
        chunk = 'data: {"choices":[{"delta":{"content":"salom"}}]}'
        for lines, expected in (([chunk, 'data: [DONE]'], True), ([chunk], None)):
            status = {}
            with patch('core.ai_client.requests.post', return_value=response(lines)):
                out = ''.join(ai_client.ask_groq_stream([{'role': 'user', 'content': 'x'}], stream_status=status))
            self.assertEqual((out, status.get('complete')), ('salom', expected))
            self.assertIn('model', status)


class TelegramBreakerTests(TestCase):
    def setUp(self):
        cache.clear()

    @override_settings(TELEGRAM_BOT_TOKEN='123:abc')
    def test_unreachable_telegram_is_only_called_once(self):
        boom = requests.exceptions.ConnectionError('proxy blocked')
        with patch.object(tg_client.SESSION, 'post', side_effect=boom) as post:
            for _ in range(3):
                result = tg_client.api_call('sendMessage', chat_id=1, text='hi')
                self.assertFalse(result['ok'])
        self.assertEqual(post.call_count, 1,
                         "a blocked Telegram API must not be retried on every request")

    @override_settings(TELEGRAM_BOT_TOKEN='123:abc')
    def test_send_message_never_raises_when_unreachable(self):
        boom = requests.exceptions.ConnectionError('proxy blocked')
        with patch.object(tg_client.SESSION, 'post', side_effect=boom):
            self.assertFalse(tg_client.send_message(1, 'salom')['ok'])
