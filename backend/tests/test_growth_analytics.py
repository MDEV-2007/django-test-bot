"""Growth analytics: daily activity, client events whitelist, growth metrics, and the
parent invoice price coming from the plan catalogue instead of a hard-coded number."""
import io
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework_simplejwt.tokens import RefreshToken

from analytics.models import DailyActivity, ProductEvent
from analytics.tracking import record_activity
from premium.models import Payment, SubscriptionPlan
from tests.factories import make_user


def auth(client, user):
    client.defaults['HTTP_AUTHORIZATION'] = f'Bearer {RefreshToken.for_user(user).access_token}'


class ActivityTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user, self.profile = make_user('act_student')

    def test_activity_is_written_once_per_day(self):
        record_activity(self.profile)
        record_activity(self.profile)
        self.assertEqual(DailyActivity.objects.filter(profile=self.profile).count(), 1)

    def test_authenticated_requests_record_activity(self):
        auth(self.client, self.user)
        self.client.get('/api/analytics/predicted-score/')
        self.assertTrue(DailyActivity.objects.filter(profile=self.profile, date=timezone.localdate()).exists())


class EventApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user, self.profile = make_user('evt_student')
        auth(self.client, self.user)

    def _post(self, name, props=None):
        return self.client.post('/api/analytics/event/', {'name': name, 'props': props or {}},
                                content_type='application/json')

    def test_known_event_is_stored_with_whitelisted_props_only(self):
        self.assertEqual(self._post('paywall_view', {'feature': 'essay', 'evil': 'x' * 500}).status_code, 200)
        ev = ProductEvent.objects.get(profile=self.profile)
        self.assertEqual(ev.props, {'feature': 'essay'})

    def test_unknown_and_server_only_events_are_rejected(self):
        self.assertEqual(self._post('drop_table').status_code, 400)
        self.assertEqual(self._post('parent_invoice_sent').status_code, 400)

    def test_rate_limited(self):
        codes = [self._post('premium_view').status_code for _ in range(32)]
        self.assertIn(429, codes)
        self.assertEqual(ProductEvent.objects.count(), 30)

    def test_anonymous_cannot_post(self):
        self.client.defaults.pop('HTTP_AUTHORIZATION')
        self.assertEqual(self._post('premium_view').status_code, 401)


class GrowthMetricsTests(TestCase):
    def setUp(self):
        cache.clear()
        self.admin, _ = make_user('growth_admin', role='superadmin')
        self.plan = SubscriptionPlan.objects.create(name='PRO', plan_type='lessons', price=Decimal('25000'),
                                                    duration_days=30)

    def test_only_superadmin(self):
        student, _ = make_user('growth_student')
        auth(self.client, student)
        self.assertEqual(self.client.get('/api/analytics/growth/').status_code, 403)

    def test_metrics_count_students_and_retention(self):
        today = timezone.localdate()
        joined = today - timedelta(days=8)
        _, s1 = make_user('g1')
        _, s2 = make_user('g2')
        _, teacher = make_user('g_teacher', role='teacher')
        for p in (s1, s2):
            type(p).objects.filter(pk=p.pk).update(created_at=timezone.now() - timedelta(days=8))
        # make_user → ensure_profile_for_user bugungi faollikni o'zi yozadi; aniq holatdan boshlaymiz.
        DailyActivity.objects.all().delete()
        DailyActivity.objects.bulk_create([
            DailyActivity(profile=s1, date=joined),
            DailyActivity(profile=s1, date=joined + timedelta(days=1)),
            DailyActivity(profile=s1, date=joined + timedelta(days=7)),
            DailyActivity(profile=s2, date=joined),
            DailyActivity(profile=s1, date=today),
            DailyActivity(profile=teacher, date=today),  # o'qituvchi hisoblanmaydi
        ])
        ProductEvent.objects.create(profile=s1, name='paywall_view')
        ProductEvent.objects.create(profile=s1, name='paywall_view')
        Payment.objects.create(profile=s1, plan=self.plan, amount=Decimal('25000'), status='approved',
                               reviewed_at=timezone.now())

        auth(self.client, self.admin)
        data = self.client.get('/api/analytics/growth/').json()
        self.assertEqual(data['activity']['dau'], 1)
        self.assertEqual(data['activity']['mau'], 2)
        steps = {s['key']: s['users'] for s in data['monetization']['steps']}
        self.assertEqual(steps['paywall_view'], 1)
        self.assertEqual(steps['payment_approved'], 1)
        self.assertEqual(Decimal(data['monetization']['revenue']), Decimal('25000'))
        cohort = [c for c in data['retention'] if c['size']][0]
        self.assertEqual(cohort['size'], 2)
        self.assertEqual(cohort['d1'], 50.0)
        self.assertEqual(cohort['d7'], 50.0)


class ParentInvoicePriceTests(TestCase):
    def test_invoice_uses_catalogue_price(self):
        from core.models import ParentConnection
        from core.services import send_parent_vip_invoice

        SubscriptionPlan.objects.create(name='PRO', plan_type='lessons', price=Decimal('25000'), duration_days=30)
        _, profile = make_user('inv_student')
        ParentConnection.objects.create(student=profile, parent_chat_id='123', is_active=True)
        with patch('core.services.send_message', return_value={'ok': True}) as send:
            sent, _, text = send_parent_vip_invoice(profile)
        self.assertEqual(sent, 1)
        self.assertIn('25 000', text)
        self.assertNotIn('39', text)
        button = send.call_args.kwargs['reply_markup']['inline_keyboard'][0][0]['text']
        self.assertIn('25 000', button)
        self.assertNotIn('Payme', button)


class ParentCheckoutTests(TestCase):
    """The parent link must work without the student's login and only for the signed
    student/plan pair."""

    def setUp(self):
        from core.models import ParentConnection

        self.plan = SubscriptionPlan.objects.create(name='PRO', plan_type='lessons', price=Decimal('25000'),
                                                    duration_days=30)
        self.user, self.profile = make_user('pc_student')
        type(self.user).objects.filter(pk=self.user.pk).update(first_name='Ali', last_name='Valiyev')
        ParentConnection.objects.create(student=self.profile, parent_chat_id='555', is_active=True)

    def _link(self):
        from core.services import send_parent_vip_invoice
        with patch('core.services.send_message', return_value={'ok': True}):
            _, url, _ = send_parent_vip_invoice(self.profile)
        return url

    def _png(self):
        import io
        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image
        buf = io.BytesIO()
        Image.new('RGB', (20, 20), 'green').save(buf, 'PNG')
        return SimpleUploadedFile('chek.png', buf.getvalue(), content_type='image/png')

    def test_link_opens_without_login_and_creates_pending_payment(self):
        url = self._link()
        self.assertIn('/pay/', url)
        token = url.rsplit('/pay/', 1)[1]
        api = f'/api/premium/parent-checkout/{token}/'
        info = self.client.get(api).json()
        self.assertEqual(info['student_name'], 'Ali V.')
        self.assertEqual(info['plan']['price'], '25000.00')

        res = self.client.post(api, {'screenshot': self._png(), 'receipt_id': 'P00001'})
        self.assertEqual(res.status_code, 200)
        pay = Payment.objects.get(profile=self.profile)
        self.assertEqual((pay.status, pay.amount), ('pending', Decimal('25000')))

    def test_tampered_token_is_rejected(self):
        token = self._link().rsplit('/pay/', 1)[1]
        self.assertEqual(self.client.get(f'/api/premium/parent-checkout/{token}x/').status_code, 404)

    def test_open_payments_are_capped(self):
        token = self._link().rsplit('/pay/', 1)[1]
        api = f'/api/premium/parent-checkout/{token}/'
        codes = [self.client.post(api, {'screenshot': self._png(), 'receipt_id': f'P0000{i}'}).status_code
                 for i in range(4)]
        self.assertEqual(codes, [200, 200, 200, 429])


class BackfillTests(TestCase):
    def test_backfill_rebuilds_history_from_attempts(self):
        from django.core.management import call_command
        from tests.factories import make_attempt, make_question, make_test_set

        _, profile = make_user('bf_student')
        q = make_question()
        attempt = make_attempt(profile, make_test_set(questions=[q]), [q])
        old = timezone.now() - timedelta(days=10)
        type(attempt).objects.filter(pk=attempt.pk).update(started_at=old)
        DailyActivity.objects.all().delete()
        call_command('backfill_daily_activity', stdout=io.StringIO())
        self.assertTrue(DailyActivity.objects.filter(profile=profile, date=timezone.localtime(old).date()).exists())


class ActivationFunnelTests(TestCase):
    def test_counts_new_students_per_step_and_day2_return(self):
        from analytics.growth import activation_funnel
        from analytics.models import DailyActivity
        from tests.factories import make_attempt, make_question, make_subject, make_test_set

        now = timezone.now()
        joined = timezone.localdate() - timedelta(days=3)
        subject = make_subject()
        questions = [make_question(subject=subject, body=f'q{i}') for i in range(2)]
        test_set = make_test_set(subject=subject, questions=questions)

        a, pa = make_user('act_a', has_seen_onboarding=True)
        b, pb = make_user('act_b')
        make_user('act_teacher', role='teacher')
        for p in (pa, pb):
            type(p).objects.filter(pk=p.pk).update(created_at=now - timedelta(days=3))
        for _ in range(3):
            attempt = make_attempt(pa, test_set, questions)
            attempt.is_completed = True
            attempt.save(update_fields=['is_completed'])
        DailyActivity.objects.create(profile=pa, date=joined + timedelta(days=1))

        data = activation_funnel(now)
        steps = {s['key']: s['users'] for s in data['steps']}
        self.assertEqual(steps, {'signup': 2, 'onboarding': 1, 'first_test': 1, 'loop_started': 0,
                                 'three_tests': 1})
        self.assertEqual(data['day2_return'], {'eligible': 2, 'returned': 1})
