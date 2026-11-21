"""Change feed under real concurrency (PostgreSQL only, contract v1.4.0).

A change row's id is taken when the trigger runs, but the row becomes visible only when
its transaction commits. These tests hold transactions open on separate connections and
prove that the feed never skips a change: not when a lower id commits after a higher one,
not across rollbacks, not across re-reads, and not under many parallel writers.

Run: DATABASE_URL=postgres://... manage.py test tests.test_change_feed_postgres
"""
import random
import threading
import time
import unittest

from django.db import connection, transaction
from django.test import TransactionTestCase

from eduexport.export import (
    CursorAheadError, attempt_changes_page, change_head_page, encode_cursor, invalidations_page,
    response_changes_page, attempt_ref,
)
from eduexport.models import ExportChange
from tests_app.models import Attempt, AttemptAnswer

from .factories import make_question, make_subject, make_test_set, make_user
from .test_eduexport import ENABLED, complete

WAIT = 10  # seconds; a hung thread fails the test instead of blocking the run


def drain(dataset_page, cursor, limit=50):
    """Read every page the feed hands out now; returns (attempt keys, cursor, records)."""
    seen, records = set(), []
    while True:
        page, cursor, has_more = dataset_page(cursor, limit)
        records.extend(page)
        seen.update(r['attempt_key'] for r in page)
        if not has_more:
            return seen, cursor, records


class HeldTransaction:
    """Runs `work` inside a transaction on its own connection and keeps it open until
    `commit()` or `rollback()` is called."""

    def __init__(self, work):
        self.work = work
        self.ready, self.finish = threading.Event(), threading.Event()
        self.rollback_requested = False
        self.error = None
        self.thread = threading.Thread(target=self._run)

    def _run(self):
        try:
            with transaction.atomic():
                self.work()
                self.ready.set()
                self.finish.wait(WAIT)
                if self.rollback_requested:
                    transaction.set_rollback(True)
        except Exception as exc:  # noqa: BLE001 - surfaced by the test
            self.error = exc
            self.ready.set()
        finally:
            connection.close()

    def start(self):
        self.thread.start()
        assert self.ready.wait(WAIT), 'transaction did not start'
        if self.error:
            raise self.error
        return self

    def commit(self):
        self.finish.set()
        self.thread.join(WAIT)

    def rollback(self):
        self.rollback_requested = True
        self.commit()


@unittest.skipUnless(connection.vendor == 'postgresql', 'PostgreSQL only (transaction ids)')
@ENABLED
class ChangeFeedOrderingTests(TransactionTestCase):
    def setUp(self):
        self.subject = make_subject('Kimyo', 'kimyo')
        self.question = make_question(self.subject)
        self.test_set = make_test_set(self.subject, [self.question], title='Kimyo testi')
        self.students = [make_user(f'oquvchi{i}')[1] for i in range(4)]
        self.head = change_head_page(None, 1)[1]

    def new_attempt(self, student):
        attempt = Attempt.objects.create(profile=student, test=self.test_set)
        AttemptAnswer.objects.create(attempt=attempt, question=self.question, time_spent_sec=3)
        return attempt

    def finish(self, attempt):
        return lambda: complete(attempt, 1, 0, 0, score=100.0)

    def test_lower_id_committing_late_is_not_skipped(self):
        """The audit's H1 scenario: id 100 commits after id 101."""
        early, late = self.new_attempt(self.students[0]), self.new_attempt(self.students[1])
        # B takes its transaction id first (an unrelated write), A takes the lower change id,
        # B then takes the higher change id and commits while A is still open.
        b_started, a_logged = threading.Event(), threading.Event()

        def writer_b():
            Attempt.objects.filter(pk=late.pk).update(score=1.0)  # assigns B's xid
            b_started.set()
            assert a_logged.wait(WAIT)
            complete(late, 1, 0, 0, score=100.0)

        b = HeldTransaction(writer_b)
        b.thread.start()
        assert b_started.wait(WAIT)
        a = HeldTransaction(self.finish(early)).start()
        a_logged.set()
        assert b.ready.wait(WAIT)
        b.commit()

        seen, cursor, _ = drain(attempt_changes_page, self.head)
        self.assertEqual(seen, {attempt_ref(late.id)})  # B is final: its xid is below A's
        a.commit()
        a_change = ExportChange.objects.filter(attempt_id=early.id).order_by('id').first()
        b_change = ExportChange.objects.filter(attempt_id=late.id).order_by('-id').first()
        self.assertLess(a_change.id, b_change.id)  # an id cursor would have skipped A
        more, _, _ = drain(attempt_changes_page, cursor)
        self.assertEqual(more, {attempt_ref(early.id)})

    def test_open_transaction_holds_back_later_commits(self):
        first, second = self.new_attempt(self.students[0]), self.new_attempt(self.students[1])
        open_tx = HeldTransaction(self.finish(first)).start()
        complete(second, 1, 0, 0, score=100.0)  # commits while `first` is still open
        seen, cursor, _ = drain(attempt_changes_page, self.head)
        self.assertEqual(seen, set())  # nothing is final yet, so nothing is handed out
        self.assertEqual(cursor, self.head)
        open_tx.commit()
        seen, _, records = drain(attempt_changes_page, cursor)
        self.assertEqual(seen, {attempt_ref(first.id), attempt_ref(second.id)})
        revisions = [r['source_revision'] for r in records]
        self.assertEqual(revisions, sorted(revisions))

    def test_rollback_leaves_no_change_and_does_not_block(self):
        rolled, kept = self.new_attempt(self.students[0]), self.new_attempt(self.students[1])
        doomed = HeldTransaction(self.finish(rolled)).start()
        complete(kept, 1, 0, 0, score=100.0)
        doomed.rollback()
        seen, _, _ = drain(attempt_changes_page, self.head)
        self.assertEqual(seen, {attempt_ref(kept.id)})
        self.assertFalse(ExportChange.objects.filter(attempt_id=rolled.id).exists())

    def test_rereading_a_cursor_is_idempotent(self):
        attempts = [self.new_attempt(s) for s in self.students[:3]]
        for attempt in attempts:
            complete(attempt, 1, 0, 0, score=100.0)
        first = drain(attempt_changes_page, self.head)
        again = drain(attempt_changes_page, self.head)  # consumer crashed before committing
        self.assertEqual(first[0], again[0])
        self.assertEqual(first[1], again[1])
        self.assertEqual(
            [(r['attempt_key'], r['source_revision']) for r in first[2]],
            [(r['attempt_key'], r['source_revision']) for r in again[2]],
        )
        responses = drain(response_changes_page, self.head)[2]
        self.assertEqual(len(responses), 3)

    def test_head_taken_during_open_transaction_does_not_lose_it(self):
        attempt = self.new_attempt(self.students[0])
        open_tx = HeldTransaction(self.finish(attempt)).start()
        records, head_cursor, _ = change_head_page(None, 1)
        snapshot_revision = records[0]['source_revision']
        open_tx.commit()  # commits after the head, before or after the snapshot: either way
        seen, _, changed = drain(attempt_changes_page, head_cursor)
        self.assertEqual(seen, {attempt_ref(attempt.id)})
        self.assertGreater(changed[0]['source_revision'], snapshot_revision)

    def test_invalidations_follow_the_same_ordering(self):
        attempt = self.new_attempt(self.students[0])
        complete(attempt, 1, 0, 0, score=100.0)
        cursor = change_head_page(None, 1)[1]
        open_tx = HeldTransaction(
            lambda: Attempt.objects.filter(pk=attempt.pk).update(is_cheating_flagged=True)
        ).start()
        page, cursor_after, _ = invalidations_page(cursor, 50)
        self.assertEqual(page, [])
        open_tx.commit()
        page, _, _ = invalidations_page(cursor_after, 50)
        self.assertEqual([(r['attempt_key'], r['reason']) for r in page],
                         [(attempt_ref(attempt.id), 'cheating_flagged')])

    def test_no_change_is_missed_under_parallel_writers(self):
        """Proof by stress: writers commit in random order while a reader follows the feed;
        every completed attempt must reach the reader exactly through the feed."""
        writers, per_writer = 6, 5
        students = [make_user(f'yozuvchi{i}')[1] for i in range(writers)]
        planned = {s.pk: [self.new_attempt(s) for _ in range(per_writer)] for s in students}
        committed, errors, done = set(), [], threading.Event()
        commit_order = []  # change ids in the order their transactions committed
        lock = threading.Lock()
        rng = random.Random(20261118)
        delays = {a.pk: rng.uniform(0, 0.05) for group in planned.values() for a in group}

        def writer(group):
            try:
                for attempt in group:
                    with transaction.atomic():
                        complete(attempt, 1, 0, 0, score=100.0)
                        change_id = ExportChange.objects.filter(attempt_id=attempt.id).latest('id').id
                        time.sleep(delays[attempt.pk])  # hold the transaction open
                    with lock:
                        committed.add(attempt_ref(attempt.id))
                        commit_order.append(change_id)
            except Exception as exc:  # noqa: BLE001
                errors.append(exc)
            finally:
                connection.close()

        seen, cursor = set(), self.head

        def reader():
            nonlocal cursor
            try:
                while not done.is_set():
                    got, cursor, _ = drain(attempt_changes_page, cursor, limit=3)
                    seen.update(got)
                    time.sleep(0.005)
            finally:
                connection.close()

        threads = [threading.Thread(target=writer, args=(g,)) for g in planned.values()]
        follow = threading.Thread(target=reader)
        follow.start()
        for t in threads:
            t.start()
        for t in threads:
            t.join(60)
        done.set()
        follow.join(WAIT)
        got, cursor, _ = drain(attempt_changes_page, cursor)  # final catch-up read
        seen.update(got)

        self.assertEqual(errors, [])
        self.assertEqual(len(committed), writers * per_writer)
        self.assertEqual(seen, committed)
        # The H1 hazard really happened: some lower change id committed after a higher one,
        # which an id-only cursor could have skipped.
        self.assertNotEqual(commit_order, sorted(commit_order), 'writers never interleaved')

    def test_read_only_long_transaction_does_not_hold_the_feed(self):
        """A long read-only transaction (a pg_dump backup, a report) has no transaction id,
        so it is not part of the horizon: only writing transactions hold the feed back."""
        attempt = self.new_attempt(self.students[0])
        reader = HeldTransaction(lambda: list(Attempt.objects.values_list('id', flat=True)))
        reader.start()
        complete(attempt, 1, 0, 0, score=100.0)
        seen, _, _ = drain(attempt_changes_page, self.head)
        reader.commit()
        self.assertEqual(seen, {attempt_ref(attempt.id)})

    def test_horizon_only_moves_forward(self):
        horizons = []
        for student in self.students[:3]:
            complete(self.new_attempt(student), 1, 0, 0, score=100.0)
            horizons.append(change_head_page(None, 1)[0][0]['source_revision'])
        self.assertEqual(horizons, sorted(horizons))

    def test_cursor_ahead_of_the_database_is_refused(self):
        """After pg_dump/restore into a new cluster transaction ids restart lower; a stored
        cursor would then skip every new change. The feed refuses it (409)."""
        far = encode_cursor(2 ** 62, 0)
        with self.assertRaises(CursorAheadError):
            attempt_changes_page(far, 10)
        with self.assertRaises(CursorAheadError):
            invalidations_page(far, 10)
