"""Bayesian Knowledge Tracing (Corbett & Anderson, 1995).

    post_correct = P(L)(1-S) / [P(L)(1-S) + (1-P(L))G]
    post_wrong   = P(L)S     / [P(L)S     + (1-P(L))(1-G)]
    P(L)'        = post + (1-post)T
    P(correct)   = P(L)(1-S) + (1-P(L))G

Observation weight w in (0, 1] tempers the likelihood (each likelihood term raised to w),
so w=1 is standard BKT and smaller w is weaker evidence (e.g. speed-pressured Arena
answers). The learning transition T is applied regardless of w: the learner still
practised. BKT has no forgetting; that is combined at read time (forgetting.py).
"""
from dataclasses import dataclass

MODEL_NAME = 'bkt'
MODEL_VERSION = 'bkt-1.0.0'


@dataclass(frozen=True)
class BKTParams:
    # Literature-typical population priors, NOT calibrated on IlmIldizi data.
    p_init: float = 0.2
    p_learn: float = 0.1
    p_guess: float = 0.2
    p_slip: float = 0.1

    def __post_init__(self):
        for name in ('p_init', 'p_learn', 'p_guess', 'p_slip'):
            value = getattr(self, name)
            if not 0.0 <= value <= 1.0:
                raise ValueError(f'{name} must be in [0, 1], got {value}')
        # G + S >= 1 makes a correct answer evidence of NOT knowing (model degeneracy).
        if self.p_guess + self.p_slip >= 1.0:
            raise ValueError('p_guess + p_slip must be < 1')


def _check_probability(p):
    if not 0.0 <= p <= 1.0:
        raise ValueError(f'probability must be in [0, 1], got {p}')


def predict_correct(p_mastery, params):
    """P(next answer correct) given current mastery."""
    _check_probability(p_mastery)
    return p_mastery * (1 - params.p_slip) + (1 - p_mastery) * params.p_guess


def posterior(p_mastery, correct, params, weight=1.0):
    """P(L | observation), before the learning transition."""
    _check_probability(p_mastery)
    if not 0.0 < weight <= 1.0:
        raise ValueError(f'weight must be in (0, 1], got {weight}')
    if correct:
        known, unknown = 1 - params.p_slip, params.p_guess
    else:
        known, unknown = params.p_slip, 1 - params.p_guess
    num = p_mastery * known ** weight
    den = num + (1 - p_mastery) * unknown ** weight
    # den == 0 only when the observation is impossible under the params; keep the prior.
    return p_mastery if den == 0 else num / den


def update(p_mastery, correct, params, weight=1.0):
    """One BKT step: Bayesian posterior, then learning transition."""
    post = posterior(p_mastery, correct, params, weight)
    return post + (1 - post) * params.p_learn


def trace(observations, params):
    """Replay observations [(correct, weight), ...] in order from p_init.

    Returns the mastery after each observation (deterministic, for history/rebuild).
    """
    p = params.p_init
    out = []
    for correct, weight in observations:
        p = update(p, correct, params, weight)
        out.append(p)
    return out


GRID = {
    'p_init': (0.1, 0.2, 0.3, 0.4, 0.5, 0.6),
    'p_learn': (0.02, 0.05, 0.1, 0.2),
    'p_guess': (0.1, 0.2, 0.3),
    'p_slip': (0.05, 0.1, 0.2),
}


def log_likelihood(sequences, params):
    """Sum of log P(observed answer) over sequences of [(correct, weight), ...]."""
    import math
    total = 0.0
    for seq in sequences:
        p = params.p_init
        for correct, weight in seq:
            q = predict_correct(p, params)
            total += math.log(max(q if correct else 1 - q, 1e-12))
            p = update(p, correct, params, weight)
    return total


def fit_grid(sequences, grid=GRID):
    """Maximum-likelihood BKT params by grid search (deterministic, bounded G and S)."""
    import itertools
    best, best_ll = None, float('-inf')
    for values in itertools.product(*grid.values()):
        params = BKTParams(**dict(zip(grid, values)))
        ll = log_likelihood(sequences, params)
        if ll > best_ll:
            best, best_ll = params, ll
    return best
