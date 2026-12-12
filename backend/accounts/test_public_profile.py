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

    def test_follow_and_unfollow(self):
        User = get_user_model()
        viewer = User.objects.create_user('viewer', password='x12345678')
        other = User.objects.create_user('other', password='x12345678')
        me, target = ensure_profile_for_user(viewer), ensure_profile_for_user(other)
        client = APIClient()
        client.force_authenticate(viewer)
        url = f'/api/auth/users/{target.id}/follow/'

        client.post(url)
        self.assertEqual(client.post(url).data, {'is_following': True, 'followers_count': 1})
        self.assertTrue(client.get(f'/api/auth/users/{target.id}/').data['is_following'])
        own = client.get('/api/auth/profile/').data
        self.assertEqual((own['followers_count'], own['following_count']), (0, 1))
        self.assertEqual(client.delete(url).data, {'is_following': False, 'followers_count': 0})
        self.assertEqual(client.post(f'/api/auth/users/{me.id}/follow/').status_code, 400)
        self.assertEqual(client.post('/api/auth/users/999999/follow/').status_code, 404)
        self.assertEqual(APIClient().post(url).status_code, 401)

