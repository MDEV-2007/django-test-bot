"""Pick practice items near the learner's level (desirable difficulty, spec A §8.2–8.3).

Target: items the learner answers correctly ~70 % of the time. Ability estimated via
IRT MLE when sufficient calibrated history exists, falls back to logit(P(L)) from
the Twin. Item difficulty b from intel_calibrate_items.
"""
import math

from django.db import models as db_models

from .models import LearnerSkillEvent, LearnerSkillState, ModelParameterSet
from .models_math import irt
from .twin import LOW_CONFIDENCE, TWIN_VERSION, is_enabled

TARGET_P = 0.7
MIN_IRT_HISTORY = 5


def _spread(ordered):
    """Re-order a difficulty-sorted list so every prefix covers easy..hard evenly
    (van der Corput positions: 1/2, 1/4, 3/4, 1/8, ...)."""
    n = len(ordered)
    out, seen, k = [], set(), 1
    while len(out) < n and k < 4 * n + 4:
        x, denom, j = 0.0, 1.0, k
        while j:
            denom *= 2
            x += (j % 2) / denom
            j //= 2
        idx = min(n - 1, int(x * n))
        if idx not in seen:
            seen.add(idx)
            out.append(ordered[idx])
        k += 1
    return out + [o for i, o in enumerate(ordered) if i not in seen]


def _theta_from_history(profile, topic, b, a=None):
    """MLE theta from learner's response history on calibrated items. Returns (theta, se)."""
    events = (LearnerSkillEvent.objects
              .filter(profile=profile, topic=topic, model_version=TWIN_VERSION)
              .values_list('question_id', 'is_correct'))
    responses = [(str(qid), int(correct)) for qid, correct in events]
    if len([r for r in responses if r[0] in b]) < MIN_IRT_HISTORY:
        return None, math.inf
    return irt.estimate_ability(responses, b, a)


def _theta_fallback(state):
    """logit(P(L)) fallback when IRT history insufficient."""
    p = min(0.95, max(0.05, state.p_mastery))
    return math.log(p / (1 - p))


def order_by_difficulty(profile, topic, ids, rng, mode='desirable'):
    """mode: 'desirable' (target ~70% correct) or 'max_info' (maximum Fisher information)."""
    if profile is None or topic is None or not ids or not is_enabled():
        return None
    row = ModelParameterSet.objects.filter(name='irt', version=irt.MODEL_VERSION).first()
    b = (row.params or {}).get('b', {}) if row else {}
    a_dict = (row.params or {}).get('a', {}) if row else {}
    if not b:
        return None
    state = LearnerSkillState.objects.filter(profile=profile, topic=topic, model_version=TWIN_VERSION).first()
    known = [i for i in ids if str(i) in b]
    unknown = [i for i in ids if str(i) not in b]
    rng.shuffle(unknown)
    if state is None or state.confidence < LOW_CONFIDENCE:
        return _spread(sorted(known, key=lambda i: b[str(i)])) + unknown

    # Proper IRT theta when enough history, else logit(P(L)) fallback
    theta, se = _theta_from_history(profile, topic, b, a_dict or None)
    if theta is None:
        theta = _theta_fallback(state)

    if mode == 'max_info':
        # argmax I_j(theta_hat) — most informative items first
        return sorted(known, key=lambda i: -irt.information(
            theta, b[str(i)], a_dict.get(str(i), 1.0)) + rng.uniform(0, 0.01)) + unknown

    # Desirable difficulty: target ~70% correct
    target = theta - math.log(TARGET_P / (1 - TARGET_P))
    return sorted(known, key=lambda i: abs(b[str(i)] - target) + rng.uniform(0, 0.3)) + unknown


def record_exposure(question_ids):
    """Increment exposure counter for items shown today."""
    from datetime import date
    from .models import ItemExposure
    today = date.today()
    for qid in question_ids:
        obj, _ = ItemExposure.objects.get_or_create(question_id=qid, window_start=today)
        ItemExposure.objects.filter(pk=obj.pk).update(count=db_models.F('count') + 1)


ARENA_POOL = 60


def arena_questions(qs, count, elos):
    """Battle rounds of similar difficulty near the players' level (spec A §8.5): target b
    makes the average player ~50 % correct, theta from ELO (logistic, 400 points = factor 10)
    [ENG]. Falls back to random order when the Twin is off or items are not calibrated."""
    import random
    pool = list(qs.order_by('?')[:ARENA_POOL])
    row = ModelParameterSet.objects.filter(name='irt', version=irt.MODEL_VERSION).first() if is_enabled() else None
    b = (row.params or {}).get('b', {}) if row else {}
    known = [q for q in pool if str(q.id) in b]
    if len(known) < count or not elos:
        return pool[:count]
    target = (sum(elos) / len(elos) - 1000) * math.log(10) / 400
    rng = random.Random()
    return sorted(known, key=lambda q: abs(b[str(q.id)] - target) + rng.uniform(0, 0.3))[:count]
