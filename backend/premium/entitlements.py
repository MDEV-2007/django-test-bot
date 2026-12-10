"""Monetizatsiya huquqlarining YAGONA manbai: kim qaysi mockga kira oladi, PRO MAX
kreditlari qanday beriladi, sarflanadi va qaytariladi, qaysi tarif hozir sotuvda.

Qoidalar (bizness.md 6.4, 21.2-21.3):
- PRO obuna mock testlarni ochmaydi. Istisno: o'zgarish oldidan PRO olganlar
  (`Profile.legacy_pro_mock_until`) va staff/superadmin.
- PRO MAX har 30 kunlik davr uchun `plan.monthly_mock_credits` ta kredit beradi.
  Kredit faqat o'z davri ichida ishlaydi va keyingisiga o'tmaydi.
- Bitta test bitta kredit; bir xil test uchun qayta start/parallel so'rov ikkinchi
  kreditni sarflamaydi (MockCreditRedemption unikal + profil qatori qulfi).
- Jonli (maxsus) Respublika Mock faqat admin `mock_credit_allowed` qo'ygan bo'lsa.
- Bayroqlar faqat YANGI xarid/berishni to'xtatadi; berilgan kreditlar ishlayveradi.
"""
import logging
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import F, Sum
from django.utils import timezone

logger = logging.getLogger(__name__)

CREDIT_PERIOD_DAYS = 30

# Tarif turi -> uni sotuvga chiqaradigan bayroq(lar).
PLAN_FLAGS = {
    'lessons': ('premium_enabled',),
    'pro_max': ('pro_max_enabled', 'mock_credit_system_enabled'),
    'mock_test': ('mock_single_purchase_enabled',),
}
FLAG_DEFAULTS = {
    'premium_enabled': True,
    'mock_single_purchase_enabled': True,
    'pro_max_enabled': False,
    'mock_credit_system_enabled': False,
    'republic_mock_enabled': True,
    'organizer_platform_enabled': False,
    'partner_program_enabled': False,
    'b2b_insights_enabled': False,
}


def flag_enabled(key):
    from panel.models import FeatureFlag
    row = FeatureFlag.get_all_cached().get(key)
    if row is None:
        return FLAG_DEFAULTS.get(key, False)
    return bool(row.get('is_enabled'))


def plan_on_sale(plan):
    return plan.is_active and all(flag_enabled(k) for k in PLAN_FLAGS.get(plan.plan_type, ()))


def plans_on_sale(qs):
    return [p for p in qs if plan_on_sale(p)]


def _audit(user, action, obj, changes):
    from panel.models import AuditLog
    try:
        AuditLog.objects.create(user=user, action=action, model_name=obj.__class__.__name__,
                                object_id=str(obj.pk), object_repr=str(obj)[:300], changes=changes)
    except Exception:  # audit yozilmasa ham pul operatsiyasi bekor qilinmaydi; ledger bor
        logger.exception("AuditLog yozilmadi: %s %s", obj.__class__.__name__, obj.pk)


# ── Mock kirish ─────────────────────────────────────────────────────────────

def pro_unlocks_all_mocks(profile):
    if profile.is_privileged:
        return True
    until = profile.legacy_pro_mock_until
    return bool(until and until > timezone.now() and profile.has_active_premium_lessons)


def credit_eligible(test):
    """Standart premium mock — kredit bilan ochiladi. Jonli maxsus tadbir — faqat ruxsat bo'lsa."""
    if not test.is_premium or test.is_random:
        return False
    if test.price is not None and test.price <= 0:
        return False
    return (not test.is_live_mock) or test.mock_credit_allowed


def _usable_periods(profile_id, now=None):
    from .models import MockCreditPeriod
    now = now or timezone.now()
    return MockCreditPeriod.objects.filter(
        profile_id=profile_id, starts_at__lte=now, ends_at__gt=now,
        credits_used__lt=F('credits_total'),
    ).order_by('ends_at', 'id')


def available_mock_credits(profile):
    agg = _usable_periods(profile.pk).aggregate(t=Sum('credits_total'), u=Sum('credits_used'))
    return (agg['t'] or 0) - (agg['u'] or 0)


def credit_summary(profile):
    from .models import MockCreditPeriod
    now = timezone.now()
    current = (MockCreditPeriod.objects.filter(profile=profile, starts_at__lte=now, ends_at__gt=now)
               .order_by('ends_at').first())
    return {
        'available': available_mock_credits(profile),
        'period_total': current.credits_total if current else 0,
        'period_used': current.credits_used if current else 0,
        'period_ends_at': current.ends_at if current else None,
    }


# ── Kredit berish / sarflash / qaytarish ───────────────────────────────────

def grant_mock_credits(payment, starts_at):
    """To'lov tasdiqlanganda chaqiriladi. Takroriy chaqiruv yangi kredit bermaydi
    (payment+period_index unikal). Plan muddati 30 kundan uzun bo'lsa — har 30 kunga
    alohida davr (har oy uchun alohida limit, ustma-ust emas)."""
    from .models import MockCreditPeriod, MockCreditTransaction
    plan = payment.plan
    per_period = plan.monthly_mock_credits
    if not per_period or plan.duration_days <= 0:
        return []
    end_of_plan = starts_at + timedelta(days=plan.duration_days)
    created, index, cursor = [], 0, starts_at
    while cursor < end_of_plan:
        period_end = min(cursor + timedelta(days=CREDIT_PERIOD_DAYS), end_of_plan)
        try:
            with transaction.atomic():
                period, is_new = MockCreditPeriod.objects.get_or_create(
                    payment=payment, period_index=index,
                    defaults={'profile_id': payment.profile_id, 'starts_at': cursor,
                              'ends_at': period_end, 'credits_total': per_period},
                )
                if is_new:
                    MockCreditTransaction.objects.create(
                        profile_id=payment.profile_id, period=period, kind='grant', amount=per_period,
                        actor=payment.reviewed_by, note=f"To'lov #{payment.pk}")
                    created.append(period)
        except IntegrityError:
            pass  # parallel approve allaqachon yaratgan
        cursor, index = period_end, index + 1
    for period in created:
        _audit(payment.reviewed_by, 'create', period, {'credits': period.credits_total, 'payment': payment.pk})
    return created


def redeem_mock_credit(profile, test, actor=None):
    """Testni bitta kredit bilan ochadi. Natija: MockCreditRedemption yoki None
    (kredit yo'q / test kreditga mos emas). Idempotent: shu test allaqachon kredit
    bilan ochilgan bo'lsa, yangi kredit sarflanmaydi."""
    from accounts.models import Profile
    from .models import MockCreditPeriod, MockCreditRedemption, MockCreditTransaction
    if not credit_eligible(test):
        return None
    with transaction.atomic():
        # Profil qatori qulfi — bir o'quvchining barcha kredit operatsiyalarini navbatga qo'yadi.
        Profile.objects.select_for_update().only('id').get(pk=profile.pk)
        existing = MockCreditRedemption.objects.select_for_update().filter(profile=profile, test=test).first()
        if existing and existing.status == MockCreditRedemption.ACTIVE:
            return existing
        period = _usable_periods(profile.pk).select_for_update().first()
        if period is None:
            return None
        # Shartli UPDATE — balans hech qachon manfiy bo'lmaydi (CheckConstraint ham himoya).
        if not MockCreditPeriod.objects.filter(pk=period.pk, credits_used__lt=F('credits_total')) \
                .update(credits_used=F('credits_used') + 1):
            return None
        if existing:
            existing.status, existing.period = MockCreditRedemption.ACTIVE, period
            existing.save(update_fields=['status', 'period', 'updated_at'])
            redemption = existing
        else:
            redemption = MockCreditRedemption.objects.create(profile=profile, test=test, period=period)
        MockCreditTransaction.objects.create(
            profile=profile, period=period, redemption=redemption, kind='consume', amount=-1,
            actor=actor, note=f"Test #{test.pk}")
    _audit(actor, 'create', redemption, {'kind': 'consume', 'test': test.pk, 'period': period.pk})
    return redemption


def refund_mock_credit(redemption, actor, note=''):
    """Admin: texnik xato yoki bekor qilingan tadbir uchun kreditni qaytaradi.
    Kredit O'Z davriga qaytadi — davr tugagan bo'lsa, u qayta ishlatib bo'lmaydi
    (non-rollover). Test ham yana qulflanadi. Qaytadi: True — qaytarildi."""
    from .models import MockCreditPeriod, MockCreditRedemption, MockCreditTransaction
    with transaction.atomic():
        r = MockCreditRedemption.objects.select_for_update().get(pk=redemption.pk)
        if r.status != MockCreditRedemption.ACTIVE:
            return False
        if not MockCreditPeriod.objects.filter(pk=r.period_id, credits_used__gt=0) \
                .update(credits_used=F('credits_used') - 1):
            return False
        r.status = MockCreditRedemption.REFUNDED
        r.save(update_fields=['status', 'updated_at'])
        MockCreditTransaction.objects.create(
            profile_id=r.profile_id, period_id=r.period_id, redemption=r, kind='refund', amount=1,
            actor=actor, note=note[:255])
    _audit(actor, 'update', r, {'kind': 'refund', 'note': note[:255]})
    return True


def unlock_test(profile, test, unlocked_ids=None):
    """(ochiqmi, kredit_sarflandimi). Boshqa yo'llar bilan yopiq premium test uchun
    mavjud kredit avtomatik sarflanadi — bizness.md: "Mock boshlanishida bitta kredit"."""
    from .models import unlocked_test_ids
    if unlocked_ids is None:
        unlocked_ids = unlocked_test_ids(profile)
    if (not test.is_premium or (test.price is not None and test.price <= 0)
            or profile.premium_mock_test_unlocked or pro_unlocks_all_mocks(profile)
            or test.id in unlocked_ids):
        return True, False
    used = redeem_mock_credit(profile, test) is not None
    return used, used


# ── AI limitlari (Ildizbek, AI Mentor) ─────────────────────────────────────
# Free va PRO bir xil Learner Twin va kontekstdan foydalanadi; tarif faqat kunlik hajmni va
# qo'shimcha imkoniyatlarni (rasm/ovoz) belgilaydi. Backend shu yerdan tekshiradi.
AI_LIMITS = {
    'free': {'chat_per_day': 30, 'plans_per_day': 15, 'lessons_per_day': 3, 'multimodal_per_day': 0},
    'pro': {'chat_per_day': 150, 'plans_per_day': 15, 'lessons_per_day': 20, 'multimodal_per_day': 20},
    'pro_max': {'chat_per_day': 150, 'plans_per_day': 15, 'lessons_per_day': 20, 'multimodal_per_day': 20},
    'staff': {'chat_per_day': 150, 'plans_per_day': 15, 'lessons_per_day': 20, 'multimodal_per_day': 20},
}


def ai_tier(profile):
    from .models import MockCreditPeriod
    if profile.is_privileged or getattr(profile, 'is_superadmin', False):
        return 'staff'
    if not profile.has_active_premium_lessons:
        return 'free'
    now = timezone.now()
    if MockCreditPeriod.objects.filter(profile=profile, starts_at__lte=now, ends_at__gt=now).exists():
        return 'pro_max'
    return 'pro'


def ai_limits(profile):
    tier = ai_tier(profile)
    return {'tier': tier, **AI_LIMITS[tier]}


def ai_quota_allowed(user_id, kind, limit):
    """Counts one use of `kind` today and says whether it is still within `limit`."""
    from django.core.cache import cache
    key = f"ai_quota:{kind}:{user_id}:{timezone.localdate().isoformat()}"
    try:
        count = cache.incr(key)
    except ValueError:
        cache.set(key, 1, 60 * 60 * 26)
        count = 1
    return count <= limit
