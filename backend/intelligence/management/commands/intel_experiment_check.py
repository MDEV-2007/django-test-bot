"""Check running experiments for significance and graduate/stop them (Phase 3).

    python manage.py intel_experiment_check
    python manage.py intel_experiment_check --auto-stop
"""
import json
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from intelligence.models import Experiment, ModelParameterSet
from intelligence.models_math import stats
from tests_app.models import RevisionAttempt

MIN_REVIEWS_PER_ARM = 30
P_THRESHOLD = 0.05
MIN_EFFECT = 0.2


class Command(BaseCommand):
    help = "Running tajribalarni tekshirish va natijalarni baholash."

    def add_arguments(self, parser):
        parser.add_argument('--auto-stop', action='store_true',
                            help='Significance ga erishgan tajribalarni avtomatik stop')

    def handle(self, *args, auto_stop, **opts):
        now = timezone.now()
        self.stdout.write(f'== {now:%F %T} intel_experiment_check')

        running = Experiment.objects.filter(status=Experiment.RUNNING)
        self.stdout.write(f'running experiments: {running.count()}')

        for exp in running:
            self.stdout.write(f'\n--- {exp.key} (started {exp.started_at}) ---')
            result = analyze_experiment(exp, now)
            self.stdout.write(json.dumps(result, indent=1, default=str))

            if result.get('conclusion') and auto_stop:
                exp.status = Experiment.STOPPED
                exp.stopped_at = now
                exp.save(update_fields=['status', 'stopped_at'])
                ModelParameterSet.objects.update_or_create(
                    name=f'experiment_{exp.key}', version='result-1.0.0',
                    defaults={
                        'params': {},
                        'metrics': result,
                        'trained_at': now,
                        'dataset_version': f'{exp.key} auto-stopped',
                    })
                self.stdout.write(f'AUTO-STOPPED: {result["conclusion"]}')

        self.stdout.write(f'\n== {timezone.now():%F %T} done')


def analyze_experiment(exp, now=None):
    """Analyze one running experiment. Returns conclusion dict."""
    now = now or timezone.now()
    if not exp.arms or len(exp.arms) < 2:
        return {'error': 'need 2+ arms'}

    control = exp.arms[0]
    control_pids = list(exp.assignments.filter(arm=control).values_list('profile_id', flat=True))
    control_qs = RevisionAttempt.objects.filter(
        profile_id__in=control_pids, answered_at__gte=exp.started_at or now)
    control_n = control_qs.count()
    control_x = control_qs.filter(is_correct=True).count()

    arms_data = []
    conclusion = None
    for arm in exp.arms[1:]:
        pids = list(exp.assignments.filter(arm=arm).values_list('profile_id', flat=True))
        qs = RevisionAttempt.objects.filter(
            profile_id__in=pids, answered_at__gte=exp.started_at or now)
        n, x = qs.count(), qs.filter(is_correct=True).count()

        arm_result = {
            'arm': arm, 'learners': len(pids), 'reviews': n,
            'correct_rate': round(x / n, 3) if n else None,
        }

        if n >= MIN_REVIEWS_PER_ARM and control_n >= MIN_REVIEWS_PER_ARM:
            z, p = stats.two_proportion_test(x, n, control_x, control_n)
            h = stats.cohens_h(x / n, control_x / control_n) if n and control_n else 0
            arm_result['z'] = round(z, 3)
            arm_result['p'] = round(p, 4)
            arm_result['h'] = round(h, 3)

            if p < P_THRESHOLD and abs(h) >= MIN_EFFECT:
                if z > 0:
                    conclusion = f'{arm} significantly better than {control} (p={p:.4f}, h={h:.3f})'
                else:
                    conclusion = f'{arm} significantly worse than {control} (p={p:.4f}, h={h:.3f})'

        arms_data.append(arm_result)

    days_running = (now - exp.started_at).days if exp.started_at else 0
    underpowered = all(
        a.get('reviews', 0) < MIN_REVIEWS_PER_ARM for a in arms_data
    ) and days_running > 30

    return {
        'key': exp.key,
        'days_running': days_running,
        'control': {'arm': control, 'learners': len(control_pids),
                    'reviews': control_n, 'correct_rate': round(control_x / control_n, 3) if control_n else None},
        'arms': arms_data,
        'conclusion': conclusion,
        'underpowered': underpowered,
    }
