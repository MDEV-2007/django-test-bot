"""Error diagnosis v1 (spec A §4.5, Phase 2): hypotheses, never verdicts.

A wrong answer does not prove a cause, so this only flags patterns worth checking with
more items: several recent wrong answers on one topic, or the same question failed
repeatedly. The NBA's diagnostic rule and the AI Mentor use these as "check this".
"""
from collections import Counter

from tests_app.models import RevisionItem

from .models import LearnerSkillEvent, LearnerSkillState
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


# ─── mistake categories (hypotheses for the tutor, never verdicts) ──────────

MISTAKE_LABELS = {
    'forgotten': "Oldin bilganini unutish",
    'not_understood': "Mavzuni tushunmaslik",
    'careless': "E'tiborsizlik",
    'confused_concepts': "O'xshash tushunchalarni chalkashtirish",
    'rule_misapplied': "Qoida yoki formulani noto'g'ri qo'llash",
    'misread_question': "Savolni noto'g'ri tushunish",
    'unknown': "Sababi aniqlanmagan",
}
FORGOT_FROM = 0.7       # topic raw mastery that counts as "was known"
FORGOT_DROP = 0.15      # forgetting-model drop that counts as "probably forgotten"
WEAK_BELOW = 0.5
STRONG_FROM = 0.8
SAME_WRONG_CHOICE = 2
PRACTICE_COUNT = 5


def classify_mistakes(profile, answers, now=None):
    """One hypothesis per wrong AttemptAnswer, from the learner's own data only.

    'strong' evidence: the same question was answered correctly earlier. Everything
    else is 'hypothesis'. rule_misapplied / misread_question cannot be told apart
    from stored data, so they are never returned here — 'unknown' leaves room for the
    tutor to suggest them, explicitly as a guess. Four queries for the whole batch.
    """
    from django.utils import timezone

    from tests_app.models import AttemptAnswer

    from .twin import LOW_CONFIDENCE, _forgetting_params, recall_mastery
    now = now or timezone.now()
    answers = list(answers)
    if not answers:
        return []
    qids = {a.question_id for a in answers}
    topic_ids = {a.question.topic_id for a in answers if a.question.topic_id}

    correct_at = {}
    for qid, at in (AttemptAnswer.objects
                    .filter(attempt__profile=profile, attempt__is_completed=True, attempt__is_cheating_flagged=False,
                            question_id__in=qids, is_correct=True)
                    .values_list('question_id', 'attempt__completed_at')):
        correct_at.setdefault(qid, []).append(at)
    wrong_picks = Counter(AttemptAnswer.objects
                          .filter(attempt__profile=profile, attempt__is_completed=True, question_id__in=qids,
                                  is_correct=False, selected_choice__isnull=False)
                          .values_list('question_id', 'selected_choice_id'))
    states = {s.topic_id: s for s in LearnerSkillState.objects.filter(
        profile=profile, model_version=TWIN_VERSION, topic_id__in=topic_ids)}
    in_revision = set(RevisionItem.objects.filter(profile=profile, question_id__in=qids, mastered=False)
                      .values_list('question_id', flat=True))
    fparams = _forgetting_params()

    out = []
    for a in answers:
        when = a.attempt.completed_at
        s = states.get(a.question.topic_id)
        recall = recall_mastery(s, now, fparams) if s else None
        picks = wrong_picks.get((a.question_id, a.selected_choice_id), 0) if a.selected_choice_id else 0
        if any(at and when and at < when for at in correct_at.get(a.question_id, ())):
            cat, strength, evidence = 'forgotten', 'strong', "bu savolga avval to'g'ri javob bergan"
        elif s and s.p_mastery >= FORGOT_FROM and s.p_mastery - recall >= FORGOT_DROP:
            days = (now - s.last_practiced_at).days
            cat, strength, evidence = ('forgotten', 'hypothesis',
                                       f"mavzu avval ~{round(s.p_mastery * 100)}% o'zlashtirilgan, "
                                       f"oxirgi mashqdan beri {days} kun o'tgan")
        elif picks >= SAME_WRONG_CHOICE:
            cat, strength, evidence = ('confused_concepts', 'hypothesis',
                                       f"aynan shu noto'g'ri variant {picks} marta tanlangan")
        elif s and s.confidence >= LOW_CONFIDENCE and s.p_mastery < WEAK_BELOW:
            cat, strength, evidence = ('not_understood', 'hypothesis',
                                       f"mavzu o'zlashtirilishi taxminan {round(s.p_mastery * 100)}% "
                                       f"({s.attempts} ta javob asosida)")
        elif s and s.confidence >= LOW_CONFIDENCE and recall >= STRONG_FROM:
            cat, strength, evidence = ('careless', 'hypothesis',
                                       "mavzu yaxshi o'zlashtirilgan, xato yakka holat")
        else:
            cat, strength, evidence = 'unknown', 'hypothesis', "ma'lumot sababni aniqlash uchun yetarli emas"
        topic_id = a.question.topic_id
        sid = a.question.topic.subject_id if topic_id else None
        out.append({
            'question_id': a.question_id, 'category': cat, 'label': MISTAKE_LABELS[cat],
            'strength': strength, 'evidence': evidence, 'in_revision': a.question_id in in_revision,
            'practice_href': (f'/sprint?autostart=true&subject={sid or "all"}&topic_id={topic_id}'
                              f'&count={PRACTICE_COUNT}') if topic_id else None,
        })
    return out
