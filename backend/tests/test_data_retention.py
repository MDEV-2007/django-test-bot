"""bizness.md 14.2: muddati o'tgan lid PII anonimlashtiriladi, eski AdEvent o'chiriladi."""
from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from b2b_ads.models import AdEvent, EduCenterCampaign, LeadDispute, StudentLeadSubmission

from .factories import make_user
from .test_ads_manager import make_center


class DataRetentionTests(TestCase):
    def setUp(self):
        owner, _ = make_user('egasi')
        self.center = make_center(owner)
        self.camp = EduCenterCampaign.objects.create(center=self.center, center_name='M', title='K')
        self.users = [make_user(f's{i}') for i in range(3)]

    def _lead(self, profile, days_old):
        lead = StudentLeadSubmission.objects.create(
            student_profile=profile, campaign=self.camp, full_name='Ali Valiyev', phone_number='+998901234567',
            telegram_username='ali', consent_at=timezone.now(), guardian_confirmed=True)
        StudentLeadSubmission.objects.filter(pk=lead.pk).update(created_at=timezone.now() - timedelta(days=days_old))
        return lead

    def test_dry_run_changes_nothing_apply_anonymizes_old_only(self):
        old = self._lead(self.users[0][1], 400)
        fresh = self._lead(self.users[1][1], 10)
        disputed = self._lead(self.users[2][1], 400)
        LeadDispute.objects.create(lead=disputed, center=self.center, reason='tekshirilmoqda')
        AdEvent.objects.create(campaign=self.camp, user=self.users[0][0], event='impression',
                               day=(timezone.now() - timedelta(days=500)).date())
        AdEvent.objects.create(campaign=self.camp, user=self.users[1][0], event='impression', day=timezone.localdate())

        out = StringIO()
        call_command('purge_ad_personal_data', stdout=out)
        self.assertIn('DRY-RUN', out.getvalue())
        old.refresh_from_db()
        self.assertEqual(old.phone_number, '+998901234567')

        call_command('purge_ad_personal_data', '--apply', stdout=StringIO())
        old.refresh_from_db(); fresh.refresh_from_db(); disputed.refresh_from_db()
        self.assertEqual((old.full_name, old.phone_number, old.telegram_username), ("[o'chirilgan]", '', ''))
        self.assertEqual(fresh.phone_number, '+998901234567')
        self.assertEqual(disputed.phone_number, '+998901234567')  # ochiq e'tiroz
        self.assertEqual(AdEvent.objects.count(), 1)
