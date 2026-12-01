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
        rows = {}
        for a in exp.assignments.all():
            qs = RevisionAttempt.objects.filter(profile_id=a.profile_id, answered_at__gte=a.assigned_at)
            n, x, _ = rows.get(a.arm, (0, 0, 0))
            rows[a.arm] = (n + qs.count(), x + qs.filter(is_correct=True).count(), _ + 1)
        self.stdout.write(f'{exp.key} [{exp.status}] {exp.hypothesis}')
        control = exp.arms[0] if exp.arms else None
        for arm in exp.arms:
            n, x, learners = rows.get(arm, (0, 0, 0))
            lo, hi = stats.wilson_interval(x, n)
            line = f'{arm}: learners {learners}, reviews {n}, correct {x / n:.3f} [{lo:.3f}, {hi:.3f}]' if n \
                else f'{arm}: learners {learners}, no reviews yet'
            if arm != control and n and rows.get(control, (0,))[0]:
                cn, cx, _ = rows[control]
                z, p = stats.two_proportion_test(x, n, cx, cn)
                line += f' | vs {control}: z {z:.2f}, p {p:.3f}, h {stats.cohens_h(x / n, cx / cn):.3f}'
            self.stdout.write(line)
