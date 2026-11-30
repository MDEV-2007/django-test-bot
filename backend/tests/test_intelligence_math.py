"""Unit tests for intelligence/models_math (pure math, no database)."""
import math

from django.test import SimpleTestCase

from intelligence.models_math import bkt, confidence, forgetting

P = bkt.BKTParams()  # L0=0.2, T=0.1, G=0.2, S=0.1


class BKTTests(SimpleTestCase):
    def test_hand_computed_steps(self):
        # correct: 0.18 / (0.18 + 0.16) = 0.529412 ; + 0.470588 * 0.1
        self.assertAlmostEqual(bkt.posterior(0.2, True, P), 0.18 / 0.34)
        self.assertAlmostEqual(bkt.update(0.2, True, P), 0.576470588, places=8)
        # wrong: 0.02 / (0.02 + 0.64) = 0.030303 ; + 0.969697 * 0.1
        self.assertAlmostEqual(bkt.update(0.2, False, P), 0.127272727, places=8)
        self.assertAlmostEqual(bkt.predict_correct(0.2, P), 0.34)

    def test_direction_and_bounds(self):
        for p in (0.0, 0.01, 0.5, 0.99, 1.0):
            up, down = bkt.posterior(p, True, P), bkt.posterior(p, False, P)
            self.assertGreaterEqual(up, p - 1e-12)
            self.assertLessEqual(down, p + 1e-12)
            for v in (up, down, bkt.update(p, True, P), bkt.update(p, False, P)):
                self.assertTrue(0.0 <= v <= 1.0)

    def test_weight_tempers_evidence(self):
        full = bkt.posterior(0.2, True, P, weight=1.0)
        half = bkt.posterior(0.2, True, P, weight=0.5)
        self.assertTrue(0.2 < half < full)
        self.assertAlmostEqual(half, 0.2 * 0.9 ** 0.5 / (0.2 * 0.9 ** 0.5 + 0.8 * 0.2 ** 0.5))

    def test_trace_is_deterministic_replay(self):
        obs = [(True, 1.0), (False, 1.0), (True, 0.5), (True, 1.0)]
        out = bkt.trace(obs, P)
        self.assertEqual(out, bkt.trace(obs, P))
        p = P.p_init
        for (c, w), got in zip(obs, out):
            p = bkt.update(p, c, P, w)
            self.assertEqual(got, p)

    def test_repeated_correct_converges_up(self):
        out = bkt.trace([(True, 1.0)] * 20, P)
        self.assertGreater(out[-1], 0.99)

    def test_invalid_input_rejected(self):
        with self.assertRaises(ValueError):
            bkt.BKTParams(p_guess=0.6, p_slip=0.5)
        with self.assertRaises(ValueError):
            bkt.BKTParams(p_init=1.2)
        with self.assertRaises(ValueError):
            bkt.update(1.5, True, P)
        with self.assertRaises(ValueError):
            bkt.update(0.5, True, P, weight=0)


class ForgettingTests(SimpleTestCase):
    def test_retention_shape(self):
        self.assertEqual(forgetting.retention(0, 0.1), 1.0)
        self.assertAlmostEqual(forgetting.retention(10, 0.1), math.exp(-1))
        self.assertLess(forgetting.retention(5, 0.1), forgetting.retention(4, 0.1))

    def test_spacing_slows_forgetting(self):
        self.assertEqual(forgetting.decay_rate(0.2, 0, 0.5), 0.2)
        self.assertAlmostEqual(forgetting.decay_rate(0.2, 2, 0.5), 0.1)

    def test_recall_does_not_exceed_mastery(self):
        self.assertAlmostEqual(forgetting.recall_probability(0.9, 3, 0.1), 0.9 * math.exp(-0.3))

    def test_due_time_hits_target(self):
        days = forgetting.days_until_due(0.95, 0.1, target=0.8)
        self.assertAlmostEqual(forgetting.recall_probability(0.95, days, 0.1), 0.8)
        self.assertEqual(forgetting.days_until_due(0.6, 0.1, target=0.8), 0.0)

    def test_invalid_input_rejected(self):
        for call in (lambda: forgetting.retention(-1, 0.1),
                     lambda: forgetting.retention(1, 0),
                     lambda: forgetting.days_until_due(0.9, 0.1, target=1.0),
                     lambda: forgetting.decay_rate(0.1, -1, 0.5)):
            with self.assertRaises(ValueError):
                call()


class ConfidenceTests(SimpleTestCase):
    def test_beta_cdf_closed_forms(self):
        for x in (0.1, 0.37, 0.5, 0.9):
            self.assertAlmostEqual(confidence.beta_cdf(x, 3, 1), x ** 3, places=12)
            self.assertAlmostEqual(confidence.beta_cdf(x, 1, 4), 1 - (1 - x) ** 4, places=12)
            self.assertAlmostEqual(confidence.beta_cdf(x, 2, 2), 3 * x ** 2 - 2 * x ** 3, places=12)

    def test_quantile_inverts_cdf(self):
        self.assertAlmostEqual(confidence.beta_quantile(0.5, 5, 5), 0.5, places=10)
        for a, b in ((3, 1), (2.5, 7.3), (40, 12), (800, 300)):
            for q in (0.025, 0.5, 0.975):
                x = confidence.beta_quantile(q, a, b)
                self.assertAlmostEqual(confidence.beta_cdf(x, a, b), q, places=9)

    def test_two_correct_answers_give_low_confidence(self):
        a, b = confidence.evidence([(True, 1.0, 0), (True, 1.0, 0)])
        self.assertEqual((a, b), (3.0, 1.0))
        lo, hi = confidence.credible_interval(a, b)
        self.assertAlmostEqual(lo, 0.025 ** (1 / 3), places=9)  # 0.292
        self.assertAlmostEqual(hi, 0.975 ** (1 / 3), places=9)  # 0.992
        self.assertAlmostEqual(confidence.confidence(a, b), 0.30, places=2)

    def test_no_evidence_and_growth(self):
        self.assertAlmostEqual(confidence.confidence(1, 1), 0.05, places=9)
        small = confidence.confidence(*confidence.evidence([(True, 1.0, 0)] * 4 + [(False, 1.0, 0)]))
        large = confidence.confidence(*confidence.evidence([(True, 1.0, 0)] * 40 + [(False, 1.0, 0)] * 10))
        self.assertLess(small, large)

    def test_old_and_weak_evidence_counts_less(self):
        fresh = confidence.evidence([(True, 1.0, 0)] * 10, decay_rate=0.05)
        old = confidence.evidence([(True, 1.0, 60)] * 10, decay_rate=0.05)
        weak = confidence.evidence([(True, 0.5, 0)] * 10)
        self.assertLess(old[0], fresh[0])
        self.assertEqual(weak, (6.0, 1.0))

    def test_invalid_input_rejected(self):
        for call in (lambda: confidence.evidence([(True, 0, 0)]),
                     lambda: confidence.evidence([(True, 1.0, -1)]),
                     lambda: confidence.beta_cdf(0.5, 0, 1),
                     lambda: confidence.beta_quantile(1.5, 2, 2)):
            with self.assertRaises(ValueError):
                call()
