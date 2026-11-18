from django.db.models.signals import pre_delete
from django.dispatch import receiver

from accounts.models import Profile

from .models import record_deletion


@receiver(pre_delete, sender=Profile, dispatch_uid='eduexport_profile_tombstone')
def profile_deleted(sender, instance, **kwargs):
    record_deletion(instance.pk, 'profile_deleted')
