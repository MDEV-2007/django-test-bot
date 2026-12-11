"""Receives Content-Security-Policy-Report-Only violation reports (audit SE-01).

The policy is report-only (set in deploy/docker/app_routes.inc): nothing is blocked yet.
Violations are logged so the policy can be tightened, then switched to enforcing.
Anonymous by design (browsers send these), so input is size-capped and rate-limited."""
import json
import logging

from django.core.cache import cache
from django.http import HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

logger = logging.getLogger('csp')
MAX_BODY = 8 * 1024
PER_MINUTE = 120  # global cap: a broken page can't flood the logs


@csrf_exempt
@require_POST
def csp_report(request):
    if len(request.body) > MAX_BODY:
        return HttpResponse(status=413)
    cache.add('csp-report-rate', 0, 60)
    try:
        if cache.incr('csp-report-rate') > PER_MINUTE:
            return HttpResponse(status=204)
    except ValueError:
        pass
    try:
        report = json.loads(request.body or b'{}').get('csp-report') or {}
    except (ValueError, UnicodeDecodeError, AttributeError):
        return HttpResponse(status=400)
    logger.warning('csp violation directive=%s blocked=%s page=%s',
                   str(report.get('violated-directive') or report.get('effective-directive'))[:80],
                   str(report.get('blocked-uri'))[:200], str(report.get('document-uri'))[:200])
    return HttpResponse(status=204)
