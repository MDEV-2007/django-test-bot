import logging
import secrets
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import PartnerAttribution, PartnerCommission, PartnerProgram

logger = logging.getLogger(__name__)
CODE_PREFIX = 'P-'
_ALPHABET = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789'


class PartnerError(Exception):
    pass


def _flag():
    from premium.entitlements import flag_enabled
    return flag_enabled('partner_program_enabled')


def _audit(user, action, obj, changes):
    from premium.entitlements import _audit as audit
    audit(user, action, obj, changes)


def is_partner_code(code):
    return (code or '').strip().upper().startswith(CODE_PREFIX)


def _new_code():
    for _ in range(20):
        code = CODE_PREFIX + ''.join(secrets.choice(_ALPHABET) for _ in range(6))
        if not PartnerProgram.objects.filter(code=code).exists():
            return code
    raise RuntimeError("Hamkor kodi yaratilmadi")


def apply_for_program(center):
    program, _ = PartnerProgram.objects.get_or_create(center=center, defaults={'code': _new_code()})
    return program


def resolve(code):
    """Faol hamkor dasturi yoki None (bayroq o'chiq, kod noto'g'ri yoki tasdiqlanmagan)."""
    if not _flag() or not is_partner_code(code):
        return None
    return (PartnerProgram.objects.select_related('center')
            .filter(code=code.strip().upper(), status='approved', center__status='approved').first())


def attribute_signup(profile, code):
    """Faqat yangi akkaunt yaratilayotganda chaqiriladi (accounts.referrals.apply_referral).
    O'z markazining egasi o'zini o'zi jalb qila olmaydi."""
    program = resolve(code)
    if program is None or program.center.owner_id == profile.user_id:
        return None
    try:
        with transaction.atomic():
            return PartnerAttribution.objects.create(profile=profile, program=program)
    except IntegrityError:
        return None


def record_commission(payment):
    """Payment.apply_to_profile() dan. Faqat bog'langan, muddati o'tmagan, faol hamkorga
    va haqiqiy pullik to'lovga. Takroriy chaqiruv ikkinchi komissiya yaratmaydi."""
    base = Decimal(str(payment.amount or 0))
    if base <= 0:
        return None
    attr = (PartnerAttribution.objects.select_related('program')
            .filter(profile_id=payment.profile_id).first())
    if attr is None:
        return None
    program = attr.program
    if (program.status != 'approved' or program.commission_percent <= 0
            or timezone.now() > attr.created_at + timedelta(days=program.attribution_days)):
        return None
    amount = (base * program.commission_percent / Decimal('100')).quantize(
        Decimal('0.01'), rounding=ROUND_HALF_UP)
    try:
        with transaction.atomic():
            return PartnerCommission.objects.create(
                program=program, payment=payment, base_amount=base,
                percent=program.commission_percent, amount=amount)
    except IntegrityError:
        return None


def approve_program(program, actor, percent):
    percent = Decimal(str(percent))
    if not (Decimal('0') <= percent <= Decimal('50')):
        raise PartnerError("Komissiya 0–50% oralig'ida.")
    program.commission_percent, program.status = percent, 'approved'
    program.approved_by, program.approved_at = actor, timezone.now()
    program.save(update_fields=['commission_percent', 'status', 'approved_by', 'approved_at'])
    _audit(actor, 'update', program, {'status': 'approved', 'percent': str(percent)})
    return program


def suspend_program(program, actor):
    program.status = 'suspended'
    program.save(update_fields=['status'])
    _audit(actor, 'update', program, {'status': 'suspended'})
    return program


def review_commission(commission, actor, action, reference='', note=''):
    """pending -> approved -> paid; pending/approved -> void (sabab bilan)."""
    with transaction.atomic():
        c = PartnerCommission.objects.select_for_update().get(pk=commission.pk)
        now = timezone.now()
        if action == 'approve' and c.status == 'pending':
            c.status, c.reviewed_by, c.reviewed_at = 'approved', actor, now
        elif action == 'paid':
            if c.status != 'approved':
                raise PartnerError("Faqat tasdiqlangan komissiya to'lanadi.")
            if not reference.strip():
                raise PartnerError("To'lov hujjati raqami majburiy.")
            c.status, c.paid_at, c.payout_reference = 'paid', now, reference[:100]
        elif action == 'void' and c.status in ('pending', 'approved'):
            if not note.strip():
                raise PartnerError("Bekor qilish sababi majburiy.")
            c.status, c.reviewed_by, c.reviewed_at, c.note = 'void', actor, now, note[:255]
        elif action not in ('approve', 'paid', 'void'):
            raise PartnerError("Noma'lum amal.")
        c.save()
    _audit(actor, 'update', c, {'status': c.status, 'reference': reference, 'note': note[:255]})
    return c


def program_summary(program):
    from django.db.models import Count, Sum
    by_status = {r['status']: {'count': r['n'], 'amount': str(r['s'])}
                 for r in program.commissions.values('status').annotate(n=Count('id'), s=Sum('amount'))}
    return {
        'code': program.code,
        'status': program.status,
        'commission_percent': str(program.commission_percent),
        'attribution_days': program.attribution_days,
        'disclosure': program.disclosure,
        'signups': program.attributions.count(),
        'paying_students': program.commissions.exclude(status='void').values('payment__profile').distinct().count(),
        'commissions': by_status,
    }
