"""Item response models across the whole item bank (spec B §1.4). Pure Python.

    Rasch: P = sigmoid(theta - b)        2PL: P = sigmoid(a * (theta - b))

Joint MAP estimation (N(0, 1) priors on theta and b, log-normal prior on a) by gradient
ascent — stable on sparse data, unlike plain JML. Separate from the certificate scorer
in tests_app/services/rasch.py, which stays unchanged.
"""
import math

MODEL_VERSION = 'irt-1.0.0'


def _sig(z):
    return 1 / (1 + math.exp(-max(-30.0, min(30.0, z))))


def prob(theta, b, a=1.0):
    return _sig(a * (theta - b))


def fit(responses, two_pl=False, epochs=200, lr=0.05):
    """responses: [(person, item, y)] -> {'theta': {}, 'b': {}, 'a': {}} (a = 1 for Rasch)."""
    theta, b, log_a = {}, {}, {}
    for p, i, _ in responses:
        theta.setdefault(p, 0.0)
        b.setdefault(i, 0.0)
        log_a.setdefault(i, 0.0)
    for _ in range(epochs):
        g_t = {p: -t for p, t in theta.items()}          # d log N(0,1) prior
        g_b = {i: -v for i, v in b.items()}
        g_a = {i: -v / 0.25 for i, v in log_a.items()}  # log a ~ N(0, 0.5^2)
        for p, i, y in responses:
            a = math.exp(log_a[i]) if two_pl else 1.0
            err = y - prob(theta[p], b[i], a)
            g_t[p] += a * err
            g_b[i] -= a * err
            if two_pl:
                g_a[i] += err * (theta[p] - b[i]) * a
        for p in theta:
            theta[p] += lr * g_t[p]
        for i in b:
            b[i] += lr * g_b[i]
            if two_pl:
                log_a[i] += lr * g_a[i]
    return {'theta': theta, 'b': b, 'a': {i: math.exp(v) if two_pl else 1.0 for i, v in log_a.items()}}


def information(theta, b, a=1.0):
    p = prob(theta, b, a)
    return a * a * p * (1 - p)


def ability_se(theta, items):
    """Standard error of theta given administered items [(b, a)]."""
    info = sum(information(theta, b, a) for b, a in items)
    return math.inf if info == 0 else 1 / math.sqrt(info)


def outfit(responses, model):
    """Item outfit mean-square (expected ~1; > 1.3 misfit) per item."""
    sums, counts = {}, {}
    for p, i, y in responses:
        e = prob(model['theta'][p], model['b'][i], model['a'][i])
        z2 = (y - e) ** 2 / max(e * (1 - e), 1e-9)
        sums[i] = sums.get(i, 0.0) + z2
        counts[i] = counts.get(i, 0) + 1
    return {i: sums[i] / counts[i] for i in sums}
