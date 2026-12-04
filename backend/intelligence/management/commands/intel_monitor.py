"""Weekly model health monitor: checks BKT prediction accuracy on recent data,
compares to stored baseline, logs alert if degraded. Read-only.

    python manage.py intel_monitor
    python manage.py intel_monitor --days 14 --save-baseline
"""
import json
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from intelligence.models import LearnerSkillEvent, LearnerSkillState, ModelParameterSet
from intelligence.models_math import bkt, evaluation
from intelligence.twin import TWIN_VERSION


class Command(BaseCommand):
    help = "BKT prediction sifatini tekshiradi, baseline bilan solishtiradi."

    def add_arguments(self, parser):
        parser.add_argument('--days', type=int, default=7, help='Oxirgi N kun eventlarini baholash')
        parser.add_argument('--save-baseline', action='store_true', help='Hozirgi metrikani baseline sifatida saqlash')

    def handle(self, *args, days, save_baseline, **opts):
        now = timezone.now()
        since = now - timedelta(days=days)
        self.stdout.write(f'== {now:%F %T} intel_monitor (last {days}d)')

        events = list(
            LearnerSkillEvent.objects
            .filter(model_version=TWIN_VERSION, created_at__gte=since)
            .values_list('p_before', 'is_correct', named=True)
        )
        if len(events) < 20:
            self.stdout.write(f'insufficient events: {len(events)} (need 20+)')
            return

        y = [int(e.is_correct) for e in events]
        p = [float(e.p_before) for e in events]
        metrics = evaluation.report(y, p)
        self.stdout.write(f'events: {metrics["n"]}')
        self.stdout.write(json.dumps(metrics, indent=1))

        # Twin health
        health = twin_health(since, now)
        self.stdout.write(f'\n--- Twin health ---')
        self.stdout.write(json.dumps(health, indent=1))

        # Compare to baseline
        baseline = ModelParameterSet.objects.filter(name='monitor_baseline').order_by('-created_at').first()
        if baseline and baseline.metrics:
            b = baseline.metrics
            degraded = []
            if metrics.get('log_loss') and b.get('log_loss') and metrics['log_loss'] > b['log_loss'] * 1.15:
                degraded.append(f"log_loss: {b['log_loss']} -> {metrics['log_loss']} (+{metrics['log_loss']/b['log_loss']*100-100:.0f}%)")
            if metrics.get('ece') and b.get('ece') and metrics['ece'] > b['ece'] * 1.25:
                degraded.append(f"ece: {b['ece']} -> {metrics['ece']}")
            if metrics.get('auc') and b.get('auc') and metrics['auc'] < b['auc'] * 0.9:
                degraded.append(f"auc: {b['auc']} -> {metrics['auc']}")
            if degraded:
                self.stderr.write(f'ALERT: model degradation detected:')
                for d in degraded:
                    self.stderr.write(f'  {d}')
            else:
                self.stdout.write('baseline comparison: OK')

        if save_baseline:
            ModelParameterSet.objects.update_or_create(
                name='monitor_baseline', version='monitor-1.0.0',
                defaults={
                    'params': {},
                    'metrics': {**metrics, 'health': health},
                    'trained_at': now,
                    'dataset_version': f'{len(events)} events, {days}d window',
                    'code_version': TWIN_VERSION,
                })
            self.stdout.write('saved as baseline')

        self.stdout.write(f'\n== {timezone.now():%F %T} done')


def twin_health(since, now):
    """Twin system health metrics."""
    states = LearnerSkillState.objects.filter(model_version=TWIN_VERSION)
    events = LearnerSkillEvent.objects.filter(model_version=TWIN_VERSION)

    total_states = states.count()
    total_learners = states.values('profile').distinct().count()
    stale_cutoff = now - timedelta(days=30)
    stale_learners = (states.values('profile').distinct()
                      .exclude(profile__in=states.filter(last_practiced_at__gte=stale_cutoff)
                               .values('profile')).count()) if total_learners else 0

    events_period = events.filter(created_at__gte=since)
    event_rate = events_period.count()
    from django.db.models import Count
    event_sources = dict(events_period.values_list('source').annotate(n=Count('id')))

    from intelligence.twin import LOW_CONFIDENCE
    low_conf_share = round(states.filter(confidence__lt=LOW_CONFIDENCE).count() / total_states, 3) if total_states else None

    return {
        'total_learners': total_learners,
        'total_states': total_states,
        'stale_learners_30d': stale_learners,
        'event_rate_period': event_rate,
        'event_sources': event_sources,
        'low_confidence_share': low_conf_share,
    }
