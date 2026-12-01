"""Adaptive revision interval (spec B §1.7) — only for learners in the 'adaptive' arm of
the `adaptive-revision` experiment; everyone else keeps the fixed Leitner boxes.

    rate_n = base_rate / (1 + spacing_gain * successful_reviews)
    due    = days until P(L) * exp(-rate_n * t) falls to TARGET, clamped to [1, 60] days

Base rate and spacing gain are priors [HYP] until fitted from RevisionAttempt outcomes;
a ModelParameterSet('forgetting', forgetting-1.0.0) overrides them.
"""
from .experiments import arm_for
from .models import LearnerSkillState, ModelParameterSet
from .models_math import forgetting
from .twin import TWIN_VERSION

EXPERIMENT_KEY = 'adaptive-revision'
TARGET = 0.8
PRIORS = {'base_rate': 0.25, 'spacing_gain': 0.8}
MIN_DAYS, MAX_DAYS = 1, 60


def adaptive_days(item):
    """Interval in days for a promoted RevisionItem, or None to keep the Leitner box."""
    if getattr(item, 'profile_id', None) is None or arm_for(item.profile, EXPERIMENT_KEY) != 'adaptive':
        return None
    row = ModelParameterSet.objects.filter(name=forgetting.MODEL_NAME, version=forgetting.MODEL_VERSION).first()
    params = {**PRIORS, **(row.params if row else {})}
    state = LearnerSkillState.objects.filter(profile_id=item.profile_id, model_version=TWIN_VERSION,
                                             topic_id=item.question.topic_id).first()
    p_mastery = state.p_mastery if state else 0.9  # no Twin state: treat the correct answer as recall
    rate = forgetting.decay_rate(params['base_rate'], item.box, params['spacing_gain'])
    days = forgetting.days_until_due(max(p_mastery, TARGET + 0.01), rate, TARGET)
    return max(MIN_DAYS, min(MAX_DAYS, round(days)))
