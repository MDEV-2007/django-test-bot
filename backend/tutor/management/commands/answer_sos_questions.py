"""Cron (every ~10 min): Ildizbek explains SOS questions nobody answered in 15 minutes.

Runs only when the `ildizbek_sos` flag is fully on; --force for a one-off run during beta
(e.g. the existing backlog: --force --max-age-days 60).
"""
from datetime import timedelta

from django.core.management.base import BaseCommand

from tutor import sos


class Command(BaseCommand):
    help = "Ildizbek: javobsiz SOS savollarga tushuntirish yozadi"

    def add_arguments(self, parser):
        parser.add_argument('--limit', type=int, default=20)
        parser.add_argument('--max-age-days', type=int, default=7)
        parser.add_argument('--force', action='store_true', help="flag beta bo'lsa ham ishlatish")

    def handle(self, *args, limit, max_age_days, force, **opts):
        if not (force or sos.queue_enabled()):
            self.stdout.write("ildizbek_sos to'liq yoqilmagan — o'tkazildi.")
            return
        done = failed = 0
        for post in sos.pending_posts(limit=limit, max_age=timedelta(days=max_age_days)):
            try:
                sos.answer(post.pk)
                done += 1
            except sos.SosLimit as exc:
                self.stdout.write(str(exc))
                break
            except sos.SosError as exc:
                failed += 1
                self.stdout.write(f"post {post.pk}: {exc}")
        self.stdout.write(f"javob yozildi: {done}, o'tkazildi: {failed}")
