"""Students' answer history must survive question edits, deletes and test re-imports.

Regression for: editing a question's options deleted every answer that chose them
(AttemptAnswer.selected_choice was CASCADE), and deleting a question deleted all of its
answers (AttemptAnswer.question was CASCADE).
"""
import json

from django.contrib.auth.models import User
from django.db.models import RestrictedError
from django.test import TestCase
from rest_framework_simplejwt.tokens import RefreshToken

from battles.consumers import _question_pool
from tests_app.management.commands.import_qa_test import Command as ImportQaCommand
from tests_app.models import AnswerOption, Attempt, AttemptAnswer, Question, TestSet

from .factories import make_question, make_subject, make_test_set, make_user


class AnswerHistoryTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(username='ustoz1', password='pw-1234-teacher')
        self.teacher.profile.role = 'teacher'
        self.teacher.profile.save()
        access = str(RefreshToken.for_user(self.teacher).access_token)
        self.client.defaults['HTTP_AUTHORIZATION'] = f'Bearer {access}'
        self.subject = make_subject()
        created = self.client.post('/api/teacher/tests/create/', {
            'title': 'Tarix testi', 'subject': self.subject.id, 'category': 'history',
            'duration_minutes': 10, 'description': '',
        }, content_type='application/json')
        self.test = TestSet.objects.get(pk=created.json()['id'])
        added = self.client.post(f'/api/teacher/tests/{self.test.id}/questions/add/', {
            'question_type': 'single_choice', 'body': '1+1?', 'difficulty': 'medium',
            'points': 1, 'explanation': '', 'image_position': 'after_body',
            'type_data': json.dumps({'options': [{'text': '2'}, {'text': '3'}], 'correct_index': 0}),
        })
        self.question = Question.objects.get(pk=added.json()['id'])
        self.right = self.question.choices.get(text='2')
        self.wrong = self.question.choices.get(text='3')
        _, self.student = make_user('oquvchi')
        self.a1 = Attempt.objects.create(profile=self.student, test=self.test, is_completed=True)
        self.a2 = Attempt.objects.create(profile=self.student, test=self.test, is_completed=True)
        AttemptAnswer.objects.create(
            attempt=self.a1, question=self.question, selected_choice=self.right, is_correct=True
        )
        AttemptAnswer.objects.create(
            attempt=self.a2, question=self.question, selected_choice=self.wrong, is_correct=False
        )

    def _edit(self, options, correct_index=0):
        return self.client.post(f'/api/teacher/tests/{self.test.id}/questions/{self.question.id}/', {
            'question_type': 'single_choice', 'body': '1+1 nechchi?', 'difficulty': 'medium',
            'points': 1, 'explanation': '', 'image_position': 'after_body',
            'type_data': json.dumps({'options': options, 'correct_index': correct_index}),
        })

    def test_editing_options_keeps_every_answer(self):
        response = self._edit([{'text': '2'}, {'text': '4'}])  # '3' replaced by '4'
        self.assertEqual(response.status_code, 200, response.content)
        answers = AttemptAnswer.objects.filter(question=self.question).order_by('attempt_id')
        self.assertEqual(answers.count(), 2)
        kept, changed = answers
        self.assertEqual(kept.selected_choice_id, self.right.id)  # unchanged option kept its row
        self.assertTrue(kept.is_correct)
        self.assertIsNone(changed.selected_choice_id)  # removed option: link cleared, row kept
        self.assertFalse(changed.is_correct)
        self.assertEqual(
            sorted(self.question.choices.values_list('text', flat=True)), ['2', '4']
        )

    def test_changing_the_correct_option_does_not_regrade_history(self):
        self._edit([{'text': '2'}, {'text': '3'}], correct_index=1)
        self.assertTrue(AnswerOption.objects.get(pk=self.wrong.pk).is_correct)
        self.assertTrue(AttemptAnswer.objects.get(attempt=self.a1).is_correct)  # stored grade

    def test_deleting_an_answered_question_archives_it(self):
        response = self.client.post(
            f'/api/teacher/tests/{self.test.id}/questions/{self.question.id}/delete/'
        )
        self.assertEqual(response.status_code, 200)
        self.question.refresh_from_db()
        self.assertTrue(self.question.is_archived)
        self.assertEqual(AttemptAnswer.objects.filter(question=self.question).count(), 2)
        self.assertFalse(self.test.questions.filter(pk=self.question.pk).exists())
        self.assertNotIn(self.question, list(_question_pool(self.subject)))

    def test_deleting_an_unanswered_question_still_deletes_it(self):
        fresh = make_question(self.subject, body='Yangi?')
        self.test.questions.add(fresh)
        self.client.post(f'/api/teacher/tests/{self.test.id}/questions/{fresh.id}/delete/')
        self.assertFalse(Question.objects.filter(pk=fresh.pk).exists())

    def test_answered_question_cannot_be_deleted_directly(self):
        with self.assertRaises(RestrictedError):
            self.question.delete()
        self.assertEqual(AttemptAnswer.objects.filter(question=self.question).count(), 2)

    def test_deleting_an_attempt_still_deletes_its_answers(self):
        self.a1.delete()
        self.assertEqual(AttemptAnswer.objects.filter(question=self.question).count(), 1)


class ImportReplaceTests(TestCase):
    def test_reimport_archives_a_test_that_has_attempts(self):
        subject = make_subject()
        question = make_question(subject)
        old = make_test_set(subject, [question], title='Import testi')
        _, student = make_user('talaba')
        attempt = Attempt.objects.create(profile=student, test=old, is_completed=True)
        AttemptAnswer.objects.create(attempt=attempt, question=question, is_correct=True)

        ImportQaCommand._replace_testset('Import testi')

        old.refresh_from_db()
        self.assertTrue(old.is_archived)
        self.assertFalse(old.is_published)
        self.assertTrue(AttemptAnswer.objects.filter(attempt=attempt).exists())

    def test_reimport_still_replaces_a_test_without_attempts(self):
        subject = make_subject()
        question = make_question(subject)
        old = make_test_set(subject, [question], title='Bosh test')
        ImportQaCommand._replace_testset('Bosh test')
        self.assertFalse(TestSet.objects.filter(pk=old.pk).exists())
        self.assertFalse(Question.objects.filter(pk=question.pk).exists())
