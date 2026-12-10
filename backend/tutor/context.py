"""Student Context Engine: one bounded, read-only view of what the tutor may know.

Every section says what kind of knowledge it is, so the prompt (and the student-facing
/context endpoint) never mixes verified results with model estimates:
  verified       — stored assessment results, counts
  estimate       — Learner Twin / diagnosis outputs (probabilities, hypotheses)
  recommendation — NBA rule output or an accepted plan
  student        — what the student told us themselves
Nothing here writes. Names, phone numbers and other identifiers are never included.
"""
import logging
from datetime import timedelta

from django.core.cache import cache
from django.db.models import Avg, Count
from django.utils import timezone

logger = logging.getLogger(__name__)

CACHE_TTL = 60
MAX_PROMPT_CHARS = 6000
RECENT_MISTAKES = 4
TUTOR_TOPICS_LIMIT = 200  # every realistic learner; bounds one indexed query
RECENT_ATTEMPTS = 5
MEMORY_NOTES = 8


def _version_key(profile_id):
    return f'tutor_ctx_v:{profile_id}'


def bust(profile_id):
    """Call after a write the tutor should see at once (plan, memory, settings)."""
    try:
        cache.incr(_version_key(profile_id))
    except ValueError:
        cache.set(_version_key(profile_id), 2, None)


def _section(key, kind, source, text, as_of=None, data=None):
    return {'key': key, 'kind': kind, 'source': source, 'text': text,
            'as_of': as_of.isoformat() if as_of else None, 'data': data}


def tutor_settings(profile):
    from .models import TutorProfile
    tp, _ = TutorProfile.objects.get_or_create(profile=profile)
    return tp


def _settings_section(profile):
    tp = tutor_settings(profile)
    parts = [f"kunlik o'qish vaqti {tp.daily_minutes} daqiqa"]
    if tp.goal:
        parts.append(f"maqsad: {tp.goal}")
    if tp.exam_target:
        parts.append(f"imtihon: {tp.exam_target}" + (f" ({tp.exam_date.isoformat()})" if tp.exam_date else ''))
    if tp.exam_date:
        left = (tp.exam_date - timezone.localdate()).days
        parts.append(f"imtihongacha {left} kun qoldi" if left >= 0 else "imtihon sanasi o'tib ketgan")
    if tp.explanation_style:
        parts.append(f"tushuntirish uslubi: {tp.get_explanation_style_display()}")
    return _section('settings', 'student', "o'quvchi sozlamalari", '; '.join(parts), tp.updated_at)


def _assessment_section(profile, now):
    from tests_app.models import Attempt
    base = Attempt.objects.filter(profile=profile, is_completed=True, is_cheating_flagged=False)
    recent = list(base.select_related('test__subject').order_by('-completed_at')[:RECENT_ATTEMPTS])
    if not recent:
        return _section('assessments', 'verified', 'test natijalari', "Hali yakunlangan test yo'q.")
    lines = []
    for a in recent:
        subject = a.test.subject.name if a.test and a.test.subject else '-'
        title = a.test.title if a.test else 'Tasodifiy test'
        score = f"{round(a.score)}%" if a.score is not None else 'ball yo\'q'
        lines.append(f"{a.completed_at:%Y-%m-%d} {subject} — '{title}': {score} "
                     f"({a.correct_answers} to'g'ri, {a.wrong_answers} xato)")
    week = now - timedelta(days=7)
    this_w = base.filter(completed_at__gte=week).aggregate(n=Count('id'), avg=Avg('score'))
    prev_w = base.filter(completed_at__gte=week - timedelta(days=7), completed_at__lt=week) \
        .aggregate(n=Count('id'), avg=Avg('score'))

    def fmt(w):
        return f"{w['n']} ta test" + (f", o'rtacha {round(w['avg'])}%" if w['avg'] is not None else '')
    text = ("So'nggi testlar: " + '; '.join(lines)
            + f". Shu hafta: {fmt(this_w)}; o'tgan hafta: {fmt(prev_w)}.")
    data = {'recent': [{'date': a.completed_at.date().isoformat(), 'score': a.score,
                        'title': a.test.title if a.test else None} for a in recent],
            'this_week': this_w, 'previous_week': prev_w}
    return _section('assessments', 'verified', 'test natijalari', text, recent[0].completed_at, data)


def _clip(text, n):
    from django.utils.html import strip_tags
    text = ' '.join(strip_tags(text or '').split())
    return text if len(text) <= n else text[:n - 1] + '…'


def _mistakes_section(profile, now):
    """Latest wrong answers from the learner's own completed, non-flagged attempts (last 30 days)."""
    from tests_app.models import AttemptAnswer
    rows = list(AttemptAnswer.objects
                .filter(attempt__profile=profile, attempt__is_completed=True, attempt__is_cheating_flagged=False,
                        attempt__completed_at__gte=now - timedelta(days=30), is_correct=False)
                .select_related('question__topic', 'selected_choice', 'attempt')
                .prefetch_related('question__choices')
                .order_by('-attempt__completed_at', '-id')[:RECENT_MISTAKES])
    if not rows:
        return _section('mistakes', 'verified', 'xato javoblar', "So'nggi 30 kunda xato javob yo'q.")
    from intelligence.diagnosis import classify_mistakes
    causes = classify_mistakes(profile, rows, now)
    items, data = [], []
    for i, (a, cause) in enumerate(zip(rows, causes), 1):
        q = a.question
        chosen = (a.selected_choice.text if a.selected_choice else
                  (a.selection_snapshot or {}).get('text') or a.text_answer or "javob berilmagan")
        correct = next((c.text for c in q.choices.all() if c.is_correct), None)
        topic = q.topic.title if q.topic_id else '-'
        line = (f"{i}) [{topic}] Savol: \"{_clip(q.body, 140)}\" — o'quvchi javobi: \"{_clip(chosen, 60)}\""
                + (f"; to'g'ri javob: \"{_clip(correct, 60)}\"" if correct else '')
                + (f"; izoh: {_clip(q.explanation, 140)}" if q.explanation else '')
                + f"; ehtimoliy sabab ({'kuchli dalil' if cause['strength'] == 'strong' else 'taxmin'}): "
                  f"{cause['label']} — {cause['evidence']}"
                + ("; takrorlash navbatida" if cause['in_revision'] else ''))
        items.append(line)
        data.append({'question_id': q.id, 'topic': topic, **cause})
    return _section('mistakes', 'verified', "so'nggi xato javoblar", ' '.join(items),
                    rows[0].answered_at, {'items': data})


def _knowledge(profile, subject):
    """Every measured topic (not only the dashboard's top 8): a weak topic with few answers
    must still reach the tutor."""
    from intelligence.twin import knowledge_map
    return knowledge_map(profile, subject, limit=TUTOR_TOPICS_LIMIT)


def _twin_section(profile, subject, km):
    if km is None:
        return _section('knowledge', 'estimate', 'Learner Twin', "Bilim modeli hozir o'chirilgan.")
    items = km['items']
    if not items:
        return _section('knowledge', 'estimate', 'Learner Twin', "Mavzular bo'yicha bilim bahosi hali yo'q.")
    measured = sorted((i for i in items if not i['is_estimate']), key=lambda i: i['mastery'])
    weak = [i for i in measured if i['mastery'] < 60]
    strong = [i for i in measured if i['mastery'] >= 80]
    unsure = [i for i in items if i['is_estimate']]
    parts = []
    if weak:
        parts.append('zaif: ' + ', '.join(f"{i['title']} (~{i['mastery']}%)" for i in weak[:4]))
    if strong:
        parts.append('kuchli: ' + ', '.join(i['title'] for i in strong[:4]))
    if unsure:
        parts.append("ma'lumot kam (taxminiy): " + ', '.join(i['title'] for i in unsure[:4]))
    from intelligence.diagnosis import error_hypotheses
    repeated = [h['topic'] for h in error_hypotheses(profile, subject) if h['kind'] == 'repeated_topic_errors']
    if repeated:
        parts.append("so'nggi paytda takroriy xatolar (sababi aniq emas): " + ', '.join(repeated[:3]))
    latest = max((i['last_practiced_at'] for i in items if i['last_practiced_at']), default=None)
    return _section('knowledge', 'estimate', 'Learner Twin (BKT + unutish modeli)',
                    "Bilim holati, taxminiy ehtimollar: " + '; '.join(parts or ['aniq xulosa yo\'q']),
                    latest, {'items': items[:8]})


FORGETTING_FROM = 60   # raw mastery (%) worth protecting
FORGETTING_DROP = 15   # forgetting-model drop (percentage points) that counts as a risk


def _forgetting_section(km):
    if not km:
        return None
    risky = sorted((i for i in km['items'] if i['raw_mastery'] >= FORGETTING_FROM
                    and i['raw_mastery'] - i['mastery'] >= FORGETTING_DROP),
                   key=lambda i: i['mastery'] - i['raw_mastery'])[:4]
    if not risky:
        return None
    return _section('forgetting', 'estimate', 'unutish modeli',
                    "Unutish xavfi (takrorlash foydali): " + ', '.join(
                        f"{i['title']} (avval ~{i['raw_mastery']}%, hozir ~{i['mastery']}%)" for i in risky),
                    data={'items': [{'topic_id': i['topic_id'], 'title': i['title'], 'was': i['raw_mastery'],
                                     'now': i['mastery']} for i in risky]})


def _revision_section(profile, now):
    from tests_app.models import RevisionItem
    from tests_app.revision import due_q
    due = RevisionItem.objects.filter(due_q(now), profile=profile, mastered=False).count()
    return _section('revision', 'verified', 'xatolar daftari',
                    f"Takrorlash vaqti kelgan xatolar: {due} ta.", now, {'due': due})


def _nba_section(profile, subject):
    from intelligence.nba import decide
    a = decide(profile, subject)
    topic = a['target_topic'].title if a['target_topic'] else None
    return _section('next_action', 'recommendation', 'Next Best Action qoidalari',
                    f"Tizim tavsiyasi: {a['action_type']}" + (f" — {topic}" if topic else '')
                    + f". Sabab: {a['reason']}.",
                    data={'action_type': a['action_type'], 'topic': topic})


def _plan_section(profile, today):
    from .plans import today_tasks
    tasks = today_tasks(profile, today)
    if not tasks:
        return _section('plan', 'recommendation', 'shaxsiy reja', "Bugun uchun qabul qilingan reja yo'q.")
    done = sum(t.status == 'completed' for t in tasks)
    lines = [f"{t.title} ({t.duration_minutes} daq, holat: {t.get_status_display()})" for t in tasks]
    return _section('plan', 'recommendation', 'shaxsiy reja',
                    f"Bugungi reja ({done}/{len(tasks)} bajarilgan): " + '; '.join(lines), today)


def _memory_section(profile):
    notes = list(profile.tutor_memories.all()[:MEMORY_NOTES])
    if not notes:
        return None
    return _section('memory', 'student', 'saqlangan eslatmalar',
                    "Eslatmalar: " + '; '.join(f"[{n.get_kind_display()}] {n.text}" for n in notes),
                    notes[0].created_at)


BUILDERS = ('settings', 'assessments', 'knowledge', 'forgetting', 'revision', 'mistakes', 'next_action', 'plan', 'memory')


def build_context(profile, subject=None):
    """List of sections. Cached per learner+subject for CACHE_TTL; bust() on writes."""
    version = cache.get_or_set(_version_key(profile.pk), 1, None)
    key = f'tutor_ctx:{profile.pk}:{getattr(subject, "pk", 0)}:{version}'
    cached = cache.get(key)
    if cached is not None:
        return cached
    now = timezone.now()
    today = timezone.localdate()
    if subject is not None:
        from intelligence.models import LearnerSkillState
        from intelligence.twin import TWIN_VERSION
        # Nothing measured in the chosen subject: knowledge and NBA look across all subjects
        # (otherwise NBA says "all topics strong" while other subjects are weak).
        if not LearnerSkillState.objects.filter(profile=profile, topic__subject=subject,
                                                model_version=TWIN_VERSION).exists():
            subject = None
    km = None
    try:
        km = _knowledge(profile, subject)
    except Exception:
        logger.exception('tutor knowledge map failed for profile %s', profile.pk)
    calls = {
        'settings': lambda: _settings_section(profile),
        'assessments': lambda: _assessment_section(profile, now),
        'knowledge': lambda: _twin_section(profile, subject, km),
        'forgetting': lambda: _forgetting_section(km),
        'revision': lambda: _revision_section(profile, now),
        'mistakes': lambda: _mistakes_section(profile, now),
        'next_action': lambda: _nba_section(profile, subject),
        'plan': lambda: _plan_section(profile, today),
        'memory': lambda: _memory_section(profile),
    }
    sections = []
    for name in BUILDERS:
        try:
            s = calls[name]()
        except Exception:
            # One broken source must not take the tutor down; it simply knows less.
            logger.exception('tutor context section %s failed for profile %s', name, profile.pk)
            s = None
        if s:
            sections.append(s)
    cache.set(key, sections, CACHE_TTL)
    return sections


KIND_LABEL = {'verified': 'TASDIQLANGAN', 'estimate': 'TAXMINIY', 'recommendation': 'TAVSIYA',
              'student': "O'QUVCHI AYTGAN"}


MIN_SECTION_CHARS = 200


def neutralize(text):
    """Data must not be able to close the <<< >>> data block of the prompt."""
    return str(text).replace('<<<', '‹‹‹').replace('>>>', '›››')


def render_for_prompt(sections, material=''):
    lines = [f"[{KIND_LABEL[s['kind']]} | {s['source']}] {neutralize(s['text'])}" for s in sections]
    if material:
        lines.append(f"[TASDIQLANGAN MATERIAL | IlmIldizi darslari] {neutralize(material)}")
    # Over budget: shorten the longest section first, so every section (memory, plan) stays in.
    budget = MAX_PROMPT_CHARS - (len(lines) - 1)
    while sum(map(len, lines)) > budget:
        i = max(range(len(lines)), key=lambda k: len(lines[k]))
        over = sum(map(len, lines)) - budget
        new_len = max(MIN_SECTION_CHARS, len(lines[i]) - over - 1)
        if new_len >= len(lines[i]):
            break
        lines[i] = lines[i][:new_len] + '…'
    return '\n'.join(lines)[:MAX_PROMPT_CHARS]
