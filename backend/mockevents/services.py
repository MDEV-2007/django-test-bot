"""Mock tadbir biznes qoidalari. Barcha pul harakatlari `_post()` orqali ledger'ga
idempotent yoziladi; summalar faqat bazadagi haqiqiy yozuvlardan hisoblanadi."""
import logging
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.utils import timezone

from .models import (EventExpense, EventLedgerEntry, EventRefund, MockEvent, MockOrganizer,
                     OrganizerSettlement)

logger = logging.getLogger(__name__)
ZERO = Decimal('0')


class EventError(Exception):
    """Biznes qoidasi buzildi — API 400 qaytaradi."""


def _audit(user, action, obj, changes):
    from premium.entitlements import _audit as audit
    audit(user, action, obj, changes)


def _post(event, kind, direction, amount, key, actor=None, note=''):
    """Ledger yozuvi; `key` bo'yicha takror bo'lsa yangi yozuv yaratilmaydi."""
    amount = Decimal(amount)
    if amount <= 0:
        return None
    try:
        with transaction.atomic():
            return EventLedgerEntry.objects.create(
                event=event, kind=kind, direction=direction, amount=amount,
                idempotency_key=key, actor=actor, note=note[:255])
    except IntegrityError:
        return None


def event_for_test(test, create=True):
    """Jonli mock uchun tadbir qatori. Eski jonli mocklar uchun birinchi murojaatda yaratiladi."""
    event = MockEvent.objects.filter(test=test).first()
    if event or not create or not test.is_live_mock:
        return event
    event, _ = MockEvent.objects.get_or_create(test=test, defaults={'event_type': 'republic'})
    return event


# ── To'lov / sovrin hooklari ───────────────────────────────────────────────

def record_entry_revenue(payment):
    """Payment.apply_to_profile() dan: tadbirga kirish to'lovi tasdiqlandi."""
    if not payment.test_id:
        return
    event = event_for_test(payment.test)
    if event:
        _post(event, 'entry_revenue', 'in', payment.amount, f'entry:{payment.pk}', payment.reviewed_by,
              f"To'lov #{payment.pk}")


def record_prize_payout(registration, actor=None):
    """Sovrin `PAID` bo'lganda. Pul sovrinlarigina ledger'ga tushadi (kitob/Premium — 0)."""
    event = event_for_test(registration.test)
    if event and registration.prize_amount and registration.prize_amount > 0:
        _post(event, 'prize_payout', 'out', registration.prize_amount, f'prize:{registration.pk}', actor,
              f"{registration.registration_id}: {registration.prize_title}"[:255])


def record_sponsorship_received(event, actor, reference):
    """Homiylik puli kelib tushdi (admin tasdiqlaydi). Bir tadbirga bir marta."""
    if not event.sponsor_id or event.sponsorship_amount <= 0:
        raise EventError("Tadbirda homiy yoki homiylik summasi yo'q.")
    if not reference.strip():
        raise EventError("To'lov hujjati raqami majburiy.")
    entry = _post(event, 'sponsorship', 'in', event.sponsorship_amount, f'sponsorship:{event.pk}', actor,
                  f"{event.sponsor}: {reference}")
    _audit(actor, 'update', event, {'sponsorship_received': str(event.sponsorship_amount), 'reference': reference})
    return entry


def add_expense(event, kind, amount, actor, note=''):
    expense = EventExpense.objects.create(event=event, kind=kind, amount=amount, created_by=actor, note=note)
    _post(event, 'expense', 'out', amount, f'expense:{expense.pk}', actor, f"{kind}: {note}")
    _audit(actor, 'create', expense, {'kind': kind, 'amount': str(amount)})
    return expense


# ── Bekor qilish va refund ─────────────────────────────────────────────────

def cancel_event(event, actor, reason):
    """Tadbirni bekor qiladi. Pullik ishtirokchilarga refund qarzi, kredit bilan
    kirganlarga kredit avtomatik qaytadi. Takroriy chaqiruv xavfsiz."""
    from premium.entitlements import refund_mock_credit
    from premium.models import MockCreditRedemption
    from tests_app.models import MockRegistration

    if not reason.strip():
        raise EventError("Bekor qilish sababi majburiy.")
    with transaction.atomic():
        event = MockEvent.objects.select_for_update().get(pk=event.pk)
        if event.status != 'cancelled':
            event.status, event.cancelled_at, event.cancel_reason = 'cancelled', timezone.now(), reason[:255]
            event.save(update_fields=['status', 'cancelled_at', 'cancel_reason'])
            event.test.is_published = False
            event.test.save(update_fields=['is_published'])
        regs = list(MockRegistration.objects.select_for_update(of=("self",))
                    .filter(test=event.test, status__in=['CONFIRMED', 'PENDING_PAYMENT'])
                    .select_related('payment'))
        refunds = 0
        for reg in regs:
            pay = reg.payment
            if pay and pay.status == 'approved' and pay.amount > 0:
                _, created = EventRefund.objects.get_or_create(
                    registration=reg,
                    defaults={'event': event, 'payment': pay, 'amount': pay.amount, 'reason': reason[:255]})
                refunds += int(created)
            reg.status = 'CANCELLED'
            reg.updated_by = actor
            reg.save(update_fields=['status', 'updated_by', 'updated_at'])
    for r in MockCreditRedemption.objects.filter(test=event.test, status=MockCreditRedemption.ACTIVE):
        refund_mock_credit(r, actor, note=f"Tadbir bekor qilindi: {reason}"[:255])
    _audit(actor, 'update', event, {'status': 'cancelled', 'reason': reason, 'refunds_created': refunds})
    return event


def mark_refund_paid(refund, actor):
    from tests_app.models import MockRegistration
    with transaction.atomic():
        refund = EventRefund.objects.select_for_update().get(pk=refund.pk)
        if refund.status == 'paid':
            return refund
        refund.status, refund.paid_at, refund.paid_by = 'paid', timezone.now(), actor
        refund.save(update_fields=['status', 'paid_at', 'paid_by'])
        MockRegistration.objects.filter(pk=refund.registration_id).update(status='REFUNDED')
        _post(refund.event, 'refund', 'out', refund.amount, f'refund:{refund.pk}', actor,
              f"Registration {refund.registration_id}")
    _audit(actor, 'update', refund, {'status': 'paid', 'amount': str(refund.amount)})
    return refund


# ── Hisobot ────────────────────────────────────────────────────────────────

def _ledger_sum(event, kind):
    return event.ledger.filter(kind=kind).aggregate(s=Sum('amount'))['s'] or ZERO


def event_report(event):
    """bizness.md 7.6 — faqat bazadagi haqiqiy ma'lumotlardan."""
    from premium.models import MockCreditRedemption, Payment
    from tests_app.models import Attempt, MockRegistration

    test = event.test
    regs = MockRegistration.objects.filter(test=test)
    confirmed = regs.filter(status__in=['CONFIRMED', 'REFUNDED', 'CANCELLED'])
    participant_ids = set(Attempt.objects.filter(test=test, is_completed=True)
                          .values_list('profile_id', flat=True))
    paid_ids = set(Payment.objects.filter(test=test, status='approved', amount__gt=0)
                   .values_list('profile_id', flat=True))
    credit_ids = set(MockCreditRedemption.objects.filter(test=test, status=MockCreditRedemption.ACTIVE)
                     .values_list('profile_id', flat=True))
    free_ids = set(regs.filter(status='CONFIRMED').values_list('profile_id', flat=True)) - paid_ids - credit_ids

    gross = Payment.objects.filter(test=test, status='approved').aggregate(s=Sum('amount'))['s'] or ZERO
    refunds_paid = _ledger_sum(event, 'refund')
    refunds_pending = event.refunds.filter(status='pending').aggregate(s=Sum('amount'))['s'] or ZERO
    prizes = _ledger_sum(event, 'prize_payout')
    expenses_by_kind = {r['kind']: r['s'] for r in event.expenses.values('kind').annotate(s=Sum('amount'))}
    payment_fee = expenses_by_kind.get('payment_fee', ZERO)
    other_expenses = sum(v for k, v in expenses_by_kind.items() if k != 'payment_fee') or ZERO
    settlement = getattr(event, 'settlement', None)
    organizer_amount = settlement.organizer_amount if settlement else ZERO
    sponsorship = _ledger_sum(event, 'sponsorship')
    net = sponsorship + gross - refunds_paid - refunds_pending - prizes - payment_fee - other_expenses - organizer_amount

    # Takroriy: shu tadbirdan oldin boshqa jonli mockda qatnashganlar.
    earlier = set(MockRegistration.objects.filter(
        profile_id__in=participant_ids, test__is_live_mock=True,
        registered_at__lt=regs.order_by('registered_at').values_list('registered_at', flat=True).first()
        or timezone.now(),
    ).exclude(test=test).values_list('profile_id', flat=True))
    start = test.scheduled_at or event.created_at
    new_users = (MockRegistration.objects.filter(test=test, profile__user__date_joined__gte=start - timedelta(days=7))
                 .count())
    conversions = (Payment.objects.filter(
        profile_id__in=participant_ids, status='approved', plan__plan_type__in=['lessons', 'pro_max'],
        created_at__gte=start, created_at__lt=start + timedelta(days=14))
        .values('profile_id').distinct().count())

    n = len(participant_ids)
    costs = refunds_paid + prizes + payment_fee + other_expenses + organizer_amount
    return {
        'event_id': event.pk, 'test_id': test.pk, 'title': test.title,
        'event_type': event.event_type, 'status': event.status,
        'registrations': regs.count(),
        'confirmed_registrations': confirmed.count(),
        'participants': n,
        'paid_participants': len(paid_ids),
        'credit_participants': len(credit_ids),
        'free_or_invite_participants': len(free_ids),
        'gross_revenue': str(gross),
        'sponsor': event.sponsor.name if event.sponsor_id else None,
        'sponsorship_received': str(sponsorship),
        'payment_fees': str(payment_fee),
        'refunds_paid': str(refunds_paid),
        'refunds_pending': str(refunds_pending),
        'prize_costs': str(prizes),
        'organizer_commission': str(organizer_amount),
        'other_expenses': str(other_expenses),
        'net_result': str(net),
        'cost_per_participant': str((costs / n).quantize(Decimal('0.01'))) if n else None,
        'repeat_participants': len(earlier),
        'new_users': new_users,
        'premium_conversions_14d': conversions,
    }


# ── Tashkilotchi hisob-kitobi ──────────────────────────────────────────────

def _event_finished(event):
    test = event.test
    end = getattr(test, 'scheduled_end', None) or (
        test.scheduled_at + timedelta(minutes=(test.duration_minutes or 60) + 120) if test.scheduled_at else None)
    return bool(end and timezone.now() >= end)


def approve_share(event, actor, percent=None):
    """7.7: komissiya admin tasdig'isiz hisob-kitobga kirmaydi."""
    if percent is not None:
        event.share_percent = Decimal(str(percent))
        event.full_clean(exclude=['test', 'organizer', 'share_approved_by'])
    event.share_approved_by, event.share_approved_at = actor, timezone.now()
    event.save(update_fields=['share_percent', 'share_approved_by', 'share_approved_at'])
    _audit(actor, 'update', event, {'share_percent': str(event.effective_share_percent)})
    return event


def build_settlement(event, actor):
    if not event.organizer_id:
        raise EventError("Tadbirda tashkilotchi yo'q.")
    if not event.share_approved_at:
        raise EventError("Tashkilotchi ulushi admin tomonidan tasdiqlanmagan.")
    if event.status != 'cancelled' and not _event_finished(event):
        raise EventError("Tadbir hali tugamagan.")
    if event.refunds.filter(status='pending').exists():
        raise EventError("Avval kutilayotgan refundlarni yakunlang.")
    from premium.models import Payment
    with transaction.atomic():
        event = MockEvent.objects.select_for_update().get(pk=event.pk)
        existing = OrganizerSettlement.objects.filter(event=event).first()
        if existing and existing.status != 'draft':
            return existing  # tasdiqlangan hisobni qayta hisoblab bo'lmaydi
        gross = Payment.objects.filter(test=event.test, status='approved').aggregate(s=Sum('amount'))['s'] or ZERO
        refunds = _ledger_sum(event, 'refund')
        prizes = _ledger_sum(event, 'prize_payout')
        expenses = event.expenses.aggregate(s=Sum('amount'))['s'] or ZERO
        base = max(gross - refunds - prizes - expenses, ZERO)
        pct = event.effective_share_percent
        org_amount = (base * pct / Decimal('100')).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        values = dict(organizer=event.organizer, gross_revenue=gross, refunds=refunds, prize_costs=prizes,
                      expenses=expenses, share_base=base, share_percent=pct, organizer_amount=org_amount,
                      platform_amount=base - org_amount)
        settlement, _ = OrganizerSettlement.objects.update_or_create(event=event, defaults=values)
    _audit(actor, 'update', settlement, {k: str(v) for k, v in values.items() if k != 'organizer'})
    return settlement


def approve_settlement(settlement, actor):
    with transaction.atomic():
        s = OrganizerSettlement.objects.select_for_update().get(pk=settlement.pk)
        if s.status == 'draft':
            s.status, s.approved_by, s.approved_at = 'approved', actor, timezone.now()
            s.save(update_fields=['status', 'approved_by', 'approved_at'])
    _audit(actor, 'update', s, {'status': s.status})
    return s


def mark_settlement_paid(settlement, actor, reference):
    if not reference.strip():
        raise EventError("To'lov hujjati raqami majburiy.")
    with transaction.atomic():
        s = OrganizerSettlement.objects.select_for_update().get(pk=settlement.pk)
        if s.status == 'draft':
            raise EventError("Avval hisob-kitobni tasdiqlang.")
        if s.status == 'approved':
            s.status, s.paid_at, s.payout_reference = 'paid', timezone.now(), reference[:100]
            s.save(update_fields=['status', 'paid_at', 'payout_reference'])
            _post(s.event, 'organizer_settlement', 'out', s.organizer_amount, f'settlement:{s.pk}', actor,
                  f"{s.organizer}: {reference}")
    _audit(actor, 'update', s, {'status': s.status, 'reference': reference})
    return s


def organizer_for(user):
    return MockOrganizer.objects.filter(owner=user, status='approved').first()
