"""Evidence-based confidence for a skill estimate, separate from mastery.

Evidence is a Beta posterior over the learner's success rate on the skill:
    alpha = 1 + sum(w * correct * decay),  beta = 1 + sum(w * (1 - correct) * decay)
    decay = exp(-rate * age_days)   (old evidence counts less; rate=0 disables decay)
    confidence = 1 - width of the central credible interval (default 95 %)

Example: 2 correct answers -> Beta(3, 1) -> 95 % interval [0.292, 0.992] -> 0.30.
Exact quantiles via the regularized incomplete beta (continued fraction, Numerical
Recipes 6.4) and bisection; the normal approximation is avoided because it overstates
confidence for small samples.
"""
import math

MODEL_NAME = 'confidence'
MODEL_VERSION = 'confidence-1.0.0'

_MAX_ITER = 500
_EPS = 3e-14
_TINY = 1e-300


def evidence(observations, decay_rate=0.0):
    """observations: [(correct, weight, age_days), ...] -> (alpha, beta)."""
    if decay_rate < 0:
        raise ValueError('decay_rate must be >= 0')
    alpha = beta = 1.0
    for correct, weight, age_days in observations:
        if not 0.0 < weight <= 1.0 or age_days < 0:
            raise ValueError('weight must be in (0, 1] and age_days >= 0')
        w = weight * math.exp(-decay_rate * age_days)
        if correct:
            alpha += w
        else:
            beta += w
    return alpha, beta


def _beta_cf(a, b, x):
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > _TINY else _TINY)
    h = d
    for m in range(1, _MAX_ITER + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > _TINY else _TINY)
        c = 1.0 + aa / c
        c = c if abs(c) > _TINY else _TINY
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > _TINY else _TINY)
        c = 1.0 + aa / c
        c = c if abs(c) > _TINY else _TINY
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < _EPS:
            return h
    raise ArithmeticError(f'incomplete beta did not converge for a={a}, b={b}')


def beta_cdf(x, a, b):
    """Regularized incomplete beta I_x(a, b) = CDF of Beta(a, b) at x."""
    if a <= 0 or b <= 0:
        raise ValueError('a and b must be > 0')
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    log_front = (math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
                 + a * math.log(x) + b * math.log1p(-x))
    front = math.exp(log_front)
    if x < (a + 1.0) / (a + b + 2.0):
        return front * _beta_cf(a, b, x) / a
    return 1.0 - front * _beta_cf(b, a, 1.0 - x) / b


def beta_quantile(q, a, b):
    """Inverse CDF by bisection (CDF is monotone); accurate to ~1e-12."""
    if not 0.0 <= q <= 1.0:
        raise ValueError('q must be in [0, 1]')
    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2.0
        if beta_cdf(mid, a, b) < q:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def credible_interval(alpha, beta, mass=0.95):
    tail = (1.0 - mass) / 2.0
    return beta_quantile(tail, alpha, beta), beta_quantile(1.0 - tail, alpha, beta)


def confidence(alpha, beta, mass=0.95):
    """1 - interval width, in [0, 1]. Beta(1, 1) (no evidence) -> 1 - mass."""
    lo, hi = credible_interval(alpha, beta, mass)
    return 1.0 - (hi - lo)
