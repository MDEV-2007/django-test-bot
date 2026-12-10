"""Server-sent events that really stream under ASGI.

Under ASGI Django serves a sync iterator by collecting all of it first
(`sync_to_async(list)` in StreamingHttpResponse.__aiter__), so a chat reply arrived in one
piece at the end. Here the sync generator stays as it is (it does ORM work) and is pulled
one chunk at a time in the request's sync thread; each chunk is sent as soon as it exists.
When the client goes away, Django cancels the response and the generator is closed, which
also closes the upstream provider connection.
"""
import logging

from asgiref.sync import sync_to_async
from django.core.handlers.asgi import ASGIRequest
from django.http import StreamingHttpResponse

logger = logging.getLogger(__name__)

_END = object()


async def _pull(iterator):
    step = sync_to_async(next, thread_sensitive=True)
    try:
        while True:
            chunk = await step(iterator, _END)
            if chunk is _END:
                return
            yield chunk
    finally:
        close = getattr(iterator, 'close', None)
        if close is not None:
            try:
                await sync_to_async(close, thread_sensitive=True)()
            except Exception:
                logger.exception('closing SSE generator failed')


def sse_response(request, iterator):
    """StreamingHttpResponse for an SSE sync generator; async on ASGI, plain on WSGI."""
    raw = getattr(request, '_request', request)  # DRF Request wraps the HttpRequest
    iterator = iter(iterator)
    content = _pull(iterator) if isinstance(raw, ASGIRequest) else iterator
    response = StreamingHttpResponse(content, content_type='text/event-stream')
    response['Cache-Control'] = 'no-cache'
    response['X-Accel-Buffering'] = 'no'
    return response
