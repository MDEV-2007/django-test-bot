"""Reel likes, bookmarks and answer statistics come from real rows — the reels screen used
to keep likes/bookmarks only in browser state and invented the "N% got this wrong" figure."""
from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from learning.api import REEL_STATS_MIN_ANSWERS
from learning.models import Reel, ReelReaction

from .factories import make_user


def make_reel(**extra):
    return Reel.objects.create(
        subject_name='Tarix', subject_slug='tarix', category_badge='Temuriylar',
        hook='Anqara jangi', fact='1402-yil', takeaway='Temur g\'alaba qilgan',
        quiz_question='Anqara jangi qachon bo\'lgan?', quiz_options=['1402', '1370', '1405', '1398'],
        quiz_correct_index=0, **extra)


class ReelReactionTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user, _ = make_user('reel_fan')
        self.other, _ = make_user('reel_other')
        self.c = APIClient()
        self.c.force_authenticate(self.user)
        self.reel = make_reel()

    def _feed_item(self, client=None, subject='all'):
        res = (client or self.c).get(f'/api/learning/reels/?subject={subject}')
        self.assertEqual(res.status_code, 200)
        return {r['id']: r for r in res.json()['reels']}

    def test_like_toggles_and_is_counted_per_user(self):
        url = f'/api/learning/reels/{self.reel.id}/react/'
        first = self.c.post(url, {'kind': 'like'}, format='json').json()
        self.assertEqual((first['active'], first['likes']), (True, 1))

        other = APIClient()
        other.force_authenticate(self.other)
        self.assertEqual(other.post(url, {'kind': 'like'}, format='json').json()['likes'], 2)

        item = self._feed_item()[self.reel.id]
        self.assertEqual((item['likes'], item['is_liked'], item['is_saved']), (2, True, False))

        again = self.c.post(url, {'kind': 'like'}, format='json').json()
        self.assertEqual((again['active'], again['likes']), (False, 1))
        self.assertFalse(self._feed_item()[self.reel.id]['is_liked'])

    def test_seeded_likes_count_is_not_shown_as_real_likes(self):
        seeded = make_reel(likes_count=524)
        self.assertEqual(self._feed_item()[seeded.id]['likes'], 0)

    def test_saved_filter_lists_only_my_bookmarks(self):
        mine, theirs = self.reel, make_reel()
        self.c.post(f'/api/learning/reels/{mine.id}/react/', {'kind': 'save'}, format='json')
        ReelReaction.objects.create(reel=theirs, user=self.other, kind=ReelReaction.SAVE)

        saved = self._feed_item(subject='saved')
        self.assertEqual(list(saved), [mine.id])
        self.assertTrue(saved[mine.id]['is_saved'])
        self.assertEqual(self._feed_item(client=APIClient(), subject='saved'), {})

    def test_react_requires_login_and_a_known_kind(self):
        url = f'/api/learning/reels/{self.reel.id}/react/'
        self.assertIn(APIClient().post(url, {'kind': 'like'}, format='json').status_code, (401, 403))
        self.assertEqual(self.c.post(url, {'kind': 'boost'}, format='json').status_code, 400)
        self.assertEqual(self.c.post('/api/learning/reels/999001/react/', {'kind': 'like'}, format='json').status_code, 404)

    def test_wrong_rate_appears_only_after_enough_answers(self):
        body = {'reel_id': self.reel.id, 'answer_index': 1}  # wrong
        self.c.post('/api/learning/reels/quiz/', body, format='json')
        item = self._feed_item()[self.reel.id]
        self.assertEqual((item['answers_count'], item['wrong_rate']), (1, None))

        Reel.objects.filter(pk=self.reel.pk).update(
            answers_count=REEL_STATS_MIN_ANSWERS, wrong_answers_count=REEL_STATS_MIN_ANSWERS // 2)
        self.assertEqual(self._feed_item()[self.reel.id]['wrong_rate'], 50)
