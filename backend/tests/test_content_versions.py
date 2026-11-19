"""G4: question/test content versions, so edited questions never mix with history."""
import json

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase
from rest_framework_simplejwt.tokens import RefreshToken

from tests_app.models import Attempt, AttemptAnswer, Question, QuestionRevision, TestSet
from tests_app.versioning import refresh_question_version, stamp_question_versions

from .factories import make_question, make_subject, make_test_set, make_user
from .test_eduexport import ENABLED, complete, signed_get


class ContentVersionTests(TestCase):
    def setUp(self):
        teacher = User.objects.create_user(username='ustoz_v', password='pw-1234-teacher')
        teacher.profile.role = 'teacher'
        teacher.profile.save()
        token = RefreshToken.for_user(teacher).access_token
        self.client.defaults['HTTP_AUTHORIZATION'] = f'Bearer {token}'
        self.subject = make_subject()
        created = self.client.post('/api/teacher/tests/create/', {
            'title': 'Versiya testi', 'subject': self.subject.id, 'category': 'history',
            'duration_minutes': 10, 'description': '',
        }, content_type='application/json')
        self.test = TestSet.objects.get(pk=created.json()['id'])
        added = self.client.post(
            f'/api/teacher/tests/{self.test.id}/questions/add/', self._form(['2', '3'])
        )
        self.question = Question.objects.get(pk=added.json()['id'])
        _, self.student = make_user('talaba_v')

    def _form(self, options, correct_index=0, body='1+1?'):
        return {
            'question_type': 'single_choice', 'body': body, 'difficulty': 'medium', 'points': 1,
            'explanation': '', 'image_position': 'after_body',
            'type_data': json.dumps(
                {'options': [{'text': t} for t in options], 'correct_index': correct_index}
            ),
        }

    def _edit(self, options, correct_index=0):
        url = f'/api/teacher/tests/{self.test.id}/questions/{self.question.id}/'
        response = self.client.post(url, self._form(options, correct_index))
        self.assertEqual(response.status_code, 200, response.content)
        self.question.refresh_from_db()

    def _answer(self):
        attempt = Attempt.objects.create(profile=self.student, test=self.test, is_completed=True)
        return attempt, AttemptAnswer.objects.create(attempt=attempt, question=self.question)

    def test_new_question_is_hashed_as_version_one(self):
        self.assertEqual(self.question.content_version, 1)
        self.assertEqual(len(self.question.content_hash), 64)
        self.assertEqual(list(self.question.revisions.values_list('version', flat=True)), [1])

    def test_content_edit_creates_a_new_version_and_history_keeps_the_old_one(self):
        test_version = TestSet.objects.get(pk=self.test.pk).content_version
        _, old_answer = self._answer()
        self.assertEqual(old_answer.question_version, 1)
        self._edit(['2', '4'])  # option text changed
        self.assertEqual(self.question.content_version, 2)
        old_answer.refresh_from_db()
        self.assertEqual(old_answer.question_version, 1)
        _, new_answer = self._answer()
        self.assertEqual(new_answer.question_version, 2)
        versions = QuestionRevision.objects.filter(question=self.question).values_list('version', flat=True)
        self.assertEqual(list(versions), [1, 2])
        self.assertGreater(TestSet.objects.get(pk=self.test.pk).content_version, test_version)

    def test_saving_without_content_change_keeps_the_version(self):
        self._answer()
        self._edit(['2', '3'])
        self.assertEqual(self.question.content_version, 1)

    def test_answer_key_change_is_a_new_version(self):
        self._answer()
        self._edit(['2', '3'], correct_index=1)
        self.assertEqual(self.question.content_version, 2)

    def test_attempt_records_test_version_and_membership_change_bumps_it(self):
        attempt = Attempt.objects.create(profile=self.student, test=self.test)
        version = TestSet.objects.get(pk=self.test.pk).content_version
        self.assertEqual(attempt.assessment_version, version)
        self.test.questions.add(make_question(self.subject, body='Yangi savol?'))
        self.assertEqual(TestSet.objects.get(pk=self.test.pk).content_version, version + 1)

    def test_bulk_created_answers_are_stamped(self):
        attempt = Attempt.objects.create(profile=self.student, test=self.test)
        AttemptAnswer.objects.bulk_create([AttemptAnswer(attempt=attempt, question=self.question)])
        stamp_question_versions(attempt)
        self.assertEqual(AttemptAnswer.objects.get(attempt=attempt).question_version, 1)


class UnhashedQuestionTests(TestCase):
    """Questions created outside the editor (imports, seeds) have no hash yet."""

    def setUp(self):
        self.subject = make_subject()
        self.question = make_question(self.subject)
        self.test = make_test_set(self.subject, [self.question])

    def test_first_refresh_of_an_answered_question_is_conservative(self):
        _, student = make_user('t1')
        attempt = Attempt.objects.create(profile=student, test=self.test)
        AttemptAnswer.objects.create(attempt=attempt, question=self.question)
        self.assertTrue(refresh_question_version(self.question))
        self.assertEqual(self.question.content_version, 2)

    def test_first_refresh_of_an_unanswered_question_only_stamps(self):
        self.assertFalse(refresh_question_version(self.question))
        self.assertEqual(self.question.content_version, 1)

    def test_backfill_hashes_without_bumping(self):
        call_command('backfill_question_versions', verbosity=0)
        self.question.refresh_from_db()
        self.assertEqual((self.question.content_version, len(self.question.content_hash)), (1, 64))
        self.assertTrue(QuestionRevision.objects.filter(question=self.question, version=1).exists())


@ENABLED
class ExportedVersionTests(TestCase):
    def test_versions_are_exported(self):
        subject = make_subject()
        question = make_question(subject)
        test = make_test_set(subject, [question])
        _, student = make_user('t2')
        attempt = Attempt.objects.create(profile=student, test=test)
        AttemptAnswer.objects.create(attempt=attempt, question=question, time_spent_sec=4)
        complete(attempt, 1, 0, 0)
        responses = signed_get(self.client, 'question_responses').json()['records']
        attempts = signed_get(self.client, 'assessment_attempts').json()['records']
        self.assertEqual(responses[0]['question_version'], 1)
        self.assertEqual(attempts[0]['assessment_version'], attempt.assessment_version)
        self.assertIsNotNone(attempts[0]['assessment_version'])


class PanelAnswerKeyReviewTests(TestCase):
    """Panel answer-key review: every save path stores the key and creates a version."""

    def setUp(self):
        admin, _ = make_user('bosh_admin', role='superadmin')
        token = RefreshToken.for_user(admin).access_token
        self.client.defaults['HTTP_AUTHORIZATION'] = f'Bearer {token}'
        self.subject = make_subject()

    def _review(self, test, question, payload):
        return self.client.post(
            f'/api/panel/testsets/{test.id}/review/{question.id}/', payload,
            content_type='application/json',
        )

    def test_written_question_without_parts_saves_reference_answer(self):
        question = Question.objects.create(
            body='Insho yozing', subject=self.subject, question_type='open_written',
        )
        test = make_test_set(self.subject, [question])
        response = self._review(test, question, {'reference_answer': 'Namuna javob'})
        self.assertEqual(response.status_code, 200, response.content)
        question.refresh_from_db()
        self.assertEqual(question.reference_answer, 'Namuna javob')
        self.assertEqual(len(question.content_hash), 64)

    def test_choice_key_change_creates_new_version(self):
        question = make_question(self.subject)
        test = make_test_set(self.subject, [question])
        refresh_question_version(question)
        _, student = make_user('t3')
        attempt = Attempt.objects.create(profile=student, test=test)
        AttemptAnswer.objects.create(attempt=attempt, question=question)
        wrong = question.choices.get(is_correct=False)
        response = self._review(test, question, {'choice_id': wrong.id})
        self.assertEqual(response.status_code, 200, response.content)
        question.refresh_from_db()
        self.assertEqual(question.content_version, 2)


class FingerprintCoverageTests(TestCase):
    def test_image_and_points_changes_create_a_new_version(self):
        subject = make_subject()
        question = make_question(subject)
        test = make_test_set(subject, [question])
        refresh_question_version(question)
        _, student = make_user('t4')
        attempt = Attempt.objects.create(profile=student, test=test)
        AttemptAnswer.objects.create(attempt=attempt, question=question)
        Question.objects.filter(pk=question.pk).update(image_url='https://cdn.example/map.png')
        self.assertTrue(refresh_question_version(question))
        Question.objects.filter(pk=question.pk).update(points=3)
        self.assertTrue(refresh_question_version(question))
        self.assertEqual(question.content_version, 3)


class RevisionSnapshotTests(TestCase):
    def test_revision_keeps_the_full_content_of_each_version(self):
        subject = make_subject()
        question = make_question(subject, correct='Toshkent', wrong='Samarqand')
        test = make_test_set(subject, [question])
        refresh_question_version(question)
        _, student = make_user('t5')
        attempt = Attempt.objects.create(profile=student, test=test)
        AttemptAnswer.objects.create(attempt=attempt, question=question)
        old = list(question.choices.order_by('id').values_list('id', 'text', 'is_correct'))
        question.choices.filter(text='Samarqand').update(text='Buxoro')
        Question.objects.filter(pk=question.pk).update(points=2)
        self.assertTrue(refresh_question_version(question))
        v1, v2 = QuestionRevision.objects.filter(question=question).order_by('version')
        self.assertEqual(
            [(o['id'], o['text'], o['is_correct']) for o in v1.snapshot['options']], list(old)
        )
        self.assertEqual([o['text'] for o in v2.snapshot['options']], ['Toshkent', 'Buxoro'])
        self.assertEqual((v1.snapshot['points'], v2.snapshot['points']), (1, 2))
        self.assertEqual([o['index'] for o in v2.snapshot['options']], [0, 1])


class BackfillRaceTests(TestCase):
    def test_backfill_never_overwrites_a_hash_an_editor_wrote_meanwhile(self):
        from unittest import mock

        from tests_app.management.commands import backfill_question_versions as command
        from tests_app.versioning import lock_question as real_lock

        question = make_question(make_subject())

        def editor_wins(q):
            Question.objects.filter(pk=q.pk).update(content_hash='e' * 64)  # editor saved first
            return real_lock(q)

        with mock.patch.object(command, 'lock_question', side_effect=editor_wins):
            call_command('backfill_question_versions', verbosity=0)
        question.refresh_from_db()
        self.assertEqual(question.content_hash, 'e' * 64)
        self.assertFalse(QuestionRevision.objects.filter(question=question).exists())
