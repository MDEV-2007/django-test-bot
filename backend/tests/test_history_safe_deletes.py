"""Re-imports and deletes must never wipe students' attempts, answers or scores.

Regressions for the integration audit (2026-11-18):
- H2: import_milliy_pdf deleted a test by title, cascading to its attempts and answers.
- M2: re-importing a CEFR test with answered grouped questions failed with RestrictedError.
- M3: deleting a test in Django admin cascaded to its attempts and answers.
"""
import json
import tempfile
from pathlib import Path
from unittest import mock

from django.contrib import admin
from django.contrib.messages.storage.fallback import FallbackStorage
from django.contrib.sessions.middleware import SessionMiddleware
from django.core.management import call_command
from django.db import transaction
from django.db.models import ProtectedError
from django.test import RequestFactory, TestCase

from tests_app.importing import retire_testset
from tests_app.management.commands.import_milliy_pdf import Command as MilliyCommand
from tests_app.models import Attempt, AttemptAnswer, Question, Subject, TestSet

from .factories import make_question, make_subject, make_test_set, make_user


def _take(test, question, username, score=7):
    """A completed attempt with one graded answer; returns (attempt, answer)."""
    _, student = make_user(username)
    attempt = Attempt.objects.create(
        profile=student, test=test, is_completed=True, score=score, correct_answers=1,
    )
    answer = AttemptAnswer.objects.create(attempt=attempt, question=question, is_correct=True)
    return attempt, answer


def _history(attempt):
    """Everything about an attempt that must survive unchanged."""
    attempt.refresh_from_db()
    return (
        attempt.test_id, attempt.score, attempt.correct_answers, attempt.is_completed,
        list(attempt.answers.values_list('id', 'question_id', 'is_correct', 'selected_choice_id')),
    )


class MilliyReimportTests(TestCase):
    """H2: import_milliy_pdf archives a test that students took instead of deleting it."""

    QUESTION = {
        'num': 1, 'body': 'Amir Temur qachon tug\'ilgan?', 'explanation': '',
        'options': [('A', '1336', True), ('B', '1370', False)],
        'figures': [], 'tables': [], 'subs': [], 'bank_answer': None,
    }

    def setUp(self):
        Subject.objects.get_or_create(name='Tarix', defaults={'slug': 'tarix'})
        self.tmp = tempfile.TemporaryDirectory()
        self.pdf = Path(self.tmp.name) / 'milliy.pdf'
        self.pdf.write_bytes(b'%PDF-1.4 test')

    def tearDown(self):
        self.tmp.cleanup()

    def _import(self):
        with mock.patch('pymupdf.open', return_value=object()), \
                mock.patch.object(MilliyCommand, '_parse', return_value=([dict(self.QUESTION)], None)):
            call_command('import_milliy_pdf', str(self.pdf), title='Milliy 1', verbosity=0)
        return TestSet.objects.get(title='Milliy 1', is_archived=False)

    def test_reimport_keeps_attempts_answers_and_scores(self):
        first = self._import()
        attempt, _ = _take(first, first.questions.get(), 'milliy_talaba')
        before = _history(attempt)

        second = self._import()

        self.assertNotEqual(first.pk, second.pk)
        first.refresh_from_db()
        self.assertTrue(first.is_archived)
        self.assertFalse(first.is_published)
        self.assertEqual(_history(attempt), before)
        self.assertEqual(second.questions.count(), 1)

    def test_reimport_without_attempts_replaces_the_test(self):
        first = self._import()
        old_question = first.questions.get()
        second = self._import()
        self.assertFalse(TestSet.objects.filter(pk=first.pk).exists())
        self.assertFalse(Question.objects.filter(pk=old_question.pk).exists())
        self.assertEqual(TestSet.objects.filter(title='Milliy 1').count(), 1)
        self.assertEqual(second.questions.count(), 1)

    def test_repeated_reimports_keep_every_archived_copy(self):
        attempts = []
        for i in range(3):
            test = self._import()
            attempts.append(_take(test, test.questions.get(), f'milliy_{i}')[0])
        self._import()
        self.assertEqual(TestSet.objects.filter(title='Milliy 1', is_archived=True).count(), 3)
        self.assertEqual(AttemptAnswer.objects.filter(attempt__in=attempts).count(), 3)


CEFR = {
    'title': 'CEFR Reading Mock 99',
    'subject': 'Ingliz tili',
    'duration_minutes': 60,
    'sections': [{
        'skill': 'reading', 'part': 1, 'title': 'HEADINGS',
        'instruction': 'Choose the correct heading.',
        'bank': {'instruction': 'Headings', 'options': {'A': 'Rest', 'B': 'Work', 'C': 'Travel'}},
        'questions': [
            {'number': 1, 'type': 'grouped_item', 'body': '1. Paragraph one', 'answer': 'A'},
            {'number': 2, 'type': 'single_choice', 'body': 'Why?',
             'choices': {'A': 'x', 'B': 'y'}, 'answer': 'B'},
        ],
    }],
}


class CefrReimportTests(TestCase):
    """M2: re-importing a CEFR test that students took no longer fails or rewrites history."""

    def setUp(self):
        Subject.objects.get_or_create(name='Ingliz tili', defaults={'slug': 'ingliz-tili'})
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / 'mock.json'

    def tearDown(self):
        self.tmp.cleanup()

    def _import(self, data=CEFR):
        self.path.write_text(json.dumps(data), encoding='utf-8')
        call_command('import_cefr_json', str(self.path), verbosity=0)
        return TestSet.objects.get(title=data['title'], is_archived=False)

    def test_reimport_with_answered_grouped_question_archives_and_keeps_history(self):
        first = self._import()
        grouped = first.questions.get(question_type='grouped_item')
        attempt, answer = _take(first, grouped, 'cefr_talaba')
        answer.grouped_option = grouped.correct_group_option
        answer.save(update_fields=['grouped_option'])
        before = _history(attempt)

        second = self._import()  # used to raise RestrictedError

        self.assertNotEqual(first.pk, second.pk)
        first.refresh_from_db()
        self.assertTrue(first.is_archived)
        self.assertEqual(_history(attempt), before)
        answer.refresh_from_db()
        self.assertEqual(answer.grouped_option_id, grouped.correct_group_option_id)
        self.assertEqual(first.questions.count(), 2)  # the archived copy is untouched
        self.assertEqual(second.questions.count(), 2)

    def test_reimport_without_attempts_rebuilds_in_place(self):
        first = self._import()
        old_ids = set(first.questions.values_list('id', flat=True))
        changed = json.loads(json.dumps(CEFR))
        changed['sections'][0]['questions'][1]['body'] = 'Why not?'
        second = self._import(changed)
        self.assertEqual(first.pk, second.pk)
        self.assertFalse(Question.objects.filter(id__in=old_ids).exists())
        self.assertTrue(second.questions.filter(body__contains='Why not?').exists())


class TestSetAdminDeleteTests(TestCase):
    """M3: Django admin archives a test that has attempts instead of deleting it."""

    def setUp(self):
        self.model_admin = admin.site._registry[TestSet]
        self.subject = make_subject()
        self.question = make_question(self.subject)
        self.taken = make_test_set(self.subject, [self.question], title='Olingan test')
        self.attempt, _ = _take(self.taken, self.question, 'admin_talaba')
        self.empty = make_test_set(self.subject, [make_question(self.subject, body='b?')], title='Bosh')
        admin_user, _ = make_user('bosh_admin', role='superadmin')
        admin_user.is_staff = admin_user.is_superuser = True
        admin_user.save()
        self.request = RequestFactory().post('/admin/')
        self.request.user = admin_user
        SessionMiddleware(lambda r: None).process_request(self.request)
        self.request._messages = FallbackStorage(self.request)

    def test_single_delete_archives_a_test_with_attempts(self):
        before = _history(self.attempt)
        self.model_admin.delete_model(self.request, self.taken)
        self.taken.refresh_from_db()
        self.assertTrue(self.taken.is_archived)
        self.assertEqual(_history(self.attempt), before)

    def test_single_delete_still_deletes_a_test_without_attempts(self):
        self.model_admin.delete_model(self.request, self.empty)
        self.assertFalse(TestSet.objects.filter(pk=self.empty.pk).exists())

    def test_bulk_delete_archives_taken_and_deletes_the_rest(self):
        before = _history(self.attempt)
        queryset = TestSet.objects.filter(pk__in=[self.taken.pk, self.empty.pk])
        self.model_admin.delete_queryset(self.request, queryset)
        self.assertTrue(TestSet.objects.get(pk=self.taken.pk).is_archived)
        self.assertFalse(TestSet.objects.filter(pk=self.empty.pk).exists())
        self.assertEqual(_history(self.attempt), before)


class TestSetDeleteGuardTests(TestCase):
    """Any other path (shell, scripts, queryset deletes) is stopped by a model-level guard."""

    def setUp(self):
        subject = make_subject()
        self.question = make_question(subject)
        self.test = make_test_set(subject, [self.question], title='Himoyalangan')
        self.attempt, _ = _take(self.test, self.question, 'guard_talaba')

    def test_instance_delete_is_refused(self):
        with self.assertRaises(ProtectedError), transaction.atomic():
            self.test.delete()
        self.assertTrue(AttemptAnswer.objects.filter(attempt=self.attempt).exists())

    def test_queryset_delete_is_refused(self):
        with self.assertRaises(ProtectedError), transaction.atomic():
            TestSet.objects.filter(pk=self.test.pk).delete()
        self.assertTrue(Attempt.objects.filter(pk=self.attempt.pk).exists())

    def test_retire_archives_instead(self):
        self.assertEqual(retire_testset('Himoyalangan'), self.test)
        self.test.refresh_from_db()
        self.assertTrue(self.test.is_archived)
        self.assertTrue(AttemptAnswer.objects.filter(attempt=self.attempt).exists())
