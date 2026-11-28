"""Faqat o'qiydigan eksport so'rovlari (EduIntelligence eduexport shartnomasi v1.1.0).

Hech qanday jadvalga yozmaydi. Faqat shartnomadagi maydonlar chiqadi: ism, Telegram,
Google ID, telefon, erkin matnli javoblar, savol matni va javob kalitlari HECH QACHON
eksport qilinmaydi. O'quvchi = HMAC-SHA256 psevdonim (sir faqat IlmIldizi'da).
"""
import base64
import hashlib
import hmac
import json
from datetime import datetime

from django.conf import settings
from django.db import connection
from django.db.models import Q
from django.utils import timezone

from learning.models import Topic
from tests_app.models import Attempt, AttemptAnswer, Question, Subject, TestSet

from .models import ExportChange, ExportTombstone

# 1.1.0: response_time_ms may be null (G1).
# 1.2.0: change feed (mode=changes), optional source_revision, invalidations, change_head (G2).
# 1.3.0: optional question_version / assessment_version (G4 content versions).
# 1.4.0: change-feed cursors and source_revision follow finished transactions
#        (txid, id), so a transaction that commits late is never skipped. Change-feed
#        cursors from 1.2.0 are rejected (400): consumers restart from change_head.
# 1.5.0: 1.4.0 feed ordering together with the 1.3.0 content-version fields.
CONTRACT_VERSION = '1.5.0'
MAX_DURATION_S = 21600
MOCK_CATEGORIES = ('certificate', 'bba', 'cefr')


class CursorAheadError(ValueError):
    """The cursor's transaction id is at or above the current horizon. That never happens
    while the database keeps its transaction-id counter (the horizon only moves forward);
    it means the database was restored from a dump or replaced. The consumer must restart
    from change_head (and re-snapshot)."""


class CursorError(ValueError):
    pass


def pseudonym(profile_id):
    secret = settings.EDUEXPORT_PSEUDONYM_SECRET.encode()
    return hmac.new(secret, f"profile:{profile_id}".encode(), hashlib.sha256).hexdigest()


def attempt_ref(attempt_id):
    """Opaque, stable attempt key. The raw database id would let anyone with access to
    IlmIldizi's database join an exported attempt back to its learner; a keyed hash cannot be
    reversed without EDUEXPORT_PSEUDONYM_SECRET, which never leaves this server."""
    secret = settings.EDUEXPORT_PSEUDONYM_SECRET.encode()
    digest = hmac.new(secret, f"attempt:{attempt_id}".encode(), hashlib.sha256).hexdigest()
    return f"att:{digest[:32]}"


def encode_cursor(*parts):
    return base64.urlsafe_b64encode(json.dumps(parts).encode()).decode()


def decode_cursor(cursor, size):
    try:
        parts = json.loads(base64.urlsafe_b64decode(cursor.encode()))
    except (ValueError, TypeError) as exc:
        raise CursorError('invalid cursor') from exc
    if not isinstance(parts, list) or len(parts) != size:
        raise CursorError('invalid cursor')
    return parts


def _local_date(value):
    return timezone.localtime(value).date().isoformat()


def assessment_type(test):
    if test.is_live_mock or test.category in MOCK_CATEGORIES:
        return 'mock'
    return 'practice'


def exportable_attempts():
    """Yakunlangan, chetlatilmagan, haqiqiy o'quvchi urinishlari (o'qituvchi, admin,
    o'chirilgan akkauntlar va fansiz testlar kirmaydi)."""
    return Attempt.objects.filter(
        is_completed=True,
        completed_at__isnull=False,
        is_cheating_flagged=False,
        test__isnull=False,
        test__subject__isnull=False,
        profile__role='student',
        profile__user__is_active=True,
        profile__user__is_staff=False,
        profile__user__is_superuser=False,
    )


def _attempt_record(a):
    q = a.correct_answers + a.wrong_answers + a.skipped_answers
    if q < 1:
        return None
    score = a.score if a.score is not None else 100.0 * a.correct_answers / q
    duration = int((a.completed_at - a.started_at).total_seconds()) if a.started_at else 0
    return {
        'attempt_key': attempt_ref(a.id),
        'learner_pseudonym': pseudonym(a.profile_id),
        'assessment_key': f"test:{a.test_id}",
        'subject_key': f"subj:{a.test.subject_id}",
        'grade_level': 0,  # IlmIldizi sinfni saqlamaydi (shartnoma G3)
        'assessment_type': assessment_type(a.test),
        'assessment_date': _local_date(a.completed_at),
        'question_count': q,
        'correct_count': a.correct_answers,
        'incorrect_count': a.wrong_answers,
        'unanswered_count': a.skipped_answers,
        'total_score': a.correct_answers,
        'normalized_score': round(min(max(float(score), 0.0), 100.0), 2),
        'completion_duration_s': min(max(duration, 0), MAX_DURATION_S),
        'assessment_version': a.assessment_version,  # None = attempt predates versioning
    }


def attempts_page(cursor, limit):
    qs = exportable_attempts().select_related('test').order_by('completed_at', 'id')
    if cursor:
        ts, pk = decode_cursor(cursor, 2)
        when = datetime.fromisoformat(ts)
        qs = qs.filter(Q(completed_at__gt=when) | Q(completed_at=when, id__gt=pk))
    rows = list(qs[: limit + 1])
    has_more = len(rows) > limit
    rows = rows[:limit]
    records = [r for r in (_attempt_record(a) for a in rows) if r]
    last = rows[-1] if rows else None
    next_cursor = encode_cursor(last.completed_at.isoformat(), last.id) if last else cursor
    return records, next_cursor, has_more


def _response_record(ans):
    attempt = ans.attempt
    question = ans.question
    subject_id = question.subject_id or attempt.test.subject_id
    if subject_id is None:
        return None
    when = ans.answered_at or attempt.completed_at
    ai_graded = question.question_type in Question.AI_GRADED_TYPES
    return {
        'attempt_key': attempt_ref(attempt.id),
        'question_key': f"q:{question.id}",
        'subject_key': f"subj:{subject_id}",
        'topic_key': f"topic:{question.topic_id}" if question.topic_id else None,
        'learner_pseudonym': pseudonym(attempt.profile_id),
        'is_correct': None if ai_graded else bool(ans.is_correct),
        # Vaqt o'lchanmagan bo'lsa null (shartnoma G1, v1.1.0): 0 medianalarni buzadi.
        'response_time_ms': (
            None if ans.time_spent_sec is None else min(ans.time_spent_sec * 1000, 21_600_000)
        ),
        'response_date': _local_date(when),
        'question_version': ans.question_version,  # None = answer predates versioning
    }


def responses_page(cursor, limit):
    qs = (
        AttemptAnswer.objects.filter(attempt__in=exportable_attempts())
        .select_related('attempt__test', 'question')
        .order_by('attempt__completed_at', 'attempt_id', 'id')
    )
    if cursor:
        ts, attempt_id, pk = decode_cursor(cursor, 3)
        when = datetime.fromisoformat(ts)
        qs = qs.filter(
            Q(attempt__completed_at__gt=when)
            | Q(attempt__completed_at=when, attempt_id__gt=attempt_id)
            | Q(attempt__completed_at=when, attempt_id=attempt_id, id__gt=pk)
        )
    rows = list(qs[: limit + 1])
    has_more = len(rows) > limit
    rows = rows[:limit]
    records = [r for r in (_response_record(a) for a in rows) if r]
    last = rows[-1] if rows else None
    next_cursor = (
        encode_cursor(last.attempt.completed_at.isoformat(), last.attempt_id, last.id)
        if last
        else cursor
    )
    return records, next_cursor, has_more


_LABEL_KINDS = ('subject', 'topic', 'assessment', 'question')


def _label_rows(kind, after_id, limit):
    if kind == 'subject':
        qs = Subject.objects.filter(id__gt=after_id).order_by('id')
        return [(s.id, f"subj:{s.id}", s.name) for s in qs[:limit]]
    if kind == 'topic':
        qs = Topic.objects.filter(id__gt=after_id).order_by('id')
        return [(t.id, f"topic:{t.id}", t.title) for t in qs[:limit]]
    if kind == 'assessment':
        qs = TestSet.objects.filter(id__gt=after_id, subject__isnull=False).order_by('id')
        return [(t.id, f"test:{t.id}", f"Test {t.id}") for t in qs[:limit]]
    qs = (
        Question.objects.filter(id__gt=after_id, subject__isnull=False)
        .select_related('subject')
        .order_by('id')
    )
    # Savol matni emas — neytral yorliq (shartnoma §4.3).
    return [(q.id, f"q:{q.id}", f"{q.subject.name} Q{q.id}") for q in qs[:limit]]


def labels_page(cursor, limit):
    kind_index, after_id = decode_cursor(cursor, 2) if cursor else (0, 0)
    records = []
    while kind_index < len(_LABEL_KINDS) and len(records) < limit:
        kind = _LABEL_KINDS[kind_index]
        wanted = limit - len(records)
        rows = _label_rows(kind, after_id, wanted)
        records.extend({'kind': kind, 'key': key, 'label': label[:200]} for _, key, label in rows)
        if len(rows) < wanted:  # this kind is exhausted
            kind_index, after_id = kind_index + 1, 0
        else:
            after_id = rows[-1][0]
    has_more = kind_index < len(_LABEL_KINDS)
    return records, encode_cursor(kind_index, after_id), has_more


def deletions_page(cursor, limit):
    after = decode_cursor(cursor, 1)[0] if cursor else 0
    rows = list(ExportTombstone.objects.filter(id__gt=after).order_by('id')[: limit + 1])
    has_more = len(rows) > limit
    rows = rows[:limit]
    records = [
        {'learner_pseudonym': pseudonym(t.profile_id), 'deleted_at': _local_date(t.deleted_at)}
        for t in rows
    ]
    return records, encode_cursor(rows[-1].id if rows else after), has_more


# --------------------------------------------------------------------------- change feed (G2)
#
# Consumers take `change_head` first, run the snapshot (legacy cursors above) and then
# follow the change log from that head. Every page re-sends the *current* state of the
# attempts touched in its window, with source_revision = the newest revision of that
# attempt; attempts that are no longer exportable appear in `invalidations` instead.
#
# Ordering (contract v1.4.0). A change row's `id` is taken when the trigger runs, but the
# row only becomes visible when its transaction commits, so ids do not become visible in
# order: a transaction holding id 100 may commit after one holding id 101. A reader that
# advanced past 101 would never see 100. The feed therefore:
#   - reads rows in (txid, id) order, txid = the writing transaction's id (xid8);
#   - hands out only rows with txid < horizon, horizon = pg_snapshot_xmin of a snapshot
#     taken now = the oldest transaction still running. Every transaction below it has
#     finished: its rows are all visible (committed) or gone (rolled back), and a
#     transaction that writes later gets a larger id than any running one. The set of
#     rows below the horizon is final and can be consumed in order without gaps.
#   - uses txid as source_revision: it only grows in reading order, and a page always
#     re-reads current state, so the newest read also carries the highest revision.
# SQLite (tests only) has one writer at a time: there id order is commit order, txid is 0
# and the id doubles as the revision.

CHANGE_WINDOW_MAX = 1000  # change rows per page; bounds the answers sent per page
POSITION_MAX = 2 ** 63 - 1


def _uses_txid():
    return connection.vendor == 'postgresql'


def _horizon():
    """Exclusive txid bound below which every transaction has finished (PostgreSQL)."""
    with connection.cursor() as cursor:
        cursor.execute('SELECT pg_snapshot_xmin(pg_current_snapshot())::text::bigint')
        return cursor.fetchone()[0]


def _revision(row):
    return row['txid'] if _uses_txid() else row['id']


def _decode_position(cursor):
    if not cursor:
        return 0, 0
    parts = decode_cursor(cursor, 2)
    try:
        txid, after = (int(p) for p in parts)
    except (TypeError, ValueError) as exc:
        raise CursorError('invalid cursor') from exc
    if txid < 0 or after < 0:
        raise CursorError('invalid cursor')
    return txid, after


def _change_window(cursor, limit):
    txid, after = _decode_position(cursor)
    size = min(limit, CHANGE_WINDOW_MAX)
    rows = ExportChange.objects.filter(Q(txid__gt=txid) | Q(txid=txid, id__gt=after))
    if _uses_txid():
        horizon = _horizon()
        if txid >= horizon:
            # Cursors only ever hold txids below an earlier horizon, and the horizon never
            # moves back on the same database. A cursor at or above it means the txid
            # counter restarted (pg_dump/restore into a new cluster): rows written now
            # would get smaller txids than the cursor and be skipped. Refuse instead.
            raise CursorAheadError('cursor is ahead of the source database')
        rows = rows.filter(txid__lt=horizon)
    rows = list(
        rows.order_by('txid', 'id')
        .values('id', 'txid', 'entity', 'op', 'attempt_id', 'question_id')[: size + 1]
    )
    has_more = len(rows) > size
    rows = rows[:size]
    latest = {}
    for row in rows:
        row['revision'] = _revision(row)
        latest[row['attempt_id']] = row['revision']
    next_cursor = encode_cursor(rows[-1]['txid'], rows[-1]['id']) if rows else encode_cursor(txid, after)
    return rows, latest, next_cursor, has_more


def attempt_changes_page(cursor, limit):
    _, latest, next_cursor, has_more = _change_window(cursor, limit)
    attempts = exportable_attempts().filter(id__in=latest).select_related('test').order_by('id')
    records = []
    for attempt in attempts:
        record = _attempt_record(attempt)
        if record:
            record['source_revision'] = latest[attempt.id]
            records.append(record)
    return records, next_cursor, has_more


def response_changes_page(cursor, limit):
    _, latest, next_cursor, has_more = _change_window(cursor, limit)
    answers = (
        AttemptAnswer.objects.filter(attempt__in=exportable_attempts(), attempt_id__in=latest)
        .select_related('attempt__test', 'question')
        .order_by('attempt_id', 'id')
    )
    records = []
    for answer in answers:
        record = _response_record(answer)
        if record:
            record['source_revision'] = latest[answer.attempt_id]
            records.append(record)
    return records, next_cursor, has_more


def _ineligible_reason(attempt):
    if attempt is None:
        return 'attempt_deleted'
    if attempt.is_cheating_flagged:
        return 'cheating_flagged'
    if not attempt.is_completed or attempt.completed_at is None:
        return 'not_completed'
    return 'not_eligible'  # account/role/test no longer exportable


def invalidations_page(cursor, limit):
    rows, latest, next_cursor, has_more = _change_window(cursor, limit)
    eligible = set(exportable_attempts().filter(id__in=latest).values_list('id', flat=True))
    existing = {
        a.id: a for a in Attempt.objects.filter(id__in=set(latest) - eligible)
    }
    records = []
    for attempt_id in sorted(set(latest) - eligible):
        records.append({
            'attempt_key': attempt_ref(attempt_id),
            'question_key': None,
            'reason': _ineligible_reason(existing.get(attempt_id)),
            'source_revision': latest[attempt_id],
        })
    for row in rows:
        if row['entity'] == 'answer' and row['op'] == 'D' and row['attempt_id'] in eligible:
            records.append({
                'attempt_key': attempt_ref(row['attempt_id']),
                'question_key': f"q:{row['question_id']}",
                'reason': 'answer_deleted',
                'source_revision': row['revision'],
            })
    return records, next_cursor, has_more


def change_head_page(cursor, limit):
    """Where a consumer starts following changes before it runs the snapshot.

    PostgreSQL: head = horizon - 1. Every transaction below the horizon has finished, so a
    snapshot read after this call already contains its effects; the change feed resumes at
    the horizon. Snapshot records get source_revision = head, every later change a larger
    one. SQLite: head = the newest change id.
    """
    if _uses_txid():
        head = _horizon() - 1
        return [{'source_revision': head}], encode_cursor(head, POSITION_MAX), False
    last = ExportChange.objects.order_by('-id').values_list('id', flat=True).first() or 0
    return [{'source_revision': last}], encode_cursor(0, last), False


PAGES = {
    'assessment_attempts': attempts_page,
    'question_responses': responses_page,
    'labels': labels_page,
    'deletions': deletions_page,
    'invalidations': invalidations_page,
    'change_head': change_head_page,
}

CHANGE_PAGES = {
    'assessment_attempts': attempt_changes_page,
    'question_responses': response_changes_page,
}

# Field allowlist per dataset (contract v1.5.0). Every served record must have exactly these
# keys (plus ``source_revision`` in change mode); the view refuses to serve anything else.
FIELDS = {
    'assessment_attempts': (
        'attempt_key', 'learner_pseudonym', 'assessment_key', 'subject_key', 'grade_level',
        'assessment_type', 'assessment_date', 'question_count', 'correct_count',
        'incorrect_count', 'unanswered_count', 'total_score', 'normalized_score',
        'completion_duration_s', 'assessment_version',
    ),
    'question_responses': (
        'attempt_key', 'question_key', 'subject_key', 'topic_key', 'learner_pseudonym',
        'is_correct', 'response_time_ms', 'response_date', 'question_version',
    ),
    'labels': ('kind', 'key', 'label'),
    'deletions': ('learner_pseudonym', 'deleted_at'),
    'invalidations': ('attempt_key', 'question_key', 'reason', 'source_revision'),
    'change_head': ('source_revision',),
}
CHANGE_EXTRA_FIELDS = ('source_revision',)


def allowed_fields(dataset, mode):
    fields = set(FIELDS[dataset])
    if mode == 'changes':
        fields.update(CHANGE_EXTRA_FIELDS)
    return fields


def manifest():
    """What this source serves: contract version, datasets, modes and field allowlists."""
    return {
        'datasets': {
            name: {
                'fields': list(FIELDS[name]),
                'modes': ['snapshot', 'changes'] if name in CHANGE_PAGES else ['snapshot'],
            }
            for name in PAGES
        },
        'max_page_size': 5000,
    }
