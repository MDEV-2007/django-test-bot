"""Sovrin `PAID` bo'lganda ledger yozuvi. Signal orqali: panel, teacher va Django admin —
qaysi yo'l bilan o'zgartirilsa ham yozuv tushadi; idempotency_key takrorni to'xtatadi."""
import logging

from django.db.models.signals import post_save
from django.dispatch import receiver

logger = logging.getLogger(__name__)


@receiver(post_save, sender='tests_app.MockRegistration')
def prize_paid_to_ledger(sender, instance, **kwargs):
    if instance.prize_status != 'PAID':
        return
    try:
        from .services import record_prize_payout
        record_prize_payout(instance, actor=instance.updated_by)
    except Exception:
        logger.exception("Sovrin ledgerga yozilmadi: registration %s", instance.pk)
