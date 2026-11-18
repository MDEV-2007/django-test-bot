"""O'chirilgan o'quvchilar ro'yxati (tombstone) — EduIntelligence ularning analitik
qatorlarini ham o'chirishi uchun. Profilga FK emas: profil o'chirilgandan keyin ham qoladi."""
from django.db import models


class ExportTombstone(models.Model):
    REASON_CHOICES = [
        ('self_service', "O'quvchi o'zi o'chirdi"),
        ('profile_deleted', "Profil admin tomonidan o'chirildi"),
    ]
    profile_id = models.BigIntegerField(unique=True)
    deleted_at = models.DateTimeField(auto_now_add=True, db_index=True)
    reason = models.CharField(max_length=20, choices=REASON_CHOICES)

    class Meta:
        ordering = ['id']
        verbose_name = 'Eksport tombstone'
        verbose_name_plural = 'Eksport tombstonelari'

    def __str__(self):
        return f"profile {self.profile_id} ({self.reason})"


def record_deletion(profile_id, reason):
    ExportTombstone.objects.get_or_create(profile_id=profile_id, defaults={'reason': reason})
