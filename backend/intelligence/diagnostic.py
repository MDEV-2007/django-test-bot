"""Cold-start diagnostic sprint (Phase 2): short adaptive test that sets initial Twin state.

A new learner with no history on a subject gets 7 items spread across the difficulty
range. After answering, MLE theta is computed and used to seed LearnerSkillState for
each topic the items touch.

Behind feature flag 'diagnostic_sprint'.
"""
import math
import random

from django.utils import timezone

from .models import LearnerSkillState, ModelParameterSet
from .models_math import irt
from .selection import _spread
from .twin import TWIN_VERSION, is_enabled

DIAGNOSTIC_COUNT = 7
MIN_CALIBRATED = 10


def needs_diagnostic(profile, subject):
    """True when learner has no Twin states for this subject's topics."""
    if not is_enabled():
        return False
    from learning.models import Topic
    topic_ids = list(Topic.objects.filter(subject=subject).values_list('id', flat=True))
    if not topic_ids:
        return False
    existing = LearnerSkillState.objects.filter(
        profile=profile, topic_id__in=topic_ids, model_version=TWIN_VERSION,
    ).count()
    return existing == 0


def build_diagnostic(subject):
    """Pick DIAGNOSTIC_COUNT items from the subject, spread across difficulty range.
    Returns list of question IDs, or None if insufficient calibrated items."""
    from tests_app.models import Question

    row = ModelParameterSet.objects.filter(name='irt', version=irt.MODEL_VERSION).first()
    b = (row.params or {}).get('b', {}) if row else {}

    candidates = list(
        Question.objects.filter(subject=subject, is_archived=False, topic__isnull=False)
        .values_list('id', flat=True)
    )
    calibrated = [qid for qid in candidates if str(qid) in b]
    if len(calibrated) < MIN_CALIBRATED:
        return None

    sorted_by_diff = sorted(calibrated, key=lambda i: b[str(i)])
    spread = _spread(sorted_by_diff)
    return spread[:DIAGNOSTIC_COUNT]


def score_diagnostic(profile, question_ids, answers):
    """After diagnostic answers, compute MLE theta and seed Twin states.
    answers: list of (question_id, is_correct) pairs.
    Returns {'theta': float, 'se': float, 'topics_seeded': int}."""
    row = ModelParameterSet.objects.filter(name='irt', version=irt.MODEL_VERSION).first()
    b = (row.params or {}).get('b', {}) if row else {}
    a_dict = (row.params or {}).get('a', {}) if row else {}

    responses = [(str(qid), int(correct)) for qid, correct in answers if str(qid) in b]
    if len(responses) < 2:
        return {'theta': 0.0, 'se': math.inf, 'topics_seeded': 0}

    theta, se = irt.estimate_ability(responses, b, a_dict or None)

    # Convert theta to p_mastery via sigmoid, seed all topics the items touch
    from tests_app.models import Question
    topic_ids = set(
        Question.objects.filter(id__in=question_ids, topic__isnull=False)
        .values_list('topic_id', flat=True)
    )

    p_mastery = 1 / (1 + math.exp(-theta))
    now = timezone.now()
    seeded = 0
    for tid in topic_ids:
        _, created = LearnerSkillState.objects.get_or_create(
            profile=profile, topic_id=tid, model_version=TWIN_VERSION,
            defaults={
                'p_mastery': p_mastery,
                'evidence_alpha': 2.0,
                'evidence_beta': max(1.0, 2.0 * (1 - p_mastery) / max(p_mastery, 0.01)),
                'confidence': 0.3,
                'attempts': len(responses),
                'correct': sum(c for _, c in responses),
                'last_practiced_at': now,
            },
        )
        if created:
            seeded += 1

    return {'theta': round(theta, 3), 'se': round(se, 3), 'topics_seeded': seeded}
