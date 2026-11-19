"""M4: a student's historical choice survives option edits, reorders and deletes.

Before: editing an option's text deleted the option and set AttemptAnswer.selected_choice
to NULL (the grade stayed, but which option the student picked was lost); an in-place
text edit silently changed what an old answer pointed at.
"""
import json

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase
from rest_framework_simplejwt.tokens import RefreshToken

from battles.models import Battle, BattlePlayerAnswer, BattleRound
from tests_app.models import (
    AnswerOption, Attempt, AttemptAnswer, GroupOption, Question, QuestionGroup, TestSet,
)
from tests_app.services.review import describe_answer

from .factories import make_question, make_subject, make_test_set, make_user


def _history(answer):
    answer.refresh_from_db()
    return answer.is_correct, answer.attempt.score, answer.attempt.correct_answers


class TeacherEditTests(TestCase):
    def setUp(self):
        teacher = User.objects.create_user(username='ustoz_m4', password='pw-1234-teacher')
        teacher.profile.role = 'teacher'
        teacher.profile.save()
        token = RefreshToken.for_user(teacher).access_token
        self.client.defaults['HTTP_AUTHORIZATION'] = f'Bearer {token}'
        subject = make_subject()
        created = self.client.post('/api/teacher/tests/create/', {
            'title': 'M4 testi', 'subject': subject.id, 'category': 'history',
            'duration_minutes': 10, 'description': '',
        }, content_type='application/json')
        self.test = TestSet.objects.get(pk=created.json()['id'])
        added = self.client.post(
            f'/api/teacher/tests/{self.test.id}/questions/add/', self._form(['1336', '1370', '1405'])
        )
        self.question = Question.objects.get(pk=added.json()['id'])
        _, student = make_user('talaba_m4')
        self.attempt = Attempt.objects.create(
            profile=student, test=self.test, is_completed=True, score=0.0, correct_answers=0,
        )
        self.chosen = self.question.choices.get(text='1370')  # B, wrong
        self.answer = AttemptAnswer.objects.create(
            attempt=self.attempt, question=self.question, selected_choice=self.chosen, is_correct=False,
        )

    @staticmethod
    def _form(options, correct_index=0):
        return {
            'question_type': 'single_choice', 'body': 'Amir Temur tug\'ilgan yil?',
            'difficulty': 'medium', 'points': 1, 'explanation': '', 'image_position': 'after_body',
            'type_data': json.dumps({'options': [{'text': t} for t in options], 'correct_index': correct_index}),
        }

    def _edit(self, options, correct_index=0):
        url = f'/api/teacher/tests/{self.test.id}/questions/{self.question.id}/'
        response = self.client.post(url, self._form(options, correct_index))
        self.assertEqual(response.status_code, 200, response.content)

    def test_snapshot_is_taken_when_answering(self):
        self.answer.refresh_from_db()
        snap = self.answer.selection_snapshot
        self.assertEqual(
            (snap['option_id'], snap['text'], snap['is_correct'], snap['label'], snap['taken']),
            (self.chosen.id, '1370', False, 'B', 'answer'),
        )

    def test_changed_option_text_keeps_the_historical_choice(self):
        before = _history(self.answer)
        self._edit(['1336', '1371', '1405'])  # the chosen option's text changes
        self.answer.refresh_from_db()
        self.assertIsNone(self.answer.selected_choice_id)  # the old option row is gone
        self.assertEqual(self.answer.selection_snapshot['text'], '1370')
        self.assertEqual(_history(self.answer), before)
        self.assertEqual(describe_answer(self.answer)['your_answer'], 'B) 1370')

    def test_reordering_options_keeps_the_label_the_student_saw(self):
        self._edit(['1405', '1370', '1336'], correct_index=2)
        self.answer.refresh_from_db()
        self.assertEqual(self.answer.selection_snapshot['label'], 'B')
        self.assertEqual(self.answer.selection_snapshot['text'], '1370')

    def test_key_change_does_not_rewrite_snapshot_or_grade(self):
        before = _history(self.answer)
        self._edit(['1336', '1370', '1405'], correct_index=1)  # 1370 becomes correct
        self.answer.refresh_from_db()
        self.assertFalse(self.answer.selection_snapshot['is_correct'])
        self.assertEqual(_history(self.answer), before)


class OptionChangeWithoutSnapshotTests(TestCase):
    """Answers saved before this feature get a copy just before their option changes."""

    def setUp(self):
        subject = make_subject()
        self.question = make_question(subject, correct='Toshkent', wrong='Samarqand')
        test = make_test_set(subject, [self.question])
        _, student = make_user('talaba_old')
        attempt = Attempt.objects.create(profile=student, test=test, is_completed=True)
        self.option = self.question.choices.get(text='Samarqand')
        self.answer = AttemptAnswer.objects.create(
            attempt=attempt, question=self.question, selected_choice=self.option,
        )
        AttemptAnswer.objects.filter(pk=self.answer.pk).update(selection_snapshot=None)  # pre-M4

    def test_in_place_text_edit_snapshots_the_old_text(self):
        self.option.text = 'Buxoro'
        self.option.save()
        self.answer.refresh_from_db()
        self.assertEqual(self.answer.selection_snapshot['text'], 'Samarqand')
        self.assertEqual(self.answer.selection_snapshot['taken'], 'before_change')
        self.assertEqual(self.answer.selected_choice_id, self.option.id)

    def test_queryset_delete_snapshots_first(self):
        AnswerOption.objects.filter(question=self.question).delete()
        self.answer.refresh_from_db()
        self.assertIsNone(self.answer.selected_choice_id)
        self.assertEqual(self.answer.selection_snapshot['text'], 'Samarqand')

    def test_later_regrade_save_does_not_drop_the_snapshot(self):
        self.option.delete()
        self.answer.refresh_from_db()
        self.answer.is_correct = True
        self.answer.save()
        self.answer.refresh_from_db()
        self.assertEqual(self.answer.selection_snapshot['text'], 'Samarqand')

    def test_backfill_is_idempotent_and_touches_only_snapshots(self):
        before = (self.answer.is_correct, self.answer.selected_choice_id)
        call_command('backfill_answer_snapshots', verbosity=0)
        self.answer.refresh_from_db()
        first = self.answer.selection_snapshot
        self.assertEqual((first['text'], first['taken']), ('Samarqand', 'backfill'))
        call_command('backfill_answer_snapshots', verbosity=0)
        self.answer.refresh_from_db()
        self.assertEqual(self.answer.selection_snapshot, first)
        self.assertEqual((self.answer.is_correct, self.answer.selected_choice_id), before)


class GroupedOptionTests(TestCase):
    def test_rebuilt_bank_keeps_the_chosen_heading(self):
        subject = make_subject()
        test = make_test_set(subject, [], title='Guruh')
        group = QuestionGroup.objects.create(test_set=test, instruction='Sarlavhalar')
        rest = GroupOption.objects.create(group=group, label='A', text='Rest', order=0)
        work = GroupOption.objects.create(group=group, label='B', text='Work', order=1)
        question = Question.objects.create(
            body='1. Paragraph', subject=subject, question_type='grouped_item',
            group=group, correct_group_option=rest,
        )
        test.questions.add(question)
        _, student = make_user('talaba_group')
        attempt = Attempt.objects.create(profile=student, test=test, is_completed=True)
        answer = AttemptAnswer.objects.create(
            attempt=attempt, question=question, grouped_option=work, is_correct=False,
        )
        GroupOption.objects.filter(group=group).delete()
        answer.refresh_from_db()
        self.assertIsNone(answer.grouped_option_id)
        self.assertEqual(
            (answer.selection_snapshot['label'], answer.selection_snapshot['text'],
             answer.selection_snapshot['is_correct']),
            ('B', 'Work', False),
        )
        self.assertEqual(answer.chosen_option_text, 'B) Work')
        self.assertFalse(answer.is_correct)


class BattleAnswerTests(TestCase):
    def test_option_delete_keeps_battle_answers(self):
        subject = make_subject()
        question = make_question(subject)
        p1, _ = make_user('jangchi1')
        battle = Battle.objects.create(player1=p1.profile, subject=subject)
        battle_round = BattleRound.objects.create(battle=battle, question=question)
        choice = question.choices.first()
        BattlePlayerAnswer.objects.create(
            battle_round=battle_round, player=p1.profile, selected_choice=choice, is_correct=True,
        )
        choice.delete()
        answer = BattlePlayerAnswer.objects.get(battle_round=battle_round)
        self.assertIsNone(answer.selected_choice_id)
        self.assertTrue(answer.is_correct)
