"""Super Admin: reklama depozitlarini tasdiqlash, yechilgan pulni qaytarish, hamyon tuzatishi.
Narx versiyalari Django admin'da (AdPricing) kiritiladi."""
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from accounts.permissions import IsSuperAdminWithMFA as IsSuperAdmin

from . import billing
from .billing import BillingError
from .models import AdDeposit, AdWalletTransaction


def _err(e):
    return Response({'error': str(e)}, status=400)


@api_view(['GET'])
@permission_classes([IsSuperAdmin])
def deposits_api(request):
    status = request.query_params.get('status', 'pending')
    qs = AdDeposit.objects.select_related('center').filter(status=status)[:200]
    return Response({'deposits': [{
        'id': d.pk, 'center': {'id': d.center_id, 'name': str(d.center)}, 'amount': str(d.amount),
        'status': d.status, 'screenshot': d.screenshot.url if d.screenshot else None,
        'created_at': d.created_at.isoformat(), 'admin_note': d.admin_note,
    } for d in qs]})


@api_view(['POST'])
@permission_classes([IsSuperAdmin])
def deposit_review_api(request, pk, action):
    d = get_object_or_404(AdDeposit, pk=pk)
    note = str(request.data.get('note', ''))
    try:
        if action == 'approve':
            d = billing.approve_deposit(d, request.user, note)
        elif action == 'reject':
            d = billing.reject_deposit(d, request.user, note)
        else:
            return Response({'error': "Noma'lum amal."}, status=404)
    except BillingError as e:
        return _err(e)
    return Response({'id': d.pk, 'status': d.status})


@api_view(['POST'])
@permission_classes([IsSuperAdmin])
def charge_refund_api(request, pk):
    tx = get_object_or_404(AdWalletTransaction, pk=pk)
    try:
        billing.refund_charge(tx, request.user, str(request.data.get('note', '')))
    except BillingError as e:
        return _err(e)
    return Response({'ok': True})


@api_view(['POST'])
@permission_classes([IsSuperAdmin])
def wallet_adjust_api(request, center_id):
    from core.models import EducationCenter
    center = get_object_or_404(EducationCenter, pk=center_id)
    try:
        tx = billing.adjust_wallet(center, request.data.get('amount'), request.user, str(request.data.get('note', '')))
    except (BillingError, ArithmeticError, ValueError) as e:
        return _err(e)
    return Response({'id': tx.pk, 'balance_after': str(tx.balance_after)})
