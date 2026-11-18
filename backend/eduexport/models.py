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


class ExportChange(models.Model):
    """Change log written by database triggers on tests_app_attempt / _attemptanswer
    (eduexport contract v1.2.0, G2). `id` is the strictly increasing change sequence.

    Triggers catch every write path, including QuerySet.update() and
    save(update_fields=...), which bypass Django signals and auto_now fields.
    Only completed attempts (and answers of completed attempts) are logged.
    """
    ENTITY_CHOICES = [('attempt', 'Attempt'), ('answer', 'AttemptAnswer')]
    OP_CHOICES = [('I', 'insert'), ('U', 'update'), ('D', 'delete')]

    id = models.BigAutoField(primary_key=True)
    entity = models.CharField(max_length=10, choices=ENTITY_CHOICES)
    op = models.CharField(max_length=1, choices=OP_CHOICES)
    record_id = models.BigIntegerField()
    attempt_id = models.BigIntegerField(db_index=True)
    question_id = models.BigIntegerField(null=True, blank=True)
    changed_at = models.DateTimeField()

    class Meta:
        ordering = ['id']
        verbose_name = "Eksport o'zgarishi"
        verbose_name_plural = "Eksport o'zgarishlari"
