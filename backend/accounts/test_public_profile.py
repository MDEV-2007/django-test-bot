from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import ensure_profile_for_user


class PublicProfileTests(TestCase):
    def test_shows_public_fields_only(self):
        User = get_user_model()
        viewer = User.objects.create_user('viewer', password='x12345678')
        other = User.objects.create_user('other', email='o@example.com', password='x12345678')
        profile = ensure_profile_for_user(other)
        client = APIClient()
        client.force_authenticate(viewer)

        res = client.get(f'/api/auth/users/{profile.id}/')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['username'], 'other')
        self.assertFalse(res.data['is_me'])
        for private in ('email', 'coins', 'school', 'district', 'telegram_id'):
            self.assertNotIn(private, res.data)

        self.assertEqual(client.get(f'/api/auth/users/{other.id}/?by=user').data['id'], profile.id)
        self.assertEqual(client.get('/api/auth/users/999999/').status_code, 404)
        self.assertEqual(APIClient().get(f'/api/auth/users/{profile.id}/').status_code, 401)
