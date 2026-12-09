"""Opt-in daily plan reminder (in-app + Telegram). At most one per student per day.

Only students who turned reminders on (TutorProfile.reminders_enabled) and still have
unfinished tasks in today's accepted plan are contacted. Schedule from cron, e.g. 17:00
Asia/Tashkent:  python manage.py send_plan_reminders
"""
from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from core.models import Notification
from tutor.flags import tutor_enabled
from tutor.models import TutorProfile
from tutor.plans import today_tasks


class Command(BaseCommand):
    help = "Ildiz AI: bugungi rejada bajarilmagan vazifasi bor (rozilik bergan) o'quvchilarga eslatma"

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true')
        parser.add_argument('--limit', type=int, default=1000)

    def handle(self, *args, dry_run=False, limit=1000, **opts):
        today = timezone.localdate()
        site = getattr(settings, 'NEXT_PUBLIC_SITE_URL', 'https://ilmildizi.uz').rstrip('/')
        sent = 0
        qs = (TutorProfile.objects.filter(reminders_enabled=True).exclude(last_reminder_date=today)
              .select_related('profile__user')[:limit])
        for tp in qs:
            profile = tp.profile
            if not tutor_enabled(profile.user):
                continue
            left = [t for t in today_tasks(profile, today) if t.status in ('pending', 'started')]
            if not left:
                continue
            minutes = sum(t.duration_minutes for t in left)
            text = f"Bugungi rejangizda {len(left)} ta vazifa qoldi (~{minutes} daqiqa). Bir qadam ham oldinga siljitadi."
            if dry_run:
                self.stdout.write(f'would notify profile {profile.pk}: {text}')
                continue
            # Claim the day first so a crash or a parallel run cannot double-send.
            if not TutorProfile.objects.filter(pk=tp.pk).exclude(last_reminder_date=today) \
                    .update(last_reminder_date=today):
                continue
            Notification.objects.create(profile=profile, title="Bugungi o'quv reja", message=text, type='system')
            if profile.telegram_id:
                try:
                    from telegrambot.mascot import send_mascot_message
                    send_mascot_message(profile.telegram_id, 'happy', text, reply_markup={'inline_keyboard': [[
                        {'text': 'Rejani ochish', 'web_app': {'url': f'{site}/dashboard'}}]]})
                except Exception as exc:
                    self.stderr.write(f'telegram failed for {profile.pk}: {exc}')
            sent += 1
        self.stdout.write(f'reminders sent: {sent}')
