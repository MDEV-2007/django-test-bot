"""Xatolar ustida ishlash: xato javob dastaga tushadi, to'g'ri takror uni "o'zlashtirilgan"
qiladi va to'g'ri javob mijozga oldindan hech qachon oshkor qilinmaydi.

Django shablonlari olib tashlangach, bu oqim faqat API orqali ketadi
(`/api/tests/...`), shuning uchun testlar ham API kontraktini tekshiradi.
"""
from django.test import TestCase
from rest_framework.test import APIClient

from tests_app.models import RevisionItem

from .factories import (make_attempt, make_question, make_subject, make_test_set, make_user)


class RevisionDeckTests(TestCase):
    def setUp(self):
        self.user, self.profile = make_user()
        self.subject = make_subject()
        self.questions = [make_question(subject=self.subject, body=f"Savol {i}") for i in range(3)]
        self.test_set = make_test_set(subject=self.subject, questions=self.questions)
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def _finish_attempt(self, answer_correctly):
        attempt = make_attempt(self.profile, self.test_set, self.questions)
        for answer in attempt.answers.select_related('question'):
            option = answer.question.choices.filter(is_correct=answer_correctly).first()
            self.client.post(f'/api/tests/attempts/{attempt.id}/answer/', {
                'question_id': answer.question_id, 'q_idx': 1, 'choice_id': option.id,
            }, format='json')
        self.client.post(f'/api/tests/attempts/{attempt.id}/finish/')
        return attempt

    def test_wrong_answers_are_added_to_the_deck(self):
        self._finish_attempt(answer_correctly=False)

        self.assertEqual(
            RevisionItem.objects.filter(profile=self.profile, mastered=False).count(),
            len(self.questions),
        )

    def test_correct_answers_do_not_enter_the_deck(self):
        self._finish_attempt(answer_correctly=True)

        self.assertEqual(RevisionItem.objects.filter(profile=self.profile).count(), 0)

    def test_correct_retry_schedules_the_item_and_removes_it_from_todays_deck(self):
        self._finish_attempt(answer_correctly=False)
        item = RevisionItem.objects.filter(profile=self.profile, mastered=False).first()
        correct = item.question.choices.get(is_correct=True)

        response = self.client.post(f'/api/tests/revision/{item.id}/check/',
                                    {'choice_id': correct.id}, format='json')
        item.refresh_from_db()

        self.assertTrue(response.json()['correct'])
        # Takrorlash jadvali: 1-quti, ertaga yana chiqadi; o'zlashtirish uchun 4 marta kerak.
        self.assertFalse(item.mastered)
        self.assertEqual(item.box, 1)
        self.assertIsNotNone(response.json()['next_due_at'])
        deck_ids = [c['item_id'] for c in self.client.get('/api/tests/revision/').json()['deck']]
        self.assertNotIn(item.id, deck_ids)

    def test_wrong_retry_keeps_the_item_in_the_deck(self):
        self._finish_attempt(answer_correctly=False)
        item = RevisionItem.objects.filter(profile=self.profile, mastered=False).first()
        wrong = item.question.choices.filter(is_correct=False).first()

        response = self.client.post(f'/api/tests/revision/{item.id}/check/',
                                    {'choice_id': wrong.id}, format='json')
        item.refresh_from_db()

        self.assertFalse(response.json()['correct'])
        self.assertFalse(item.mastered)

    def test_deck_payload_does_not_leak_which_choice_is_correct(self):
        self._finish_attempt(answer_correctly=False)

        deck = self.client.get('/api/tests/revision/').json()['deck']

        self.assertTrue(deck, 'deck should not be empty')
        for card in deck:
            for choice in card['choices']:
                self.assertNotIn('is_correct', choice)

    def test_cannot_grade_another_users_revision_item(self):
        self._finish_attempt(answer_correctly=False)
        item = RevisionItem.objects.filter(profile=self.profile).first()

        other_user, _ = make_user(username='intruder')
        other = APIClient()
        other.force_authenticate(user=other_user)
        response = other.post(f'/api/tests/revision/{item.id}/check/',
                              {'choice_id': 1}, format='json')

        self.assertEqual(response.status_code, 404)

    def test_master_action_blocked_on_inline_questions_but_allowed_on_non_inline(self):
        self._finish_attempt(answer_correctly=False)
        item = RevisionItem.objects.filter(profile=self.profile, mastered=False).first()
        res = self.client.post(f'/api/tests/revision/{item.id}/check/', {'action': 'master'}, format='json')
        self.assertEqual(res.status_code, 400)
        item.refresh_from_db()
        self.assertFalse(item.mastered)

        item.question.question_type = 'open_written'
        item.question.save(update_fields=['question_type'])
        res_ok = self.client.post(f'/api/tests/revision/{item.id}/check/', {'action': 'master'}, format='json')
        self.assertEqual(res_ok.status_code, 200)
        item.refresh_from_db()
        self.assertFalse(item.mastered)  # bir takrorlash — keyingi quti, hali o'zlashtirilmagan
        self.assertEqual(item.box, 1)


class RevisionScheduleTests(TestCase):
    """Leitner jadvali: to'g'ri — keyingi quti (1/3/7 kun), xato — 0-quti va darhol."""

    def test_schedule_progresses_to_mastery_and_resets_on_a_mistake(self):
        from datetime import timedelta
        from django.utils import timezone
        from tests_app.revision import BOX_DAYS, MASTER_BOX, promote, reset_fields

        class Item:
            box, mastered, due_at, last_reviewed_at = 0, False, None, None

        item, now = Item(), timezone.now()
        for box in range(1, MASTER_BOX):
            promote(item, now)
            self.assertEqual((item.box, item.mastered), (box, False))
            self.assertEqual(item.due_at, now + timedelta(days=BOX_DAYS[box]))
        promote(item, now)
        self.assertTrue(item.mastered)
        self.assertIsNone(item.due_at)
        self.assertEqual(reset_fields(), {'box': 0, 'due_at': None, 'mastered': False})


class RevisionExplanationAiFlagTests(RevisionDeckTests):
    """Students must see when a revision explanation is unverified AI text."""

    def _check_wrong(self):
        self._finish_attempt(answer_correctly=False)
        item = RevisionItem.objects.filter(profile=self.profile, mastered=False).first()
        wrong = item.question.choices.get(is_correct=False)
        return item, self.client.post(f'/api/tests/revision/{item.id}/check/', {'choice_id': wrong.id},
                                      format='json').json()

    def test_pending_ai_draft_is_flagged(self):
        from tests_app.models import Question
        Question.objects.update(explanation='', explanation_draft='AI qoralama', explanation_draft_status='pending')
        _, data = self._check_wrong()
        self.assertEqual((data['explanation'], data['explanation_is_ai']), ('AI qoralama', True))

    def test_verified_explanation_is_not_flagged(self):
        from tests_app.models import Question
        Question.objects.update(explanation="O'qituvchi izohi")
        _, data = self._check_wrong()
        self.assertFalse(data['explanation_is_ai'])
