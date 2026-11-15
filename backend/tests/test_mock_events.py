"""Phase 2: Respublika Mock tadbirlari — tashkilotchi, refund, sovrin, hisob-kitob, hisobot."""
from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone
from rest_framework_simplejwt.tokens import RefreshToken

from mockevents import services
from mockevents.models import EventLedgerEntry, EventRefund, MockOrganizer
from panel.models import FeatureFlag
from premium.models import Payment, SubscriptionPlan
from tests.factories import make_question, make_subject, make_test_set, make_user
from tests_app.models import MockRegistration


def _live_mock(title='Respublika', past=True):
    subject = make_subject()
    t = make_test_set(subject=subject, questions=[make_question(subject=subject, body=title)], title=title)
    t.is_premium = True
    t.is_live_mock = True
    t.price = Decimal('25000')
    t.scheduled_at = timezone.now() - timedelta(days=1) if past else timezone.now() + timedelta(days=1)
    t.save()
    return t


def _auth(client, user):
    client.defaults['HTTP_AUTHORIZATION'] = f'Bearer {RefreshToken.for_user(user).access_token}'


class MockEventTests(TestCase):
    def setUp(self):
        self.admin, self.admin_profile = make_user('boss', role='superadmin')
        self.org_user, _ = make_user('orguser')
        self.org = MockOrganizer.objects.create(name='Markaz', owner=self.org_user, status='approved',
                                                default_share_percent=Decimal('15'))
        self.plan = SubscriptionPlan.objects.create(plan_type='mock_test', name='Mock', price=9000, duration_days=0)
        self.test = _live_mock()
        self.event = services.event_for_test(self.test)
        self.event.organizer = self.org
        self.event.save()

    def _paid_student(self, name, amount='25000'):
        user, profile = make_user(name)
        MockRegistration.objects.create(profile=profile, test=self.test, full_name=name, phone='998901234567',
                                        status='PENDING_PAYMENT')
        p = Payment.objects.create(profile=profile, plan=self.plan, test=self.test, amount=amount,
                                   status='approved', reviewed_by=self.admin)
        p.apply_to_profile()
        p.apply_to_profile()  # takroriy approve
        return profile, p

    def test_entry_revenue_is_recorded_once(self):
        self._paid_student('s1')
        self.assertEqual(EventLedgerEntry.objects.filter(kind='entry_revenue').count(), 1)
        self.assertEqual(MockRegistration.objects.get().status, 'CONFIRMED')

    def test_cancel_creates_refunds_once_and_blocks_registration(self):
        self._paid_student('s1')
        self._paid_student('s2')
        services.cancel_event(self.event, self.admin, 'Texnik nosozlik')
        services.cancel_event(self.event, self.admin, 'Texnik nosozlik')
        self.assertEqual(EventRefund.objects.count(), 2)
        self.assertFalse(MockRegistration.objects.filter(status='CONFIRMED').exists())
        refund = EventRefund.objects.first()
        services.mark_refund_paid(refund, self.admin)
        services.mark_refund_paid(refund, self.admin)
        self.assertEqual(EventLedgerEntry.objects.filter(kind='refund').count(), 1)
        user, _ = make_user('late')
        _auth(self.client, user)
        self.test.is_published = True
        self.test.save()
        r = self.client.post(f'/api/tests/{self.test.id}/register/', {'full_name': 'Late Kid', 'phone': '998901112233'})
        self.assertEqual(r.status_code, 410)

    def test_prize_paid_goes_to_ledger_once(self):
        profile, _ = self._paid_student('s1')
        reg = MockRegistration.objects.get(profile=profile)
        reg.prize_status, reg.prize_amount = 'PAID', Decimal('1000000')
        reg.save()
        reg.save()
        self.assertEqual(EventLedgerEntry.objects.filter(kind='prize_payout').count(), 1)

    def test_settlement_requires_share_approval_and_is_correct(self):
        for i in range(4):
            self._paid_student(f's{i}')  # 100 000
        services.add_expense(self.event, 'payment_fee', Decimal('2000'), self.admin)
        with self.assertRaises(services.EventError):
            services.build_settlement(self.event, self.admin)
        services.approve_share(self.event, self.admin)
        s = services.build_settlement(self.event, self.admin)
        self.assertEqual(s.share_base, Decimal('98000'))
        self.assertEqual(s.organizer_amount, Decimal('14700.00'))
        self.assertEqual(s.platform_amount, Decimal('83300.00'))
        with self.assertRaises(services.EventError):
            services.mark_settlement_paid(s, self.admin, 'PP-1')  # tasdiqlanmagan
        services.approve_settlement(s, self.admin)
        services.mark_settlement_paid(s, self.admin, 'PP-1')
        services.mark_settlement_paid(s, self.admin, 'PP-1')
        self.assertEqual(EventLedgerEntry.objects.filter(kind='organizer_settlement').count(), 1)
        report = services.event_report(self.event)
        self.assertEqual(Decimal(report['gross_revenue']), Decimal('100000'))
        self.assertEqual(Decimal(report['net_result']), Decimal('100000') - Decimal('2000') - Decimal('14700'))

    def test_settlement_blocked_before_event_ends(self):
        future = _live_mock('Kelajak', past=False)
        ev = services.event_for_test(future)
        ev.organizer = self.org
        ev.save()
        services.approve_share(ev, self.admin)
        with self.assertRaises(services.EventError):
            services.build_settlement(ev, self.admin)

    def test_organizer_sees_only_own_events_and_flag_gates(self):
        other_org = MockOrganizer.objects.create(name='Boshqa', owner=make_user('o2')[0], status='approved')
        other_ev = services.event_for_test(_live_mock('Begona'))
        other_ev.organizer = other_org
        other_ev.save()
        _auth(self.client, self.org_user)
        self.assertEqual(self.client.get('/api/mock-events/organizer/events/').status_code, 403)  # flag o'chiq
        FeatureFlag.get_all_cached()
        FeatureFlag.objects.filter(key='organizer_platform_enabled').update(is_enabled=True)
        data = self.client.get('/api/mock-events/organizer/events/').json()
        self.assertEqual([e['id'] for e in data['events']], [self.event.pk])
        self.assertEqual(self.client.get(f'/api/mock-events/organizer/events/{other_ev.pk}/report/').status_code, 404)
        self.assertEqual(self.client.get(f'/api/mock-events/organizer/events/{self.event.pk}/report/').status_code, 200)

    def test_admin_endpoints_reject_non_admin(self):
        _auth(self.client, self.org_user)
        self.assertEqual(self.client.get('/api/mock-events/').status_code, 403)
        self.assertEqual(self.client.post(f'/api/mock-events/{self.event.pk}/cancel/', {'reason': 'x'}).status_code, 403)
