"""Shared rules for importers that replace a test by title.

A test that students already took is never deleted: deleting a TestSet cascades to its
attempts and answers (Attempt.test is CASCADE). Such a test is archived and the import
creates a fresh TestSet; a test without attempts is replaced as before.
"""
from django.core.management.base import CommandError

from .models import Question, TestSet


class ActiveMockError(CommandError):
    """The test is the question source of a mock that is still running or planned.
    Archiving it would make registration and starting return 404 for students
    (tests_app.api.mock_register_api / start_test_api only serve unarchived tests)."""


def active_mock_links(test):
    """Human-readable list of active mocks that use `test`; empty when none."""
    links = []
    try:
        event = test.mock_event
    except Exception:  # noqa: BLE001 - RelatedObjectDoesNotExist: no event for this test
        event = None
    if event is not None and event.status != 'cancelled':
        links.append(f"MockEvent #{event.pk} ({event.status})")
    for mock in test.mock_tests.exclude(status='finished').only('pk', 'status'):
        links.append(f"classroom MockTest #{mock.pk} ({mock.status})")
    return links


def retire_testset(title, allow_active_mock=False):
    """Make room for a re-imported test with this title.

    Returns the archived TestSet when it had attempts, otherwise None (the old test, if
    any, is deleted together with the questions that belonged only to it and were never
    answered).
    """
    old = (
        TestSet.objects.filter(title=title, is_archived=False)
        .prefetch_related('questions__test_sets')
        .first()
    )
    if not old:
        return None
    if old.has_attempts:
        archive_testset(old, allow_active_mock=allow_active_mock)
        return old
    if active_mock_links(old) and not allow_active_mock:
        raise ActiveMockError(_active_message(old))
    orphan_ids = [q.id for q in old.questions.all() if q.test_sets.count() == 1]
    deletable_questions(Question.objects.filter(id__in=orphan_ids)).delete()
    old.delete()
    return None


def deletable_questions(queryset):
    """Questions that carry no history: never answered in a test and never played in a
    battle (BattleRound.question is RESTRICT; deleting them would lose battle rounds)."""
    return queryset.filter(attemptanswer__isnull=True, battleround__isnull=True)


def _active_message(test):
    return (
        f"'{test.title}' (#{test.pk}) is used by an active mock: {', '.join(active_mock_links(test))}. "
        "Replacing or archiving it would make the mock return 404 to students. Finish or "
        "cancel the mock first, or re-run with --allow-active-mock after re-pointing it."
    )


def archive_testset(test, allow_active_mock=False):
    """Hide a test from students and catalogs while keeping its attempts and answers.

    Refuses (ActiveMockError) when an active mock still uses the test, unless the caller
    explicitly allows it."""
    if not allow_active_mock and active_mock_links(test):
        raise ActiveMockError(_active_message(test))
    test.is_archived = True
    test.is_published = False
    test.save(update_fields=['is_archived', 'is_published'])
