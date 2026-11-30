"""Prediction metrics for model benchmarks (spec B §5). Pure Python.

y: list of 0/1 outcomes, p: list of predicted P(correct) in [0, 1], same length.
"""
import math

MODEL_VERSION = 'evaluation-1.0.0'
_EPS = 1e-12


def auc(y, p):
    """ROC AUC via rank statistic (ties get average rank). None if one class only."""
    pos = sum(y)
    neg = len(y) - pos
    if not pos or not neg:
        return None
    order = sorted(range(len(p)), key=lambda i: p[i])
    ranks = [0.0] * len(p)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and p[order[j + 1]] == p[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    rank_sum = sum(r for r, t in zip(ranks, y) if t)
    return (rank_sum - pos * (pos + 1) / 2) / (pos * neg)


def log_loss(y, p):
    return -sum(t * math.log(max(q, _EPS)) + (1 - t) * math.log(max(1 - q, _EPS))
                for t, q in zip(y, p)) / len(y)


def brier(y, p):
    return sum((q - t) ** 2 for t, q in zip(y, p)) / len(y)


def accuracy(y, p):
    return sum((q >= 0.5) == bool(t) for t, q in zip(y, p)) / len(y)


def calibration(y, p, bins=10):
    """(expected calibration error, [(bin_mean_p, observed_rate, n), ...])."""
    buckets = [[] for _ in range(bins)]
    for t, q in zip(y, p):
        buckets[min(int(q * bins), bins - 1)].append((t, q))
    table, ece = [], 0.0
    for b in buckets:
        if not b:
            continue
        mean_p = sum(q for _, q in b) / len(b)
        rate = sum(t for t, _ in b) / len(b)
        ece += len(b) / len(y) * abs(mean_p - rate)
        table.append((round(mean_p, 3), round(rate, 3), len(b)))
    return ece, table


def report(y, p):
    ece, _ = calibration(y, p)
    a = auc(y, p)
    return {'n': len(y), 'auc': None if a is None else round(a, 4), 'log_loss': round(log_loss(y, p), 4),
            'brier': round(brier(y, p), 4), 'accuracy': round(accuracy(y, p), 4), 'ece': round(ece, 4)}
