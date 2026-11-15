"""Referral (viral loop) domain logic — kept out of views so it's reusable from the
website, the Telegram bot, and the Mini App login paths, and unit-testable without HTTP.

Mechanics: a referral link/code carries a Profile's `referral_code`. When a BRAND NEW
account is created with that code, both sides get +REFERRAL_BONUS_COINS coins, once,
forever — enforced at the database level by ReferralBonus.referred being a OneToOneField
(see accounts.models), not just by the check in `apply_referral` below.
"""
import secrets

from django.db import transaction

from .models import Profile, ReferralBonus

REFERRAL_BONUS_COINS = 10

# Excludes visually ambiguous characters (0/O, 1/I/L) so a code read aloud or hand-typed
# from a screenshot doesn't get mistyped.
_CODE_ALPHABET = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789'
_CODE_LENGTH = 8


def generate_referral_code() -> str:
    return ''.join(secrets.choice(_CODE_ALPHABET) for _ in range(_CODE_LENGTH))


def ensure_referral_code(profile: Profile) -> str:
    """Return this profile's referral code, generating and persisting one if it doesn't
    have one yet. Lazy generation means every pre-existing profile is backfilled on first
    use instead of needing a data migration."""
    if profile.referral_code:
        return profile.referral_code
    # Collision odds are astronomically low (32^8 codes), but loop anyway rather than trust it.     
    for _ in range(10):
        code = generate_referral_code()
        if not Profile.objects.filter(referral_code=code).exists():
            profile.referral_code = code
            profile.save(update_fields=['referral_code'])
            return code
    raise RuntimeError("Could not generate a unique referral code")


def get_referral_link(profile: Profile, request=None) -> str:
    """Ulashish uchun to'liq havola.

    Ro'yxatdan o'tish sahifasi endi Django'da emas, Next.js frontendida (`/register`).
    Shuning uchun manzil `reverse()` bilan emas, `FRONTEND_URL` (yoki `WEBAPP_URL`)
    asosida quriladi; sozlama bo'lmasa — joriy so'rov hosti ishlatiladi.
    """
    from django.conf import settings

    code = ensure_referral_code(profile)
    path = f'/register?ref={code}'
    base = (getattr(settings, 'FRONTEND_URL', '') or getattr(settings, 'WEBAPP_URL', '') or '').rstrip('/')
    if base:
        return f'{base}{path}'
    if request is not None:
        return request.build_absolute_uri(path)
    return path


def get_telegram_deep_link(profile: Profile) -> str:
    """t.me/<bot>?start=CODE deep link, or '' if TELEGRAM_BOT_USERNAME isn't configured.

    Used instead of the website link when sharing from INSIDE the Telegram Mini App: a
    plain website URL opened from Telegram's share sheet just opens a browser, dropping the
    recipient out of Telegram entirely, whereas this deep link reopens Telegram itself and
    triggers the bot's /start handler (which applies the referral and offers the Mini App)."""
    from django.conf import settings

    username = (getattr(settings, 'TELEGRAM_BOT_USERNAME', '') or '').lstrip('@')
    if not username:
        return ''
    code = ensure_referral_code(profile)
    return f'https://t.me/{username}?start={code}'


@transaction.atomic
def apply_referral(new_profile: Profile, code: str) -> Profile | None:
    """Link `new_profile` to the referrer identified by `code` and award coins to both
    sides. Returns the referrer profile on success, or None if the code is invalid, the
    user is referring themselves, or `new_profile` was already referred (already linked or
    already has a bonus row) — all silent no-ops, since a bad/missing code should never
    block signup.

    Must be called ONLY at account-creation time (new_profile.referred_by is still None) —
    callers are responsible for that, since applying it later would let an existing user
    farm bonuses by "discovering" a code after the fact.
    """
    code = (code or '').strip().upper()
    if code.startswith('P-'):
        # Ta'lim markazi hamkorlik havolasi (partners app) — o'quvchi-o'quvchi bonusi emas.
        from partners.services import attribute_signup
        attribute_signup(new_profile, code)
        return None
    if not code or new_profile.referred_by_id is not None:
        return None

    referrer = Profile.objects.select_for_update().filter(referral_code=code).first()
    if referrer is None or referrer.pk == new_profile.pk:
        return None
    if ReferralBonus.objects.filter(referred=new_profile).exists():
        return None  # already rewarded (defensive; OneToOneField would also raise below)

    new_profile.referred_by = referrer
    new_profile.save(update_fields=['referred_by'])
    # Tanga HOZIR berilmaydi (bizness.md 12.3): faqat taklif qilingan o'quvchi birinchi
    # testini tugatganda — grant_referral_bonus(). Bo'sh akkaunt bilan tanga yig'ib bo'lmaydi.

    # O'qituvchi-orqali-sinf (Feature 1): agar taklif qilgan odam o'qituvchi bo'lsa,
    # o'quvchi avtomatik uning sinfiga bog'lanadi. Alohida "sinf kodi" o'ylab topilmadi —
    # o'qituvchi allaqachon bor referral kodini/Telegram deep-linkini tarqatadi, shuning
    # uchun o'qituvchi uchun qo'shimcha qadam yo'q.
    if referrer.role == 'teacher' or referrer.is_teacher:
        from teacher.models import TeacherStudent
        TeacherStudent.objects.get_or_create(student=new_profile, defaults={'teacher': referrer})

    return referrer


def grant_referral_bonus(referred: Profile) -> bool:
    """Taklif qilingan o'quvchi birinchi testini tugatganda ikkala tomonga bonus. Bir marta
    (ReferralBonus.referred OneToOne); taklif qiluvchiga kunlik limit (audit AUTH-009).
    Qaytadi: bonus hozir berildimi."""
    from django.db import IntegrityError
    if referred.referred_by_id is None or ReferralBonus.objects.filter(referred=referred).exists():
        return False
    try:
        with transaction.atomic():
            ReferralBonus.objects.create(referrer_id=referred.referred_by_id, referred=referred,
                                         coins_awarded=REFERRAL_BONUS_COINS)
            from core.reward_caps import claim_daily_reward
            referrer = Profile.objects.get(pk=referred.referred_by_id)
            if claim_daily_reward(referrer.pk, 'referral_bonus'):
                referrer.add_coins(REFERRAL_BONUS_COINS)
            Profile.objects.get(pk=referred.pk).add_coins(REFERRAL_BONUS_COINS)
    except IntegrityError:
        return False  # parallel tugatish allaqachon bergan
    return True


def referral_stats(profile: Profile) -> dict:
    """Summary for the profile page / dashboard: how many people this profile has
    referred and how many coins that has earned them so far."""
    count = profile.referral_bonuses_given.count()
    return {
        'referral_count': count,
        'coins_earned': count * REFERRAL_BONUS_COINS,
    }
