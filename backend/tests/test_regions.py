"""Hudud: qat'iy 14 qiymat, normalizatsiya, bir martalik mukofot, eski ma'lumotni ko'chirish."""
from django.test import TestCase
from rest_framework.test import APIClient

from accounts.regions import REGION_REWARD_COINS, REGIONS, normalize_region

from .factories import make_user


class NormalizeRegionTests(TestCase):
    def test_aliases(self):
        cases = {
            'Toshkent': 'Toshkent shahri', 'toshkent sh.': 'Toshkent shahri', 'Ташкент': 'Toshkent shahri',
            'Toshkent viloyati': 'Toshkent viloyati', "Farg'ona": "Farg'ona", 'Fergana': "Farg'ona",
            'Fargʻona': "Farg'ona", 'Nukus': "Qoraqalpog'iston", 'Samarkand': 'Samarqand', 'Termiz': 'Surxondaryo',
            '': '', 'Mars': '', 'Moskva': '',
        }
        for raw, expected in cases.items():
            self.assertEqual(normalize_region(raw), expected, raw)
        self.assertEqual(len(REGIONS), 14)


class ProfileRegionTests(TestCase):
    def setUp(self):
        self.user, self.profile = make_user('hududchi')
        self.c = APIClient()
        self.c.force_authenticate(self.user)

    def _coins(self):
        self.profile.refresh_from_db()
        return self.profile.coins

    def test_invalid_rejected_valid_rewarded_once(self):
        c0 = self._coins()
        self.assertEqual(self.c.patch('/api/auth/profile/', {'region': 'Mars'}, format='json').status_code, 400)
        r = self.c.patch('/api/auth/profile/', {'region': 'samarkand'}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['region_reward'], REGION_REWARD_COINS)
        self.assertEqual(self._coins(), c0 + REGION_REWARD_COINS)
        self.assertEqual(self.profile.region, 'Samarqand')
        # o'chirib qayta tanlash — mukofot yana berilmaydi
        self.c.patch('/api/auth/profile/', {'region': ''}, format='json')
        r = self.c.patch('/api/auth/profile/', {'region': 'Buxoro'}, format='json')
        self.assertEqual(r.json()['region_reward'], 0)
        self.assertEqual(self._coins(), c0 + REGION_REWARD_COINS)


class RegionBackfillTests(TestCase):
    def test_normalizes_and_copies_from_mock_registration(self):
        import importlib

        from django.apps import apps
        from tests_app.models import MockRegistration

        from .factories import make_question, make_subject, make_test_set
        _, messy = make_user('eski', region='toshkent sh.')
        _, unknown = make_user('nomalum', region='Mars')
        _, empty = make_user('bosh')
        subject = make_subject()
        test = make_test_set(subject=subject, questions=[make_question(subject=subject)])
        MockRegistration.objects.create(profile=empty, test=test, full_name='A B', phone='998901234567', region='Andijon')
        mig = importlib.import_module('accounts.migrations.0020_normalize_regions')
        mig.normalize_and_backfill(apps, None)
        for p, expected in ((messy, 'Toshkent shahri'), (unknown, ''), (empty, 'Andijon')):
            p.refresh_from_db()
            self.assertEqual(p.region, expected)
