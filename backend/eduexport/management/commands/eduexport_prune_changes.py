"""Delete change-log rows older than N days (default 90).

A consumer that has not synced within that window must take a new `change_head` and
re-run the snapshot; nothing else depends on old change rows.
"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from eduexport.models import ExportChange


class Command(BaseCommand):
    help = "Eski eduexport o'zgarish yozuvlarini o'chiradi (standart: 90 kundan eski)."

    def add_arguments(self, parser):
        parser.add_argument('--keep-days', type=int, default=90)
        parser.add_argument('--batch', type=int, default=10_000)

    def handle(self, *args, keep_days, batch, **options):
        cutoff = timezone.now() - timedelta(days=keep_days)
        total = 0
        while True:
            ids = list(
                ExportChange.objects.filter(changed_at__lt=cutoff)
                .order_by('id').values_list('id', flat=True)[:batch]
            )
            if not ids:
                break
            total += ExportChange.objects.filter(id__in=ids).delete()[0]
        self.stdout.write(f"{total} ta o'zgarish yozuvi o'chirildi.")
