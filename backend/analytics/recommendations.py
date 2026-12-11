"""Personalised lesson / practice recommendations on top of NBA + Knowledge Map.

Each item names the subject, topic, why (NBA rule), which gap it closes (Twin state),
duration, type, and only content that exists: published lessons of the topic, with
premium media marked locked from the learner's real entitlement and a plan shown only
when one is actually on sale. A topic without a lesson is flagged `content_needed`
instead of inventing one. Every item is logged as an intelligence.Recommendation, so
accepted/skipped and the outcome (Twin change after acceptance) are tracked.
"""
from datetime import timedelta
from types import SimpleNamespace

from django.utils import timezone

MAX_ITEMS = 3
OUTCOME_WINDOW_DAYS = 30
TYPE_LABEL = {'revision': 'Xatolarni takrorlash', 'diagnostic': 'Qisqa diagnostika', 'practice': 'Maqsadli mashq',
              'new_topic': 'Yangi mavzu', 'mixed': 'Aralash mashq'}


def _subjects(profile):
    from django.db.models import Count
    from intelligence.models import LearnerSkillState
    from intelligence.twin import TWIN_VERSION
    from tests_app.models import Subject
    ids = [profile.target_subject_id] if profile.target_subject_id else []
    ids += list(LearnerSkillState.objects.filter(profile=profile, model_version=TWIN_VERSION,
                                                 topic__subject__isnull=False)
                .values('topic__subject').annotate(n=Count('id')).order_by('-n')
                .values_list('topic__subject', flat=True)[:3])
    ordered = list(dict.fromkeys(ids))[:3]
    by_id = Subject.objects.in_bulk(ordered)
    return [by_id[i] for i in ordered if i in by_id]


def _gap(profile, topic, action_type):
    from intelligence.models import LearnerSkillState
    from intelligence.twin import LOW_CONFIDENCE, TWIN_VERSION, mastery_label, recall_mastery
    s = LearnerSkillState.objects.filter(profile=profile, topic=topic, model_version=TWIN_VERSION).first()
    if s is None:
        return {'text': "Bu mavzu hali boshlanmagan", 'mastery': None, 'confidence': None, 'is_estimate': True}
    m = round(recall_mastery(s, timezone.now()) * 100)
    estimate = s.confidence < LOW_CONFIDENCE
    text = (f"Ma'lumot kam ({s.attempts} ta javob) — bilim darajasi hali aniq emas" if estimate
            else f"O'zlashtirish {mastery_label(m / 100)} ({s.attempts} ta javob asosida)")
    return {'text': text, 'mastery': m, 'confidence': round(s.confidence, 2), 'is_estimate': estimate}


def _content(profile, topic, cache):
    """Published lessons of the topic. Media lock comes from the real entitlement."""
    from learning.models import Lesson
    lessons = list(Lesson.objects.filter(topic=topic, is_published=True)
                   .prefetch_related('videos', 'audios').order_by('order', 'id')[:3])
    unlocked = profile.has_active_premium_lessons or profile.is_privileged
    items, any_locked = [], False
    for lesson in lessons:
        media = [{'kind': kind, 'title': m.title, 'locked': bool(m.is_premium and not unlocked)}
                 for kind, rel in (('video', lesson.videos.all()), ('audio', lesson.audios.all())) for m in rel]
        any_locked |= any(m['locked'] for m in media)
        items.append({'lesson_id': lesson.id, 'title': lesson.title, 'href': f'/learning?topic_id={topic.id}',
                      'media': media})
    upgrade = None
    if any_locked:
        if 'plan' not in cache:
            from premium.entitlements import plans_on_sale
            from premium.models import SubscriptionPlan
            on_sale = plans_on_sale(SubscriptionPlan.objects.filter(plan_type='lessons', is_active=True)
                                    .order_by('order', 'price'))
            cache['plan'] = ({'name': on_sale[0].name, 'price': str(on_sale[0].price), 'href': '/premium'}
                             if on_sale else None)
        upgrade = cache['plan']
    return {'lessons': items, 'content_needed': not items, 'upgrade': upgrade}


def _item(profile, rec, action, subject, cache):
    from intelligence.nba import DURATION
    from tutor.plans import task_href
    topic = action['target_topic']
    href = task_href(SimpleNamespace(task_type=action['action_type'], subject_id=getattr(subject, 'pk', None),
                                     topic_id=getattr(topic, 'pk', None)))
    out = {
        'id': rec.id, 'action_type': action['action_type'], 'type_label': TYPE_LABEL[action['action_type']],
        'subject': {'id': subject.pk, 'name': subject.name} if subject else None,
        'topic': {'id': topic.pk, 'title': topic.title} if topic else None,
        'reason': action['reason'], 'duration_min': round(DURATION[action['action_type']] / 60),
        'practice_href': href, 'gap': None, 'content': None,
    }
    if topic is not None:
        out['gap'] = _gap(profile, topic, action['action_type'])
        out['content'] = _content(profile, topic, cache)
    return out


def recommendations(profile, limit=MAX_ITEMS):
    from intelligence.nba import decide, log_recommendation
    from tutor.plans import _due_revision
    items, cache, used = [], {}, []
    if _due_revision(profile):
        action = decide(profile, None)
        if action['action_type'] == 'revision':
            items.append(_item(profile, log_recommendation(profile, action, None), action, None, cache))
    for _round in range(limit):
        added = False
        for subject in _subjects(profile):
            if len(items) >= limit:
                break
            action = decide(profile, subject, exclude_topic_ids=used, revision=False)
            if action['target_topic'] is None:
                continue
            used.append(action['target_topic'].pk)
            items.append(_item(profile, log_recommendation(profile, action, subject), action, subject, cache))
            added = True
        if not added or len(items) >= limit:
            break
    return {'items': items, 'outcomes': outcomes(profile)}


def outcomes(profile, now=None):
    """What happened after an accepted recommendation: the Twin change on its topic from
    the first to the last answer since acceptance. A change, not proof of effect."""
    from intelligence.models import LearnerSkillEvent, Recommendation
    from intelligence.twin import TWIN_VERSION
    now = now or timezone.now()
    recs = (Recommendation.objects
            .filter(profile=profile, accepted_at__gte=now - timedelta(days=OUTCOME_WINDOW_DAYS),
                    target_topic__isnull=False)
            .select_related('target_topic').order_by('-accepted_at')[:10])
    out = []
    for rec in recs:
        ev = list(LearnerSkillEvent.objects
                  .filter(profile=profile, topic=rec.target_topic, model_version=TWIN_VERSION,
                          observed_at__gte=rec.accepted_at)
                  .order_by('observed_at', 'id').values_list('p_before', 'p_after'))
        row = {'id': rec.id, 'topic': rec.target_topic.title, 'action_type': rec.action_type,
               'accepted_at': rec.accepted_at, 'answers': len(ev)}
        if ev:
            row.update(status='measured', before=round(ev[0][0] * 100), after=round(ev[-1][1] * 100),
                       delta=round((ev[-1][1] - ev[0][0]) * 100, 1))
        else:
            row.update(status='pending', before=None, after=None, delta=None)
        out.append(row)
    return out
