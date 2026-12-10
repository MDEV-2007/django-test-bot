"""SSE chat replies must reach the client chunk by chunk under ASGI (prod runs uvicorn).

Django serves a sync iterator under ASGI by collecting all of it first; core.streaming
pulls the generator one chunk at a time instead. These tests run the real ASGI request path
(AsyncClient) and check ordering: the first delta is received before the provider has
produced the next one.
"""
import json
from unittest import mock

from asgiref.sync import sync_to_async
from django.core.cache import cache
from django.test import AsyncClient, TestCase
from rest_framework_simplejwt.tokens import RefreshToken

from core.streaming import _pull
from tutor import chat
from tutor.models import TutorMessage

from .factories import make_subject, make_user
from .test_tutor import enable_tutor


def recording_stream(log, *chunks):
    """Fake ask_groq_stream that logs when each chunk is produced and when it is closed."""
    def fake(*a, stream_status=None, **k):
        try:
            for i, c in enumerate(chunks):
                log.append(f'produced {i}')
                yield c
            if stream_status is not None:
                stream_status['complete'] = True
        finally:
            log.append('closed')
    return fake


class AsgiStreamingTests(TestCase):
    def setUp(self):
        cache.clear()
        enable_tutor()
        self.user, self.profile = make_user('sse1')
        self.profile.target_subject = make_subject()
        self.profile.save()
        token = str(RefreshToken.for_user(self.user).access_token)
        self.auth = {'Authorization': f'Bearer {token}'}
        self.client = AsyncClient()

    async def _consume(self, path, log):
        response = await self.client.post(path, {'message': 'Amir Temur kim?'}, content_type='application/json',
                                         headers=self.auth)
        self.assertEqual(response.status_code, 200, response.content if not response.streaming else '')
        self.assertTrue(response.is_async)
        deltas = []
        async for part in response.streaming_content:
            for line in part.decode().split('\n\n'):
                if line.startswith('data: ') and line[6:] != '[DONE]':
                    delta = json.loads(line[6:]).get('delta')
                    if delta:
                        log.append(f'received {delta}')
                        deltas.append(delta)
        return deltas

    async def test_tutor_reply_streams_incrementally(self):
        log = []
        with mock.patch('core.ai_client.ask_groq_stream', side_effect=recording_stream(log, 'A', 'B', 'C')):
            deltas = await self._consume('/api/tutor/chat/stream/', log)
        self.assertEqual(deltas, ['A', 'B', 'C'])
        self.assertLess(log.index('received A'), log.index('produced 1'))
        self.assertLess(log.index('received B'), log.index('produced 2'))

    async def test_mentor_reply_streams_incrementally(self):
        log = []
        with mock.patch('learning.api.ask_groq_stream', side_effect=recording_stream(log, 'X', 'Y')):
            deltas = await self._consume('/api/learning/mentor/stream/', log)
        self.assertEqual(deltas[:2], ['X', 'Y'])
        self.assertLess(log.index('received X'), log.index('produced 1'))


class DisconnectTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user, self.profile = make_user('sse2')

    async def test_pull_closes_the_sync_generator(self):
        log = []
        source = recording_stream(log, 'a', 'b', 'c')()
        stream = _pull(source)
        self.assertEqual(await stream.__anext__(), 'a')
        await stream.aclose()  # what a cancelled ASGI response does
        self.assertEqual(log, ['produced 0', 'closed'])

    def test_client_disconnect_keeps_partial_reply(self):
        log = []
        with mock.patch('core.ai_client.ask_groq_stream', side_effect=recording_stream(log, 'Birinchi ', 'ikkinchi')):
            gen = chat.stream_reply(self.profile, None, 'Savol', allow_ai=True)
            # conversation id, chosen strategy, then the first delta
            event = next(e for e in gen if '"delta"' in e)
            self.assertIn('Birinchi', event)
            gen.close()
        self.assertIn('closed', log)
        reply = TutorMessage.objects.get(profile=self.profile, role='assistant')
        self.assertTrue(reply.text.startswith('Birinchi '))
        self.assertIn(chat.PARTIAL_NOTE.strip(), reply.text)

    async def test_disconnect_before_any_text_saves_nothing(self):
        log = []
        with mock.patch('core.ai_client.ask_groq_stream', side_effect=recording_stream(log, 'z')):
            gen = chat.stream_reply(self.profile, None, 'Savol', allow_ai=True)
            await sync_to_async(next)(gen)  # conversation event only
            await sync_to_async(gen.close)()
        self.assertFalse(await TutorMessage.objects.filter(profile=self.profile, role='assistant').aexists())
