"""bizness.md 8.14: advertiser jamoasi — egasi / menejer / kuzatuvchi huquqlari serverda."""
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone

from b2b_ads.models import AdTeamMember, EduCenterCampaign, StudentLeadSubmission

from .factories import make_subject, make_user
from .test_ads_manager import API, client_for, make_center


class AdTeamTests(TestCase):
    def setUp(self):
        cache.clear()
        make_subject('Tarix', 'tarix')
        self.owner, _ = make_user('egasi')
        self.center = make_center(self.owner)
        self.mgr, _ = make_user('menejer')
        self.viewer, _ = make_user('kuzatuvchi')
        o = client_for(self.owner)
        self.assertEqual(o.post(API + 'team/', {'username': 'menejer', 'role': 'manager'}, format='json').status_code, 201)
        self.assertEqual(o.post(API + 'team/', {'username': 'kuzatuvchi', 'role': 'viewer'}, format='json').status_code, 201)
        _, student = make_user('oquvchi')
        self.camp = EduCenterCampaign.objects.create(center=self.center, center_name='M', title='K',
                                                     review_status='approved')
        self.lead = StudentLeadSubmission.objects.create(
            student_profile=student, campaign=self.camp, full_name='Ali Valiyev', phone_number='+998901234567',
            consent_at=timezone.now(), guardian_confirmed=True)

    def test_only_owner_manages_team(self):
        m = client_for(self.mgr)
        self.assertEqual(m.post(API + 'team/', {'username': 'oquvchi', 'role': 'viewer'}, format='json').status_code, 403)
        member = AdTeamMember.objects.get(user=self.viewer)
        self.assertEqual(m.delete(f'{API}team/{member.pk}/').status_code, 403)
        o = client_for(self.owner)
        # bir foydalanuvchi ikki jamoada bo'lmaydi
        other, _ = make_user('boshqa_egasi')
        make_center(other, name='B')
        self.assertEqual(client_for(other).post(API + 'team/', {'username': 'menejer', 'role': 'viewer'},
                                                format='json').status_code, 400)
        self.assertEqual(o.patch(f'{API}team/{member.pk}/', {'role': 'manager'}, format='json').json()['member']['role'], 'manager')

    def test_viewer_is_read_only_and_pii_masked(self):
        v = client_for(self.viewer)
        self.assertEqual(v.get(API + 'campaigns/').status_code, 200)
        lead = v.get(f'{API}leads/{self.lead.id}/').json()['lead']
        self.assertFalse(lead['pii_visible'])
        self.assertNotIn('1234567', lead['phone_number'])
        self.assertEqual(v.post(API + 'campaigns/', {'title': 'Yangi kurs'}, format='json').status_code, 403)
        self.assertEqual(v.post(f'{API}leads/{self.lead.id}/status/', {'status': 'CONTACTED'}, format='json').status_code, 403)
        self.assertEqual(v.get(API + 'leads/export/?confirm=1').status_code, 403)

    def test_manager_works_with_leads_but_not_billing_or_profile(self):
        m = client_for(self.mgr)
        self.assertTrue(m.get(f'{API}leads/{self.lead.id}/').json()['lead']['pii_visible'])
        self.assertEqual(m.post(f'{API}leads/{self.lead.id}/status/', {'status': 'CONTACTED'}, format='json').status_code, 200)
        self.assertEqual(m.post(API + 'billing/', {'amount': '1000'}).status_code, 403)
        self.assertEqual(m.patch(API + 'profile/', {'phone': '+998901112233'}, format='json').status_code, 403)
        self.assertEqual(m.get(API + 'me/').json()['role'], 'manager')
