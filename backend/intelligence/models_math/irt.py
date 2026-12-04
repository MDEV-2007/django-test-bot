"""Item response models across the whole item bank (spec B §1.4). Pure Python.

    Rasch: P = sigmoid(theta - b)        2PL: P = sigmoid(a * (theta - b))
    3PL:   P = c + (1 - c) * sigmoid(a * (theta - b))

Joint MAP estimation (N(0, 1) priors on theta and b, log-normal prior on a) by gradient
ascent — stable on sparse data, unlike plain JML. Separate from the certificate scorer
in tests_app/services/rasch.py, which stays unchanged.
"""
import math

MODEL_VERSION = 'irt-1.0.0'


def _sig(z):
    return 1 / (1 + math.exp(-max(-30.0, min(30.0, z))))


def prob(theta, b, a=1.0, c=0.0):
    return c + (1 - c) * _sig(a * (theta - b))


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


def information(theta, b, a=1.0, c=0.0):
    p = prob(theta, b, a, c)
    p_star = _sig(a * (theta - b))
    if p < 1e-12:
        return 0.0
    return a * a * (p_star ** 2) * ((1 - p_star) / p) if c > 0 else a * a * p * (1 - p)


def ability_se(theta, items):
    """Standard error of theta given administered items [(b, a)]."""
    info = sum(information(theta, b, a) for b, a in items)
    return math.inf if info == 0 else 1 / math.sqrt(info)


def estimate_ability(responses_for_person, b_dict, a_dict=None, epochs=30, lr=0.3):
    """MLE theta for one learner from their response history and calibrated item params.
    responses_for_person: [(item_id, is_correct)] — item_id as str keys into b_dict.
    Falls back to 0.0 when fewer than 2 calibrated items answered."""
    calibrated = [(i, y) for i, y in responses_for_person if i in b_dict]
    if len(calibrated) < 2:
        return 0.0, math.inf
    theta = 0.0
    for _ in range(epochs):
        grad = -theta  # N(0,1) prior
        for i, y in calibrated:
            a = a_dict[i] if a_dict else 1.0
            grad += a * (y - prob(theta, b_dict[i], a))
        theta += lr * grad
    items = [(b_dict[i], a_dict[i] if a_dict else 1.0) for i, _ in calibrated]
    se = ability_se(theta, items)
    return theta, se


def outfit(responses, model):
    """Item outfit mean-square (expected ~1; > 1.3 misfit) per item."""
    sums, counts = {}, {}
    for p, i, y in responses:
        c = model.get('c', {}).get(i, 0.0)
        e = prob(model['theta'][p], model['b'][i], model['a'][i], c)
        z2 = (y - e) ** 2 / max(e * (1 - e), 1e-9)
        sums[i] = sums.get(i, 0.0) + z2
        counts[i] = counts.get(i, 0) + 1
    return {i: sums[i] / counts[i] for i in sums}


def fit_3pl(responses, epochs=200, lr=0.03):
    """3PL: P = c + (1-c) * sigmoid(a * (theta - b)).
    c (guessing) is per-item, constrained to [0.01, 0.45].
    Returns {'theta': {}, 'b': {}, 'a': {}, 'c': {}}."""
    theta, b, log_a, logit_c = {}, {}, {}, {}
    for p, i, _ in responses:
        theta.setdefault(p, 0.0)
        b.setdefault(i, 0.0)
        log_a.setdefault(i, 0.0)
        logit_c.setdefault(i, -1.4)  # ~0.2
    for _ in range(epochs):
        g_t = {p: -t for p, t in theta.items()}
        g_b = {i: -v for i, v in b.items()}
        g_la = {i: -v / 0.25 for i, v in log_a.items()}
        g_lc = {i: 0.0 for i in logit_c}
        for p, i, y in responses:
            a = math.exp(log_a[i])
            c = _sig(logit_c[i])
            p_val = c + (1 - c) * _sig(a * (theta[p] - b[i]))
            p_star = _sig(a * (theta[p] - b[i]))
            err = y - p_val
            dp_dtheta = a * (1 - c) * p_star * (1 - p_star)
            g_t[p] += err * dp_dtheta / max(p_val * (1 - p_val), 1e-9)
            g_b[i] -= err * dp_dtheta / max(p_val * (1 - p_val), 1e-9)
            g_la[i] += err * (theta[p] - b[i]) * a * (1 - c) * p_star * (1 - p_star) / max(p_val * (1 - p_val), 1e-9)
            g_lc[i] += err * (1 - p_star) * c * (1 - c) / max(p_val * (1 - p_val), 1e-9)
        for p in theta:
            theta[p] += lr * g_t[p]
        for i in b:
            b[i] += lr * g_b[i]
            log_a[i] += lr * g_la[i]
            logit_c[i] += lr * 0.3 * g_lc[i]  # slower lr for c
            logit_c[i] = max(-3.0, min(logit_c[i], -0.2))  # c in ~[0.05, 0.45]
    return {
        'theta': theta, 'b': b,
        'a': {i: math.exp(v) for i, v in log_a.items()},
        'c': {i: _sig(v) for i, v in logit_c.items()},
    }


def compare_models(responses, model_2pl, model_3pl):
    """Compare 2PL vs 3PL on held-out data. Returns improvement metrics."""
    from . import evaluation
    y = [yi for _, _, yi in responses]
    p_2pl = [prob(model_2pl['theta'].get(p, 0), model_2pl['b'].get(i, 0),
                  model_2pl['a'].get(i, 1)) for p, i, _ in responses]
    p_3pl = [prob(model_3pl['theta'].get(p, 0), model_3pl['b'].get(i, 0),
                  model_3pl['a'].get(i, 1), model_3pl['c'].get(i, 0)) for p, i, _ in responses]
    return {
        '2pl': evaluation.report(y, p_2pl),
        '3pl': evaluation.report(y, p_3pl),
    }
