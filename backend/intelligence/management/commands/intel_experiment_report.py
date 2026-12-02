"""Per-arm outcome of an experiment (read-only). Outcome = correctness of revision reviews
answered after the learner's assignment — a retention proxy; 7/30-day delayed tests on
new items are the target design once traffic allows (spec A §14).

    python manage.py intel_experiment_report adaptive-revision
"""
from django.core.management.base import BaseCommand, CommandError

from tests_app.models import RevisionAttempt

from intelligence.models import Experiment
from intelligence.models_math import stats


class Command(BaseCommand):
    help = "Tajriba guruhlari natijasi va statistik test."

    def add_arguments(self, parser):
        parser.add_argument('key')

    def handle(self, *args, key, **opts):
        exp = Experiment.objects.filter(key=key).first()
        if exp is None:
            raise CommandError(f'No experiment {key}')
        # Aggregate per-learner first (each learner = one data point), then compare arms.
        # Previous version counted individual reviews, violating independence (reviews
        # within a learner are correlated).
        arm_rates = {}  # arm -> list of per-learner correctness rates
        arm_raw = {}    # arm -> (total_reviews, total_correct, n_learners)
        for a in exp.assignments.all():
            qs = RevisionAttempt.objects.filter(profile_id=a.profile_id, answered_at__gte=a.assigned_at)
            n = qs.count()
            x = qs.filter(is_correct=True).count() if n else 0
            rn, rx, rl = arm_raw.get(a.arm, (0, 0, 0))
            arm_raw[a.arm] = (rn + n, rx + x, rl + 1)
            if n > 0:
                arm_rates.setdefault(a.arm, []).append(x / n)
        self.stdout.write(f'{exp.key} [{exp.status}] {exp.hypothesis}')
        control = exp.arms[0] if exp.arms else None
        for arm in exp.arms:
            rn, rx, learners = arm_raw.get(arm, (0, 0, 0))
            rates = arm_rates.get(arm, [])
            if rn:
                lo, hi = stats.wilson_interval(rx, rn)
                mean_rate = sum(rates) / len(rates) if rates else 0
                line = (f'{arm}: learners {learners} ({len(rates)} with reviews), '
                        f'reviews {rn}, pooled {rx / rn:.3f} [{lo:.3f}, {hi:.3f}], '
                        f'mean per-learner {mean_rate:.3f}')
            else:
                line = f'{arm}: learners {learners}, no reviews yet'
            if arm != control and rates and arm_rates.get(control):
                cn, cx, _ = arm_raw[control]
                z, p = stats.two_proportion_test(rx, rn, cx, cn)
                line += f' | vs {control}: z {z:.2f}, p {p:.3f}, h {stats.cohens_h(rx / rn, cx / cn):.3f}'
                line += f' (pooled; per-learner test needs ≥20 learners/arm)'
            self.stdout.write(line)
