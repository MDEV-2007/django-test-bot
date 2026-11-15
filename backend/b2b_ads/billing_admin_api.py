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


@api_view(['GET'])
@permission_classes([IsSuperAdmin])
def fraud_api(request):
    try:
        days = min(90, max(1, int(request.query_params.get('days', 7))))
    except ValueError:
        days = 7
    return Response(billing.fraud_report(days))


@api_view(['GET'])
@permission_classes([IsSuperAdmin])
def disputes_api(request):
    from .models import LeadDispute
    status = request.query_params.get('status', 'open')
    qs = LeadDispute.objects.select_related('center', 'lead__campaign').filter(status=status)[:200]
    return Response({'disputes': [{
        'id': d.pk, 'center': d.center.name, 'campaign': d.lead.campaign.title if d.lead.campaign else '',
        'lead_id': d.lead_id, 'lead_status': d.lead.status, 'reason': d.reason, 'status': d.status,
        'admin_note': d.admin_note, 'created_at': d.created_at.isoformat(),
    } for d in qs]})


@api_view(['POST'])
@permission_classes([IsSuperAdmin])
def dispute_resolve_api(request, pk, action):
    from .models import LeadDispute
    d = get_object_or_404(LeadDispute, pk=pk)
    if action not in ('accept', 'reject'):
        return Response({'error': "Noma'lum amal."}, status=404)
    try:
        d = billing.resolve_dispute(d, request.user, action == 'accept', str(request.data.get('note', '')))
    except BillingError as e:
        return _err(e)
    return Response({'id': d.pk, 'status': d.status})


@api_view(['GET', 'POST'])
@permission_classes([IsSuperAdmin])
def pricing_api(request):
    """Versiyalangan reklama narxlari. Yangi narx = yangi qator (eskisi tahrirlanmaydi);
    yuborilgan kampaniyalar o'z snapshot narxida qoladi."""
    from decimal import Decimal, InvalidOperation
    from .models import AdPricing
    if request.method == 'POST':
        model = str(request.data.get('billing_model') or '')
        if model not in dict(AdPricing.MODEL_CHOICES):
            return Response({'error': "Model: cpm, cpc yoki cpl."}, status=400)
        try:
            price = Decimal(str(request.data.get('price'))).quantize(Decimal('0.01'))
            min_budget = Decimal(str(request.data.get('min_campaign_budget') or 0)).quantize(Decimal('0.01'))
        except (InvalidOperation, TypeError):
            return Response({'error': "Summa noto'g'ri."}, status=400)
        if price <= 0 or min_budget < 0:
            return Response({'error': "Narx musbat, minimal budjet manfiy emas bo'lsin."}, status=400)
        p = AdPricing.objects.create(
            billing_model=model, price=price, min_campaign_budget=min_budget,
            region=str(request.data.get('region') or '').strip()[:100],
            note=str(request.data.get('note') or '').strip()[:255], created_by=request.user)
        billing._audit(request.user, 'create', p, {'price': str(price), 'min_budget': str(min_budget)})
        return Response({'id': p.pk}, status=201)
    rows = AdPricing.objects.select_related('created_by').order_by('-valid_from')[:100]
    return Response({'pricing': [{
        'id': p.pk, 'billing_model': p.billing_model, 'price': str(p.price),
        'min_campaign_budget': str(p.min_campaign_budget), 'region': p.region, 'note': p.note,
        'is_active': p.is_active, 'valid_from': p.valid_from.isoformat(),
        'campaigns': p.campaigns.count(),
    } for p in rows]})


@api_view(['POST'])
@permission_classes([IsSuperAdmin])
def pricing_deactivate_api(request, pk):
    from .models import AdPricing
    p = get_object_or_404(AdPricing, pk=pk)
    if p.is_active:
        p.is_active = False
        p.save(update_fields=['is_active'])
        billing._audit(request.user, 'update', p, {'is_active': False})
    return Response({'id': p.pk, 'is_active': p.is_active})
