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
from tests_app.revision import due_q

from .models import LearnerSkillState, Recommendation
from .twin import LOW_CONFIDENCE, TWIN_VERSION

MODEL_VERSION = 'nba-rules-1.0.0'
LOW_MASTERY = 0.6        # [ENG] below this a measured topic needs targeted practice
SKIP_COOLDOWN = timedelta(hours=24)
REUSE_WINDOW = timedelta(hours=24)

# Seconds; rough: ~30 s per question in Sprint, ~40 s per revision item.
DURATION = {'revision': 300, 'diagnostic': 210, 'practice': 300, 'new_topic': 600, 'mixed': 300}
DIAGNOSTIC_COUNT = 7
PRACTICE_COUNT = 10


def _difficulty(p_mastery):
    return 'easy' if p_mastery < 0.3 else 'medium' if p_mastery < 0.7 else 'hard'


def decide(profile, subject=None, now=None, exclude_topic_ids=(), revision=True):
    """Pure decision (no writes). Returns the action dict. revision=False skips rule 1 —
    for callers that need a topic (the Learning Loop runs its own mistake cleanup)."""
    now = now or timezone.now()
    skipped = set(Recommendation.objects.filter(
        profile=profile, skipped_at__gte=now - SKIP_COOLDOWN, target_topic__isnull=False,
    ).values_list('target_topic_id', flat=True)) | set(exclude_topic_ids)

    due = RevisionItem.objects.filter(due_q(now), profile=profile, mastered=False)
    if subject is not None:
        due = due.filter(Q(subject=subject) | Q(question__subject=subject))
    due_count = due.count() if revision else 0
    if due_count:
        return {'action_type': 'revision', 'target_topic': None, 'confidence': None, 'difficulty': '',
                'reason': f"{due_count} ta xatoni takrorlash vaqti keldi",
                'context': {'due_count': due_count}}

    states = LearnerSkillState.objects.filter(profile=profile, model_version=TWIN_VERSION) \
        .exclude(topic_id__in=skipped).select_related('topic')
    if subject is not None:
        states = states.filter(topic__subject=subject)

    uncertain = states.filter(confidence__lt=LOW_CONFIDENCE).order_by('-last_practiced_at', 'topic_id').first()
    # A topic with a repeated-error hypothesis is checked first (spec A §4.5).
    from .diagnosis import error_hypotheses
    flagged = [h['topic_id'] for h in error_hypotheses(profile, subject)
               if h['kind'] == 'repeated_topic_errors' and h['topic_id'] not in skipped]
    if flagged:
        uncertain = states.filter(topic_id=flagged[0]).first() or uncertain
    if uncertain:
        return {'action_type': 'diagnostic', 'target_topic': uncertain.topic,
                'confidence': uncertain.confidence, 'difficulty': _difficulty(uncertain.p_mastery),
                'reason': f"Ma'lumot hali kam ({uncertain.attempts} ta javob) — bilimingizni aniqlaymiz",
                'context': {'p_mastery': uncertain.p_mastery, 'confidence': uncertain.confidence,
                            'attempts': uncertain.attempts}}

    from .adapters import adapter_for
    low_mastery = adapter_for(subject)['mastery'].get('low_mastery', LOW_MASTERY) if subject else LOW_MASTERY
    weak = states.filter(p_mastery__lt=low_mastery).order_by('p_mastery', 'topic_id').first()
    if weak:
        return {'action_type': 'practice', 'target_topic': weak.topic,
                'confidence': weak.confidence, 'difficulty': _difficulty(weak.p_mastery),
                'reason': f"O'zlashtirish taxminan {round(weak.p_mastery * 100)}% — mustahkamlash kerak",
                'context': {'p_mastery': weak.p_mastery, 'confidence': weak.confidence}}

    practised = LearnerSkillState.objects.filter(profile=profile, model_version=TWIN_VERSION) \
        .values_list('topic_id', flat=True)
    topics = Topic.objects.annotate(n=Count('questions')).filter(n__gt=0) \
        .exclude(id__in=practised).exclude(id__in=skipped)
    if subject is not None:
        topics = topics.filter(subject=subject)
    new = topics.order_by('order', 'id').first()
    if new:
        return {'action_type': 'new_topic', 'target_topic': new, 'confidence': None, 'difficulty': '',
                'reason': "Hali boshlanmagan keyingi mavzu", 'context': {}}

    return {'action_type': 'mixed', 'target_topic': None, 'confidence': None, 'difficulty': '',
            'reason': "Barcha mavzular yaxshi — aralash mashq bilimni mustahkamlaydi", 'context': {}}


def next_best_action(profile, subject=None):
    """Decide, log (reusing an unanswered identical recommendation from the last day),
    and return the API payload."""
    action = decide(profile, subject)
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
            confidence=action['confidence'], context=action['context'], model_version=MODEL_VERSION,
        )
        from analytics.tracking import track_once
        track_once(profile, 'recommendation_shown', rec.pk, recommendation_id=rec.pk,
                   action_type=rec.action_type, topic_id=rec.target_topic_id, model_version=MODEL_VERSION)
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
    }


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
