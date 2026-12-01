"""Experiment engine, stats and the adaptive-revision arm."""
from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.test import SimpleTestCase
from django.utils import timezone

from intelligence import experiments
from intelligence.models import Experiment
from intelligence.models_math import stats
from tests_app.models import RevisionItem
from tests_app.revision import promote

from .factories import make_user
from .test_learner_twin import TwinTestBase


class StatsTests(SimpleTestCase):
    def test_known_values(self):
        lo, hi = stats.wilson_interval(8, 10)
        self.assertAlmostEqual(lo, 0.4902, places=3)
        self.assertAlmostEqual(hi, 0.9433, places=3)
        z, p = stats.two_proportion_test(60, 100, 40, 100)
        self.assertAlmostEqual(z, 2.8284, places=3)
        self.assertAlmostEqual(p, 0.00468, places=4)
        self.assertAlmostEqual(stats.cohens_h(0.6, 0.4), 0.4027, places=3)
        self.assertEqual(stats.required_n_per_arm(0.5, 0.5), float('inf'))
        self.assertEqual(stats.required_n_per_arm(0.6, 0.4), 49)


class ExperimentTests(TwinTestBase):
    def setUp(self):
        super().setUp()
        self.exp = Experiment.objects.create(key='adaptive-revision', hypothesis='h', arms=['leitner', 'adaptive'])

    def test_no_assignment_unless_running(self):
        self.assertIsNone(experiments.arm_for(self.profile, 'adaptive-revision'))
        self.assertFalse(self.exp.assignments.exists())

    def test_assignment_is_deterministic_and_sticky(self):
        experiments.start(self.exp)
        arm = experiments.arm_for(self.profile, 'adaptive-revision')
        self.assertIn(arm, self.exp.arms)
        self.exp.arms = list(reversed(self.exp.arms))
        self.exp.save()
        self.assertEqual(experiments.arm_for(self.profile, 'adaptive-revision'), arm)  # sticky
        arms = {experiments.arm_for(make_user(username=f'x{i}')[1], 'adaptive-revision') for i in range(20)}
        self.assertEqual(arms, {'leitner', 'adaptive'})

    def _promoted_days(self):
        item = RevisionItem.objects.create(profile=self.profile, question=self.q[0], subject=self.subject, box=1)
        now = timezone.now()
        promote(item, now)
        return (item.due_at - now).days

    def test_leitner_unchanged_outside_the_adaptive_arm(self):
        self.assertEqual(self._promoted_days(), 3)  # box 1 -> 2: Leitner BOX_DAYS[2]

    def test_adaptive_arm_uses_forgetting_interval(self):
        experiments.start(self.exp)
        from intelligence.models import ExperimentAssignment
        ExperimentAssignment.objects.create(experiment=self.exp, profile=self.profile, arm='adaptive')
        days = self._promoted_days()
        self.assertTrue(1 <= days <= 60)

    def test_report_runs(self):
        experiments.start(self.exp)
        experiments.arm_for(self.profile, 'adaptive-revision')
        out = StringIO()
        call_command('intel_experiment_report', 'adaptive-revision', stdout=out)
        self.assertIn('adaptive-revision [running]', out.getvalue())
