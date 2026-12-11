"""Xatolar dastasi uchun takrorlash jadvali (Leitner qutilari).

To'g'ri takrorlash savolni keyingi qutiga o'tkazadi va u keyingi safar 1 / 3 / 7 kundan keyin
chiqadi; MASTER_BOX ga yetganda o'zlashtirilgan hisoblanadi. Xato javob savolni 0-qutiga
qaytaradi va u darhol takrorlashga chiqadi. `due_at` NULL — "hozir takrorlash kerak".
"""
from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

BOX_DAYS = [0, 1, 3, 7]
MASTER_BOX = len(BOX_DAYS)  # 4 ta ketma-ket to'g'ri takrorlash (≈ 11 kun)


# Kunlik takrorlash me'yori: navbat minglab bo'lsa ham bir kunda shuncha savol beriladi,
# me'yor bajarilgach tavsiya yangi mavzuga o'tadi (audit LI-01).
DAILY_REVISION_CAP = 15


def quota_left(profile, now=None):
    """Bugun yana nechta takrorlash berilishi mumkin."""
    from .models import RevisionAttempt
    day_start = timezone.localtime(now or timezone.now()).replace(hour=0, minute=0, second=0, microsecond=0)
    done = RevisionAttempt.objects.filter(profile=profile, answered_at__gte=day_start).count()
    return max(0, DAILY_REVISION_CAP - done)


def due_q(now=None):
    """Takrorlash vaqti kelgan yozuvlar filtri."""
    return Q(due_at__isnull=True) | Q(due_at__lte=now or timezone.now())


def promote(item, now=None):
    """To'g'ri takrorlash: keyingi quti yoki o'zlashtirildi. Saqlanmaydi — o'zgargan maydonlar
    ro'yxatini qaytaradi."""
    now = now or timezone.now()
    item.box = min(item.box + 1, MASTER_BOX)
    item.mastered = item.box >= MASTER_BOX
    days = BOX_DAYS[min(item.box, len(BOX_DAYS) - 1)]
    if not item.mastered:
        from intelligence.revision_policy import adaptive_days
        days = adaptive_days(item) or days  # None unless the learner is in the adaptive arm
    item.due_at = None if item.mastered else now + timedelta(days=days)
    item.last_reviewed_at = now
    return ['box', 'mastered', 'due_at', 'last_reviewed_at']


def reset_fields():
    """Xato javob: 0-quti, darhol takrorlanadi (update()/defaults uchun)."""
    return {'box': 0, 'due_at': None, 'mastered': False}
