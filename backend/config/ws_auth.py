"""JWT-based WebSocket auth for the Next.js frontend (frontend/).

Channels' built-in AuthMiddlewareStack authenticates a WS connection from the Django
session cookie carried on the handshake — that's fine for the existing same-origin Django
templates (templates/battles/arena.html), but a cross-origin Next.js client can't reliably
rely on that cookie arriving at all (SameSite=Lax blocks it on a cross-site handshake; see
accounts/api.py for the matching HTTP-side reasoning).

Token transport (audit P0-03): the JWT is sent via the Sec-WebSocket-Protocol header as
``access_token.<JWT>`` — a subprotocol that the server echoes back on accept so the
browser keeps the connection open. This avoids leaking the token in URLs, browser history,
server access logs, and proxy logs (the old ``?token=`` query-string approach). The
query-string path is kept as a temporary fallback for older clients.

Wire this as the innermost layer, i.e. AuthMiddlewareStack(JWTAuthMiddleware(router)) — so
session-cookie auth still works for same-origin clients when no token is present.
"""
from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from django.contrib.auth.models import AnonymousUser
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import AccessToken


@database_sync_to_async
def _user_from_token(token):
    # Imported here (apps must be ready) but BEFORE the try: the except clause below
    # references User, which used to raise NameError when AccessToken() failed first.
    from django.contrib.auth.models import User

    from accounts.tokens import token_is_revoked

    try:
        validated = AccessToken(token)
        user = User.objects.get(id=validated['user_id'])
    except (TokenError, User.DoesNotExist, KeyError):
        return AnonymousUser()
    # Banned users and revoked tokens must not keep live sockets (audit AUTH-004).
    if not user.is_active or token_is_revoked(user.pk, validated.payload):
        return AnonymousUser()
    return user


def _extract_token_from_subprotocols(scope):
    """Extract JWT from Sec-WebSocket-Protocol header.

    The client sends ``access_token.<JWT>`` as one of the requested subprotocols.
    We find the first one with that prefix and return the raw JWT."""
    for proto in scope.get('subprotocols', []):
        if proto.startswith('access_token.'):
            return proto[len('access_token.'):]
    return None


class JWTAuthMiddleware:
    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        token = _extract_token_from_subprotocols(scope)
        # Fallback: legacy query-string transport (remove once all clients are upgraded).
        if not token:
            query = parse_qs((scope.get('query_string') or b'').decode())
            token = query.get('token', [None])[0]
        if token:
            scope['user'] = await _user_from_token(token)
            # Store the accepted subprotocol so consumers' accept() echoes it back.
            scope['_ws_accepted_subprotocol'] = f'access_token.{token}'
        return await self.inner(scope, receive, send)


def JWTAuthMiddlewareStack(inner):
    from channels.auth import AuthMiddlewareStack
    return AuthMiddlewareStack(JWTAuthMiddleware(inner))
