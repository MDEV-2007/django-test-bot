from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from accounts.models import Profile
from panel.models import AuditLog
from premium.models import Payment, SubscriptionPlan

from .factories import make_user


class PanelScopesTests(TestCase):
    def setUp(self):
        self.admin, _ = make_user('sc_admin', role='superadmin')
        self.staff, self.staff_profile = make_user('sc_staff')
        self.student, self.student_profile = make_user('sc_student')
        plan = SubscriptionPlan.objects.create(plan_type='lessons', name='PRO', price=29900, duration_days=30)
        self.payment = Payment.objects.create(profile=self.student_profile, plan=plan, amount=29900, status='pending')
        self.client = APIClient()

    def _as(self, user, scopes=None):
        if scopes is not None:
            Profile.objects.filter(user=user).update(panel_scopes=scopes)
            user.refresh_from_db()
        self.client.force_authenticate(user)

    def test_staff_without_scopes_is_not_a_panel_user(self):
        self._as(self.student)
        self.assertEqual(self.client.get('/api/panel/mfa/status/').status_code, 403)
        self.assertEqual(self.client.get('/api/panel/subjects/').status_code, 403)

    def test_content_staff_reaches_content_only(self):
        self._as(self.staff, ['content'])
        self.assertEqual(self.client.get('/api/panel/mfa/status/').json()['scopes'], ['content'])
        self.assertEqual(self.client.get('/api/panel/subjects/').status_code, 200)
        for path in ('/api/panel/payments/', '/api/panel/users/', '/api/panel/settings/',
                     '/api/panel/audit-log/', '/api/panel/overview/'):
            self.assertEqual(self.client.get(path).status_code, 403, path)
        inbox = {i['key'] for i in self.client.get('/api/panel/inbox/').json()['items']}
        self.assertEqual(inbox, {'question_reports', 'explanation_drafts', 'topic_suggestions'})
        groups = {g['key'] for g in self.client.get('/api/panel/search/', {'q': 'sc_'}).json()['groups']}
        self.assertNotIn('users', groups)

    def test_finance_staff_sees_payments_but_cannot_approve(self):
        self._as(self.staff, ['finance'])
        self.assertEqual(self.client.get('/api/panel/payments/').status_code, 200)
        self.assertEqual(self.client.post(f'/api/panel/payments/{self.payment.id}/approve/').status_code, 403)
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, 'pending')

    def test_users_staff_cannot_impersonate_or_reset_password(self):
        self._as(self.staff, ['users'])
        self.assertEqual(self.client.get('/api/panel/users/').status_code, 200)
        sid = self.student.id
        self.assertEqual(self.client.post(f'/api/panel/users/{sid}/impersonate/').status_code, 403)
        self.assertEqual(self.client.post(f'/api/panel/users/{sid}/reset-password/').status_code, 403)
        self.assertEqual(self.client.post(f'/api/panel/users/{sid}/scopes/', {'scopes': ['finance']},
                                          format='json').status_code, 403)

    def test_superadmin_sets_scopes_with_audit(self):
        self._as(self.admin)
        url = f'/api/panel/users/{self.staff.id}/scopes/'
        self.assertEqual(self.client.post(url, {'scopes': ['nope']}, format='json').status_code, 400)
        res = self.client.post(url, {'scopes': ['content', 'exams']}, format='json')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()['scopes'], ['content', 'exams'])
        self.staff_profile.refresh_from_db()
        self.assertEqual(self.staff_profile.panel_scopes, ['content', 'exams'])
        self.assertTrue(AuditLog.objects.filter(model_name='PanelScopes', object_id=str(self.staff.id)).exists())

    @override_settings(ADMIN_MFA_REQUIRED=True)
    def test_staff_needs_mfa_like_superadmin(self):
        self._as(self.staff, ['content'])
        res = self.client.get('/api/panel/subjects/')
        self.assertEqual(res.status_code, 403)
        self.assertEqual(res.json()['code'], 'MFA_REQUIRED')
