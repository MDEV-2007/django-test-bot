"""Small, dependency-free statistics for experiment analysis (spec A §14, B §2)."""
import math

MODEL_VERSION = 'stats-1.0.0'


def wilson_interval(successes, n, z=1.96):
    if n == 0:
        return (0.0, 1.0)
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def two_proportion_test(x1, n1, x2, n2):
    """(z, two-sided p) for H0: p1 == p2, pooled normal approximation."""
    if not n1 or not n2:
        return (0.0, 1.0)
    pooled = (x1 + x2) / (n1 + n2)
    se = math.sqrt(pooled * (1 - pooled) * (1 / n1 + 1 / n2))
    if se == 0:
        return (0.0, 1.0)
    z = (x1 / n1 - x2 / n2) / se
    return (z, math.erfc(abs(z) / math.sqrt(2)))


def cohens_h(p1, p2):
    return 2 * math.asin(math.sqrt(p1)) - 2 * math.asin(math.sqrt(p2))


def required_n_per_arm(p1_or_h, p2=None, z_alpha=1.96, z_beta=0.8416):
    """Learners per arm for 80% power at alpha 0.05 (two-sided).
    Call with (p1, p2) to compute effect size, or (h) with pre-computed Cohen's h."""
    if p2 is not None:
        h = abs(cohens_h(p1_or_h, p2))
    else:
        h = abs(p1_or_h)
    return math.inf if h == 0 else math.ceil(((z_alpha + z_beta) / h) ** 2)
