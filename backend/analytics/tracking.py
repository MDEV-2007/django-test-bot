"""O'sish analitikasi: kunlik faollik va monetizatsiya hodisalarini yozish.

Ikkala yozuv ham asosiy so'rov oqimini hech qachon buzmasligi kerak — xato bo'lsa
log qilinadi va jim o'tib ketiladi.
"""
import logging

from django.core.cache import cache
from django.utils import timezone

logger = logging.getLogger(__name__)

# Klient (brauzer) yuborishi mumkin bo'lgan hodisalar. Server o'zi yozadiganlari ham
# shu nomlardan foydalanadi, shunda voronka bitta joydan o'qiladi.
CLIENT_EVENTS = {'paywall_view', 'premium_view', 'checkout_view', 'result_view'}
# Learning loop voronkasi: sikl (DailyLearningLoop) bo'yicha bir martalik. Klient bularni
# /api/analytics/event/ orqali emas, /api/v1/loop/event/ orqali yuboradi — sikl serverda aniqlanadi.
LOOP_EVENTS = {'loop_open', 'loop_warmup_continue', 'loop_exit', 'loop_completed'}
# Learning Intelligence (spec A §11): once per object, schema-versioned props.
INTELLIGENCE_EVENTS = {'recommendation_shown', 'recommendation_accepted', 'recommendation_skipped',
                       'mastery_rewarded',
                       # Ildiz AI tutor (engagement only, not learning outcomes).
                       'tutor_plan_generated', 'tutor_plan_accepted', 'tutor_task_completed'}
EVENT_SCHEMA_VERSION = 1
SERVER_EVENTS = CLIENT_EVENTS | LOOP_EVENTS | INTELLIGENCE_EVENTS | {'parent_invoice_sent', 'onboarding_completed'}
ALLOWED_PROP_KEYS = {'feature', 'plan_id', 'source'}


def record_activity(profile):
    """O'quvchining bugungi faolligini bir marta yozadi. Kesh kaliti tufayli bazaga
    kuniga ko'pi bilan bitta so'rov ketadi (ensure_profile_for_user har daqiqada chaqiradi)."""
    if profile is None or profile.pk is None:
        return
    today = timezone.localdate()
    key = f'dau:{profile.pk}:{today.isoformat()}'
    try:
        if not cache.add(key, 1, timeout=26 * 3600):
            return
        from .models import DailyActivity
        DailyActivity.objects.bulk_create(
            [DailyActivity(profile_id=profile.pk, date=today)], ignore_conflicts=True)
    except Exception:  # pragma: no cover — analitika asosiy oqimni to'xtatmasin
        logger.warning('record_activity failed', exc_info=True)


def clean_props(props):
    if not isinstance(props, dict):
        return {}
    out = {}
    for k in ALLOWED_PROP_KEYS:
        v = props.get(k)
        if v is None:
            continue
        out[k] = str(v)[:50]
    return out


def track_event(profile, name, **props):
    if name not in SERVER_EVENTS:
        raise ValueError(f'unknown event: {name}')
    try:
        from .models import ProductEvent
        ProductEvent.objects.create(profile=profile, name=name, props=clean_props(props))
    except Exception:  # pragma: no cover
        logger.warning('track_event failed', exc_info=True)


_SOURCE_ALLOWED = set('abcdefghijklmnopqrstuvwxyz0123456789_-.')


def clean_source(raw):
    """Havoladan kelgan belgini xavfsiz qisqa nomga aylantiradi: kichik harf,
    faqat [a-z0-9_-.], ko'pi bilan 64 belgi. Bo'sh bo'lsa — None."""
    if not raw:
        return None
    value = ''.join(ch for ch in str(raw).strip().lower() if ch in _SOURCE_ALLOWED)[:64]
    return value or None


def record_signup_source(profile, raw_source, referred=False):
    """Faqat yangi profil uchun, bir marta (birinchi tegish) yoziladi. Referal kod bilan
    kelganlar `referral` deb belgilanadi: har bir o'quvchining shaxsiy kodi alohida
    manba bo'lib jadvalni to'ldirib yubormasin."""
    source = 'referral' if referred else clean_source(raw_source)
    if not source or profile is None or profile.pk is None:
        return
    try:
        from .models import SignupSource
        SignupSource.objects.get_or_create(profile=profile, defaults={'source': source})
    except Exception:  # pragma: no cover
        logger.warning('record_signup_source failed', exc_info=True)


def track_loop_event(profile, loop, name, stage=None):
    """Sikl hodisasini bir marta yozadi: `loop_open` va `loop_warmup_continue` — sikl uchun bitta,
    `loop_exit` — sikl va bosqich uchun bitta. Takroriy chaqiruv jim o'tadi (unique `dedup_key`)."""
    if name not in LOOP_EVENTS:
        raise ValueError(f'unknown loop event: {name}')
    if profile is None or loop is None:
        return
    stage = stage or loop.current_stage
    key = f'{name}:{loop.pk}' + (f':{stage}' if name == 'loop_exit' else '')
    try:
        from .models import ProductEvent
        ProductEvent.objects.bulk_create(
            [ProductEvent(profile=profile, name=name, dedup_key=key,
                          props={'loop_id': loop.pk, 'cycle': loop.cycle_number, 'stage': stage})],
            ignore_conflicts=True,
        )
    except Exception:  # pragma: no cover — analitika asosiy oqimni to'xtatmasin
        logger.warning('track_loop_event failed', exc_info=True)


def track_once(profile, name, dedup_key, **props):
    """Idempotent server event: a repeat with the same dedup_key is ignored."""
    if name not in INTELLIGENCE_EVENTS:
        raise ValueError(f'unknown intelligence event: {name}')
    try:
        from .models import ProductEvent
        ProductEvent.objects.bulk_create(
            [ProductEvent(profile=profile, name=name, dedup_key=f'{name}:{dedup_key}'[:80],
                          props={**props, 'v': EVENT_SCHEMA_VERSION})],
            ignore_conflicts=True,
        )
    except Exception:  # pragma: no cover — analitika asosiy oqimni to'xtatmasin
        logger.warning('track_once failed', exc_info=True)
