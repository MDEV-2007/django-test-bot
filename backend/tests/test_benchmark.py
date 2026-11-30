"""Evaluation metrics, PFA and the intel_benchmark command."""
from io import StringIO
import json
import random

from django.core.management import call_command
from django.test import SimpleTestCase

from intelligence.models_math import evaluation as ev, pfa

from .test_learner_twin import TwinTestBase, enable_twin
from intelligence import twin


class MetricTests(SimpleTestCase):
    def test_known_values(self):
        self.assertEqual(ev.auc([0, 0, 1, 1], [0.1, 0.4, 0.35, 0.8]), 0.75)
        self.assertEqual(ev.auc([1, 1], [0.2, 0.3]), None)
        self.assertEqual(ev.auc([0, 1, 0, 1], [0.5, 0.5, 0.5, 0.5]), 0.5)  # ties
        self.assertAlmostEqual(ev.brier([1, 0], [0.8, 0.4]), (0.04 + 0.16) / 2)
        self.assertAlmostEqual(ev.log_loss([1], [0.5]), 0.6931471805599453)
        self.assertEqual(ev.accuracy([1, 0, 1], [0.9, 0.2, 0.4]), 2 / 3)
        ece, table = ev.calibration([1, 0, 1, 1], [0.95, 0.95, 0.05, 0.05])
        self.assertAlmostEqual(ece, 0.5 * 0.45 + 0.5 * 0.95)
        self.assertEqual(len(table), 2)


class PFATests(SimpleTestCase):
    def test_features_count_prior_outcomes_only(self):
        rows = pfa.features([(1, 'k', True), (1, 'k', False), (1, 'k', True), (2, 'k', True)])
        self.assertEqual([(s, f) for _, s, f, _ in rows], [(0, 0), (1, 0), (1, 1), (0, 0)])

    def test_learns_that_practice_helps(self):
        r = random.Random(7)
        obs = [(i, 'k', r.random() < min(0.95, 0.2 + 0.08 * t)) for i in range(80) for t in range(10)]
        model = pfa.fit(pfa.features(obs))
        self.assertGreater(model['gamma'], 0)
        self.assertGreater(pfa.predict(model, 'k', 8, 1), pfa.predict(model, 'k', 0, 0))


class BenchmarkCommandTests(TwinTestBase):
    def test_runs_end_to_end(self):
        enable_twin()
        from .factories import make_user
        users = [self.profile] + [make_user(username=f'u{i}')[1]
                                  for i in range(12)]
        for n, prof in enumerate(users):
            for k in range(3):
                twin.record_attempt(self.attempt([(q, (n + k + j) % 3 != 0) for j, q in enumerate(self.q)],
                                                 profile=prof).id)
        out = StringIO()
        call_command('intel_benchmark', stdout=out)
        result = json.loads(out.getvalue())
        self.assertEqual(result['observations'], 13 * 3 * 3)
        for model in ('baseline', 'bkt', 'pfa'):
            self.assertIn('brier', result[model])


class DuplicateReportTests(TwinTestBase):
    def test_groups_identical_text_within_subject(self):
        from intelligence.management.commands.intel_duplicate_questions import duplicate_groups
        from .factories import make_question
        a = make_question(subject=self.subject, body='<p>Amir Temur qachon   tug‘ilgan?</p>')
        b = make_question(subject=self.subject, body="Amir Temur qachon tug'ilgan?")
        groups = duplicate_groups(self.subject.name)
        self.assertIn(sorted([a.id, b.id]), [sorted(v) for v in groups.values()])
