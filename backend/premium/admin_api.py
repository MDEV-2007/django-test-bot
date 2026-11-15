"""Super Admin: tariflarni panel ichida boshqarish (bizness.md 13.2 "Premium tariflari").

Tahrirlanadi: nom, tavsif, narx, xususiyatlar, faollik, tartib, oylik Mock kreditlari.
Tahrirlanmaydi: plan_type va duration_days — katalogning tabiiy kaliti (plan_catalog.find_plan)
va obuna/kredit mantig'i shularga tayanadi. Narx o'zgarishi eski to'lovlarga ta'sir qilmaydi:
Payment.amount to'lov paytida yozib qo'yilgan. Har o'zgarish audit logga yoziladi.
"""
from decimal import Decimal, InvalidOperation

from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from accounts.permissions import IsSuperAdmin

from .entitlements import _audit, plan_on_sale
from .models import Payment, SubscriptionPlan

MAX_PRICE = Decimal('10000000')


def _row(p):
    return {
        'id': p.pk, 'plan_type': p.plan_type, 'plan_type_display': p.get_plan_type_display(),
        'name': p.name, 'description': p.description, 'price': str(p.price),
        'duration_days': p.duration_days, 'features_list': p.features_list,
        'monthly_mock_credits': p.monthly_mock_credits, 'is_active': p.is_active, 'order': p.order,
        'on_sale': plan_on_sale(p),
        'approved_payments': Payment.objects.filter(plan=p, status='approved').count(),
    }


@api_view(['GET'])
@permission_classes([IsSuperAdmin])
def plans_admin_api(request):
    return Response({'plans': [_row(p) for p in SubscriptionPlan.objects.order_by('order', 'id')]})


@api_view(['PATCH'])
@permission_classes([IsSuperAdmin])
def plan_admin_update_api(request, pk):
    plan = get_object_or_404(SubscriptionPlan, pk=pk)
    data = request.data or {}
    changes = {}

    def put(field, value):
        old = getattr(plan, field)
        if old != value:
            changes[field] = [str(old), str(value)]
            setattr(plan, field, value)

    if 'name' in data:
        name = str(data['name'] or '').strip()
        if not 3 <= len(name) <= 100:
            return Response({'error': "Nom 3–100 belgi bo'lsin."}, status=400)
        put('name', name)
    if 'description' in data:
        put('description', str(data['description'] or '').strip()[:2000])
    if 'features_list' in data:
        lines = [l.strip() for l in str(data['features_list'] or '').splitlines() if l.strip()]
        put('features_list', '\n'.join(lines[:20]))
    if 'price' in data:
        try:
            price = Decimal(str(data['price'])).quantize(Decimal('0.01'))
        except (InvalidOperation, TypeError):
            return Response({'error': "Narx noto'g'ri."}, status=400)
        if price < 0 or price > MAX_PRICE:
            return Response({'error': "Narx 0 dan 10 000 000 gacha bo'lsin."}, status=400)
        put('price', price)
    if 'is_active' in data:
        put('is_active', bool(data['is_active']))
    if 'order' in data:
        try:
            put('order', max(0, min(1000, int(data['order']))))
        except (TypeError, ValueError):
            return Response({'error': "Tartib butun son bo'lsin."}, status=400)
    if 'monthly_mock_credits' in data:
        if plan.plan_type != 'pro_max':
            return Response({'error': "Mock kreditlari faqat PRO MAX tarifida."}, status=400)
        try:
            credits = int(data['monthly_mock_credits'])
        except (TypeError, ValueError):
            return Response({'error': "Kredit soni butun son bo'lsin."}, status=400)
        if not 1 <= credits <= 100:
            return Response({'error': "Kredit soni 1–100."}, status=400)
        put('monthly_mock_credits', credits)

    if changes:
        plan.save()
        _audit(request.user, 'update', plan, changes)
    return Response({'plan': _row(plan)})
