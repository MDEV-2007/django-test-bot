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

    def test_same_stem_with_different_options_is_not_a_duplicate(self):
        from intelligence.management.commands.intel_duplicate_questions import duplicate_groups
        from .factories import make_question
        make_question(subject=self.subject, body='Quyidagilardan nomuvofiqlik saqlangan', correct='A', wrong='B')
        make_question(subject=self.subject, body='Quyidagilardan nomuvofiqlik saqlangan', correct='C', wrong='D')
        self.assertEqual(duplicate_groups(self.subject.name), {})


class BKTFitTests(SimpleTestCase):
    def test_grid_recovers_a_high_guess_rate(self):
        from intelligence.models_math import bkt
        r = random.Random(3)
        truth = bkt.BKTParams(p_init=0.3, p_learn=0.1, p_guess=0.3, p_slip=0.1)
        seqs = []
        for _ in range(300):
            known, seq = r.random() < truth.p_init, []
            for _ in range(6):
                correct = (r.random() > truth.p_slip) if known else (r.random() < truth.p_guess)
                seq.append((correct, 1.0))
                known = known or r.random() < truth.p_learn
            seqs.append(seq)
        fitted = bkt.fit_grid(seqs)
        self.assertGreater(bkt.log_likelihood(seqs, fitted), bkt.log_likelihood(seqs, bkt.BKTParams()))
        self.assertGreaterEqual(fitted.p_guess, 0.2)


class IRTTests(SimpleTestCase):
    def _simulate(self, two_pl):
        from intelligence.models_math import irt
        r = random.Random(5)
        thetas = {p: r.gauss(0, 1) for p in range(150)}
        items = {i: (r.uniform(-1.5, 1.5), r.uniform(0.6, 1.8) if two_pl else 1.0) for i in range(20)}
        data = [(p, i, int(r.random() < irt.prob(t, b, a))) for p, t in thetas.items() for i, (b, a) in items.items()]
        return irt, items, data

    def test_rasch_recovers_difficulty_order(self):
        irt, items, data = self._simulate(False)
        model = irt.fit(data)
        true_order = sorted(items, key=lambda i: items[i][0])
        est = model['b']
        hits = sum(est[true_order[k]] < est[true_order[k + 5]] for k in range(15))
        self.assertGreaterEqual(hits, 14)
        fit = irt.outfit(data, model)
        self.assertLess(abs(sum(fit.values()) / len(fit) - 1), 0.2)

    def test_information_and_se(self):
        from intelligence.models_math import irt
        self.assertAlmostEqual(irt.information(0, 0, 1), 0.25)
        self.assertAlmostEqual(irt.ability_se(0, [(0, 1)] * 4), 1.0)


class CDMTests(SimpleTestCase):
    Q = {'i1': (1, 0), 'i2': (0, 1), 'i3': (1, 1), 'i4': (1, 0), 'i5': (0, 1)}

    def test_dina_vs_dino_ideal_response(self):
        from intelligence.models_math import cdm
        self.assertFalse(cdm.ideal((1, 0), (1, 1), 'dina'))
        self.assertTrue(cdm.ideal((1, 0), (1, 1), 'dino'))

    def test_posterior_identifies_mastered_skill(self):
        from intelligence.models_math import cdm
        s = {j: 0.1 for j in self.Q}
        g = {j: 0.2 for j in self.Q}
        marg, _ = cdm.posterior({'i1': 1, 'i4': 1, 'i2': 0, 'i5': 0, 'i3': 0}, self.Q, s, g)
        self.assertGreater(marg[0], 0.8)
        self.assertLess(marg[1], 0.2)

    def test_em_recovers_slip_and_guess(self):
        from intelligence.models_math import cdm
        r = random.Random(11)
        data = []
        for _ in range(400):
            prof = (r.random() < 0.5, r.random() < 0.5)
            data.append({j: int(r.random() < (0.9 if cdm.ideal(prof, q) else 0.15)) for j, q in self.Q.items()})
        slip, guess = cdm.fit_em(data, self.Q)
        self.assertLess(abs(sum(slip.values()) / 5 - 0.1), 0.06)
        self.assertLess(abs(sum(guess.values()) / 5 - 0.15), 0.06)


class BanditTests(SimpleTestCase):
    def test_ucb_tries_untried_then_prefers_better(self):
        from intelligence.models_math import bandit
        self.assertEqual(bandit.ucb1({'a': (5, 3.0), 'b': (0, 0.0)}), 'b')
        self.assertEqual(bandit.ucb1({'a': (500, 450.0), 'b': (500, 50.0)}), 'a')

    def test_thompson_and_replay_find_the_better_arm(self):
        from intelligence.models_math import bandit
        r = random.Random(2)
        picks = [bandit.thompson({'a': (100, 80.0), 'b': (100, 20.0)}, r) for _ in range(50)]
        self.assertGreater(picks.count('a'), 45)
        logged = [(arm, float(r.random() < (0.8 if arm == 'a' else 0.2)))
                  for arm in (r.choice('ab') for _ in range(4000))]
        value, n = bandit.replay(lambda s: bandit.ucb1(s), logged)
        self.assertGreater(value, 0.6)
        self.assertGreater(n, 500)


class SafeArchiveTests(TwinTestBase):
    def test_safe_archive_keeps_real_test_copies_and_restores(self):
        from io import StringIO
        from tests_app.models import Question, TestSet
        from .factories import make_question, make_test_set
        copies = [make_question(subject=self.subject, body='Bir xil savol matni shu yerda', correct='A', wrong='B')
                  for _ in range(3)]
        make_test_set(subject=self.subject, questions=[copies[1]], title='Real mock')
        out = StringIO()
        call_command('intel_duplicate_questions', '--archive-safe', '--apply', stdout=out)
        archived = set(Question.objects.filter(is_archived=True).values_list('id', flat=True))
        self.assertEqual(archived, {copies[0].id, copies[2].id})
        call_command('intel_duplicate_questions', '--restore', f'{copies[0].id},{copies[2].id}', stdout=StringIO())
        self.assertFalse(Question.objects.filter(is_archived=True).exists())


class SingleSkillDINATests(SimpleTestCase):
    def test_recovers_two_classes(self):
        from intelligence.models_math import cdm
        r = random.Random(4)
        seqs = []
        for _ in range(500):
            m = r.random() < 0.4
            seqs.append([int(r.random() < (0.85 if m else 0.25)) for _ in range(6)])
        prior, slip, guess = cdm.fit_single_skill(seqs)
        self.assertLess(abs(prior - 0.4), 0.08)
        self.assertLess(abs(slip - 0.15), 0.05)
        self.assertLess(abs(guess - 0.25), 0.05)
        self.assertGreater(cdm.predict_single_skill([1, 1, 1], prior, slip, guess),
                           cdm.predict_single_skill([0, 0, 0], prior, slip, guess))


class PFAIRTTests(SimpleTestCase):
    def test_item_difficulty_improves_fit(self):
        from intelligence.models_math import evaluation as ev
        r = random.Random(9)
        b = {i: (i - 5) * 0.5 for i in range(10)}
        obs = [(p, 'k', i) for p in range(120) for i in r.sample(range(10), 6)]
        counts, rows = {}, []
        for p, k, i in obs:
            s, f = counts.get(p, (0, 0))
            y = int(r.random() < 1 / (1 + 2.718 ** (b[i] - 0.3 * s)))
            rows.append((k, s, f, y, i))
            counts[p] = (s + 1, f) if y else (s, f + 1)
        with_b = pfa.fit_with_difficulty(rows, b)
        plain = pfa.fit([row[:4] for row in rows])
        y = [row[3] for row in rows]
        ll_b = ev.log_loss(y, [pfa.predict_with_difficulty(with_b, k, s, f, i) for k, s, f, _, i in rows])
        ll = ev.log_loss(y, [pfa.predict(plain, k, s, f) for k, s, f, _ in [row[:4] for row in rows]])
        self.assertLess(ll_b, ll)
        self.assertGreater(with_b['w'], 0.5)
