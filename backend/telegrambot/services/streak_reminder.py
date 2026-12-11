import logging
import time
from datetime import timedelta
from django.utils import timezone
from django.conf import settings
from django.core.cache import cache
from django.db import IntegrityError

from accounts.models import Profile
from core.models import StreakReminderLog
from telegrambot.mascot import send_mascot_message

logger = logging.getLogger(__name__)

BLOCKED_KEY = 'tg_blocked:{chat_id}'
BLOCKED_TTL = 90 * 86400
REENGAGE_DAYS = (3, 7, 21)  # one nudge on each of these inactive days, then silence
ACTIVATION_WINDOW = timedelta(days=7)


def _is_blocked(profile):
    return bool(cache.get(BLOCKED_KEY.format(chat_id=profile.telegram_id)))


def _note_failure(profile, res):
    # 403 = the user blocked the bot; stop messaging them instead of retrying every night.
    if res.get('error_code') == 403:
        cache.set(BLOCKED_KEY.format(chat_id=profile.telegram_id), '1', BLOCKED_TTL)


def send_unified_streak_reminders(mode: str = 'all', dry_run: bool = False, limit: int = 500, stdout=None):
    """
    O'quvchilarga aqlli Telegram eslatmalarini yuboruvchi yagona unifikatsiyalangan servis.
    StreakReminderLog orqali kunlik takrorlanishdan (deduplication) 100% himoyalangan.
    """
    def log(msg: str):
        if stdout:
            stdout.write(msg)
        else:
            logger.info(msg)

    today = timezone.localdate()
    now = timezone.now()
    yesterday_cutoff = now - timedelta(hours=18)
    yesterday = today - timedelta(days=1)

    site_url = getattr(settings, 'NEXT_PUBLIC_SITE_URL', 'https://ilmildizi.uz').rstrip('/')

    sent_streak = 0
    sent_activation = 0
    sent_reengage = 0
    failed_count = 0

    # 0. Uzilgan seriyalarni 0 ga tushirish — aks holda ketganlarga "xavfda" deyilardi.
    if not dry_run:
        from shop.services import decay_stale_streaks
        log(f"[Streak decay] {decay_stale_streaks(today)} ta uzilgan seriya 0 ga tushirildi.\n")

    # 1. STREAK SAVER: kecha faol bo'lib, bugun hali kirmaganlar (seriya haqiqatan bugun uziladi)
    if mode in ('all', 'streak'):
        streak_candidates = (
            Profile.objects.filter(
                telegram_id__isnull=False,
                streak__gt=0,
                last_active_date=yesterday,
            )
            .exclude(streak_reminders__date=today)
            .select_related('user')[:limit]
        )
        total_streak = streak_candidates.count()
        log(f"[Streak Saver] {total_streak} ta o'quvchi topildi.\n")

        if not dry_run:
            for profile in streak_candidates:
                # DB logi mavjudligini qayta tekshiramiz
                if StreakReminderLog.objects.filter(profile=profile, date=today).exists() or _is_blocked(profile):
                    continue

                name = profile.user.first_name or profile.user.username or "O'quvchi"
                streak = profile.streak

                text = (
                    f"Salom, <b>{name}</b>! 🔥\n\n"
                    f"⏳ <b>{streak} kunlik ketma-ketligingiz (streak)</b> bugun o'chib qolish xavfida!\n\n"
                    f"Bugungi zanjir uzilmasligi va olovingiz yonib turishi uchun hoziroq 1 ta test ishlang 👇"
                )

                reply_markup = {
                    "inline_keyboard": [
                        [
                            {
                                "text": "🔥 Olovni saqlab qolish",
                                "web_app": {"url": f"{site_url}/dashboard"},
                            }
                        ]
                    ]
                }

                res = send_mascot_message(profile.telegram_id, 'missing', text, reply_markup=reply_markup)
                if res.get('ok'):
                    sent_streak += 1
                    try:
                        StreakReminderLog.objects.create(profile=profile, date=today)
                    except IntegrityError:
                        pass
                else:
                    failed_count += 1
                    _note_failure(profile, res)
                time.sleep(0.04)

    # 2. D1 ACTIVATION: 18+ soat oldin ro'yxatdan o'tgan, lekin 0 ta test tugatganlar
    if mode in ('all', 'activation'):
        activation_candidates = (
            Profile.objects.filter(
                telegram_id__isnull=False,
                role='student',
                user__date_joined__lte=yesterday_cutoff,
                user__date_joined__gte=now - ACTIVATION_WINDOW,
            )
            .exclude(attempts__is_completed=True)
            .select_related('user')
            .distinct()[:limit]
        )
        total_act = activation_candidates.count()
        log(f"[D1 Activation] 0 ta test ishlagan {total_act} ta yangi o'quvchi topildi.\n")

        if not dry_run:
            for profile in activation_candidates:
                cache_key = f"retention:d1_act:{profile.id}"
                if cache.get(cache_key) or _is_blocked(profile):
                    continue

                name = profile.user.first_name or profile.user.username or "Do'stim"

                text = (
                    f"Assalomu alaykum, <b>{name}</b>! 🎯\n\n"
                    f"IlmIldizi'dagi ilk <b>3 daqiqalik ekspress testingiz</b> sizni kutmoqda!\n\n"
                    f"• Bor-yo'g'i 5 ta qiziqarli savol\n"
                    f"• O'z darajangizni aniqlaysiz\n"
                    f"• <b>+50 Tanga</b> bonus yutib olasiz\n\n"
                    f"Bilimingizni sinab ko'rishga tayyormisiz? 👇"
                )

                reply_markup = {
                    "inline_keyboard": [
                        [
                            {
                                "text": "🚀 3 daqiqalik testni boshlash",
                                "web_app": {"url": f"{site_url}/tests"},
                            }
                        ],
                        [
                            {
                                "text": "⚔️ 1v1 Arena'da kuch sinashish",
                                "web_app": {"url": f"{site_url}/battles"},
                            }
                        ]
                    ]
                }

                res = send_mascot_message(profile.telegram_id, 'hero', text, reply_markup=reply_markup)
                if res.get('ok'):
                    sent_activation += 1
                    cache.set(cache_key, '1', 86400 * 3)
                else:
                    failed_count += 1
                    _note_failure(profile, res)
                time.sleep(0.04)

    # 3. RE-ENGAGEMENT: 3, 7 va 21 kun kirmaganlarga bittadan xabar, keyin jim.
    if mode in ('all', 'reengage'):
        reengage_candidates = (
            Profile.objects.filter(
                telegram_id__isnull=False,
                role='student',
                last_active_date__in=[today - timedelta(days=d) for d in REENGAGE_DAYS],
                attempts__is_completed=True,
            )
            .select_related('user')
            .distinct()[:limit]
        )
        total_re = reengage_candidates.count()
        log(f"[Re-engagement] 3/7/21 kun kirmagan {total_re} ta o'quvchi topildi.\n")

        if not dry_run:
            for profile in reengage_candidates:
                cache_key = f"retention:reengage:{profile.id}:{profile.last_active_date}"
                if cache.get(cache_key) or _is_blocked(profile):
                    continue

                name = profile.user.first_name or profile.user.username or "O'quvchi"

                text = (
                    f"Salom, <b>{name}</b>! ⚡️\n\n"
                    f"Sizni sog'indik! Bugun 5 daqiqalik mashq bilan bilimingizni yangilab oling.\n\n"
                    f"Yangi Milliy sertifikat savollari va 1v1 Battle Arena sizni kutmoqda. "
                    f"Davom etamizmi? 🌱"
                )

                reply_markup = {
                    "inline_keyboard": [
                        [
                            {
                                "text": "⚔️ 1v1 Jang yoki Testga kirish",
                                "web_app": {"url": f"{site_url}/battles"},
                            }
                        ]
                    ]
                }

                res = send_mascot_message(profile.telegram_id, 'comeback', text, reply_markup=reply_markup)
                if res.get('ok'):
                    sent_reengage += 1
                    cache.set(cache_key, '1', 86400 * 2)
                else:
                    failed_count += 1
                    _note_failure(profile, res)
                time.sleep(0.04)

    result_summary = {
        'sent_streak': sent_streak,
        'sent_activation': sent_activation,
        'sent_reengage': sent_reengage,
        'failed_count': failed_count,
        'dry_run': dry_run,
    }
    return result_summary
