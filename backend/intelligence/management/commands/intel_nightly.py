"""Nightly Learning Intelligence job (cron): auto-tag untagged questions subject by
subject within the AI quota, then rebuild the Twin if anything changed.

    python manage.py intel_nightly --subjects "Tarix" --limit 100
"""
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.utils import timezone

from tests_app.models import Subject

from intelligence import topic_suggest


class Command(BaseCommand):
    help = "Tungi ish: mavzularni avtomatik bog'lash va Twin'ni qayta hisoblash."

    def add_arguments(self, parser):
        parser.add_argument('--subjects', default='Tarix', help='Comma-separated subject names, in order')
        parser.add_argument('--limit', type=int, default=100, help='Questions per subject')

    def handle(self, *args, subjects, limit, **opts):
        self.stdout.write(f'== {timezone.now():%F %T} intel_nightly')
        applied = 0
        for name in [n.strip() for n in subjects.split(',') if n.strip()]:
            subject = Subject.objects.filter(name=name).first()
            if subject is None:
                self.stdout.write(f'{name}: no such subject')
                continue
            rows = list(topic_suggest.iter_autotag(subject, limit, apply=True))
            done = sum(1 for r in rows if r[3])
            applied += done
            self.stdout.write(f'{name} [{topic_suggest._model_label()}]: {len(rows)} asked, {done} applied, '
                              f'{topic_suggest.candidates(subject).count()} left')
            if len(rows) < limit and len(rows) >= 3 and all(a is None and b is None for _, a, b, _ in rows[-3:]):
                self.stdout.write('AI quota spent for all tagging models — stopping until tomorrow')
                break
        if applied:  # new tags can give learners their first evidence: rebuild everyone
            call_command('intel_rebuild_twin', '--all', stdout=self.stdout)
