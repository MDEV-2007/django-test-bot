"""Recompute Learner Digital Twin state from answer history (current model version).

Safe to re-run: each learner's state and events for this version are replaced in one
transaction. Works regardless of the enable_learner_twin flag (explicit operator action).

    python manage.py intel_rebuild_twin --profile 12 --profile 15
    python manage.py intel_rebuild_twin --all
"""
from django.core.management.base import BaseCommand, CommandError

from tests_app.models import Attempt

from intelligence.twin import TWIN_VERSION, rebuild


class Command(BaseCommand):
    help = "Learner Digital Twin holatini javoblar tarixidan qayta hisoblaydi."

    def add_arguments(self, parser):
        parser.add_argument('--profile', type=int, action='append', default=[], help='Profile id (repeatable)')
        parser.add_argument('--all', action='store_true', help='Every profile with a completed attempt')

    def handle(self, *args, **opts):
        if opts['all'] == bool(opts['profile']):
            raise CommandError('Give either --all or at least one --profile')
        ids = opts['profile'] or (Attempt.objects.filter(is_completed=True)
                                  .values_list('profile_id', flat=True).distinct().order_by('profile_id'))
        learners = events = 0
        for pid in ids:
            events += rebuild(pid)
            learners += 1
        self.stdout.write(f'{TWIN_VERSION}: {learners} learner(s), {events} event(s) applied')
