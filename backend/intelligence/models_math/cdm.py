"""Cognitive diagnosis models DINA / DINO (spec B §1.5). Pure Python, small K.

    DINA (conjunctive): eta_ij = prod_k alpha_ik ^ q_jk      (needs ALL required skills)
    DINO (disjunctive): omega_ij = 1 - prod_k (1 - alpha_ik) ^ q_jk   (ANY required skill)
    P(X_ij = 1 | alpha) = (1 - s_j) if ideal else g_j

Posterior over all 2^K attribute profiles (uniform prior) gives per-skill mastery
probabilities; `fit_em` estimates slip/guess from many learners. Not wired to prod data:
needs an expert-validated Q-matrix (items x skills), which IlmIldizi does not have yet.
"""
import itertools

MODEL_VERSION = 'cdm-1.0.0'


def ideal(profile, q_row, rule='dina'):
    required = [a for a, q in zip(profile, q_row) if q]
    if not required:
        return True
    return all(required) if rule == 'dina' else any(required)


def posterior(responses, q_matrix, slip, guess, rule='dina'):
    """responses: {item: 0/1}. Returns (per-skill mastery probabilities, profile posterior)."""
    k = len(next(iter(q_matrix.values())))
    profiles = list(itertools.product((0, 1), repeat=k))
    weights = []
    for prof in profiles:
        like = 1.0
        for item, y in responses.items():
            p = (1 - slip[item]) if ideal(prof, q_matrix[item], rule) else guess[item]
            like *= p if y else (1 - p)
        weights.append(like)
    total = sum(weights) or 1.0
    post = [w / total for w in weights]
    marginals = [sum(p for prof, p in zip(profiles, post) if prof[s]) for s in range(k)]
    return marginals, dict(zip(profiles, post))


def fit_em(data, q_matrix, rule='dina', iterations=30):
    """data: [{item: 0/1}, ...] per learner -> (slip, guess) by EM, clipped to [0.01, 0.45]."""
    slip = {j: 0.2 for j in q_matrix}
    guess = {j: 0.2 for j in q_matrix}
    for _ in range(iterations):
        n_ideal = {j: 0.0 for j in q_matrix}
        c_ideal = {j: 0.0 for j in q_matrix}
        n_non = {j: 0.0 for j in q_matrix}
        c_non = {j: 0.0 for j in q_matrix}
        for responses in data:
            _, post = posterior(responses, q_matrix, slip, guess, rule)
            for prof, w in post.items():
                for j, y in responses.items():
                    if ideal(prof, q_matrix[j], rule):
                        n_ideal[j] += w
                        c_ideal[j] += w * y
                    else:
                        n_non[j] += w
                        c_non[j] += w * y
        for j in q_matrix:
            if n_ideal[j]:
                slip[j] = min(0.45, max(0.01, 1 - c_ideal[j] / n_ideal[j]))
            if n_non[j]:
                guess[j] = min(0.45, max(0.01, c_non[j] / n_non[j]))
    return slip, guess
