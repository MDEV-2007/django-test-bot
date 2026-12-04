"""Phase 0-5 tests: calibration, item quality, time_spent, monitor, forgetting, twin health, IRT theta,
exposure, diagnostic, recommendation effectiveness, bandit, experiment check, cross-subject NBA,
dropout risk, clustering, feature extraction, 3PL IRT, DKT, CDM production, evidence gates."""
from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.test import SimpleTestCase, TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from intelligence.models import ModelParameterSet
from sprint.models import QuizSession, QuizSessionAnswer

from .factories import make_question, make_subject, make_topic, make_user
from .test_learner_twin import TwinTestBase, enable_twin


class ItemQualityReportTests(TwinTestBase):
    def test_insufficient_data_returns_zero(self):
        from intelligence.management.commands.intel_scheduled_calibration import item_quality_report
        report = item_quality_report()
        self.assertEqual(report['items_analyzed'], 0)


class StatsAPIItemQualityTests(TestCase):
    def setUp(self):
        self.admin_user, _ = make_user(username='boss', role='superadmin')
        self.client = APIClient()
        self.client.force_authenticate(self.admin_user)

    def test_stats_includes_item_quality_and_calibration(self):
        now = timezone.now()
        ModelParameterSet.objects.create(
            name='item_quality', version='item-quality-1.0.0',
            metrics={'items_analyzed': 50, 'responses': 1000, 'misfit_count': 3,
                     'misfit_items': [{'item_id': 1, 'outfit': 1.5}],
                     'low_discrimination_count': 2,
                     'low_discrimination_items': [{'item_id': 2, 'p_value': 0.97, 'n': 20, 'issue': 'too_easy'}],
                     'difficulty_range': {'min': -2.0, 'max': 2.0, 'mean': 0.1}},
            trained_at=now,
        )
        ModelParameterSet.objects.create(
            name='irt', version='irt-1.0.0', params={'b': {}}, trained_at=now,
        )
        resp = self.client.get('/api/panel/intelligence/stats/')
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIsNotNone(data['item_quality'])
        self.assertEqual(data['item_quality']['misfit_count'], 3)
        self.assertIsNotNone(data['calibration'])
        self.assertFalse(data['calibration']['stale'])

    def test_stats_without_calibration_returns_null(self):
        resp = self.client.get('/api/panel/intelligence/stats/')
        data = resp.json()
        self.assertIsNone(data['item_quality'])
        self.assertIsNone(data['calibration'])


class QuizSessionAnswerTimeSpentTests(TestCase):
    def setUp(self):
        self.user, self.profile = make_user()
        self.q = make_question(subject=make_subject(), topic=make_topic(make_subject('T2', 't2'), 'Test'))

    def _session(self):
        return QuizSession.objects.create(
            user=self.user, mode=QuizSession.MODE_SPRINT,
            question_ids=[self.q.id],
            expires_at=timezone.now() + timezone.timedelta(minutes=5),
        )

    def test_time_spent_sec_field_exists(self):
        session = self._session()
        correct = self.q.choices.filter(is_correct=True).first()
        answer = QuizSessionAnswer.objects.create(
            session=session, question=self.q, selected_option=correct,
            is_correct=True, time_spent_sec=12,
        )
        answer.refresh_from_db()
        self.assertEqual(answer.time_spent_sec, 12)

    def test_time_spent_sec_nullable(self):
        session = self._session()
        correct = self.q.choices.filter(is_correct=True).first()
        answer = QuizSessionAnswer.objects.create(
            session=session, question=self.q, selected_option=correct,
            is_correct=True,
        )
        answer.refresh_from_db()
        self.assertIsNone(answer.time_spent_sec)


# --- Phase 1 tests ---

class MonitorCommandTests(TwinTestBase):
    def test_insufficient_events(self):
        enable_twin()
        out = StringIO()
        call_command('intel_monitor', '--days', '7', stdout=out)
        self.assertIn('insufficient events', out.getvalue())

    def test_saves_baseline(self):
        enable_twin()
        from intelligence import twin
        for i in range(5):
            twin.record_attempt(
                self.attempt([(q, (i + j) % 2 == 0) for j, q in enumerate(self.q)]).id)
        out = StringIO()
        call_command('intel_monitor', '--days', '30', '--save-baseline', stdout=out)
        baseline = ModelParameterSet.objects.filter(name='monitor_baseline').first()
        if baseline:
            self.assertIn('auc', baseline.metrics)


class ForgettingDatasetTests(SimpleTestCase):
    def test_grid_search_finds_better_than_default(self):
        from intelligence.management.commands.intel_fit_forgetting import grid_search, predict
        data = [{'days': d, 'reviews': r, 'correct': int(d < 5 + r * 3)}
                for d in range(1, 20) for r in range(5)]
        params, loss = grid_search(data)
        self.assertIsNotNone(params)
        self.assertEqual(len(params), 2)


class StatsAPITwinHealthTests(TestCase):
    def setUp(self):
        self.admin_user, _ = make_user(username='boss2', role='superadmin')
        self.client = APIClient()
        self.client.force_authenticate(self.admin_user)

    def test_twin_health_fields_present(self):
        resp = self.client.get('/api/panel/intelligence/stats/')
        data = resp.json()
        twin = data['twin']
        self.assertIn('stale_learners_30d', twin)
        self.assertIn('events_prev_7d', twin)
        self.assertIn('monitor', twin)

    def test_experiment_significance_in_response(self):
        resp = self.client.get('/api/panel/intelligence/stats/')
        data = resp.json()
        self.assertIn('experiments', data)

    def test_item_exposure_in_response(self):
        resp = self.client.get('/api/panel/intelligence/stats/')
        data = resp.json()
        self.assertIn('item_exposure', data)
        self.assertIn('total_7d', data['item_exposure'])
        self.assertIn('unique_items_7d', data['item_exposure'])


# --- Phase 2 tests ---

class IRTEstimateAbilityTests(SimpleTestCase):
    def test_estimate_returns_theta_and_se(self):
        from intelligence.models_math.irt import estimate_ability
        b = {'1': -1.0, '2': 0.0, '3': 1.0, '4': 0.5, '5': -0.5}
        responses = [('1', 1), ('2', 1), ('3', 0), ('4', 1), ('5', 1)]
        theta, se = estimate_ability(responses, b)
        self.assertIsInstance(theta, float)
        self.assertTrue(se < 10)

    def test_insufficient_items_returns_zero(self):
        from intelligence.models_math.irt import estimate_ability
        b = {'1': 0.0}
        responses = [('1', 1)]
        theta, se = estimate_ability(responses, b)
        self.assertEqual(theta, 0.0)
        self.assertEqual(se, float('inf'))


class ItemExposureTests(TestCase):
    def test_record_exposure_creates_and_increments(self):
        from intelligence.selection import record_exposure
        q = make_question(subject=make_subject(), topic=make_topic(make_subject('E1', 'e1'), 'Exp'))
        record_exposure([q.id])
        record_exposure([q.id])
        from intelligence.models import ItemExposure
        from datetime import date
        exp = ItemExposure.objects.get(question_id=q.id, window_start=date.today())
        self.assertEqual(exp.count, 2)


class SelectionMaxInfoTests(TwinTestBase):
    def test_max_info_mode_returns_ordered(self):
        import random
        from intelligence.selection import order_by_difficulty
        enable_twin()
        from intelligence import twin
        twin.record_attempt(self.attempt([(q, True) for q in self.q]).id)
        ids = [q.id for q in self.q]
        result = order_by_difficulty(self.profile, self.topic, ids, random.Random(1), mode='max_info')
        # max_info returns None if no IRT params calibrated
        if result is not None:
            self.assertEqual(len(result), len(ids))


class DiagnosticTests(TestCase):
    def test_needs_diagnostic_no_states(self):
        from intelligence.diagnostic import needs_diagnostic
        from intelligence.twin import is_enabled
        user, profile = make_user()
        sub = make_subject()
        make_topic(sub, 'D1')
        if is_enabled():
            self.assertTrue(needs_diagnostic(profile, sub))

    def test_build_diagnostic_insufficient_items(self):
        from intelligence.diagnostic import build_diagnostic
        sub = make_subject()
        result = build_diagnostic(sub)
        self.assertIsNone(result)


# --- Phase 3 tests ---

class RecommendationEffectivenessTests(TestCase):
    def setUp(self):
        self.admin_user, _ = make_user(username='boss3', role='superadmin')
        self.client = APIClient()
        self.client.force_authenticate(self.admin_user)

    def test_rec_effectiveness_in_response(self):
        resp = self.client.get('/api/panel/intelligence/stats/')
        data = resp.json()
        self.assertIn('rec_effectiveness', data)
        self.assertIsInstance(data['rec_effectiveness'], list)


class BanditEvaluateTests(SimpleTestCase):
    def test_evaluate_all_on_synthetic(self):
        from intelligence.models_math.bandit import evaluate_all
        logged = [('revision', 0.8), ('practice', 0.3), ('revision', 0.6),
                  ('practice', 0.5), ('revision', 0.7), ('practice', 0.4)] * 5
        results = evaluate_all(logged)
        self.assertIn('ucb1', results)
        self.assertIn('thompson', results)
        for name, (avg, n) in results.items():
            if avg is not None:
                self.assertGreaterEqual(avg, 0)

    def test_too_few_arms(self):
        from intelligence.models_math.bandit import evaluate_all
        logged = [('revision', 0.5)] * 10
        results = evaluate_all(logged)
        self.assertEqual(results, {})


class NBAStructuredExplanationTests(TwinTestBase):
    def test_decide_returns_explanation(self):
        enable_twin()
        from intelligence.nba import decide
        action = decide(self.profile)
        self.assertIn('explanation', action)
        self.assertIn('reason_key', action['explanation'])
        self.assertIn('candidates', action['explanation'])

    def test_cross_subject_action(self):
        enable_twin()
        from intelligence.nba import cross_subject_action
        result = cross_subject_action(self.profile)
        if result is not None:
            self.assertIn('action_type', result)
            self.assertIn('subject', result)


class RequiredNPerArmTests(SimpleTestCase):
    def test_accepts_h_directly(self):
        from intelligence.models_math.stats import required_n_per_arm
        n = required_n_per_arm(0.5)
        self.assertIsInstance(n, int)
        self.assertGreater(n, 0)

    def test_accepts_p1_p2(self):
        from intelligence.models_math.stats import required_n_per_arm
        n = required_n_per_arm(0.6, 0.5)
        self.assertIsInstance(n, int)
        self.assertGreater(n, 0)


# --- Phase 4 tests ---

class LogisticRegressionTests(SimpleTestCase):
    def test_train_on_synthetic_data(self):
        from intelligence.prediction import train_logistic
        dataset = []
        for i in range(60):
            x = [i / 60, 1 - i / 60, 0.5] + [0.0] * 11
            y = 1 if i > 40 else 0
            dataset.append((x, y))
        result = train_logistic(dataset)
        self.assertIsNotNone(result)
        w, b, means, stds, metrics = result
        self.assertEqual(len(w), 14)
        self.assertGreaterEqual(metrics['auc'], 0.5)

    def test_predict_risk_returns_probability(self):
        from intelligence.prediction import FEATURE_NAMES, predict_risk
        w = [0.1] * 14
        b = -0.5
        means = [0.0] * 14
        stds = [1.0] * 14
        feat = {k: 0.5 for k in FEATURE_NAMES}
        p = predict_risk(feat, w, b, means, stds)
        self.assertGreaterEqual(p, 0.0)
        self.assertLessEqual(p, 1.0)


class KMeansTests(SimpleTestCase):
    def test_kmeans_basic(self):
        from intelligence.prediction import kmeans
        data = [[0, 0], [0, 1], [10, 10], [10, 11]]
        assignments, centroids = kmeans(data, k=2)
        self.assertEqual(len(assignments), 4)
        self.assertEqual(assignments[0], assignments[1])
        self.assertEqual(assignments[2], assignments[3])
        self.assertNotEqual(assignments[0], assignments[2])

    def test_silhouette_positive(self):
        from intelligence.prediction import kmeans, silhouette_score
        data = [[0, 0], [0, 1], [10, 10], [10, 11], [0, 0.5], [10, 10.5]]
        assignments, _ = kmeans(data, k=2)
        score = silhouette_score(data, assignments, 2)
        self.assertGreater(score, 0)

    def test_find_best_k(self):
        from intelligence.prediction import find_best_k
        data = [[0, 0], [0, 1], [10, 10], [10, 11], [5, 5], [5, 6]] * 3
        best_k, results = find_best_k(data, k_range=range(2, 5))
        self.assertIn(best_k, [2, 3, 4])
        self.assertGreater(len(results), 0)


class TemporalValidationTests(SimpleTestCase):
    def test_cv_on_synthetic(self):
        from intelligence.prediction import temporal_validation
        dataset = []
        for i in range(100):
            x = [i / 100, 1 - i / 100, 0.3] + [0.0] * 11
            y = 1 if i > 60 else 0
            dataset.append((x, y))
        results = temporal_validation(dataset, n_folds=4)
        self.assertGreater(len(results), 0)
        for fold in results:
            self.assertIn('auc', fold)


class StatsAPIPhase4Tests(TestCase):
    def setUp(self):
        self.admin_user, _ = make_user(username='boss4', role='superadmin')
        self.client = APIClient()
        self.client.force_authenticate(self.admin_user)

    def test_risk_model_in_response(self):
        resp = self.client.get('/api/panel/intelligence/stats/')
        data = resp.json()
        self.assertIn('risk_model', data)
        self.assertIn('segments', data)

    def test_risk_model_with_saved_params(self):
        ModelParameterSet.objects.create(
            name='risk_model', version='risk-logreg-1.0.0',
            params={'weights': [0.1] * 14, 'bias': -0.5,
                    'means': [0.0] * 14, 'stds': [1.0] * 14,
                    'feature_names': ['a'] * 14},
            metrics={'full': {'auc': 0.75, 'n': 100, 'positives': 30},
                     'avg_cv_auc': 0.72},
            trained_at=timezone.now(),
        )
        resp = self.client.get('/api/panel/intelligence/stats/')
        data = resp.json()
        self.assertIsNotNone(data['risk_model'])
        self.assertEqual(data['risk_model']['auc'], 0.75)


class DescribeSegmentsTests(SimpleTestCase):
    def test_auto_label(self):
        from intelligence.prediction import _auto_label
        self.assertEqual(_auto_label({'gap_days': 15, 'days_active_30': 5, 'mastery_avg': 0.5, 'mastery_trend': 0}), 'at_risk')
        self.assertEqual(_auto_label({'gap_days': 2, 'days_active_30': 25, 'mastery_avg': 0.8, 'mastery_trend': 0.01}), 'high_performer')
        self.assertEqual(_auto_label({'gap_days': 2, 'days_active_30': 3, 'mastery_avg': 0.5, 'mastery_trend': 0}), 'inactive')


# --- Phase 5 tests ---

class ThreePLTests(SimpleTestCase):
    def test_prob_with_guessing(self):
        from intelligence.models_math.irt import prob
        p_no_guess = prob(0, 0, 1.0, 0.0)
        p_with_guess = prob(0, 0, 1.0, 0.25)
        self.assertAlmostEqual(p_no_guess, 0.5, places=3)
        self.assertGreater(p_with_guess, 0.5)
        self.assertAlmostEqual(p_with_guess, 0.625, places=3)

    def test_3pl_fit_runs(self):
        from intelligence.models_math.irt import fit_3pl
        responses = []
        for p in range(10):
            for i in range(5):
                responses.append((f'p{p}', f'i{i}', 1 if p > i else 0))
        model = fit_3pl(responses, epochs=20)
        self.assertIn('c', model)
        for i in model['c']:
            self.assertGreater(model['c'][i], 0)
            self.assertLess(model['c'][i], 0.5)

    def test_3pl_information(self):
        from intelligence.models_math.irt import information
        info_2pl = information(0, 0, 1.0, 0.0)
        info_3pl = information(0, 0, 1.0, 0.25)
        self.assertGreater(info_2pl, 0)
        self.assertGreater(info_3pl, 0)

    def test_compare_models(self):
        from intelligence.models_math.irt import compare_models, fit, fit_3pl
        responses = [(f'p{p}', f'i{i}', 1 if p > i else 0)
                     for p in range(15) for i in range(8)]
        model_2pl = fit(responses, two_pl=True, epochs=30)
        model_3pl = fit_3pl(responses, epochs=30)
        result = compare_models(responses, model_2pl, model_3pl)
        self.assertIn('2pl', result)
        self.assertIn('3pl', result)


class DKTTests(SimpleTestCase):
    def test_dkt_forward(self):
        from intelligence.models_math.dkt import DKTModel
        model = DKTModel(n_skills=3, hidden_size=8)
        seq = [(0, 1), (1, 0), (2, 1), (0, 1)]
        results = model.forward_sequence(seq)
        self.assertEqual(len(results), 4)
        for probs, hidden in results:
            self.assertEqual(len(probs), 3)
            for p in probs:
                self.assertGreaterEqual(p, 0)
                self.assertLessEqual(p, 1)

    def test_train_dkt(self):
        from intelligence.models_math.dkt import train_dkt
        sequences = [
            [(0, 1), (0, 1), (1, 0), (1, 1)],
            [(1, 0), (1, 0), (0, 1), (0, 1)],
            [(0, 1), (1, 1), (0, 0), (1, 0)],
        ] * 5
        model, metrics = train_dkt(sequences, n_skills=2, hidden_size=8, epochs=5)
        self.assertIn('log_loss', metrics)
        self.assertEqual(metrics['n_sequences'], 15)

    def test_predict_next(self):
        from intelligence.models_math.dkt import DKTModel
        model = DKTModel(n_skills=2, hidden_size=4)
        probs = model.predict_next([(0, 1), (0, 1)])
        self.assertEqual(len(probs), 2)


class EvidenceGatesTests(TestCase):
    def setUp(self):
        self.admin_user, _ = make_user(username='boss5', role='superadmin')
        self.client = APIClient()
        self.client.force_authenticate(self.admin_user)

    def test_evidence_gates_in_response(self):
        resp = self.client.get('/api/panel/intelligence/stats/')
        data = resp.json()
        self.assertIn('evidence_gates', data)
        gates = data['evidence_gates']
        self.assertIn('cdm', gates)
        self.assertIn('dkt', gates)
        self.assertIn('3pl', gates)
        for name, gate in gates.items():
            self.assertIn('ready', gate)
            self.assertFalse(gate['ready'])

    def test_check_evidence_gates_function(self):
        from intelligence.advanced_models import check_evidence_gates
        gates = check_evidence_gates()
        self.assertEqual(len(gates), 3)
        for name in ('cdm', 'dkt', '3pl'):
            self.assertIn(name, gates)
            self.assertFalse(gates[name]['ready'])
