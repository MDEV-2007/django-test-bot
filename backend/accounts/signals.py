"""Referral bonusi: taklif qilingan o'quvchi birinchi testini tugatganda (bizness.md 12.3).
Signal — chunki test tugashining bir nechta yo'li bor (oddiy test, CEFR, sinf mocki, vaqt tugashi)."""
import logging

from django.db.models.signals import post_save
from django.dispatch import receiver

logger = logging.getLogger(__name__)


@receiver(post_save, sender='tests_app.Attempt')
def referral_bonus_on_first_completed_attempt(sender, instance, **kwargs):
    if not instance.is_completed or not instance.profile_id:
        return
    try:
        from .models import Profile
        from .referrals import grant_referral_bonus
        profile = Profile.objects.only('id', 'referred_by_id').get(pk=instance.profile_id)
        if profile.referred_by_id:
            grant_referral_bonus(profile)
    except Exception:
        logger.exception("Referral bonus berilmadi: attempt %s", instance.pk)
