"""Ma'lumot saqlash muddati (bizness.md 14.2, docs/data-retention.md).

- Lid: LEAD_RETENTION_DAYS dan eski lidlarning shaxsiy maydonlari (ism, telefon, Telegram,
  zaif mavzular, prognoz ball, izoh) anonimlashtiriladi. Qator o'chirilmaydi: kampaniya
  statistikasi, billing ledger va e'tirozlar unga bog'langan.
- AdEvent: AD_EVENT_RETENTION_DAYS dan eski hodisalar o'chiriladi (foydalanuvchi bog'langan).
  Kampaniyadagi umrbod hisoblagichlar (impressions_count/clicks_count) saqlanadi.

Ochiq e'tirozi bor lidga tegilmaydi. Default — dry-run; yozish uchun --apply.
"""
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

ANON_NAME = "[o'chirilgan]"


class Command(BaseCommand):
    help = "Muddati o'tgan reklama lidlarini anonimlashtiradi va eski AdEvent'larni o'chiradi."

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true', help="O'zgarishlarni yozish (aks holda dry-run)")

    def handle(self, *args, **opts):
        from b2b_ads.models import AdEvent, StudentLeadSubmission
        lead_days = int(getattr(settings, 'LEAD_RETENTION_DAYS', 365))
        event_days = int(getattr(settings, 'AD_EVENT_RETENTION_DAYS', 400))
        now = timezone.now()
        leads = (StudentLeadSubmission.objects.filter(created_at__lt=now - timedelta(days=lead_days))
                 .exclude(full_name=ANON_NAME).exclude(dispute__status='open'))
        events = AdEvent.objects.filter(day__lt=(now - timedelta(days=event_days)).date())
        n_leads, n_events = leads.count(), events.count()
        if opts['apply']:
            leads.update(full_name=ANON_NAME, phone_number='', telegram_username='', weakest_topics='',
                         predicted_dtm_score='', note='')
            events.delete()
        prefix = '' if opts['apply'] else '[DRY-RUN] '
        self.stdout.write(f"{prefix}Lidlar anonimlashtirildi: {n_leads} (>{lead_days} kun); "
                          f"AdEvent o'chirildi: {n_events} (>{event_days} kun)")
