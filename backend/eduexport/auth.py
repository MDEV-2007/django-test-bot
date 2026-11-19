"""HMAC so'rov imzosi (EduIntelligence eduexport shartnomasi §3).

signature = hex(HMAC-SHA256(secret, "GET\\n<path>\\n<sorted query>\\n<unix timestamp>"))
"""
import hashlib
import hmac
import time
from urllib.parse import urlencode

from django.conf import settings

from accounts.utils import client_ip

MAX_SKEW_SECONDS = 300


def canonical_query(params):
    return urlencode(sorted((k, v) for k, v in params.items()))


def signature(secret, method, path, query, timestamp):
    message = f"{method}\n{path}\n{query}\n{timestamp}".encode()
    return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


def enabled():
    return bool(settings.EDUEXPORT_KEYS and settings.EDUEXPORT_PSEUDONYM_SECRET)


def verify(request):
    """True if the request is signed with a configured key, fresh, and from an allowed IP."""
    allowed = settings.EDUEXPORT_ALLOWED_IPS
    if allowed and client_ip(request) not in allowed:
        return False
    key_id = request.headers.get('X-EduExport-Key-Id', '')
    secret = settings.EDUEXPORT_KEYS.get(key_id)
    timestamp = request.headers.get('X-EduExport-Timestamp', '')
    given = request.headers.get('X-EduExport-Signature', '')
    if not secret or not timestamp.isdigit() or not given:
        return False
    if abs(time.time() - int(timestamp)) > MAX_SKEW_SECONDS:
        return False
    params = {k: v for k, v in request.GET.items()}
    expected = signature(secret, 'GET', request.path, canonical_query(params), timestamp)
    return hmac.compare_digest(expected, given)
