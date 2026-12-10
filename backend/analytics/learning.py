"""Learner-facing learning analytics: KPIs, insights and mistake analytics.

Data-integrity rules (product spec "Ildizbek analytics", §6):
  * Every number comes from stored answers or the Learner Twin; nothing is estimated
    to fill a gap. Below its minimum sample a metric is `insufficient` with value None.
  * A change (delta) is shown only when the previous window is also complete and
    has enough data.
  * An insight is shown only when a statistical test says the difference is unlikely
    to be noise; its basis (n, window, method, p) is returned with it. Correlations are
    labelled as such, never as causes.
  * Hint Usage / Independent Solving have no source (the platform has no hints), so
    they are reported as `unavailable`, never as zero.
Read-only: nothing here writes.
"""
from collections import Counter, defaultdict
from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

from . import stats

AI_GRADED_TYPES = ('open_written', 'writing_task')
MAX_SOLVE_SEC = 600          # shortcut: longer answers are idle tabs, not solving time; revisit with real per-item timing
WEEK, MONTH = 7, 28


# ─── raw answer log ─────────────────────────────────────────────────────────

def answer_log(profile):
    """(question_id, is_correct, at, time_sec) for every graded, non-skipped answer from
    tests and Sprint-type sessions, oldest first. Revision re-answers and Arena are
    excluded: they are not first-attempt or solving evidence (same rule as the Twin)."""
    from intelligence.observations import SPRINT_MODES
    from sprint.models import QuizSessionAnswer
    from tests_app.models import AttemptAnswer
    tests = (AttemptAnswer.objects
             .filter(attempt__profile=profile, attempt__is_completed=True, attempt__is_cheating_flagged=False)
             .exclude(question__question_type__in=AI_GRADED_TYPES)
             .exclude(selected_choice__isnull=True, text_answer='', grouped_option__isnull=True,
                      matching_data={}, open_answers={})
             .values_list('question_id', 'is_correct', 'answered_at', 'attempt__completed_at', 'time_spent_sec'))
    rows = [(q, ok, at or done, t) for q, ok, at, done, t in tests if (at or done)]
    rows += list(QuizSessionAnswer.objects
                 .filter(session__user_id=profile.user_id, session__mode__in=SPRINT_MODES)
                 .exclude(question__question_type__in=AI_GRADED_TYPES)
                 .values_list('question_id', 'is_correct', 'answered_at', 'time_spent_sec'))
    rows.sort(key=lambda r: r[2])
    return rows


def first_attempts(log):
    """The learner's first ever answer to each question (the log is all-time)."""
    seen, out = set(), []
    for r in log:
        if r[0] not in seen:
            seen.add(r[0])
            out.append(r)
    return out


def _within(rows, start, end):
    return [r for r in rows if start <= r[2] < end]


def _active_days(rows):
    return {timezone.localtime(r[2]).date() for r in rows}


# ─── KPIs ───────────────────────────────────────────────────────────────────

def reliability(n, min_n):
    if n < min_n:
        return None
    return 'low' if n < 3 * min_n else ('medium' if n < 10 * min_n else 'high')


def _kpi(key, label, unit, formula, source, window_days, value, n, min_n, previous=None, reason='', exact=False):
    """exact=True: a complete count over a whole window (active days), not a sample."""
    ok = value is not None and n >= min_n
    prev_ok = previous is not None and previous['value'] is not None and previous['n'] >= min_n
    return {
        'key': key, 'label': label, 'unit': unit, 'formula': formula, 'source': source,
        'window_days': window_days, 'n': n, 'min_n': min_n,
        'status': 'ok' if ok else 'insufficient',
        'value': value if ok else None,
        'reliability': ('high' if exact else reliability(n, min_n)) if ok else None,
        'previous': previous if prev_ok else None,
        'delta': round(value - previous['value'], 1) if ok and prev_ok else None,
        'reason': '' if ok else (reason or "Ma'lumot yetarli emas"),
    }


def _unavailable(key, label, reason):
    return {'key': key, 'label': label, 'status': 'unavailable', 'value': None, 'n': 0, 'delta': None,
            'previous': None, 'reliability': None, 'reason': reason}


def _pct(k, n):
    return round(k / n * 100, 1) if n else None


def _account_days(profile, today):
    return (today - timezone.localtime(profile.user.date_joined).date()).days + 1


def _active_share(log, now, today, age, days):
    """Share of the last `days` days with at least one answer; None until the account
    is old enough to have a whole window (a 2-day-old account is not '29% consistent')."""
    def window(offset):
        if age < days * (offset + 1):
            return None
        end = now - timedelta(days=days * offset)
        active = _active_days(_within(log, end - timedelta(days=days), end))
        return {'value': _pct(len(active), days), 'n': days}
    return window(0), window(1)


def _weekly_progress(profile, now):
    from intelligence.models import LearnerSkillEvent
    from intelligence.twin import TWIN_VERSION, is_enabled
    if not is_enabled():
        return None

    def window(start, end):
        by_topic = defaultdict(list)
        events = (LearnerSkillEvent.objects
                  .filter(profile=profile, model_version=TWIN_VERSION, observed_at__gte=start, observed_at__lt=end)
                  .order_by('observed_at', 'id').values_list('topic_id', 'p_before', 'p_after'))
        n = 0
        for topic_id, before, after in events:
            by_topic[topic_id].append((before, after))
            n += 1
        gains = [ev[-1][1] - ev[0][0] for ev in by_topic.values()]
        return {'value': round(sum(gains) / len(gains) * 100, 1) if gains else None, 'n': n,
                'topics': len(gains)}
    return window(now - timedelta(days=WEEK), now), window(now - timedelta(days=2 * WEEK), now - timedelta(days=WEEK))


def compute_kpis(profile, now=None, log=None):
    now = now or timezone.now()
    today = timezone.localdate(now)
    log = answer_log(profile) if log is None else log
    age = _account_days(profile, today)
    week, prev_week = now - timedelta(days=WEEK), now - timedelta(days=2 * WEEK)

    engagement, engagement_prev = _active_share(log, now, today, age, WEEK)
    consistency, consistency_prev = _active_share(log, now, today, age, MONTH)

    firsts = first_attempts(log)
    f_now, f_prev = _within(firsts, week, now), _within(firsts, prev_week, week)

    def timed(rows):
        return [r[3] for r in rows if r[3] and 1 <= r[3] <= MAX_SOLVE_SEC]
    t_now, t_prev = timed(_within(log, week, now)), timed(_within(log, prev_week, week))

    progress = _weekly_progress(profile, now)
    no_hints = "Platformada hint (maslahat) tizimi yo'q — bu ko'rsatkich uchun manba mavjud emas."
    kpis = [
        _kpi('engagement', "Faollik darajasi", '%', "kamida bitta javob berilgan kunlar / 7 kun",
             'testlar va Sprint javoblari', WEEK,
             engagement['value'] if engagement else None, engagement['n'] if engagement else max(age, 0),
             WEEK, engagement_prev, "Hisob 7 kundan yosh — to'liq hafta yo'q", exact=True),
        _kpi('weekly_progress', "Haftalik o'sish", 'pp',
             "mavzular bo'yicha o'rtacha (oxirgi p_after − birinchi p_before), Learner Twin",
             'Learner Twin hodisalari', WEEK,
             progress[0]['value'], progress[0]['n'], 10, progress[1])
        if progress else _unavailable('weekly_progress', "Haftalik o'sish", "Learner Twin o'chirilgan"),
        _kpi('first_attempt_accuracy', "Birinchi urinish aniqligi", '%',
             "birinchi marta javob berilgan savollar ichida to'g'rilari / jami", 'testlar va Sprint javoblari',
             WEEK, _pct(sum(r[1] for r in f_now), len(f_now)), len(f_now), 20,
             {'value': _pct(sum(r[1] for r in f_prev), len(f_prev)), 'n': len(f_prev)}),
        _unavailable('independent_solving', "Mustaqil yechish", no_hints),
        _unavailable('hint_usage', "Hint'dan foydalanish", no_hints),
        _kpi('consistency', "Muntazamlik", '%', "kamida bitta javob berilgan kunlar / 28 kun",
             'testlar va Sprint javoblari', MONTH,
             consistency['value'] if consistency else None, consistency['n'] if consistency else max(age, 0),
             MONTH, consistency_prev, "Hisob 28 kundan yosh — to'liq davr yo'q", exact=True),
        _kpi('avg_solving_time', "O'rtacha yechish vaqti", 's',
             f"savolga ketgan vaqt medianasi (1–{MAX_SOLVE_SEC} s oralig'idagi javoblar)",
             'testlar va Sprint javoblari (time_spent_sec)', WEEK,
             stats.median(t_now), len(t_now), 20, {'value': stats.median(t_prev), 'n': len(t_prev)}),
    ]
    return {'as_of': now, 'kpis': kpis}


# ─── series for charts ──────────────────────────────────────────────────────

SERIES_WEEKS = 8
ACTIVITY_DAYS = 28
WEEK_MIN_FIRSTS = 10


def compute_series(profile, now=None, log=None):
    """Weekly first-attempt accuracy (None below WEEK_MIN_FIRSTS answers or before sign-up)
    and daily answer counts. Gaps stay gaps: nothing is interpolated."""
    now = now or timezone.now()
    log = answer_log(profile) if log is None else log
    joined = profile.user.date_joined
    firsts = first_attempts(log)
    weekly = []
    for w in range(SERIES_WEEKS - 1, -1, -1):
        end = now - timedelta(days=WEEK * w)
        start = end - timedelta(days=WEEK)
        f = _within(firsts, start, end)
        n = len(f)
        weekly.append({'start': timezone.localtime(start).date(), 'end': timezone.localtime(end).date(),
                       'answers': len(_within(log, start, end)), 'first_attempts': n,
                       'accuracy': _pct(sum(r[1] for r in f), n) if n >= WEEK_MIN_FIRSTS else None,
                       'before_signup': start < joined})
    today = timezone.localdate(now)
    counts = Counter(timezone.localtime(r[2]).date() for r in _within(log, now - timedelta(days=ACTIVITY_DAYS), now))
    activity = [{'date': d, 'answers': counts.get(d, 0)}
                for d in (today - timedelta(days=i) for i in range(ACTIVITY_DAYS - 1, -1, -1))]
    return {'weekly': weekly, 'weekly_min_n': WEEK_MIN_FIRSTS, 'activity': activity}


# ─── insights ───────────────────────────────────────────────────────────────

INSIGHT_MIN_N = 30
BUCKETS = (('night', "tunda (00–06)", 0), ('morning', "ertalab (06–12)", 6), ('day', "kunduzi (12–18)", 12),
           ('evening', "kechqurun (18–24)", 18))
WEEKDAYS = ('dushanba', 'seshanba', 'chorshanba', 'payshanba', 'juma', 'shanba', 'yakshanba')


def _bucket(at):
    return BUCKETS[timezone.localtime(at).hour // 6]


def _best_time(log, now):
    rows = _within(log, now - timedelta(days=60), now)
    groups = defaultdict(list)
    for r in rows:
        groups[_bucket(r[2])].append(r[1])
    eligible = [(b, v) for b, v in groups.items() if len(v) >= INSIGHT_MIN_N]
    if len(eligible) < 2:
        return None
    (key, label, _), best = max(eligible, key=lambda bv: sum(bv[1]) / len(bv[1]))
    rest = [ok for b, v in groups.items() if b[0] != key for ok in v]
    if len(rest) < INSIGHT_MIN_N:
        return None
    p = stats.two_proportion_p(sum(best), len(best), sum(rest), len(rest))
    if p is None or p >= stats.ALPHA:
        return None
    a, b = _pct(sum(best), len(best)), _pct(sum(rest), len(rest))
    return {'key': 'best_time', 'kind': 'correlation', 'title': "Eng samarali vaqt",
            'text': (f"{label.capitalize()} javoblaringiz aniqligi {a}%, boshqa vaqtlarda {b}%. "
                     "Bu bog'liqlik, sabab emas: o'sha vaqtda boshqa turdagi testlar yechilgan bo'lishi mumkin."),
            'basis': {'method': 'two-proportion z-test', 'p_value': round(p, 4), 'window_days': 60,
                      'n': {key: len(best), 'other': len(rest)}}}


def _first_attempt_trend(log, now):
    firsts = first_attempts(log)
    cur = _within(firsts, now - timedelta(days=14), now)
    prev = _within(firsts, now - timedelta(days=28), now - timedelta(days=14))
    if len(cur) < INSIGHT_MIN_N or len(prev) < INSIGHT_MIN_N:
        return None
    k1, k2 = sum(r[1] for r in cur), sum(r[1] for r in prev)
    p = stats.two_proportion_p(k1, len(cur), k2, len(prev))
    if p is None or p >= stats.ALPHA:
        return None
    a, b = _pct(k1, len(cur)), _pct(k2, len(prev))
    return {'key': 'first_attempt_trend', 'kind': 'trend', 'title': "Birinchi urinish natijasi",
            'text': f"So'nggi 14 kunda yangi savollarga birinchi urinishda {a}% to'g'ri (oldingi 14 kunda {b}%) — "
                    f"{'oshgan' if a > b else 'pasaygan'}.",
            'basis': {'method': 'two-proportion z-test', 'p_value': round(p, 4), 'window_days': 28,
                      'n': {'current': len(cur), 'previous': len(prev)}}}


def _speed_trend(log, now):
    def times(rows):
        return [r[3] for r in rows if r[3] and 1 <= r[3] <= MAX_SOLVE_SEC]
    cur = times(_within(log, now - timedelta(days=14), now))
    prev = times(_within(log, now - timedelta(days=28), now - timedelta(days=14)))
    if len(cur) < INSIGHT_MIN_N or len(prev) < INSIGHT_MIN_N:
        return None
    m1, m2 = stats.median(cur), stats.median(prev)
    p = stats.mann_whitney_p(cur, prev)
    if p is None or p >= stats.ALPHA or abs(m1 - m2) < 0.1 * m2:
        return None
    return {'key': 'speed_trend', 'kind': 'trend', 'title': "Yechish tezligi",
            'text': f"So'nggi 14 kunda savolga o'rtacha (median) {m1:g} s sarflayapsiz, oldin {m2:g} s edi — "
                    f"{'tezlashgan' if m1 < m2 else 'sekinlashgan'}. Tezlik aniqlik bilan birga baholansin.",
            'basis': {'method': 'Mann-Whitney U', 'p_value': round(p, 4), 'window_days': 28,
                      'n': {'current': len(cur), 'previous': len(prev)}}}


def _revision_effect(profile, now):
    from tests_app.models import RevisionAttempt
    rows = list(RevisionAttempt.objects.filter(profile=profile, answered_at__gte=now - timedelta(days=60))
                .values_list('is_correct', flat=True))
    if len(rows) < 20:
        return None
    return {'key': 'revision', 'kind': 'descriptive', 'title': "Takrorlash natijasi",
            'text': (f"So'nggi 60 kunda xatolarni takrorlashda {_pct(sum(rows), len(rows))}% savolga to'g'ri "
                     "javob berdingiz. Eslatma: bu o'sha savolning o'zi, javobni eslab qolish ham ta'sir qiladi."),
            'basis': {'method': 'ulush', 'window_days': 60, 'n': len(rows)}}


def _habits(log, now, age):
    if age < MONTH * 2:
        return None
    days = _active_days(_within(log, now - timedelta(days=MONTH * 2), now))
    if len(days) < 8:
        return None
    counts = Counter(d.weekday() for d in days)
    top = [WEEKDAYS[w] for w, c in counts.most_common(2) if c >= 3]
    if not top:
        return None
    return {'key': 'habits', 'kind': 'descriptive', 'title': "O'qish odati",
            'text': f"So'nggi 8 haftada eng ko'p {' va '.join(top)} kunlari mashq qilgansiz ({len(days)} faol kun).",
            'basis': {'method': 'hafta kunlari bo\'yicha sanash', 'window_days': MONTH * 2, 'n': len(days)}}


def compute_insights(profile, now=None, log=None):
    now = now or timezone.now()
    log = answer_log(profile) if log is None else log
    age = _account_days(profile, timezone.localdate(now))
    found = [i for i in (_best_time(log, now), _first_attempt_trend(log, now), _speed_trend(log, now),
                         _revision_effect(profile, now), _habits(log, now, age)) if i]
    return {'insights': found,
            'unavailable': [{'key': 'hint_trend', 'reason': "Hint tizimi yo'q — dinamikani o'lchab bo'lmaydi."}],
            'note': "Faqat yetarli kuzatuv va statistik test bilan tasdiqlangan xulosalar ko'rsatiladi."}


# ─── mistake analytics ──────────────────────────────────────────────────────

MISTAKE_WINDOW = 30
MISTAKE_CAP = 200


def _after_mistake(profile, now):
    """After a wrong answer in a topic, how often the learner's NEXT answer in that topic
    (another or the same question) is correct — topic-level, from the Twin event log."""
    from intelligence.models import LearnerSkillEvent
    from intelligence.twin import TWIN_VERSION
    events = (LearnerSkillEvent.objects
              .filter(profile=profile, model_version=TWIN_VERSION, observed_at__gte=now - timedelta(days=60))
              .order_by('observed_at', 'id').values_list('topic_id', 'is_correct'))
    pending, pairs = set(), []
    for topic_id, ok in events:
        if topic_id in pending:
            pairs.append(ok)
            pending.discard(topic_id)
        if not ok:
            pending.add(topic_id)
    if len(pairs) < 10:
        return {'status': 'insufficient', 'n': len(pairs), 'min_n': 10, 'value': None,
                'reason': "Ma'lumot yetarli emas"}
    return {'status': 'ok', 'n': len(pairs), 'min_n': 10, 'value': _pct(sum(pairs), len(pairs)),
            'reason': '', 'note': "Xatodan keyingi shu mavzudagi navbatdagi javob; o'xshashlik mavzu darajasida."}


def mistake_analytics(profile, now=None):
    from intelligence.diagnosis import MISTAKE_LABELS, classify_mistakes
    from intelligence.models import LearnerSkillState
    from intelligence.twin import LOW_CONFIDENCE, TWIN_VERSION
    from intelligence.nba import LOW_MASTERY
    from tests_app.models import AttemptAnswer, RevisionItem
    now = now or timezone.now()
    wrong = list(AttemptAnswer.objects
                 .filter(attempt__profile=profile, attempt__is_completed=True, attempt__is_cheating_flagged=False,
                         attempt__completed_at__gte=now - timedelta(days=MISTAKE_WINDOW), is_correct=False)
                 .exclude(question__question_type__in=AI_GRADED_TYPES)
                 .filter(Q(selected_choice__isnull=False) | ~Q(text_answer=''))
                 .select_related('attempt', 'question__topic')
                 .order_by('-attempt__completed_at', '-id')[:MISTAKE_CAP])
    causes = classify_mistakes(profile, wrong, now)
    by_cat = Counter(c['category'] for c in causes)
    categories = ({'status': 'ok', 'n': len(causes),
                   'items': [{'category': k, 'label': MISTAKE_LABELS[k], 'count': v,
                              'share': _pct(v, len(causes))} for k, v in by_cat.most_common()],
                   'note': "Har bir sabab gipoteza (taxmin), aniq tashxis emas."}
                  if len(causes) >= 5 else {'status': 'insufficient', 'n': len(causes), 'min_n': 5, 'items': [],
                                            'reason': "Ma'lumot yetarli emas"})
    repeated = (RevisionItem.objects.filter(profile=profile, mastered=False, times_wrong__gte=2)
                .select_related('question__topic'))
    rep_topics = Counter(r.question.topic.title for r in repeated if r.question.topic_id)
    focus = (LearnerSkillState.objects
             .filter(profile=profile, model_version=TWIN_VERSION, confidence__gte=LOW_CONFIDENCE,
                     p_mastery__lt=LOW_MASTERY)
             .select_related('topic__subject').order_by('p_mastery')[:5])
    return {
        'window_days': MISTAKE_WINDOW,
        'categories': categories,
        'repeated': {'count': repeated.count(),
                     'topics': [{'topic': t, 'count': n} for t, n in rep_topics.most_common(5)]},
        'after_mistake': _after_mistake(profile, now),
        'explanation_effect': {'status': 'insufficient', 'value': None,
                               'reason': "Tushuntirish ko'rilgani hali qayd etilmaydi — samaradorlikni baholab "
                                         "bo'lmaydi (sababiy xulosa chiqarilmaydi)."},
        'focus_topics': [{'topic_id': s.topic_id, 'topic': s.topic.title,
                          'subject': s.topic.subject.name if s.topic.subject_id else None,
                          'mastery': round(s.p_mastery * 100), 'confidence': round(s.confidence, 2),
                          'attempts': s.attempts} for s in focus],
    }


BUNDLE_TTL = 300


def cached_bundle(profile):
    """KPIs + insights + series + mistakes for one learner, cached 5 min (shared by API and tutor chat)."""
    from django.core.cache import cache
    key = f'learning_analytics:{profile.pk}'
    data = cache.get(key)
    if data is None:
        log = answer_log(profile)
        data = {**compute_kpis(profile, log=log), **compute_insights(profile, log=log),
                'series': compute_series(profile, log=log), 'mistakes': mistake_analytics(profile)}
        cache.set(key, data, BUNDLE_TTL)
    return data
