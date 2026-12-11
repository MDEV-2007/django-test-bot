"""Community write endpoints are rate limited per user (audit SE-02); reads are not."""
from unittest import mock

from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from learning.api import CommunityWriteThrottle

from .factories import make_user


@mock.patch.object(CommunityWriteThrottle, 'THROTTLE_RATES', {'community_write': '2/min'})
class CommunityWriteThrottleTests(TestCase):
    def setUp(self):
        cache.clear()
        user, _ = make_user('throttled')
        self.client = APIClient()
        self.client.force_authenticate(user)

    def test_third_write_in_a_minute_is_429(self):
        codes = [self.client.post('/api/learning/feed/999999/react/', {}, format='json').status_code for _ in range(3)]
        self.assertNotEqual(codes[1], 429)
        self.assertEqual(codes[2], 429)

    def test_reads_are_not_counted(self):
        for _ in range(3):
            self.assertNotEqual(self.client.get('/api/learning/feed/999999/comments/').status_code, 429)
