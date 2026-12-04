"""Offline bandit evaluation on logged NBA recommendation data (Phase 3).

    python manage.py intel_bandit_eval
    python manage.py intel_bandit_eval --days 60
"""
import json
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from intelligence.models import LearnerSkillEvent, Recommendation
from intelligence.models_math import bandit
from intelligence.twin import TWIN_VERSION


class Command(BaseCommand):
    help = "Logged NBA tavsiyalardan offline bandit baholash."

    def add_arguments(self, parser):
        parser.add_argument('--days', type=int, default=30, help='Oxirgi N kun tavsiyalarini baholash')

    def handle(self, *args, days, **opts):
        now = timezone.now()
        since = now - timedelta(days=days)
        self.stdout.write(f'== {now:%F %T} intel_bandit_eval (last {days}d)')

        logged = build_logged_data(since)
        self.stdout.write(f'logged entries: {len(logged)}')

        if len(logged) < 20:
            self.stdout.write('insufficient logged data for evaluation')
            return

        results = bandit.evaluate_all(logged)
        self.stdout.write('\n--- Policy comparison ---')
        for name, (avg, n) in sorted(results.items()):
            self.stdout.write(f'{name}: avg_reward={avg}, matched={n}')

        # Current rules baseline
        rewards = [r for _, r in logged]
        baseline = sum(rewards) / len(rewards) if rewards else 0
        self.stdout.write(f'\nrules baseline: avg_reward={round(baseline, 4)}, n={len(logged)}')

        self.stdout.write(f'\n== {timezone.now():%F %T} done')


def build_logged_data(since):
    """Build (action, reward) tuples from accepted recommendations.
    Reward = mastery delta within 24h after acceptance (clamped to [0, 1])."""
    recs = Recommendation.objects.filter(
        accepted_at__isnull=False, accepted_at__gte=since,
    ).select_related('target_topic')

    logged = []
    for rec in recs:
        events = LearnerSkillEvent.objects.filter(
            profile_id=rec.profile_id, model_version=TWIN_VERSION,
            created_at__gte=rec.accepted_at,
            created_at__lte=rec.accepted_at + timedelta(hours=24),
        )
        if rec.target_topic_id:
            events = events.filter(topic_id=rec.target_topic_id)
        events = events.order_by('created_at')
        if not events.exists():
            logged.append((rec.action_type, 0.0))
            continue
        first_p = events.first().p_before
        last_p = events.last().p_after
        delta = max(0.0, min(1.0, last_p - first_p))
        logged.append((rec.action_type, delta))

    return logged
