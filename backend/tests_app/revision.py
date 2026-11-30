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


def due_q(now=None):
    """Takrorlash vaqti kelgan yozuvlar filtri."""
    return Q(due_at__isnull=True) | Q(due_at__lte=now or timezone.now())


def promote(item, now=None):
    """To'g'ri takrorlash: keyingi quti yoki o'zlashtirildi. Saqlanmaydi — o'zgargan maydonlar
    ro'yxatini qaytaradi."""
    now = now or timezone.now()
    item.box = min(item.box + 1, MASTER_BOX)
    item.mastered = item.box >= MASTER_BOX
    item.due_at = None if item.mastered else now + timedelta(days=BOX_DAYS[item.box])
    item.last_reviewed_at = now
    return ['box', 'mastered', 'due_at', 'last_reviewed_at']


def reset_fields():
    """Xato javob: 0-quti, darhol takrorlanadi (update()/defaults uchun)."""
    return {'box': 0, 'due_at': None, 'mastered': False}
