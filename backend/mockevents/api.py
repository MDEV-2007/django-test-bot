from decimal import Decimal, InvalidOperation

from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from accounts.permissions import IsSuperAdminWithMFA as IsSuperAdmin
from premium.entitlements import flag_enabled

from . import services
from .models import EventExpense, EventRefund, MockEvent, MockOrganizer, OrganizerSettlement
from .services import EventError


def _event_row(e):
    s = getattr(e, 'settlement', None)
    return {
        'id': e.pk, 'test_id': e.test_id, 'title': e.test.title, 'event_type': e.event_type,
        'status': e.status, 'scheduled_at': e.test.scheduled_at,
        'organizer': {'id': e.organizer_id, 'name': e.organizer.name} if e.organizer_id else None,
        'share_percent': str(e.effective_share_percent),
        'share_approved': bool(e.share_approved_at),
        'sponsor': {'id': e.sponsor_id, 'name': e.sponsor.name} if e.sponsor_id else None,
        'sponsorship_amount': str(e.sponsorship_amount),
        'settlement': {'status': s.status, 'organizer_amount': str(s.organizer_amount),
                       'platform_amount': str(s.platform_amount)} if s else None,
    }


def _err(exc):
    return Response({'error': str(exc)}, status=400)


# ── Super Admin ────────────────────────────────────────────────────────────

@api_view(['GET'])
@permission_classes([IsSuperAdmin])
def event_list_api(request):
    # Eski jonli mocklar uchun tadbir qatori birinchi ko'rishda yaratiladi.
    from tests_app.models import TestSet
    for test in TestSet.objects.filter(is_live_mock=True, mock_event__isnull=True).order_by('-id')[:100]:
        services.event_for_test(test)
    qs = MockEvent.objects.select_related('test', 'organizer', 'settlement', 'sponsor').order_by('-created_at')[:200]
    return Response({'events': [_event_row(e) for e in qs]})


@api_view(['POST'])
@permission_classes([IsSuperAdmin])
def event_upsert_api(request, test_id):
    """Jonli mock uchun tadbir turi va tashkilotchini belgilash."""
    from tests_app.models import TestSet
    test = get_object_or_404(TestSet, pk=test_id, is_live_mock=True)
    event = services.event_for_test(test)
    data = request.data or {}
    fields = []
    if 'event_type' in data:
        if data['event_type'] not in dict(MockEvent.TYPE_CHOICES):
            return Response({'error': "Noto'g'ri tadbir turi."}, status=400)
        event.event_type = data['event_type']
        fields.append('event_type')
    if 'organizer_id' in data:
        org_id = data['organizer_id']
        new_org = get_object_or_404(MockOrganizer, pk=org_id, status='approved') if org_id else None
        if (new_org.pk if new_org else None) != event.organizer_id:
            event.organizer = new_org
            # Tashkilotchi o'zgarsa, oldingi ulush tasdig'i bekor bo'ladi.
            event.share_approved_by = event.share_approved_at = None
            fields += ['organizer', 'share_approved_by', 'share_approved_at']
    if 'sponsor_id' in data:
        from core.models import EducationCenter
        sid = data['sponsor_id']
        event.sponsor = get_object_or_404(EducationCenter, pk=sid, status='approved') if sid else None
        fields.append('sponsor')
    if 'sponsorship_amount' in data:
        try:
            amt = Decimal(str(data['sponsorship_amount'] or 0))
        except (InvalidOperation, TypeError):
            return Response({'error': "Homiylik summasi noto'g'ri."}, status=400)
        if amt < 0:
            return Response({'error': "Homiylik summasi manfiy bo'lmaydi."}, status=400)
        event.sponsorship_amount = amt
        fields.append('sponsorship_amount')
    if fields:
        event.save(update_fields=fields)
        services._audit(request.user, 'update', event, {f: str(getattr(event, f)) for f in fields})
    return Response(_event_row(event))


@api_view(['GET'])
@permission_classes([IsSuperAdmin])
def event_report_api(request, pk):
    event = get_object_or_404(MockEvent.objects.select_related('test'), pk=pk)
    report = services.event_report(event)
    report['refunds'] = [{
        'id': r.pk, 'registration_id': r.registration.registration_id, 'amount': str(r.amount),
        'status': r.status, 'paid_at': r.paid_at,
    } for r in event.refunds.select_related('registration')]
    report['expenses'] = [{'id': x.pk, 'kind': x.kind, 'amount': str(x.amount), 'note': x.note}
                          for x in event.expenses.all()]
    return Response(report)


@api_view(['POST'])
@permission_classes([IsSuperAdmin])
def event_cancel_api(request, pk):
    event = get_object_or_404(MockEvent, pk=pk)
    try:
        event = services.cancel_event(event, request.user, str(request.data.get('reason', '')))
    except EventError as e:
        return _err(e)
    return Response({**_event_row(event), 'pending_refunds': event.refunds.filter(status='pending').count()})


@api_view(['POST'])
@permission_classes([IsSuperAdmin])
def event_expense_api(request, pk):
    event = get_object_or_404(MockEvent, pk=pk)
    kind = request.data.get('kind')
    if kind not in dict(EventExpense.KIND_CHOICES):
        return Response({'error': "Noto'g'ri xarajat turi."}, status=400)
    try:
        amount = Decimal(str(request.data.get('amount')))
    except (InvalidOperation, TypeError):
        return Response({'error': "Summa noto'g'ri."}, status=400)
    if amount <= 0:
        return Response({'error': "Summa musbat bo'lishi kerak."}, status=400)
    x = services.add_expense(event, kind, amount, request.user, str(request.data.get('note', ''))[:255])
    return Response({'id': x.pk}, status=201)


@api_view(['POST'])
@permission_classes([IsSuperAdmin])
def sponsorship_received_api(request, pk):
    event = get_object_or_404(MockEvent, pk=pk)
    try:
        services.record_sponsorship_received(event, request.user, str(request.data.get('reference', '')))
    except EventError as e:
        return _err(e)
    return Response({'ok': True})


@api_view(['POST'])
@permission_classes([IsSuperAdmin])
def refund_paid_api(request, refund_id):
    refund = services.mark_refund_paid(get_object_or_404(EventRefund, pk=refund_id), request.user)
    return Response({'id': refund.pk, 'status': refund.status})


@api_view(['POST'])
@permission_classes([IsSuperAdmin])
def share_approve_api(request, pk):
    event = get_object_or_404(MockEvent, pk=pk)
    if not event.organizer_id:
        return Response({'error': "Tadbirda tashkilotchi yo'q."}, status=400)
    percent = request.data.get('percent')
    try:
        if percent is not None:
            percent = Decimal(str(percent))
            if not (0 <= percent <= 100):
                raise InvalidOperation
    except (InvalidOperation, TypeError):
        return Response({'error': "Foiz 0 dan 100 gacha bo'lishi kerak."}, status=400)
    return Response(_event_row(services.approve_share(event, request.user, percent)))


@api_view(['POST'])
@permission_classes([IsSuperAdmin])
def settlement_api(request, pk, action):
    event = get_object_or_404(MockEvent, pk=pk)
    try:
        if action == 'build':
            s = services.build_settlement(event, request.user)
        else:
            s = get_object_or_404(OrganizerSettlement, event=event)
            if action == 'approve':
                s = services.approve_settlement(s, request.user)
            elif action == 'paid':
                s = services.mark_settlement_paid(s, request.user, str(request.data.get('reference', '')))
            else:
                return Response({'error': "Noma'lum amal."}, status=404)
    except EventError as e:
        return _err(e)
    return Response({
        'status': s.status, 'gross_revenue': str(s.gross_revenue), 'refunds': str(s.refunds),
        'prize_costs': str(s.prize_costs), 'expenses': str(s.expenses), 'share_base': str(s.share_base),
        'share_percent': str(s.share_percent), 'organizer_amount': str(s.organizer_amount),
        'platform_amount': str(s.platform_amount), 'payout_reference': s.payout_reference,
    })


# ── Tashkilotchi kabineti ──────────────────────────────────────────────────

def _organizer_or_403(request):
    if not flag_enabled('organizer_platform_enabled'):
        return None, Response({'error': "Tashkilotchi kabineti hozircha yopiq."}, status=403)
    org = services.organizer_for(request.user)
    if not org:
        return None, Response({'error': "Siz tasdiqlangan tashkilotchi emassiz."}, status=403)
    return org, None


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def organizer_events_api(request):
    org, denied = _organizer_or_403(request)
    if denied:
        return denied
    qs = org.events.select_related('test', 'organizer', 'settlement').order_by('-created_at')
    return Response({'organizer': {'id': org.pk, 'name': org.name}, 'events': [_event_row(e) for e in qs]})


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def organizer_event_report_api(request, pk):
    org, denied = _organizer_or_403(request)
    if denied:
        return denied
    # Faqat o'z tadbiri — boshqa tashkilotchi tadbiri 404 (mavjudligini ham oshkor qilmaydi).
    event = get_object_or_404(MockEvent.objects.select_related('test'), pk=pk, organizer=org)
    return Response(services.event_report(event))


@api_view(['GET', 'POST'])
@permission_classes([IsSuperAdmin])
def organizer_list_api(request):
    if request.method == 'POST':
        from django.contrib.auth.models import User
        name = str(request.data.get('name') or '').strip()
        username = str(request.data.get('owner_username') or '').strip().lstrip('@')
        if len(name) < 2:
            return Response({'error': "Tashkilotchi nomini kiriting."}, status=400)
        owner = User.objects.filter(username__iexact=username, is_active=True).first()
        if owner is None:
            return Response({'error': "Egasi (login) topilmadi."}, status=404)
        try:
            share = Decimal(str(request.data.get('default_share_percent') or 0))
        except (InvalidOperation, TypeError):
            return Response({'error': "Foiz noto'g'ri."}, status=400)
        if not (0 <= share <= 100):
            return Response({'error': "Foiz 0–100."}, status=400)
        o = MockOrganizer.objects.create(name=name[:200], owner=owner, default_share_percent=share,
                                         contact_phone=str(request.data.get('contact_phone') or '')[:30],
                                         contract_ref=str(request.data.get('contract_ref') or '')[:100],
                                         status='approved')
        services._audit(request.user, 'create', o, {'owner': owner.username, 'share': str(share)})
        return Response({'id': o.pk}, status=201)
    return Response({'organizers': [{
        'id': o.pk, 'name': o.name, 'status': o.status, 'default_share_percent': str(o.default_share_percent),
        'owner': o.owner.username,
    } for o in MockOrganizer.objects.select_related('owner').order_by('name')]})
