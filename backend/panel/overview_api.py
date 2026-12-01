from django.core.cache import cache
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from accounts.permissions import IsSuperAdmin
from analytics.overview import ALLOWED_DAYS, overview


@api_view(['GET'])
@permission_classes([IsSuperAdmin])
def overview_api(request):
    """Panel home: KPIs for ?days=7|30|90 against the period before, plus daily series."""
    try:
        days = int(request.query_params.get('days', 7))
    except ValueError:
        days = 7
    if days not in ALLOWED_DAYS:
        days = 7
    key = f'panel:overview:{days}'
    data = cache.get(key)
    if data is None:
        data = overview(days)
        cache.set(key, data, 60)
    return Response(data)
