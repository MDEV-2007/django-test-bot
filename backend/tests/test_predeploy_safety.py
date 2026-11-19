"""Production pre-deployment audit (2026-11-19): regressions for the confirmed risks.

- Risk A: a question played only in battles was deleted together with its battle rounds
  and battle answers (BattleRound.question CASCADE).
- Risk B: re-importing or admin-archiving a test that an active MockEvent uses made
  registration and starting return 404 for students.
- Risk C: result pages showed the CURRENT answer key for an answer graded against an
  earlier key.
- Backfill: answer-snapshot backfill works per option, supports --dry-run / --limit,
  resumes safely and never changes grades or selections.
- eduexport: every page served leaves an access log line without secrets.
"""
import json
import tempfile
from pathlib import Path
from unittest import mock

from django.contrib import admin
from django.contrib.auth.models import User
from django.contrib.messages.storage.fallback import FallbackStorage
from django.contrib.sessions.middleware import SessionMiddleware
from django.core.management import call_command
from django.db import transaction
from django.db.models import RestrictedError
from django.test import RequestFactory, TestCase
from rest_framework_simplejwt.tokens import RefreshToken

from battles.models import Battle, BattlePlayerAnswer, BattleRound
from mockevents.models import MockEvent
from tests_app.importing import ActiveMockError, retire_testset
from tests_app.models import (
    AnswerOption, Attempt, AttemptAnswer, GroupOption, Question, QuestionGroup, Subject, TestSet,
)
from tests_app.services.review import describe_answer
from tests_app.versioning import refresh_question_version

from .factories import make_question, make_subject, make_test_set, make_user
from .test_eduexport import ENABLED, signed_get


def _battle_on(question, username):
    user, profile = make_user(username)
    battle = Battle.objects.create(player1=profile, subject=question.subject)
    battle_round = BattleRound.objects.create(battle=battle, question=question)
    BattlePlayerAnswer.objects.create(
        battle_round=battle_round, player=profile, selected_choice=question.choices.first(),
        is_correct=True,
    )
    return battle, battle_round


class BattleHistoryTests(TestCase):
    """Risk A."""

    def setUp(self):
        teacher = User.objects.create_user(username='ustoz_a', password='pw-1234-teacher')
        teacher.profile.role = 'teacher'
        teacher.profile.save()
        self.client.defaults['HTTP_AUTHORIZATION'] = f'Bearer {RefreshToken.for_user(teacher).access_token}'
        subject = make_subject()
        created = self.client.post('/api/teacher/tests/create/', {
            'title': 'Battle testi', 'subject': subject.id, 'category': 'history',
            'duration_minutes': 10, 'description': '',
        }, content_type='application/json')
        self.test = TestSet.objects.get(pk=created.json()['id'])
        added = self.client.post(f'/api/teacher/tests/{self.test.id}/questions/add/', {
            'question_type': 'single_choice', 'body': 'Battle savoli?', 'difficulty': 'medium',
            'points': 1, 'explanation': '', 'image_position': 'after_body',
            'type_data': json.dumps({'options': [{'text': 'a'}, {'text': 'b'}], 'correct_index': 0}),
        })
        self.question = Question.objects.get(pk=added.json()['id'])

    def test_teacher_delete_archives_a_question_played_only_in_battles(self):
        _, battle_round = _battle_on(self.question, 'jangchi_a')
        response = self.client.post(f'/api/teacher/tests/{self.test.id}/questions/{self.question.id}/delete/')
        self.assertEqual(response.status_code, 200, response.content)
        self.question.refresh_from_db()
        self.assertTrue(self.question.is_archived)
        self.assertTrue(BattleRound.objects.filter(pk=battle_round.pk).exists())
        self.assertEqual(BattlePlayerAnswer.objects.filter(battle_round=battle_round).count(), 1)

    def test_direct_delete_of_a_battle_question_is_refused(self):
        _battle_on(self.question, 'jangchi_b')
        with self.assertRaises(RestrictedError), transaction.atomic():
            self.question.delete()

    def test_deleting_a_battle_still_removes_its_rounds(self):
        battle, battle_round = _battle_on(self.question, 'jangchi_c')
        battle.delete()
        self.assertFalse(BattleRound.objects.filter(pk=battle_round.pk).exists())
        self.assertTrue(Question.objects.filter(pk=self.question.pk).exists())

    def test_reimport_keeps_a_battle_question(self):
        _battle_on(self.question, 'jangchi_d')
        retire_testset('Battle testi')  # no attempts: test replaced, orphan questions deleted
        self.assertFalse(TestSet.objects.filter(pk=self.test.pk).exists())
        self.assertTrue(Question.objects.filter(pk=self.question.pk).exists())


class ActiveMockTests(TestCase):
    """Risk B."""

    def setUp(self):
        self.subject = make_subject()
        self.question = make_question(self.subject)
        self.test = make_test_set(self.subject, [self.question], title='Respublika Mock')
        self.event = MockEvent.objects.create(test=self.test)

    def _with_attempt(self):
        _, student = make_user('mock_talaba')
        Attempt.objects.create(profile=student, test=self.test, is_completed=True)

    def test_reimport_of_an_active_mock_test_is_refused(self):
        for attempts in (False, True):
            if attempts:
                self._with_attempt()
            with self.assertRaises(ActiveMockError):
                retire_testset('Respublika Mock')
            self.test.refresh_from_db()
            self.assertFalse(self.test.is_archived)

    def test_archiving_breaks_the_mock_lobby_so_it_is_refused(self):
        user, _ = make_user('mock_oquvchi')
        headers = {'HTTP_AUTHORIZATION': f'Bearer {RefreshToken.for_user(user).access_token}'}
        lobby = f'/api/tests/{self.test.id}/lobby/'
        self.assertEqual(self.client.get(lobby, **headers).status_code, 200)
        with self.assertRaises(ActiveMockError):
            retire_testset('Respublika Mock')
        self.assertEqual(self.client.get(lobby, **headers).status_code, 200)  # still served
        self._with_attempt()
        retire_testset('Respublika Mock', allow_active_mock=True)  # the old behaviour
        self.assertEqual(self.client.get(lobby, **headers).status_code, 404)  # the bug (Risk B)

    def test_explicit_override_and_cancelled_events(self):
        self._with_attempt()
        self.assertEqual(retire_testset('Respublika Mock', allow_active_mock=True), self.test)
        other = make_test_set(self.subject, [make_question(self.subject, body='b?')], title='Bekor')
        MockEvent.objects.create(test=other, status='cancelled')
        _, s2 = make_user('mock_t2')
        Attempt.objects.create(profile=s2, test=other, is_completed=True)
        self.assertEqual(retire_testset('Bekor'), other)  # cancelled event: allowed

    def test_admin_does_not_archive_an_active_mock_test(self):
        self._with_attempt()
        admin_user, _ = make_user('bosh_admin_b', role='superadmin')
        admin_user.is_staff = admin_user.is_superuser = True
        admin_user.save()
        request = RequestFactory().post('/admin/')
        request.user = admin_user
        SessionMiddleware(lambda r: None).process_request(request)
        request._messages = FallbackStorage(request)
        admin.site._registry[TestSet].delete_model(request, self.test)
        self.test.refresh_from_db()
        self.assertFalse(self.test.is_archived)
        self.assertIn('active mock', ' '.join(str(m) for m in request._messages))

    def test_cefr_reimport_of_an_active_mock_is_refused(self):
        Subject.objects.get_or_create(name='Ingliz tili', defaults={'slug': 'ingliz-tili'})
        self.test.title = 'CEFR Mock 1'
        self.test.save(update_fields=['title'])
        data = {'title': 'CEFR Mock 1', 'subject': 'Ingliz tili', 'duration_minutes': 60, 'sections': [{
            'skill': 'reading', 'part': 1, 'title': 'P1', 'instruction': 'Choose.',
            'questions': [{'number': 1, 'type': 'single_choice', 'body': 'Why?',
                           'choices': {'A': 'x', 'B': 'y'}, 'answer': 'A'}],
        }]}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'mock.json'
            path.write_text(json.dumps(data), encoding='utf-8')
            with self.assertRaises(ActiveMockError):
                call_command('import_cefr_json', str(path), verbosity=0)
        self.test.refresh_from_db()
        self.assertFalse(self.test.is_archived)
        self.assertEqual(list(self.test.questions.all()), [self.question])


class HistoricalKeyTests(TestCase):
    """Risk C."""

    def test_review_shows_the_key_the_answer_was_graded_against(self):
        subject = make_subject()
        question = make_question(subject, correct='Toshkent', wrong='Samarqand')
        test = make_test_set(subject, [question])
        refresh_question_version(question)
        _, student = make_user('tarix_c')
        attempt = Attempt.objects.create(profile=student, test=test, is_completed=True)
        old = AttemptAnswer.objects.create(
            attempt=attempt, question=question,
            selected_choice=question.choices.get(text='Toshkent'), is_correct=True,
        )
        for choice in question.choices.all():  # the key is changed after grading
            choice.is_correct = choice.text == 'Samarqand'
            choice.save(update_fields=['is_correct'])
        refresh_question_version(question)
        old.refresh_from_db()
        self.assertEqual(describe_answer(old)['correct_answer'], 'Toshkent')
        _, s2 = make_user('tarix_c2')
        new = AttemptAnswer.objects.create(
            attempt=Attempt.objects.create(profile=s2, test=test, is_completed=True),
            question=question, selected_choice=question.choices.get(text='Samarqand'), is_correct=True,
        )
        self.assertEqual(describe_answer(new)['correct_answer'], 'Samarqand')


class SnapshotBackfillTests(TestCase):
    def setUp(self):
        subject = make_subject()
        self.questions = [make_question(subject, body=f'b{i}') for i in range(3)]
        test = make_test_set(subject, self.questions)
        self.answers = []
        for s in range(4):
            _, student = make_user(f'bf_{s}')
            attempt = Attempt.objects.create(profile=student, test=test, is_completed=True)
            for q in self.questions:
                self.answers.append(AttemptAnswer.objects.create(
                    attempt=attempt, question=q, selected_choice=q.choices.order_by('id')[s % 2],
                    is_correct=(s % 2 == 0)))
        group = QuestionGroup.objects.create(test_set=test, instruction='g')
        rest = GroupOption.objects.create(group=group, label='A', text='Rest', order=0)
        work = GroupOption.objects.create(group=group, label='B', text='Work', order=1)
        gq = Question.objects.create(body='g1', subject=subject, question_type='grouped_item',
                                     group=group, correct_group_option=rest)
        self.answers.append(AttemptAnswer.objects.create(
            attempt=attempt, question=gq, grouped_option=work, is_correct=False))
        AttemptAnswer.objects.update(selection_snapshot=None)  # answers saved before M4
        self.core = self._core()

    @staticmethod
    def _core():
        return list(AttemptAnswer.objects.order_by('pk').values_list(
            'pk', 'selected_choice_id', 'grouped_option_id', 'is_correct', 'question_id'))

    def _missing(self):
        return AttemptAnswer.objects.filter(selection_snapshot__isnull=True).count()

    def test_dry_run_limit_resume_and_idempotency(self):
        call_command('backfill_answer_snapshots', dry_run=True, verbosity=0)
        self.assertEqual(self._missing(), 13)
        call_command('backfill_answer_snapshots', limit=1, verbosity=0)
        self.assertEqual(self._missing(), 13 - 2)  # first option: chosen by 2 students
        call_command('backfill_answer_snapshots', batch=1, verbosity=0)  # resume, tiny UPDATEs
        self.assertEqual(self._missing(), 0)
        first = list(AttemptAnswer.objects.order_by('pk').values_list('selection_snapshot', flat=True))
        call_command('backfill_answer_snapshots', verbosity=0)
        again = list(AttemptAnswer.objects.order_by('pk').values_list('selection_snapshot', flat=True))
        self.assertEqual(first, again)
        self.assertEqual(self._core(), self.core)
        grouped = AttemptAnswer.objects.get(grouped_option__isnull=False)
        self.assertEqual((grouped.selection_snapshot['label'], grouped.selection_snapshot['is_correct']),
                         ('B', False))
        for answer in AttemptAnswer.objects.filter(selected_choice__isnull=False):
            self.assertEqual(answer.selection_snapshot['option_id'], answer.selected_choice_id)
            self.assertEqual(answer.selection_snapshot['taken'], 'backfill')

    def test_question_backfill_dry_run_and_limit(self):
        Question.objects.update(content_hash='')
        call_command('backfill_question_versions', dry_run=True, verbosity=0)
        self.assertEqual(Question.objects.filter(content_hash='').count(), 4)
        call_command('backfill_question_versions', limit=2, verbosity=0)
        self.assertEqual(Question.objects.filter(content_hash='').count(), 2)
        call_command('backfill_question_versions', verbosity=0)
        self.assertEqual(Question.objects.filter(content_hash='').count(), 0)


@ENABLED
class ExportAccessLogTests(TestCase):
    def test_page_served_is_logged_without_secrets(self):
        with self.assertLogs('eduexport.views', level='INFO') as logs:
            response = signed_get(self.client, 'labels')
        self.assertEqual(response.status_code, 200)
        record = next(r for r in logs.records if r.getMessage() == 'eduexport: page served')
        self.assertEqual((record.dataset, record.mode), ('labels', 'snapshot'))
        self.assertTrue(record.key_id)
        from django.conf import settings
        for secret in settings.EDUEXPORT_KEYS.values():
            self.assertNotIn(secret, json.dumps(record.__dict__, default=str))


class BackupDownloadMfaTests(TestCase):
    """Final pre-desktop audit P1: the backup download skipped the panel MFA check
    (AllowAny + manual role check), so a stolen superadmin JWT could download a full dump."""

    def setUp(self):
        import os
        from django.conf import settings

        self.dir = os.path.join(settings.BASE_DIR, 'media', 'backups')
        os.makedirs(self.dir, exist_ok=True)
        self.name = 'predeploy_test_dump.json'
        self.path = os.path.join(self.dir, self.name)
        with open(self.path, 'w', encoding='utf-8') as fh:
            fh.write('{}')
        self.admin_user, _ = make_user('bosh_admin_mfa', role='superadmin')
        self.url = f'/api/panel/system/backups/download/{self.name}/'

    def tearDown(self):
        import os
        os.remove(self.path)

    def _get(self, user):
        token = RefreshToken.for_user(user).access_token
        return self.client.get(self.url, HTTP_AUTHORIZATION=f'Bearer {token}')

    def test_superadmin_without_mfa_is_refused(self):
        from django.test import override_settings
        with override_settings(ADMIN_MFA_REQUIRED=True):
            response = self._get(self.admin_user)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json().get('code'), 'MFA_REQUIRED')

    def test_superadmin_with_mfa_downloads(self):
        from django.test import override_settings
        from django.utils import timezone
        from accounts.models import AdminMFADevice
        AdminMFADevice.objects.create(user=self.admin_user, secret='test-only', is_confirmed=True,
                                      last_verified_at=timezone.now())
        with override_settings(ADMIN_MFA_REQUIRED=True):
            response = self._get(self.admin_user)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b''.join(response.streaming_content), b'{}')

    def test_students_and_anonymous_are_refused(self):
        student, _ = make_user('oddiy_talaba')
        self.assertEqual(self._get(student).status_code, 403)
        self.assertIn(self.client.get(self.url).status_code, (401, 403))
