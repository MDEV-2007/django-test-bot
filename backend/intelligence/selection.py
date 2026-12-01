"""Pick practice items near the learner's level (desirable difficulty, spec A §8.2–8.3).

Target: items the learner answers correctly ~70 % of the time. Ability on the topic is
approximated from the Twin as theta = logit(P(L)) [ENG — BKT mastery is not an IRT
ability]; item difficulty b comes from intel_calibrate_items. Returns None (caller keeps
its random choice) when the Twin is off or items are not calibrated.
"""
import math

from .models import LearnerSkillState, ModelParameterSet
from .models_math import irt
from .twin import LOW_CONFIDENCE, TWIN_VERSION, is_enabled

TARGET_P = 0.7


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


def order_by_difficulty(profile, topic, ids, rng):
    if profile is None or topic is None or not ids or not is_enabled():
        return None
    row = ModelParameterSet.objects.filter(name='irt', version=irt.MODEL_VERSION).first()
    b = (row.params or {}).get('b', {}) if row else {}
    if not b:
        return None
    state = LearnerSkillState.objects.filter(profile=profile, topic=topic, model_version=TWIN_VERSION).first()
    known = [i for i in ids if str(i) in b]
    unknown = [i for i in ids if str(i) not in b]
    rng.shuffle(unknown)
    if state is None or state.confidence < LOW_CONFIDENCE:
        # Diagnostic mode (spec A §8.2): the estimate is uncertain, so spread items over the
        # whole difficulty range — easy to hard — instead of clustering at one level.
        return _spread(sorted(known, key=lambda i: b[str(i)])) + unknown
    p = min(0.95, max(0.05, state.p_mastery))
    target = math.log(p / (1 - p)) - math.log(TARGET_P / (1 - TARGET_P))
    # Small jitter so equally suitable items rotate between loops.
    return sorted(known, key=lambda i: abs(b[str(i)] - target) + rng.uniform(0, 0.3)) + unknown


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
