"""bizness.md 12.3: referral bonusi faqat taklif qilingan o'quvchi birinchi testini tugatganda."""
from types import SimpleNamespace

from django.test import TestCase

from accounts.referrals import REFERRAL_BONUS_COINS, apply_referral, ensure_referral_code
from accounts.models import ReferralBonus
from classroom.services import has_class_access

from .factories import make_question, make_subject, make_test_set, make_user


class ReferralBonusTests(TestCase):
    def setUp(self):
        self.ref_user, self.referrer = make_user('taklifchi')
        self.new_user, self.new = make_user('yangi')
        subject = make_subject()
        self.test = make_test_set(subject=subject, questions=[make_question(subject=subject)])

    def _coins(self, p):
        p.refresh_from_db()
        return p.coins

    def test_no_coins_at_signup_only_after_first_completed_test(self):
        r0, n0 = self._coins(self.referrer), self._coins(self.new)
        self.assertEqual(apply_referral(self.new, ensure_referral_code(self.referrer)), self.referrer)
        self.assertEqual((self._coins(self.referrer), self._coins(self.new)), (r0, n0))
        self.assertFalse(ReferralBonus.objects.exists())

        from tests_app.models import Attempt
        a = Attempt.objects.create(profile=self.new, test=self.test)
        self.assertFalse(ReferralBonus.objects.exists())  # tugallanmagan
        a.is_completed = True
        a.save()
        a.save()  # takroriy saqlash
        Attempt.objects.create(profile=self.new, test=self.test, is_completed=True)  # ikkinchi test
        self.assertEqual(ReferralBonus.objects.count(), 1)
        self.assertEqual(self._coins(self.new), n0 + REFERRAL_BONUS_COINS)
        self.assertEqual(self._coins(self.referrer), r0 + REFERRAL_BONUS_COINS)

    def test_unreferred_user_gets_nothing(self):
        from tests_app.models import Attempt
        n0 = self._coins(self.new)
        Attempt.objects.create(profile=self.new, test=self.test, is_completed=True)
        self.assertEqual(self._coins(self.new), n0)


class ClassMockAccessTests(TestCase):
    def test_pro_does_not_open_teacher_class_mock(self):
        from datetime import timedelta
        from django.utils import timezone
        _, student = make_user('pro_oquvchi', is_premium=True, premium_expires_at=timezone.now() + timedelta(days=20))
        self.assertTrue(student.is_vip_active)
        mock = SimpleNamespace(is_free_preview=False, teacher_id=999)
        self.assertFalse(has_class_access(student, mock))
        _, admin = make_user('boss', role='superadmin')
        self.assertTrue(has_class_access(admin, mock))
