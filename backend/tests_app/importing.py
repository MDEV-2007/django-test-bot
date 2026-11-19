"""Shared rules for importers that replace a test by title.

A test that students already took is never deleted: deleting a TestSet cascades to its
attempts and answers (Attempt.test is CASCADE). Such a test is archived and the import
creates a fresh TestSet; a test without attempts is replaced as before.
"""
from .models import Question, TestSet


def retire_testset(title):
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
        archive_testset(old)
        return old
    orphan_ids = [q.id for q in old.questions.all() if q.test_sets.count() == 1]
    Question.objects.filter(id__in=orphan_ids, attemptanswer__isnull=True).delete()
    old.delete()
    return None


def archive_testset(test):
    """Hide a test from students and catalogs while keeping its attempts and answers."""
    test.is_archived = True
    test.is_published = False
    test.save(update_fields=['is_archived', 'is_published'])
