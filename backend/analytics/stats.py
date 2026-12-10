"""Small, dependency-free tests used by learning insights. An insight is shown only
when one of these says the difference is unlikely to be noise (p < ALPHA)."""
import math

ALPHA = 0.05


def _two_sided_p(z):
    return math.erfc(abs(z) / math.sqrt(2))


def two_proportion_p(k1, n1, k2, n2):
    """Two-proportion z-test (pooled). None when it cannot be computed."""
    if not n1 or not n2:
        return None
    pooled = (k1 + k2) / (n1 + n2)
    se = math.sqrt(pooled * (1 - pooled) * (1 / n1 + 1 / n2))
    if se == 0:
        return None
    return _two_sided_p((k1 / n1 - k2 / n2) / se)


def mann_whitney_p(a, b):
    """Mann-Whitney U, normal approximation with tie-averaged ranks (fine for n >= 20)."""
    n1, n2 = len(a), len(b)
    if not n1 or not n2:
        return None
    pooled = sorted([(v, 0) for v in a] + [(v, 1) for v in b])
    ranks, i = [0.0] * len(pooled), 0
    while i < len(pooled):
        j = i
        while j + 1 < len(pooled) and pooled[j + 1][0] == pooled[i][0]:
            j += 1
        for k in range(i, j + 1):
            ranks[k] = (i + j) / 2 + 1
        i = j + 1
    r1 = sum(r for r, (_, g) in zip(ranks, pooled) if g == 0)
    u = r1 - n1 * (n1 + 1) / 2
    sd = math.sqrt(n1 * n2 * (n1 + n2 + 1) / 12)
    if sd == 0:
        return None
    return _two_sided_p((u - n1 * n2 / 2) / sd)


def median(values):
    s = sorted(values)
    if not s:
        return None
    m = len(s) // 2
    return s[m] if len(s) % 2 else (s[m - 1] + s[m]) / 2
