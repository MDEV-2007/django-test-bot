from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Profile
from analytics.models import DailyActivity
from premium.models import Payment, SubscriptionPlan
from tests_app.models import Attempt

from .factories import make_question, make_test_set, make_user

URL = '/api/panel/overview/'


class PanelOverviewTests(TestCase):
    def setUp(self):
        cache.clear()
        self.admin, _ = make_user('ov_admin', role='superadmin')
        self.client = APIClient()

    def _get(self, days=7):
        self.client.force_authenticate(self.admin)
        return self.client.get(URL, {'days': days}).json()

    def test_requires_superadmin(self):
        self.assertEqual(self.client.get(URL).status_code, 401)
        student, _ = make_user('ov_student')
        self.client.force_authenticate(student)
        self.assertEqual(self.client.get(URL).status_code, 403)

    def test_current_period_against_previous(self):
        now = timezone.now()
        _, fresh = make_user('ov_fresh')                     # joined now, completed a test
        _, old = make_user('ov_old')                         # joined 10 days ago: previous 7-day period
        Profile.objects.filter(pk=old.pk).update(created_at=now - timedelta(days=10))
        make_user('ov_teacher', role='teacher')             # never counted

        test_set = make_test_set(questions=[make_question()])
        Attempt.objects.create(profile=fresh, test=test_set, is_completed=True, completed_at=now)
        DailyActivity.objects.all().delete()  # make_user records activity; keep only one active student
        DailyActivity.objects.create(profile=fresh, date=timezone.localdate())

        plan = SubscriptionPlan.objects.create(plan_type='lessons', name='PRO', price=29900, duration_days=30)
        Payment.objects.create(profile=fresh, plan=plan, amount=29900, status='approved', reviewed_at=now)
        Payment.objects.create(profile=fresh, plan=plan, amount=29900, status='pending')
        Payment.objects.create(profile=old, plan=plan, amount=0, status='approved', reviewed_at=now)

        data = self._get(7)
        cur, prev = data['current'], data['previous']
        self.assertEqual(cur['new_students'], 1)
        self.assertEqual(prev['new_students'], 1)
        self.assertEqual(cur['activated'], 1)
        self.assertEqual(cur['completed_attempts'], 1)
        self.assertEqual(cur['active_learners'], 1)
        self.assertEqual(cur['revenue'], 29900)   # pending and zero-amount payments excluded
        self.assertEqual(cur['payers'], 1)
        self.assertEqual(len(data['series']['dates']), 7)
        self.assertEqual(data['series']['active_learners'][-1], 1)
        self.assertEqual(sum(data['series']['completed_attempts']), 1)

    def test_unknown_days_falls_back_to_seven(self):
        self.assertEqual(self._get('abc')['days'], 7)
        cache.clear()
        self.assertEqual(self._get(30)['days'], 30)
