"""Ichki hisobot: har bir o'quvchi (ism, username, email, Telegram) va uning natijalari.

Faqat o'qiydi. Natija CSV faylga tushadi va EduIntelligence'ga yuborilmaydi: u yerga
eksport psevdonimligicha qoladi, `pseudonym` ustuni ikkalasini solishtirish uchun.
Fayl shaxsiy ma'lumot saqlaydi, git'ga qo'shmang va keraksiz bo'lganda o'chiring.

    python manage.py eduexport_learner_report --out oquvchilar.csv
"""
import csv

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db.models import Avg, Count, Max

from accounts.models import Profile
from eduexport.export import exportable_attempts, pseudonym

HEADER = [
    'pseudonym', 'username', 'full_name', 'email', 'telegram_username',
    'attempts', 'average_score', 'last_attempt', 'weakest_subject', 'weakest_subject_score',
]


def _cell(value):
    # Excel runs a cell that starts with these as a formula; names are user input.
    text = '' if value is None else str(value)
    return f"'{text}" if text.startswith(('=', '+', '-', '@', '\t', '\r')) else text


def rows():
    attempts = exportable_attempts()
    totals = {
        t['profile_id']: t
        for t in attempts.values('profile_id').annotate(
            n=Count('id'), avg=Avg('score'), last=Max('completed_at'))
    }
    weakest = {}
    for s in attempts.values('profile_id', 'test__subject__name').annotate(avg=Avg('score')):
        current = weakest.get(s['profile_id'])
        if s['avg'] is not None and (current is None or s['avg'] < current[1]):
            weakest[s['profile_id']] = (s['test__subject__name'], s['avg'])
    has_secret = bool(settings.EDUEXPORT_PSEUDONYM_SECRET)
    for p in Profile.objects.filter(id__in=totals).select_related('user').order_by('id'):
        t = totals[p.id]
        subject, score = weakest.get(p.id, ('', None))
        yield [
            pseudonym(p.id) if has_secret else '',
            p.user.username, p.user.get_full_name(), p.user.email, p.telegram_username,
            t['n'], None if t['avg'] is None else round(t['avg'], 1),
            t['last'].date().isoformat(), subject, None if score is None else round(score, 1),
        ]


class Command(BaseCommand):
    help = "O'quvchilar ro'yxati va natijalari (shaxsiy ma'lumot bilan) CSV faylga."

    def add_arguments(self, parser):
        parser.add_argument('--out', required=True, help='CSV fayl yo\'li')

    def handle(self, *args, **options):
        count = 0
        # utf-8-sig: Excel o'zbekcha harflarni to'g'ri ochadi.
        with open(options['out'], 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            writer.writerow(HEADER)
            for row in rows():
                writer.writerow([_cell(v) for v in row])
                count += 1
        self.stdout.write(f"{count} ta o'quvchi -> {options['out']}")
