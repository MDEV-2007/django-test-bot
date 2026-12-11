"""Learner Digital Twin: the only write path for learner mastery.

Validated answers -> observations -> BKT + evidence confidence -> LearnerSkillState,
with every applied step logged in LearnerSkillEvent. Idempotent per source answer.
Live updates apply answers in arrival order; `rebuild` replays a learner's whole history
in canonical order, so it is also the repair tool after a skipped/failed background run.
"""
import logging
from collections import OrderedDict

from django.db import transaction

from core import background
from core.models import SystemFeatureFlags

from .models import LearnerSkillEvent, LearnerSkillState, ModelParameterSet
from .models_math import bkt, confidence
from .observations import SOURCES, all_observations, test_observations

logger = logging.getLogger(__name__)

TWIN_VERSION = f'{bkt.MODEL_VERSION}+{confidence.MODEL_VERSION}'
CONFIDENCE_MASS = 0.95


def is_enabled():
    return SystemFeatureFlags.load().enable_learner_twin


def bkt_params():
    """Versioned parameters if stored, else the code's literature priors."""
    row = ModelParameterSet.objects.filter(name=bkt.MODEL_NAME, version=bkt.MODEL_VERSION).first()
    return bkt.BKTParams(**row.params) if row else bkt.BKTParams()


def apply_observations(observations, params=None, reward=False):
    """Apply observations to the Twin. Returns the number of newly applied events."""
    params = params or bkt_params()
    groups = OrderedDict()
    for obs in observations:
        groups.setdefault((obs.profile_id, obs.topic_id), []).append(obs)

    applied = 0
    for (profile_id, topic_id), group in groups.items():
        with transaction.atomic():
            state, _ = LearnerSkillState.objects.get_or_create(
                profile_id=profile_id, topic_id=topic_id, model_version=TWIN_VERSION,
                defaults={'p_mastery': params.p_init,
                          'confidence': confidence.confidence(1.0, 1.0, CONFIDENCE_MASS)},
            )
            # Lock first, then check what is already applied: concurrent runs for the
            # same answers serialise here and the second one finds them done.
            state = LearnerSkillState.objects.select_for_update().get(pk=state.pk)
            done = set(LearnerSkillEvent.objects.filter(
                model_version=TWIN_VERSION, source__in={o.source for o in group},
                source_id__in=[o.source_id for o in group],
            ).values_list('source', 'source_id'))
            events = []
            for obs in group:
                if (obs.source, obs.source_id) in done:
                    continue
                done.add((obs.source, obs.source_id))
                p_before = state.p_mastery
                state.p_mastery = bkt.update(p_before, obs.correct, params, obs.weight)
                if obs.correct:
                    state.evidence_alpha += obs.weight
                    state.correct += 1
                else:
                    state.evidence_beta += obs.weight
                state.attempts += 1
                if obs.observed_at and (state.last_practiced_at is None
                                        or obs.observed_at > state.last_practiced_at):
                    state.last_practiced_at = obs.observed_at
                events.append(LearnerSkillEvent(
                    profile_id=profile_id, topic_id=topic_id, model_version=TWIN_VERSION,
                    source=obs.source, source_id=obs.source_id, question_id=obs.question_id,
                    is_correct=obs.correct, weight=obs.weight,
                    p_before=p_before, p_after=state.p_mastery, observed_at=obs.observed_at,
                ))
            if not events:
                continue
            mastered_before = _is_mastered(events[0].p_before, None)
            state.confidence = confidence.confidence(
                state.evidence_alpha, state.evidence_beta, CONFIDENCE_MASS)
            state.save()
            if reward and not mastered_before and _is_mastered(state.p_mastery, state.confidence):
                transaction.on_commit(lambda pid=profile_id, tid=topic_id: _mastery_reward(pid, tid))
            LearnerSkillEvent.objects.bulk_create(events)
            applied += len(events)
    return applied


MASTERY_P = 0.95
MASTERY_REWARD_XP = 100


def _is_mastered(p_mastery, conf):
    return p_mastery >= MASTERY_P and (conf is None or conf >= LOW_CONFIDENCE)


def _mastery_reward(profile_id, topic_id):
    """Spec A §8.7: reward knowledge growth, once per learner and topic, behind its own flag
    (economy decision). Live answers only — rebuilds never pay out."""
    from accounts.models import Profile
    from analytics.models import ProductEvent
    from analytics.tracking import track_once
    if not SystemFeatureFlags.load().enable_mastery_rewards:
        return
    if ProductEvent.objects.filter(dedup_key=f'mastery_rewarded:{profile_id}:{topic_id}').exists():
        return
    profile = Profile.objects.filter(pk=profile_id).first()
    if profile is None:
        return
    track_once(profile, 'mastery_rewarded', f'{profile_id}:{topic_id}', topic_id=topic_id, xp=MASTERY_REWARD_XP)
    profile.add_xp(MASTERY_REWARD_XP)


def record_attempt(attempt_id):
    """Background entry point after a test is completed."""
    if not is_enabled():
        return 0
    return apply_observations(test_observations(attempt_id=attempt_id), reward=True)


def schedule_attempt(attempt_id):
    """Call from the request path once the attempt is completed; never blocks or raises."""
    try:
        transaction.on_commit(lambda: background.submit(record_attempt, attempt_id))
    except Exception:
        logger.exception('learner twin scheduling failed for attempt %s', attempt_id)


def record_source(source, source_id):
    """Background entry point for one practice answer (Sprint answer, revision review)."""
    if not is_enabled():
        return 0
    return apply_observations(SOURCES[source](ids=[source_id]), reward=True)


def schedule_source(source, source_id):
    """Like schedule_attempt, for one row of a practice source."""
    if source not in SOURCES:
        raise ValueError(f'unknown source {source}')
    try:
        transaction.on_commit(lambda: background.submit(record_source, source, source_id))
    except Exception:
        logger.exception('learner twin scheduling failed for %s %s', source, source_id)


# Below this the estimate is shown as "taxminiy", not as a measured percentage.
# [ENG] 2 correct answers -> 0.30; about 4-5 consistent answers reach it.
LOW_CONFIDENCE = 0.4
KNOWLEDGE_MAP_LIMIT = 8


def _forgetting_params():
    from .models_math import forgetting
    row = ModelParameterSet.objects.filter(
        name=forgetting.MODEL_NAME, version=forgetting.MODEL_VERSION).first()
    defaults = {'base_rate': 0.25, 'spacing_gain': 0.8}
    return {**defaults, **(row.params if row else {})}


def mastery_label(p):
    """Learner-facing level instead of a BKT percent: the model does not yet beat the
    base rate (audit LI-07), so a precise number would overstate what we know."""
    return 'yaxshi' if p >= 0.7 else "o'rta" if p >= 0.4 else 'kam'


def successful_review_days(state):
    """Spaced successful reviews: distinct days with a correct answer, minus the first one.
    Ten right answers in one sitting are not ten reviews (audit LI-02)."""
    from django.db.models.functions import TruncDate
    days = (LearnerSkillEvent.objects.filter(profile_id=state.profile_id, topic_id=state.topic_id,
                                             model_version=state.model_version, is_correct=True)
            .annotate(d=TruncDate('observed_at')).values('d').distinct().count())
    return max(0, days - 1)


def recall_mastery(state, now, fparams=None):
    """p_mastery discounted by the forgetting model (unchanged when never practised)."""
    from .models_math import forgetting
    p = state.p_mastery
    if state.last_practiced_at is None:
        return p
    fparams = fparams or _forgetting_params()
    days = max(0.0, (now - state.last_practiced_at).total_seconds() / 86400)
    rate = forgetting.decay_rate(fparams['base_rate'], successful_review_days(state), fparams['spacing_gain'])
    return forgetting.recall_probability(p, days, rate)


def knowledge_map(profile, subject=None, limit=KNOWLEDGE_MAP_LIMIT):
    """Read path for the dashboard (None when the Twin is off). One indexed query.
    Mastery is discounted by the forgetting model when last_practiced_at is set."""
    if not is_enabled():
        return None
    from django.utils import timezone
    qs = (LearnerSkillState.objects
          .filter(profile=profile, model_version=TWIN_VERSION)
          .select_related('topic'))
    if subject is not None:
        qs = qs.filter(topic__subject=subject)
    now = timezone.now()
    fparams = _forgetting_params()
    items = []
    for s in qs.order_by('-attempts', 'topic_id')[:limit]:
        p = recall_mastery(s, now, fparams)
        items.append({
            'topic_id': s.topic_id,
            'title': s.topic.title,
            'mastery': round(p * 100),
            'raw_mastery': round(s.p_mastery * 100),
            'confidence': round(s.confidence, 2),
            'is_estimate': s.confidence < LOW_CONFIDENCE,
            'attempts': s.attempts,
            'last_practiced_at': s.last_practiced_at,
        })
    return {'model_version': TWIN_VERSION, 'low_confidence': LOW_CONFIDENCE, 'items': items}


def rebuild(profile_id):
    """Recompute one learner's Twin (current version) from all their history."""
    with transaction.atomic():
        LearnerSkillEvent.objects.filter(profile_id=profile_id, model_version=TWIN_VERSION).delete()
        LearnerSkillState.objects.filter(profile_id=profile_id, model_version=TWIN_VERSION).delete()
        return apply_observations(all_observations(profile_id))
