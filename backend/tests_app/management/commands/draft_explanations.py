"""Izohsiz savollar uchun AI qoralama izohlari (panelda tasdiqlanguncha o'quvchiga ko'rinmaydi).

    python manage.py draft_explanations --limit 50
    python manage.py draft_explanations --count   # faqat nechta qolganini ko'rsatadi
"""
from django.core.management.base import BaseCommand

from tests_app import explanation_drafts


class Command(BaseCommand):
    help = "Izohsiz savollarga AI qoralama izoh yozadi (status: pending)."

    def add_arguments(self, parser):
        parser.add_argument('--limit', type=int, default=50)
        parser.add_argument('--count', action='store_true', help="Faqat nomzodlar sonini ko'rsatish.")

    def handle(self, *args, limit=50, count=False, **opts):
        left = explanation_drafts.candidates().count()
        self.stdout.write(f"Izohsiz nomzod savollar: {left}")
        if count:
            return
        written, skipped = explanation_drafts.generate(max(1, min(limit, 500)))
        self.stdout.write(self.style.SUCCESS(f"Qoralama yozildi: {written}, o'tkazib yuborildi: {skipped}."))
