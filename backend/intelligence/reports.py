"""Read-only Learning Intelligence views for the UI (spec A §13): test result breakdown,
profile mastery map + history. Nothing here writes."""
from tests_app.models import AttemptAnswer

from .models import LearnerSkillEvent
from .twin import TWIN_VERSION, is_enabled, knowledge_map

HISTORY = 15


def attempt_report(attempt):
    """Per-topic result of one test, Twin change caused by it, and the next step; None if off."""
    if not is_enabled():
        return None
    answers = (AttemptAnswer.objects.filter(attempt=attempt, question__topic__isnull=False)
               .select_related('question__topic'))
    topics, answer_ids = {}, []
    for a in answers:
        if a.is_skipped:
            continue
        t = a.question.topic
        row = topics.setdefault(t.id, {'topic_id': t.id, 'title': t.title, 'correct': 0, 'total': 0})
        row['total'] += 1
        row['correct'] += int(bool(a.is_correct))
        answer_ids.append(a.id)
    events = (LearnerSkillEvent.objects.filter(model_version=TWIN_VERSION, source='test', source_id__in=answer_ids)
              .order_by('id').values_list('topic_id', 'p_before', 'p_after'))
    for topic_id, before, after in events:
        row = topics.get(topic_id)
        if row is not None:
            row.setdefault('mastery_before', round(before * 100))
            row['mastery_after'] = round(after * 100)
    from .nba import decide
    subject = attempt.test.subject if attempt.test else None
    action = decide(attempt.profile, subject)
    return {
        'model_version': TWIN_VERSION,
        'topics': sorted(topics.values(), key=lambda r: (r['correct'] / r['total'], r['title'])),
        'twin_updated': bool(events),
        'next_action': {'action_type': action['action_type'], 'reason': action['reason'],
                        'topic': action['target_topic'].title if action['target_topic'] else None},
    }


def profile_report(profile):
    """All-subject mastery map and the latest evidence the Twin used; None if off."""
    km = knowledge_map(profile, None, limit=40)
    if km is None:
        return None
    history = (LearnerSkillEvent.objects.filter(profile=profile, model_version=TWIN_VERSION)
               .select_related('topic').order_by('-observed_at', '-id')[:HISTORY])
    return {**km, 'history': [{'topic': e.topic.title, 'correct': e.is_correct, 'source': e.source,
                               'at': e.observed_at, 'mastery_after': round(e.p_after * 100)} for e in history]}
