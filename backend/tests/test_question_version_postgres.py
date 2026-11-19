"""Concurrent edits of one question keep every content version (PostgreSQL only, M1).

Without a row lock two editors could both read content_version 1, both write version 2,
and one edited content would never get a QuestionRevision. Each edit flow now locks the
question first (tests_app.versioning.lock_question), so edits run one after another and
the versions form an unbroken sequence with one revision per edit.

Run: DATABASE_URL=postgres://... manage.py test tests.test_question_version_postgres
"""
import json
import threading
import unittest

from django.db import connection, transaction
from django.test import TransactionTestCase
from rest_framework.test import APIClient

from tests_app.models import Attempt, AttemptAnswer, Question, QuestionRevision, TestSet
from tests_app.versioning import fingerprint, lock_question, refresh_question_version

from .factories import make_subject, make_user
from .test_concurrency_postgres import run_parallel

WAIT = 10


@unittest.skipUnless(connection.vendor == 'postgresql', "PostgreSQL only (row locks)")
class QuestionVersionConcurrencyTests(TransactionTestCase):
    def setUp(self):
        self.teacher, _ = make_user('ustoz_parallel', role='teacher')
        subject = make_subject()
        client = self.client_for()
        created = client.post('/api/teacher/tests/create/', {
            'title': 'Parallel', 'subject': subject.id, 'category': 'history',
            'duration_minutes': 10, 'description': '',
        }, format='json')
        self.test = TestSet.objects.get(pk=created.json()['id'])
        added = client.post(
            f'/api/teacher/tests/{self.test.id}/questions/add/', self.form('boshlang\'ich'),
        )
        self.question = Question.objects.get(pk=added.json()['id'])
        _, student = make_user('talaba_parallel')
        attempt = Attempt.objects.create(profile=student, test=self.test, is_completed=True)
        AttemptAnswer.objects.create(attempt=attempt, question=self.question)  # answered: bumps

    def client_for(self):
        client = APIClient()
        client.force_authenticate(self.teacher)
        return client

    @staticmethod
    def form(option):
        return {
            'question_type': 'single_choice', 'body': '1+1?', 'difficulty': 'medium',
            'points': 1, 'explanation': '', 'image_position': 'after_body',
            'type_data': json.dumps({'options': [{'text': '2'}, {'text': option}], 'correct_index': 0}),
        }

    def assert_unbroken(self, edits):
        self.question.refresh_from_db()
        versions = list(
            QuestionRevision.objects.filter(question=self.question)
            .order_by('version').values_list('version', 'content_hash')
        )
        self.assertEqual([v for v, _ in versions], list(range(1, edits + 2)))
        self.assertEqual(len({h for _, h in versions}), edits + 1)  # one revision per content
        self.assertEqual(self.question.content_version, edits + 1)
        self.assertEqual(self.question.content_hash, fingerprint(self.question))
        self.assertEqual(versions[-1][1], self.question.content_hash)

    def test_parallel_teacher_edits_each_get_a_version(self):
        url = f'/api/teacher/tests/{self.test.id}/questions/{self.question.id}/'
        counter = iter(range(100))
        lock = threading.Lock()

        def edit():
            with lock:
                n = next(counter)
            return self.client_for().post(url, self.form(f'variant {n}')).status_code

        results, errors = run_parallel(edit, n=8)
        self.assertEqual(errors, [])
        self.assertEqual(results, [200] * 8)
        self.assert_unbroken(8)

    def test_second_editor_waits_for_the_first(self):
        holding, release = threading.Event(), threading.Event()
        errors = []

        def first_editor():
            try:
                with transaction.atomic():
                    question = lock_question(Question.objects.get(pk=self.question.pk))
                    Question.objects.filter(pk=question.pk).update(body='birinchi tahrir')
                    holding.set()
                    release.wait(WAIT)
                    refresh_question_version(question)
            except Exception as exc:  # noqa: BLE001
                errors.append(exc)
            finally:
                connection.close()

        thread = threading.Thread(target=first_editor)
        thread.start()
        self.assertTrue(holding.wait(WAIT))

        def second_editor():
            try:
                with transaction.atomic():
                    question = lock_question(Question.objects.get(pk=self.question.pk))
                    Question.objects.filter(pk=question.pk).update(body='ikkinchi tahrir')
                    refresh_question_version(question)
            except Exception as exc:  # noqa: BLE001
                errors.append(exc)
            finally:
                connection.close()

        second = threading.Thread(target=second_editor)
        second.start()
        second.join(0.5)
        self.assertTrue(second.is_alive(), 'second editor did not wait for the row lock')
        release.set()
        thread.join(WAIT)
        second.join(WAIT)
        self.assertEqual(errors, [])
        self.assert_unbroken(2)
        bodies = list(
            QuestionRevision.objects.filter(question=self.question)
            .order_by('version').values_list('snapshot__body', flat=True)
        )
        self.assertEqual(bodies[1:], ['birinchi tahrir', 'ikkinchi tahrir'])

    def test_parallel_panel_key_reviews_each_get_a_version(self):
        admin_user, _ = make_user('panel_parallel', role='superadmin')
        choices = list(self.question.choices.order_by('id').values_list('id', flat=True))
        url = f'/api/panel/testsets/{self.test.id}/review/{self.question.id}/'
        picks = iter([choices[1], choices[0]] * 4)
        lock = threading.Lock()

        def review():
            with lock:
                choice = next(picks)
            client = APIClient()
            client.force_authenticate(admin_user)
            return client.post(url, {'choice_id': choice}, format='json').status_code

        results, errors = run_parallel(review, n=8)
        self.assertEqual(errors, [])
        self.assertEqual(results, [200] * 8)
        self.question.refresh_from_db()
        versions = list(
            QuestionRevision.objects.filter(question=self.question)
            .order_by('version').values_list('version', flat=True)
        )
        # Each review that changed the key got the next version; none collided or vanished.
        self.assertEqual(versions, list(range(1, self.question.content_version + 1)))
        self.assertGreaterEqual(self.question.content_version, 2)
