"""GET /api/eduexport/v1/<dataset> — EduIntelligence uchun faqat o'qiladigan eksport.

GET /api/eduexport/v1/manifest — shartnoma versiyasi, datasetlar va maydonlar ro'yxati.

Sozlanmagan bo'lsa (EDUEXPORT_KEYS / EDUEXPORT_PSEUDONYM_SECRET yo'q) endpoint mavjud
emasdek 404 qaytaradi. Imzo noto'g'ri bo'lsa 401. Hech qachon yozmaydi.
"""
import logging

from django.conf import settings
from django.core.cache import cache
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_GET

from accounts.utils import client_ip

from . import auth
from .export import (
    CHANGE_PAGES,
    CONTRACT_VERSION,
    PAGES,
    CursorAheadError,
    CursorError,
    allowed_fields,
    manifest,
)

logger = logging.getLogger(__name__)
MAX_LIMIT = 5000
ALLOWED_PARAMS = frozenset({'limit', 'cursor', 'mode'})
MANIFEST = 'manifest'


def _rate_limited(key_id):
    """Fixed one-minute window per key id (shared cache). True if the key is over its limit."""
    limit = settings.EDUEXPORT_RATE_LIMIT_PER_MINUTE
    if limit <= 0:
        return False
    bucket = f"eduexport:rl:{key_id}:{int(timezone.now().timestamp()) // 60}"
    cache.add(bucket, 0, timeout=120)
    try:
        count = cache.incr(bucket)
    except ValueError:  # evicted between add and incr
        cache.set(bucket, 1, timeout=120)
        count = 1
    return count > limit


def _envelope(contract, records=None, **extra):
    body = {
        'contract': contract,
        'contract_version': CONTRACT_VERSION,
        'generated_at': timezone.now().strftime('%Y-%m-%dT%H:%M:%SZ'),
        'is_synthetic': settings.EDUEXPORT_IS_SYNTHETIC,
    }
    if records is not None:
        body['records'] = records
    body.update(extra)
    return body


@require_GET
def export_view(request, dataset):
    if not auth.enabled() or (dataset not in PAGES and dataset != MANIFEST):
        return JsonResponse({'detail': 'not found'}, status=404)
    if not auth.verify(request):
        logger.warning('eduexport: rejected request', extra={
            'dataset': dataset, 'client_ip': client_ip(request),
        })
        return JsonResponse({'detail': 'unauthorized'}, status=401)
    key_id = request.headers.get('X-EduExport-Key-Id', '')[:64]
    if _rate_limited(key_id):
        logger.warning('eduexport: rate limited', extra={'dataset': dataset, 'key_id': key_id})
        response = JsonResponse({'detail': 'rate limited', 'code': 'rate_limited'}, status=429)
        response['Retry-After'] = '60'
        return response
    # Only the documented parameters; anything else is a client error, never ignored.
    if set(request.GET) - ALLOWED_PARAMS:
        return JsonResponse({'detail': 'unknown parameter', 'code': 'unknown_parameter'}, status=400)
    if dataset == MANIFEST:
        logger.info('eduexport: manifest served', extra={
            'key_id': key_id, 'client_ip': client_ip(request),
        })
        return JsonResponse(_envelope(MANIFEST, **manifest()))
    try:
        limit = min(max(int(request.GET.get('limit', MAX_LIMIT)), 1), MAX_LIMIT)
    except ValueError:
        return JsonResponse({'detail': 'invalid limit'}, status=400)
    mode = request.GET.get('mode', 'snapshot')
    if mode not in ('snapshot', 'changes') or (mode == 'changes' and dataset not in CHANGE_PAGES):
        return JsonResponse({'detail': 'invalid mode'}, status=400)
    page = CHANGE_PAGES[dataset] if mode == 'changes' else PAGES[dataset]
    try:
        records, next_cursor, has_more = page(request.GET.get('cursor'), limit)
    except CursorAheadError:
        # The source database was restored or replaced: transaction ids restarted.
        return JsonResponse(
            {'detail': 'cursor ahead of source; restart from change_head', 'code': 'cursor_ahead'},
            status=409,
        )
    except (CursorError, ValueError, TypeError):
        # A tampered cursor (bad date, non-numeric id) is a client error, never a 500.
        return JsonResponse({'detail': 'invalid cursor'}, status=400)
    fields = allowed_fields(dataset, mode)
    if any(set(record) - fields for record in records):
        # Defence in depth: a code change added a field the contract does not allow.
        logger.error('eduexport: record outside the field allowlist', extra={'dataset': dataset})
        return JsonResponse({'detail': 'export unavailable', 'code': 'field_allowlist'}, status=500)
    # Access trail for every page served (student data, possibly minors): who (key id,
    # never the secret), from where, what and how much. No record content is logged.
    logger.info('eduexport: page served', extra={
        'dataset': dataset, 'mode': mode, 'records': len(records),
        'key_id': key_id,
        'client_ip': client_ip(request),
    })
    return JsonResponse(_envelope(dataset, records, next_cursor=next_cursor, has_more=has_more))
