"""Performance Factors Analysis (Pavlik, Cen & Koedinger, 2009) — prediction only.

    P(Y_ik = 1) = sigmoid(beta_k + gamma * S_ik + rho * F_ik)

S_ik / F_ik = learner i's prior successes / failures on skill k. With little data per
skill, gamma and rho are shared across skills and only beta_k is per skill (all L2-
regularised) — a documented simplification of the per-skill gamma_k / rho_k form.
Output is a predicted P(correct), never a mastery estimate (spec B §1.2).
"""
import math

MODEL_NAME = 'pfa'
MODEL_VERSION = 'pfa-1.0.0'


def _sigmoid(z):
    return 1 / (1 + math.exp(-max(-30.0, min(30.0, z))))


def features(observations):
    """observations: time-ordered [(learner, skill, correct)] -> [(skill, S, F, correct)]."""
    counts, rows = {}, []
    for learner, skill, correct in observations:
        s, f = counts.get((learner, skill), (0, 0))
        rows.append((skill, s, f, int(correct)))
        counts[(learner, skill)] = (s + 1, f) if correct else (s, f + 1)
    return rows


def fit(rows, l2=0.1, lr=0.1, epochs=300):
    """Full-batch gradient descent on log-loss + L2. Deterministic."""
    beta, gamma, rho = {}, 0.0, 0.0
    n = max(1, len(rows))
    per_skill = {}
    for skill, *_ in rows:
        per_skill[skill] = per_skill.get(skill, 0) + 1
    for _ in range(epochs):
        g_beta, g_gamma, g_rho = {}, 0.0, 0.0
        for skill, s, f, y in rows:
            err = predict({'beta': beta, 'gamma': gamma, 'rho': rho}, skill, s, f) - y
            g_beta[skill] = g_beta.get(skill, 0.0) + err
            g_gamma += err * math.log1p(s)
            g_rho += err * math.log1p(f)
        for skill, g in g_beta.items():
            b = beta.get(skill, 0.0)
            beta[skill] = b - lr * (g + l2 * b) / per_skill[skill]
        gamma -= lr * (g_gamma + l2 * gamma) / n
        rho -= lr * (g_rho + l2 * rho) / n
    return {'beta': beta, 'gamma': gamma, 'rho': rho}


def predict(params, skill, s, f):
    # log1p counts: diminishing returns of practice (a common PFA variant), keeps fits stable.
    return _sigmoid(params['beta'].get(skill, 0.0) + params['gamma'] * math.log1p(s)
                    + params['rho'] * math.log1p(f))


def fit_with_difficulty(rows, difficulty, l2=0.1, lr=0.1, epochs=300):
    """PFA + IRT item difficulty: logit = beta_k + gamma*log1p(S) + rho*log1p(F) - w * b_item.
    rows: [(skill, S, F, y, item)]; difficulty: {item: b} (missing item -> 0). Fits beta, gamma,
    rho and the weight w on b; b itself comes from an IRT fit on the same training data."""
    beta, gamma, rho, w = {}, 0.0, 0.0, 1.0
    n = max(1, len(rows))
    per_skill = {}
    for skill, *_ in rows:
        per_skill[skill] = per_skill.get(skill, 0) + 1
    for _ in range(epochs):
        g_beta, g_gamma, g_rho, g_w = {}, 0.0, 0.0, 0.0
        for skill, s, f, y, item in rows:
            b = difficulty.get(item, 0.0)
            err = _sigmoid(beta.get(skill, 0.0) + gamma * math.log1p(s) + rho * math.log1p(f) - w * b) - y
            g_beta[skill] = g_beta.get(skill, 0.0) + err
            g_gamma += err * math.log1p(s)
            g_rho += err * math.log1p(f)
            g_w -= err * b
        for skill, g in g_beta.items():
            v = beta.get(skill, 0.0)
            beta[skill] = v - lr * (g + l2 * v) / per_skill[skill]
        gamma -= lr * (g_gamma + l2 * gamma) / n
        rho -= lr * (g_rho + l2 * rho) / n
        w -= lr * (g_w + l2 * (w - 1.0)) / n
    return {'beta': beta, 'gamma': gamma, 'rho': rho, 'w': w, 'b': difficulty}


def predict_with_difficulty(params, skill, s, f, item):
    return _sigmoid(params['beta'].get(skill, 0.0) + params['gamma'] * math.log1p(s)
                    + params['rho'] * math.log1p(f) - params['w'] * params['b'].get(item, 0.0))
