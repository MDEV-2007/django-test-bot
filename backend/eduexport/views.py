"""GET /api/eduexport/v1/<dataset> — EduIntelligence uchun faqat o'qiladigan eksport.

Sozlanmagan bo'lsa (EDUEXPORT_KEYS / EDUEXPORT_PSEUDONYM_SECRET yo'q) endpoint mavjud
emasdek 404 qaytaradi. Imzo noto'g'ri bo'lsa 401. Hech qachon yozmaydi.
"""
import logging

from django.conf import settings
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_GET

from accounts.utils import client_ip

from . import auth
from .export import CHANGE_PAGES, CONTRACT_VERSION, PAGES, CursorAheadError, CursorError

logger = logging.getLogger(__name__)
MAX_LIMIT = 5000


@require_GET
def export_view(request, dataset):
    if not auth.enabled() or dataset not in PAGES:
        return JsonResponse({'detail': 'not found'}, status=404)
    if not auth.verify(request):
        logger.warning('eduexport: rejected request', extra={'dataset': dataset})
        return JsonResponse({'detail': 'unauthorized'}, status=401)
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
    # Access trail for every page served (student data, possibly minors): who (key id,
    # never the secret), from where, what and how much. No record content is logged.
    logger.info('eduexport: page served', extra={
        'dataset': dataset, 'mode': mode, 'records': len(records),
        'key_id': request.headers.get('X-EduExport-Key-Id', '')[:64],
        'client_ip': client_ip(request),
    })
    return JsonResponse(
        {
            'contract': dataset,
            'contract_version': CONTRACT_VERSION,
            'generated_at': timezone.now().strftime('%Y-%m-%dT%H:%M:%SZ'),
            'is_synthetic': settings.EDUEXPORT_IS_SYNTHETIC,
            'records': records,
            'next_cursor': next_cursor,
            'has_more': has_more,
        }
    )
