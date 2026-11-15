"""bizness.md 14.2: o'quvchi o'z akkauntini o'chiradi — anonimlashtirish, pul tarixi qoladi."""
from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient

from premium.models import Payment, SubscriptionPlan

from .factories import make_user


class AccountDeletionTests(TestCase):
    def setUp(self):
        self.user, self.profile = make_user('o_chiruvchi', telegram_username='tg_name', region='Toshkent')
        self.user.first_name, self.user.email = 'Ali', 'ali@example.com'
        self.user.save()
        plan = SubscriptionPlan.objects.create(plan_type='lessons', name='PRO', price=29900, duration_days=30)
        self.payment = Payment.objects.create(profile=self.profile, plan=plan, amount=29900, status='approved')
        self.c = APIClient()
        self.c.force_authenticate(self.user)

    def test_requires_confirm_word_and_password(self):
        url = '/api/auth/delete-account/'
        self.assertEqual(self.c.post(url, {'password': 'pw-for-tests-1234', 'confirm': 'ha'}, format='json').status_code, 400)
        self.assertEqual(self.c.post(url, {'password': 'xato', 'confirm': "O'CHIRISH"}, format='json').status_code, 400)
        self.assertTrue(User.objects.get(pk=self.user.pk).is_active)

    def test_anonymizes_and_keeps_payments(self):
        r = self.c.post('/api/auth/delete-account/', {'password': 'pw-for-tests-1234', 'confirm': "oʻchirish"}, format='json')
        self.assertEqual(r.status_code, 200, r.content)
        u = User.objects.get(pk=self.user.pk)
        self.assertEqual((u.username, u.first_name, u.email, u.is_active), (f'deleted_{u.pk}', '', '', False))
        self.assertFalse(u.has_usable_password())
        self.profile.refresh_from_db()
        self.assertEqual((self.profile.telegram_username, self.profile.region), ('', ''))
        self.assertTrue(Payment.objects.filter(pk=self.payment.pk).exists())

    def test_admin_cannot_self_delete(self):
        admin, _ = make_user('boss', role='superadmin')
        c = APIClient()
        c.force_authenticate(admin)
        r = c.post('/api/auth/delete-account/', {'password': 'pw-for-tests-1234', 'confirm': "O'CHIRISH"}, format='json')
        self.assertEqual(r.status_code, 400)
