from django.contrib.auth.models import User
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from accounts.models import ensure_profile_for_user
from accounts.panel_scopes import SCOPES
from accounts.permissions import IsSuperAdmin

from .api import _audit


@api_view(['GET', 'POST'])
@permission_classes([IsSuperAdmin])
def user_scopes_api(request, pk):
    """Panel module access of one user. GET: available and granted scopes. POST {scopes: [...]}
    replaces them. Superadmin only (no rule in panel_scopes opens this path to staff); the
    explicit check below keeps it that way even if a rule is added by mistake."""
    if not request.user.profile.is_superadmin:
        return Response({'detail': "Faqat Super Admin ruxsat bera oladi."}, status=403)
    user = get_object_or_404(User, pk=pk)
    profile = ensure_profile_for_user(user)
    available = [{'key': k, 'label': v} for k, v in SCOPES.items()]

    if request.method == 'POST':
        requested = request.data.get('scopes')
        if not isinstance(requested, list) or any(s not in SCOPES for s in requested):
            return Response({'detail': "Noma'lum ruxsat."}, status=400)
        if profile.is_superadmin:
            return Response({'detail': "Super Admin'da barcha ruxsatlar bor."}, status=400)
        before = sorted(profile.panel_scopes or [])
        profile.panel_scopes = sorted(set(requested))
        profile.save(update_fields=['panel_scopes'])
        _audit(request, 'update', 'PanelScopes', user.id, user.username,
               {'panel_scopes': {'old': before, 'new': profile.panel_scopes}})

    return Response({
        'is_superadmin': profile.is_superadmin,
        'available': available,
        'scopes': list(SCOPES) if profile.is_superadmin else profile.panel_scopes,
    })
