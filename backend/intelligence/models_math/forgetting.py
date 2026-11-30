"""Exponential forgetting and the revision due time derived from it.

    R(t)       = exp(-rate * t)                       t in days since last practice
    rate_n     = base_rate / (1 + spacing_gain * n)   n = successful reviews  [HYPOTHESIS]
    p_recall   = P(L) * R(t)                          BKT state is never overwritten
    t_due      = ln(P(L) / target) / rate             0 when P(L) <= target

The exponential form is the classic Ebbinghaus-style approximation; the spacing term and
all parameter values are design hypotheses until fitted on revision outcomes (P2).
No default rates here on purpose: they come from a versioned parameter set.
"""
import math

MODEL_NAME = 'forgetting'
MODEL_VERSION = 'forgetting-1.0.0'


def _check_rate(rate):
    if rate <= 0:
        raise ValueError(f'rate must be > 0, got {rate}')


def decay_rate(base_rate, successful_reviews, spacing_gain):
    """Forgetting rate after n successful reviews (more reviews -> slower forgetting)."""
    _check_rate(base_rate)
    if successful_reviews < 0 or spacing_gain < 0:
        raise ValueError('successful_reviews and spacing_gain must be >= 0')
    return base_rate / (1 + spacing_gain * successful_reviews)


def retention(days, rate):
    """R(t) in (0, 1]. Negative elapsed time is a caller bug (clock/ordering), so it raises."""
    _check_rate(rate)
    if days < 0:
        raise ValueError(f'days must be >= 0, got {days}')
    return math.exp(-rate * days)


def recall_probability(p_mastery, days, rate):
    """Mastery discounted by retention; read-time only."""
    if not 0.0 <= p_mastery <= 1.0:
        raise ValueError(f'p_mastery must be in [0, 1], got {p_mastery}')
    return p_mastery * retention(days, rate)


def days_until_due(p_mastery, rate, target=0.8):
    """Days from last practice until p_recall drops to target."""
    _check_rate(rate)
    if not 0.0 < target < 1.0:
        raise ValueError(f'target must be in (0, 1), got {target}')
    if p_mastery <= target:
        return 0.0
    return math.log(p_mastery / target) / rate
