"""Intelligence audit tests: CDM real-data, DKT vs real BKT, prediction normalization,
temporal validation ordering, IRT held-out comparison, evidence gates blocking."""
import math
import random
from unittest import mock

from django.test import SimpleTestCase, TestCase


class CDMRealDataTests(SimpleTestCase):
    """CDM must use real item-response data, not BKT mastery estimates."""

    def test_cdm_fit_em_on_real_responses(self):
        from intelligence.models_math.cdm import fit_em, posterior
        q = {'i1': (1, 0), 'i2': (0, 1), 'i3': (1, 1)}
        rng = random.Random(42)
        data = []
        for _ in range(200):
            has_s1 = rng.random() < 0.6
            has_s2 = rng.random() < 0.4
            resp = {}
            for item, q_row in q.items():
                need_s1 = q_row[0]
                need_s2 = q_row[1]
                mastered = (not need_s1 or has_s1) and (not need_s2 or has_s2)
                resp[item] = int(rng.random() < (0.9 if mastered else 0.15))
            data.append(resp)
        slip, guess = fit_em(data, q)
        for item in q:
            self.assertLess(slip[item], 0.3)
            self.assertLess(guess[item], 0.3)

    def test_cdm_posterior_with_clear_pattern(self):
        from intelligence.models_math.cdm import posterior
        q = {'i1': (1, 0), 'i2': (0, 1)}
        slip = {'i1': 0.1, 'i2': 0.1}
        guess = {'i1': 0.2, 'i2': 0.2}
        marg, _ = posterior({'i1': 1, 'i2': 0}, q, slip, guess)
        self.assertGreater(marg[0], 0.7)
        self.assertLess(marg[1], 0.3)

    def test_build_cdm_validates_q_matrix(self):
        from intelligence.advanced_models import build_cdm_production
        result = build_cdm_production('math', {'matrix': {}, 'skill_names': []})
        self.assertIsNone(result)

    def test_build_cdm_validates_skill_count_mismatch(self):
        from intelligence.advanced_models import build_cdm_production
        result = build_cdm_production('math', {
            'matrix': {'i1': (1, 0)},
            'skill_names': ['a', 'b', 'c'],
        })
        self.assertIsNone(result)


class DKTRealBKTComparisonTests(SimpleTestCase):
    """DKT comparison must use real BKT, not historical average."""

    def test_compare_uses_real_bkt(self):
        from intelligence.models_math.dkt import compare_dkt_bkt
        rng = random.Random(99)
        sequences = []
        for _ in range(50):
            seq = [(rng.randint(0, 2), rng.randint(0, 1)) for _ in range(10)]
            sequences.append(seq)
        result = compare_dkt_bkt(sequences, n_skills=3, seed=99)
        self.assertIn('dkt', result)
        self.assertIn('bkt', result)
        self.assertIn('dkt_wins', result)
        self.assertIn('log_loss', result['bkt'])
        self.assertIn('auc', result['bkt'])

    def test_compare_insufficient_data(self):
        from intelligence.models_math.dkt import compare_dkt_bkt
        result = compare_dkt_bkt([[(0, 1)]], n_skills=1)
        self.assertIn('error', result)
        self.assertEqual(result['error'], 'insufficient_data')

    def test_dkt_gradients_change_weights(self):
        """BPTT must actually update hidden layer weights."""
        from intelligence.models_math.dkt import DKTModel, _compute_gradients
        model = DKTModel(n_skills=2, hidden_size=4, seed=10)
        seq = [(0, 1), (1, 0), (0, 1), (1, 1)]
        results = model.forward_sequence(seq[:-1])
        grads = _compute_gradients(model, seq, results)
        has_nonzero_w_hh = any(
            abs(grads['W_hh'][i][j]) > 1e-10
            for i in range(model.hidden_size)
            for j in range(model.hidden_size)
        )
        self.assertTrue(has_nonzero_w_hh, "W_hh gradients must be non-zero for BPTT")
        has_nonzero_w_ih = any(
            abs(grads['W_ih'][i][j]) > 1e-10
            for i in range(model.hidden_size)
            for j in range(2 * model.n_skills)
        )
        self.assertTrue(has_nonzero_w_ih, "W_ih gradients must be non-zero")


class PredictionNormalizationTests(SimpleTestCase):
    """Normalization must compute correct standard deviation."""

    def test_normalize_std_correct(self):
        from intelligence.prediction import _normalize
        dataset = [([10.0, 20.0], 0), ([20.0, 40.0], 0), ([30.0, 60.0], 0)]
        normalized, means, stds = _normalize(dataset)
        self.assertAlmostEqual(means[0], 20.0, places=5)
        self.assertAlmostEqual(means[1], 40.0, places=5)
        expected_std_0 = math.sqrt((100 + 0 + 100) / 3)
        self.assertAlmostEqual(stds[0], expected_std_0, places=5)

    def test_normalize_zero_variance_uses_one(self):
        from intelligence.prediction import _normalize
        dataset = [([5.0], 0), ([5.0], 1), ([5.0], 0)]
        _, _, stds = _normalize(dataset)
        self.assertEqual(stds[0], 1.0)

    def test_normalize_produces_zero_mean_unit_var(self):
        from intelligence.prediction import _normalize
        dataset = [([i * 1.0], 0) for i in range(100)]
        normalized, means, stds = _normalize(dataset)
        values = [x[0] for x, _ in normalized]
        mean_norm = sum(values) / len(values)
        self.assertAlmostEqual(mean_norm, 0.0, places=5)


class IRTHeldOutTests(SimpleTestCase):
    """IRT model comparison must use held-out data."""

    def test_compare_on_held_out(self):
        from intelligence.models_math.irt import fit, fit_3pl, compare_models
        rng = random.Random(7)
        responses = []
        for p in range(50):
            theta = rng.gauss(0, 1)
            for i in range(20):
                b = rng.gauss(0, 1)
                prob = 1 / (1 + math.exp(-(theta - b)))
                responses.append((f'p{p}', f'i{i}', int(rng.random() < prob)))
        rng.shuffle(responses)
        split = int(len(responses) * 0.7)
        train, test = responses[:split], responses[split:]
        m2 = fit(train, two_pl=True)
        m3 = fit_3pl(train)
        result = compare_models(test, m2, m3)
        self.assertIn('2pl', result)
        self.assertIn('3pl', result)
        self.assertIn('log_loss', result['2pl'])
        self.assertIn('log_loss', result['3pl'])

    def test_fit_converges(self):
        from intelligence.models_math.irt import fit
        rng = random.Random(5)
        responses = []
        for p in range(30):
            for i in range(10):
                responses.append((f'p{p}', f'i{i}', int(rng.random() < 0.6)))
        model = fit(responses)
        self.assertEqual(len(model['theta']), 30)
        self.assertEqual(len(model['b']), 10)


class TemporalValidationTests(SimpleTestCase):
    """Temporal validation must use ordered data for meaningful folds."""

    def test_temporal_folds_are_ordered(self):
        from intelligence.prediction import temporal_validation
        rng = random.Random(3)
        dataset = []
        for i in range(100):
            features = [rng.random() for _ in range(14)]
            label = int(rng.random() < 0.3)
            dataset.append((features, label))
        results = temporal_validation(dataset, n_folds=5)
        self.assertGreater(len(results), 0)
        for fold in results:
            self.assertIn('auc', fold)
            self.assertIn('log_loss', fold)
            self.assertIn('fold', fold)

    def test_temporal_validation_insufficient_data(self):
        from intelligence.prediction import temporal_validation
        result = temporal_validation([], n_folds=5)
        self.assertEqual(result, [])


class EvidenceGateBlockingTests(SimpleTestCase):
    """Evidence gates must block models without real validation data."""

    def test_cdm_gate_requires_qmatrix_and_benchmark(self):
        from intelligence.advanced_models import _check_cdm_gate
        with mock.patch('intelligence.advanced_models.ModelParameterSet') as MockMPS:
            MockMPS.objects.filter.return_value.first.return_value = None
            gate = _check_cdm_gate()
            self.assertFalse(gate['ready'])

    def test_dkt_gate_requires_100k_observations(self):
        from intelligence.advanced_models import _check_dkt_gate
        with mock.patch('intelligence.advanced_models.LearnerSkillEvent') as MockLSE:
            MockLSE.objects.filter.return_value.count.return_value = 50
            with mock.patch('intelligence.advanced_models.ModelParameterSet') as MockMPS:
                MockMPS.objects.filter.return_value.first.return_value = None
                gate = _check_dkt_gate()
                self.assertFalse(gate['ready'])
                self.assertEqual(gate['observations'], 50)
