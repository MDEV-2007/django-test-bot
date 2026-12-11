"""Next Best Action v1: deterministic, explainable rules over the Learner Twin.

UNIFIED_SPECIFICATION.md §5. First matching rule wins:
  1. revision   — revision items are due (existing Leitner queue; forgetting model is step 7)
  2. diagnostic — a practised topic whose estimate is still uncertain (confidence < LOW_CONFIDENCE)
  3. practice   — a topic measured with enough evidence but low mastery (< LOW_MASTERY)
  4. new_topic  — the next topic of the subject the learner has not practised
  5. mixed      — interleaved practice across the subject
Topics the learner skipped in the last SKIP_COOLDOWN are not re-proposed, so the engine
does not keep pushing one topic. The utility formula U(a) stays an offline hypothesis.
"""
from datetime import timedelta

from django.db.models import Count, Q
from django.utils import timezone

from learning.models import Topic
from tests_app.models import RevisionItem
from tests_app.revision import due_q, quota_left

from .models import LearnerSkillState, Recommendation
from .twin import LOW_CONFIDENCE, TWIN_VERSION

MODEL_VERSION = 'nba-rules-1.0.0'
LOW_MASTERY = 0.6        # [ENG] below this a measured topic needs targeted practice
SKIP_COOLDOWN = timedelta(hours=24)
REUSE_WINDOW = timedelta(hours=24)

# Seconds; rough: ~30 s per question in Sprint, ~40 s per revision item.
WEAK_SCAN_LIMIT = 80  # states checked for forgetting per decision (one query each)
DURATION = {'revision': 300, 'diagnostic': 210, 'practice': 300, 'new_topic': 600, 'mixed': 300}
DIAGNOSTIC_COUNT = 7
PRACTICE_COUNT = 10


def _difficulty(p_mastery):
    return 'easy' if p_mastery < 0.3 else 'medium' if p_mastery < 0.7 else 'hard'


def decide(profile, subject=None, now=None, exclude_topic_ids=(), revision=True):
    """Pure decision (no writes). Returns the action dict with structured explanation.
    revision=False skips rule 1 — for callers that need a topic."""
    now = now or timezone.now()
    skipped = set(Recommendation.objects.filter(
        profile=profile, skipped_at__gte=now - SKIP_COOLDOWN, target_topic__isnull=False,
    ).values_list('target_topic_id', flat=True)) | set(exclude_topic_ids)

    candidates = []

    due = RevisionItem.objects.filter(due_q(now), profile=profile, mastered=False)
    if subject is not None:
        due = due.filter(Q(subject=subject) | Q(question__subject=subject))
    # Bugungi me'yor bajarilgan bo'lsa takrorlash yutmaydi: aks holda katta navbatda
    # tavsiya har doim faqat takrorlash bo'lib qolardi.
    due_count = min(due.count(), quota_left(profile, now)) if revision else 0
    if due_count:
        candidates.append({'action_type': 'revision', 'score': due_count, 'rule': 1})
        return _action('revision', None, None, '',
                       f"{due_count} ta xatoni takrorlash vaqti keldi",
                       {'due_count': due_count},
                       {'reason_key': 'revision_due', 'variables': {'due_count': due_count}},
                       candidates)

    states = LearnerSkillState.objects.filter(profile=profile, model_version=TWIN_VERSION) \
        .exclude(topic_id__in=skipped).select_related('topic')
    if subject is not None:
        states = states.filter(topic__subject=subject)

    uncertain = states.filter(confidence__lt=LOW_CONFIDENCE).order_by('-last_practiced_at', 'topic_id').first()
    from .diagnosis import error_hypotheses
    flagged = [h['topic_id'] for h in error_hypotheses(profile, subject)
               if h['kind'] == 'repeated_topic_errors' and h['topic_id'] not in skipped]
    if flagged:
        uncertain = states.filter(topic_id=flagged[0]).first() or uncertain
    if uncertain:
        candidates.append({'action_type': 'diagnostic', 'topic_id': uncertain.topic_id,
                           'score': 1 - uncertain.confidence, 'rule': 2})
        return _action('diagnostic', uncertain.topic, uncertain.confidence,
                       _difficulty(uncertain.p_mastery),
                       f"Ma'lumot hali kam ({uncertain.attempts} ta javob) — bilimingizni aniqlaymiz",
                       {'p_mastery': uncertain.p_mastery, 'confidence': uncertain.confidence,
                        'attempts': uncertain.attempts},
                       {'reason_key': 'low_confidence', 'variables': {
                        'attempts': uncertain.attempts, 'confidence': round(uncertain.confidence, 2)}},
                       candidates)

    from .adapters import adapter_for
    low_mastery = adapter_for(subject)['mastery'].get('low_mastery', LOW_MASTERY) if subject else LOW_MASTERY
    # Forgetting-adjusted (audit LI-02): a topic mastered weeks ago can be weak again today.
    from .twin import _forgetting_params, mastery_label, recall_mastery
    fparams = _forgetting_params()
    scored = sorted(((recall_mastery(st, now, fparams), st.topic_id, st)
                     for st in states.order_by('p_mastery', 'topic_id')[:WEAK_SCAN_LIMIT]),
                    key=lambda t: (t[0], t[1]))
    weak_p, _, weak = scored[0] if scored and scored[0][0] < low_mastery else (None, None, None)
    if weak:
        candidates.append({'action_type': 'practice', 'topic_id': weak.topic_id,
                           'score': 1 - weak_p, 'rule': 3})
        return _action('practice', weak.topic, weak.confidence,
                       _difficulty(weak_p),
                       f"O'zlashtirish {mastery_label(weak_p)} — mustahkamlash kerak",
                       {'p_mastery': weak.p_mastery, 'recall': weak_p, 'confidence': weak.confidence},
                       {'reason_key': 'low_mastery', 'variables': {
                        'p_mastery': round(weak_p, 2), 'threshold': low_mastery}},
                       candidates)

    practised = LearnerSkillState.objects.filter(profile=profile, model_version=TWIN_VERSION) \
        .values_list('topic_id', flat=True)
    topics = Topic.objects.annotate(n=Count('questions')).filter(n__gt=0) \
        .exclude(id__in=practised).exclude(id__in=skipped)
    if subject is not None:
        topics = topics.filter(subject=subject)
    new = topics.order_by('order', 'id').first()
    if new:
        candidates.append({'action_type': 'new_topic', 'topic_id': new.id, 'rule': 4})
        return _action('new_topic', new, None, '',
                       "Hali boshlanmagan keyingi mavzu", {},
                       {'reason_key': 'next_unpractised_topic', 'variables': {'topic_title': new.title}},
                       candidates)

    candidates.append({'action_type': 'mixed', 'rule': 5})
    return _action('mixed', None, None, '',
                   "Barcha mavzular yaxshi — aralash mashq bilimni mustahkamlaydi", {},
                   {'reason_key': 'all_topics_strong', 'variables': {}},
                   candidates)


def _action(action_type, topic, confidence, difficulty, reason, context, explanation, candidates):
    return {
        'action_type': action_type, 'target_topic': topic,
        'confidence': confidence, 'difficulty': difficulty,
        'reason': reason, 'context': context,
        'explanation': {**explanation, 'candidates': candidates},
    }


def next_best_action(profile, subject=None):
    """Decide, log (reusing an unanswered identical recommendation from the last day),
    and return the API payload."""
    action = decide(profile, subject)
    topic = action['target_topic']
    rec = log_recommendation(profile, action, subject)
    return {
        'id': rec.id,
        'action_type': rec.action_type,
        'target_topic': {'id': topic.id, 'title': topic.title, 'subject_id': topic.subject_id} if topic else None,
        'reason': rec.reason,
        'expected_duration_s': rec.expected_duration_s,
        'difficulty': rec.difficulty,
        'confidence': rec.confidence,
        'question_count': {'diagnostic': DIAGNOSTIC_COUNT, 'practice': PRACTICE_COUNT,
                           'mixed': PRACTICE_COUNT}.get(rec.action_type),
        'model_version': rec.model_version,
        'explanation': rec.explanation or {},
    }


def log_recommendation(profile, action, subject=None):
    """Store a decided action as a Recommendation (reusing an unanswered identical one
    from the last day) so shown/accepted/skipped and the outcome can be tracked."""
    topic = action['target_topic']
    rec = Recommendation.objects.filter(
        profile=profile, action_type=action['action_type'], target_topic=topic,
        model_version=MODEL_VERSION, accepted_at__isnull=True, skipped_at__isnull=True,
        shown_at__gte=timezone.now() - REUSE_WINDOW,
    ).order_by('-shown_at').first()
    if rec is None:
        rec = Recommendation.objects.create(
            profile=profile, action_type=action['action_type'], target_topic=topic,
            subject_id_snapshot=getattr(subject, 'pk', None), reason=action['reason'],
            expected_duration_s=DURATION[action['action_type']], difficulty=action['difficulty'],
            confidence=action['confidence'], context=action['context'],
            explanation=action.get('explanation', {}), model_version=MODEL_VERSION,
        )
        from analytics.tracking import track_once
        track_once(profile, 'recommendation_shown', rec.pk, recommendation_id=rec.pk,
                   action_type=rec.action_type, topic_id=rec.target_topic_id, model_version=MODEL_VERSION)
    return rec


def cross_subject_action(profile):
    """Cross-subject NBA: recommend the subject with the most urgent action (Phase 3).
    Returns the best action across all subjects, or None."""
    from tests_app.models import Subject
    subjects = Subject.objects.all()
    best = None
    best_priority = 999
    priority_map = {'revision': 1, 'diagnostic': 2, 'practice': 3, 'new_topic': 4, 'mixed': 5}
    for subject in subjects:
        action = decide(profile, subject)
        p = priority_map.get(action['action_type'], 5)
        if p < best_priority:
            best_priority = p
            best = {**action, 'subject': {'id': subject.id, 'name': subject.name}}
    return best


def record_feedback(profile, rec_id, outcome):
    """'accepted' or 'skipped'; first answer wins. Returns False if not this learner's."""
    field = {'accepted': 'accepted_at', 'skipped': 'skipped_at'}.get(outcome)
    if field is None:
        raise ValueError('outcome must be accepted or skipped')
    qs = Recommendation.objects.filter(pk=rec_id, profile=profile)
    if not qs.exists():
        return False
    if qs.filter(accepted_at__isnull=True, skipped_at__isnull=True).update(**{field: timezone.now()}):
        from analytics.tracking import track_once
        track_once(profile, f'recommendation_{outcome}', rec_id, recommendation_id=rec_id)
    return True
