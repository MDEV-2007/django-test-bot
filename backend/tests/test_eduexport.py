"""EduIntelligence eduexport: imzo, sahifalash, istisnolar, shaxsiy ma'lumot yo'qligi, tombstone.

Faqat sintetik test ma'lumotlari ishlatiladi.
"""
import csv
import io
import json
import os
import tempfile
import time
from datetime import timedelta
from unittest import mock

from django.core.cache import cache
from django.core.management import call_command
from django.db import connection
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone

from eduexport.auth import canonical_query, signature
from eduexport.export import CONTRACT_VERSION, FIELDS, encode_cursor, pseudonym, attempt_ref
from eduexport.models import ExportChange, ExportTombstone
from tests_app.models import Attempt, AttemptAnswer

from .factories import make_question, make_subject, make_test_set, make_topic, make_user

KEY_ID = 'edu-test'
SECRET = 's' * 40
PSEUDO = 'p' * 40
BASE = '/api/eduexport/v1/'
FORBIDDEN_TEXT = ('Ali', 'tg_ali', 'ali@example.com', 'Toshkent', '2+2 nechchi?', 'yozma javob')

ENABLED = override_settings(
    EDUEXPORT_KEYS={KEY_ID: SECRET},
    EDUEXPORT_PSEUDONYM_SECRET=PSEUDO,
    EDUEXPORT_ALLOWED_IPS=[],
    EDUEXPORT_IS_SYNTHETIC=True,
    SECURE_SSL_REDIRECT=False,
)


def signed_get(client, dataset, secret=SECRET, timestamp=None, **params):
    params = {k: str(v) for k, v in params.items()}
    path = f"{BASE}{dataset}"
    query = canonical_query(params)
    ts = str(timestamp if timestamp is not None else int(time.time()))
    headers = {
        'HTTP_X_EDUEXPORT_KEY_ID': KEY_ID,
        'HTTP_X_EDUEXPORT_TIMESTAMP': ts,
        'HTTP_X_EDUEXPORT_SIGNATURE': signature(secret, 'GET', path, query, ts),
    }
    return client.get(f"{path}?{query}" if query else path, secure=True, **headers)


def all_records(client, dataset, limit=2):
    records, cursor = [], None
    for _ in range(100):
        params = {'limit': limit, **({'cursor': cursor} if cursor else {})}
        body = signed_get(client, dataset, **params).json()
        records.extend(body['records'])
        cursor = body['next_cursor']
        if not body['has_more']:
            return records
    raise AssertionError('pagination did not terminate')


def complete(attempt, correct, wrong, skipped, minutes_ago=0, score=None):
    now = timezone.now() - timedelta(minutes=minutes_ago)
    Attempt.objects.filter(pk=attempt.pk).update(
        is_completed=True,
        completed_at=now,
        started_at=now - timedelta(minutes=12),
        correct_answers=correct,
        wrong_answers=wrong,
        skipped_answers=skipped,
        score=score,
    )


@ENABLED
class EduExportTests(TestCase):
    def setUp(self):
        self.subject = make_subject('Matematika', 'matematika')
        self.topic = make_topic(self.subject, 'Algebra asoslari')
        self.questions = [make_question(self.subject, self.topic) for _ in range(3)]
        self.test_set = make_test_set(self.subject, self.questions, title='Ali Valiyev Algebra testi')

        self.user, self.student = make_user('ali', telegram_username='tg_ali', region='Toshkent')
        self.user.first_name, self.user.email = 'Ali', 'ali@example.com'
        self.user.save()
        self.attempts = []
        for i in range(3):
            attempt = Attempt.objects.create(profile=self.student, test=self.test_set)
            for j, q in enumerate(self.questions):
                AttemptAnswer.objects.create(
                    attempt=attempt, question=q, is_correct=j == 0, time_spent_sec=7,
                    text_answer='yozma javob', answered_at=timezone.now(),
                )
            complete(attempt, 1, 1, 1, minutes_ago=30 - i, score=33.3)
            self.attempts.append(attempt)

        # Not exported: unfinished, cheating-flagged, teacher, deactivated account.
        Attempt.objects.create(profile=self.student, test=self.test_set)
        flagged = Attempt.objects.create(profile=self.student, test=self.test_set)
        complete(flagged, 3, 0, 0)
        Attempt.objects.filter(pk=flagged.pk).update(is_cheating_flagged=True)
        _, teacher = make_user('ustoz', role='teacher')
        complete(Attempt.objects.create(profile=teacher, test=self.test_set), 3, 0, 0)
        gone_user, gone = make_user('ketgan')
        complete(Attempt.objects.create(profile=gone, test=self.test_set), 2, 1, 0)
        gone_user.is_active = False
        gone_user.save()

    def test_rejects_unsigned_stale_and_wrong_key(self):
        self.assertEqual(self.client.get(f"{BASE}assessment_attempts", secure=True).status_code, 401)
        stale = signed_get(self.client, 'assessment_attempts', timestamp=int(time.time()) - 1000)
        self.assertEqual(stale.status_code, 401)
        self.assertEqual(signed_get(self.client, 'assessment_attempts', secret='x' * 40).status_code, 401)
        self.assertEqual(signed_get(self.client, 'unknown_dataset').status_code, 404)
        self.assertEqual(signed_get(self.client, 'labels', cursor='!!bad').status_code, 400)
        tampered = encode_cursor('not-a-date', 'x')
        self.assertEqual(
            signed_get(self.client, 'assessment_attempts', cursor=tampered).status_code, 400
        )
        tampered_ids = encode_cursor(timezone.now().isoformat(), 'x', 'y')
        self.assertEqual(
            signed_get(self.client, 'question_responses', cursor=tampered_ids).status_code, 400
        )

    @override_settings(EDUEXPORT_KEYS={})
    def test_disabled_without_configuration(self):
        self.assertEqual(signed_get(self.client, 'assessment_attempts').status_code, 404)

    def test_attempts_contract_fields_and_exclusions(self):
        records = all_records(self.client, 'assessment_attempts')
        self.assertEqual({r['attempt_key'] for r in records}, {attempt_ref(a.id) for a in self.attempts})
        first = records[0]
        self.assertEqual(
            set(first),
            {
                'attempt_key', 'learner_pseudonym', 'assessment_key', 'subject_key', 'grade_level',
                'assessment_type', 'assessment_date', 'question_count', 'correct_count',
                'incorrect_count', 'unanswered_count', 'total_score', 'normalized_score',
                'completion_duration_s', 'assessment_version',
            },
        )
        self.assertEqual(first['learner_pseudonym'], pseudonym(self.student.pk))
        self.assertEqual(len(first['learner_pseudonym']), 64)
        self.assertEqual((first['question_count'], first['correct_count']), (3, 1))
        self.assertEqual(first['completion_duration_s'], 720)
        self.assertEqual(first['assessment_type'], 'practice')
        self.assertEqual(first['grade_level'], 0)

    def test_responses_pagination_is_complete_and_has_no_free_text(self):
        records = all_records(self.client, 'question_responses', limit=4)
        self.assertEqual(len(records), 9)  # 3 exported attempts x 3 answers, no duplicates
        self.assertEqual(len({(r['attempt_key'], r['question_key']) for r in records}), 9)
        self.assertEqual(sum(r['is_correct'] for r in records), 3)
        self.assertTrue(all(r['response_time_ms'] == 7000 for r in records))
        self.assertTrue(all(r['topic_key'] == f"topic:{self.topic.id}" for r in records))

    def test_unknown_response_time_is_null(self):
        AttemptAnswer.objects.filter(attempt=self.attempts[0]).update(time_spent_sec=None)
        records = all_records(self.client, 'question_responses', limit=50)
        unknown = [r for r in records if r['attempt_key'] == attempt_ref(self.attempts[0].id)]
        self.assertTrue(unknown and all(r['response_time_ms'] is None for r in unknown))
        body = signed_get(self.client, 'question_responses').json()
        self.assertEqual(body['contract_version'], '1.5.0')

    def test_no_personal_data_in_any_dataset(self):
        for dataset in ('assessment_attempts', 'question_responses', 'labels', 'deletions'):
            payload = json.dumps(all_records(self.client, dataset))
            for text in FORBIDDEN_TEXT:
                self.assertNotIn(text, payload, f"{text!r} leaked in {dataset}")

    def test_labels_cover_all_kinds_without_question_text(self):
        records = all_records(self.client, 'labels', limit=2)
        kinds = {r['kind'] for r in records}
        self.assertEqual(kinds, {'subject', 'topic', 'assessment', 'question'})
        question_labels = [r['label'] for r in records if r['kind'] == 'question']
        self.assertTrue(all(label.startswith('Matematika Q') for label in question_labels))

        assessment_labels = [r for r in all_records(self.client, 'labels', limit=2)
                             if r['kind'] == 'assessment']
        self.assertTrue(assessment_labels)
        for row in assessment_labels:
            self.assertEqual(row['label'], f"Test {row['key'].split(':', 1)[1]}")
        self.assertNotIn(self.test_set.title, [r['label'] for r in assessment_labels])

    def test_cursor_resumes_after_new_attempts(self):
        body = signed_get(self.client, 'assessment_attempts', limit=5000).json()
        self.assertEqual(len(body['records']), 3)
        newer = Attempt.objects.create(profile=self.student, test=self.test_set)
        complete(newer, 2, 1, 0)
        later = signed_get(self.client, 'assessment_attempts', cursor=body['next_cursor']).json()
        self.assertEqual([r['attempt_key'] for r in later['records']], [attempt_ref(newer.id)])

    def test_deletion_creates_tombstone_and_stops_export(self):
        from accounts.deletion import delete_account

        delete_account(self.user, 'pw-for-tests-1234', "O'CHIRISH")
        self.assertTrue(ExportTombstone.objects.filter(profile_id=self.student.pk).exists())
        deletions = all_records(self.client, 'deletions')
        self.assertEqual(deletions[0]['learner_pseudonym'], pseudonym(self.student.pk))
        self.assertEqual(all_records(self.client, 'assessment_attempts'), [])

    def test_profile_hard_delete_creates_tombstone(self):
        pk = self.student.pk
        self.student.delete()
        self.assertTrue(ExportTombstone.objects.filter(profile_id=pk, reason='profile_deleted').exists())

    def test_endpoint_never_writes(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        with CaptureQueriesContext(connection) as queries:
            for dataset in ('assessment_attempts', 'question_responses', 'labels', 'deletions'):
                all_records(self.client, dataset)
        writes = [
            q['sql'] for q in queries.captured_queries
            if q['sql'].lstrip().upper().startswith(('INSERT', 'UPDATE', 'DELETE'))
        ]
        self.assertEqual(writes, [])


    # --- manifest, allowlists, rate limit, access separation (contract v1.5.0 hardening) ---

    def test_manifest_is_signed_and_lists_the_field_allowlist(self):
        self.assertEqual(self.client.get(f"{BASE}manifest", secure=True).status_code, 401)
        body = signed_get(self.client, 'manifest').json()
        self.assertEqual(body['contract'], 'manifest')
        self.assertEqual(body['contract_version'], CONTRACT_VERSION)
        self.assertTrue(body['is_synthetic'])
        self.assertEqual(set(body['datasets']), set(FIELDS))
        self.assertEqual(body['datasets']['assessment_attempts']['modes'], ['snapshot', 'changes'])
        self.assertEqual(body['datasets']['labels']['modes'], ['snapshot'])
        for name, spec in body['datasets'].items():
            self.assertEqual(tuple(spec['fields']), FIELDS[name])
        self.assertNotIn('records', body)

    def test_served_records_have_exactly_the_allowlisted_fields(self):
        for dataset in ('assessment_attempts', 'question_responses', 'labels'):
            records = all_records(self.client, dataset, limit=50)
            self.assertTrue(records, dataset)
            for record in records:
                self.assertEqual(set(record), set(FIELDS[dataset]), dataset)

    def test_unknown_query_parameters_are_rejected(self):
        response = signed_get(self.client, 'assessment_attempts', fields='email')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['code'], 'unknown_parameter')
        self.assertEqual(signed_get(self.client, 'manifest', debug=1).status_code, 400)

    def test_field_outside_the_allowlist_is_never_served(self):
        leaky = {**FIELDS, 'labels': ('kind', 'key')}  # pretend 'label' was never approved
        with mock.patch('eduexport.export.FIELDS', leaky):
            response = signed_get(self.client, 'labels')
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json(), {'detail': 'export unavailable', 'code': 'field_allowlist'})

    @override_settings(EDUEXPORT_RATE_LIMIT_PER_MINUTE=2)
    def test_rate_limit_per_key(self):
        cache.clear()
        self.assertEqual(signed_get(self.client, 'labels').status_code, 200)
        self.assertEqual(signed_get(self.client, 'manifest').status_code, 200)
        limited = signed_get(self.client, 'labels')
        self.assertEqual(limited.status_code, 429)
        self.assertEqual(limited['Retry-After'], '60')
        self.assertEqual(limited.json()['code'], 'rate_limited')

    def test_ordinary_user_session_cannot_read_the_export(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(f"{BASE}assessment_attempts", secure=True).status_code, 401)
        self.assertEqual(self.client.get(f"{BASE}manifest", secure=True).status_code, 401)
        staff, _ = make_user('admin_user')
        staff.is_staff = staff.is_superuser = True
        staff.save()
        self.client.force_login(staff)
        self.assertEqual(self.client.get(f"{BASE}question_responses", secure=True).status_code, 401)

    def test_export_is_read_only(self):
        for method in (self.client.post, self.client.put, self.client.delete):
            self.assertEqual(method(f"{BASE}assessment_attempts", secure=True).status_code, 405)

class SignatureVectorTests(TestCase):
    def test_matches_eduintelligence_client(self):
        """Same vector is asserted in EduIntelligence apps/api/tests/test_sync.py."""
        query = canonical_query({'limit': '5', 'cursor': 'WzAsIDBd'})
        self.assertEqual(query, 'cursor=WzAsIDBd&limit=5')
        got = signature('k' * 32, 'GET', '/api/eduexport/v1/labels', query, '1700000000')
        self.assertEqual(got, '0fbed5d11dcfd0ce31ef9efd10c932f254aa20f83247e13543be367a26d68837')


# On PostgreSQL the feed only hands out rows of finished transactions (contract v1.4.0),
# so these tests cannot run inside TestCase's open transaction there.
_FeedTestCase = TransactionTestCase if connection.vendor == 'postgresql' else TestCase


@ENABLED
class ChangeFeedTests(_FeedTestCase):
    """G2: corrections, invalidations and back-dated completions after export."""

    def setUp(self):
        self.subject = make_subject('Fizika', 'fizika')
        self.questions = [make_question(self.subject) for _ in range(2)]
        self.test_set = make_test_set(self.subject, self.questions, title='Fizika testi')
        _, self.student = make_user('vali')
        self.attempt = Attempt.objects.create(profile=self.student, test=self.test_set)
        for q in self.questions:
            AttemptAnswer.objects.create(attempt=self.attempt, question=q, time_spent_sec=5)
        complete(self.attempt, 1, 1, 0, score=50.0)
        self.head = signed_get(self.client, 'change_head').json()['next_cursor']

    def changes(self, dataset, cursor=None, mode='changes'):
        params = {'cursor': cursor or self.head}
        if mode:
            params['mode'] = mode
        body = signed_get(self.client, dataset, **params).json()
        return body['records'], body['next_cursor']

    def test_incomplete_attempt_writes_nothing(self):
        before = ExportChange.objects.count()
        draft = Attempt.objects.create(profile=self.student, test=self.test_set)
        AttemptAnswer.objects.create(attempt=draft, question=self.questions[0])
        self.assertEqual(ExportChange.objects.count(), before)

    def test_regrade_after_export_is_resent(self):
        # teacher override path: save(update_fields=...) without any timestamp field
        self.attempt.correct_answers, self.attempt.wrong_answers, self.attempt.score = 2, 0, 100.0
        self.attempt.save(update_fields=['correct_answers', 'wrong_answers', 'score'])
        records, _ = self.changes('assessment_attempts')
        self.assertEqual(len(records), 1)
        self.assertEqual((records[0]['correct_count'], records[0]['normalized_score']), (2, 100.0))
        self.assertGreater(records[0]['source_revision'], 0)
        answers, _ = self.changes('question_responses')
        self.assertEqual(len(answers), 2)  # the whole attempt is re-sent
        self.assertEqual({a['source_revision'] for a in answers}, {records[0]['source_revision']})

    def test_cheating_flag_via_queryset_update_becomes_invalidation(self):
        Attempt.objects.filter(pk=self.attempt.pk).update(is_cheating_flagged=True)
        records, _ = self.changes('assessment_attempts')
        self.assertEqual(records, [])
        invalid, _ = self.changes('invalidations', mode=None)
        self.assertEqual(invalid[0]['attempt_key'], attempt_ref(self.attempt.id))
        self.assertEqual(invalid[0]['reason'], 'cheating_flagged')

    def test_back_dated_completion_is_not_lost(self):
        late = Attempt.objects.create(profile=self.student, test=self.test_set)
        AttemptAnswer.objects.create(attempt=late, question=self.questions[0])
        complete(late, 1, 0, 0, minutes_ago=600)  # completed_at = a deadline in the past
        snapshot_cursor = signed_get(self.client, 'assessment_attempts').json()['next_cursor']
        self.assertIsNotNone(snapshot_cursor)
        records, _ = self.changes('assessment_attempts')
        self.assertIn(attempt_ref(late.id), {r['attempt_key'] for r in records})

    def test_deleted_answer_and_attempt_become_invalidations(self):
        AttemptAnswer.objects.filter(attempt=self.attempt, question=self.questions[1]).delete()
        invalid, cursor = self.changes('invalidations', mode=None)
        self.assertEqual(
            [(r['reason'], r['question_key']) for r in invalid],
            [('answer_deleted', f"q:{self.questions[1].id}")],
        )
        attempt_id = self.attempt.id
        self.attempt.delete()
        invalid, _ = self.changes('invalidations', cursor=cursor, mode=None)
        self.assertIn(
            (attempt_ref(attempt_id), 'attempt_deleted'),
            {(r['attempt_key'], r['reason']) for r in invalid},
        )

    def test_head_skips_older_changes_and_invalid_mode_is_rejected(self):
        records, cursor = self.changes('assessment_attempts')
        self.assertEqual(records, [])
        self.assertEqual(cursor, self.head)
        head = signed_get(self.client, 'change_head').json()['records']
        if connection.vendor == 'postgresql':
            newest = ExportChange.objects.order_by('-txid').first().txid
            self.assertGreaterEqual(head[0]['source_revision'], newest)  # every writer finished
        else:
            self.assertEqual(head, [{'source_revision': ExportChange.objects.order_by('-id').first().id}])
        bad = signed_get(self.client, 'labels', mode='changes')
        self.assertEqual(bad.status_code, 400)
        legacy = signed_get(self.client, 'assessment_attempts', mode='changes', cursor=encode_cursor(5))
        self.assertEqual(legacy.status_code, 400)  # v1.2.0 cursor: restart from change_head
        if connection.vendor == 'postgresql':
            ahead = signed_get(self.client, 'assessment_attempts', mode='changes',
                               cursor=encode_cursor(2 ** 62, 0))
            self.assertEqual((ahead.status_code, ahead.json()['code']), (409, 'cursor_ahead'))


class AttemptRefTests(TestCase):
    """attempt_key must not expose IlmIldizi's database id (re-identification by join)."""

    @override_settings(EDUEXPORT_PSEUDONYM_SECRET='p' * 48)
    def test_attempt_key_is_opaque_and_stable(self):
        key = attempt_ref(12345)
        self.assertTrue(key.startswith('att:'))
        self.assertEqual(len(key), 4 + 32)
        self.assertNotIn('12345', key)
        self.assertEqual(key, attempt_ref(12345))
        self.assertNotEqual(key, attempt_ref(12346))

    def test_attempt_key_depends_on_the_server_secret(self):
        with override_settings(EDUEXPORT_PSEUDONYM_SECRET='a' * 48):
            first = attempt_ref(7)
        with override_settings(EDUEXPORT_PSEUDONYM_SECRET='b' * 48):
            second = attempt_ref(7)
        self.assertNotEqual(first, second)


@ENABLED
class LearnerReportTests(TestCase):
    def test_report_lists_students_and_neutralises_formulas(self):
        user, student = make_user('ali', telegram_username='tg_ali')
        user.first_name = '=1+1'
        user.save()
        subject = make_subject('Matematika', 'matematika')
        attempt = Attempt.objects.create(profile=student, test=make_test_set(subject, []))
        complete(attempt, 2, 1, 0, score=66.7)

        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, 'r.csv')
            call_command('eduexport_learner_report', out=path, stdout=io.StringIO())
            with open(path, encoding='utf-8-sig', newline='') as f:
                row, = list(csv.DictReader(f))

        self.assertEqual(row['username'], 'ali')
        self.assertEqual(row['telegram_username'], 'tg_ali')
        self.assertEqual(row['pseudonym'], pseudonym(student.id))
        self.assertEqual(row['full_name'], "'=1+1")
        self.assertEqual(row['weakest_subject'], 'Matematika')
