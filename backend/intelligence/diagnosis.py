"""Error diagnosis v1 (spec A §4.5, Phase 2): hypotheses, never verdicts.

A wrong answer does not prove a cause, so this only flags patterns worth checking with
more items: several recent wrong answers on one topic, or the same question failed
repeatedly. The NBA's diagnostic rule and the AI Mentor use these as "check this".
"""
from collections import Counter

from tests_app.models import RevisionItem

from .models import LearnerSkillEvent
from .twin import TWIN_VERSION

RECENT_EVENTS = 40
TOPIC_ERRORS = 3
SAME_QUESTION_ERRORS = 2


def error_hypotheses(profile, subject=None):
    events = LearnerSkillEvent.objects.filter(profile=profile, model_version=TWIN_VERSION).select_related('topic')
    if subject is not None:
        events = events.filter(topic__subject=subject)
    recent = list(events.order_by('-observed_at', '-id')[:RECENT_EVENTS])
    wrong = Counter(e.topic for e in recent if not e.is_correct)
    out = [{'kind': 'repeated_topic_errors', 'topic_id': t.id, 'topic': t.title, 'evidence': n,
            'status': 'hypothesis', 'check': 'diagnostic'}
           for t, n in wrong.most_common() if n >= TOPIC_ERRORS]
    stuck = RevisionItem.objects.filter(profile=profile, mastered=False, times_wrong__gte=SAME_QUESTION_ERRORS,
                                        question__topic__isnull=False).select_related('question__topic')
    if subject is not None:
        stuck = stuck.filter(question__topic__subject=subject)
    for item in stuck.order_by('-times_wrong')[:5]:
        out.append({'kind': 'repeated_same_question', 'topic_id': item.question.topic_id,
                    'topic': item.question.topic.title, 'question_id': item.question_id,
                    'evidence': item.times_wrong, 'status': 'hypothesis', 'check': 'revision'})
    return out
