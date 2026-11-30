"""Tez tuzatishlar: premium mock tangaga sotilmaydi, loop shpargalkasi mavzuga xos (yoki soxta
da'vosiz), loop arenasidagi raqib real odam ismi bilan ko'rsatilmaydi."""
from django.core.cache import cache
from django.test import TestCase

from core.models import TopicCheatSheet
from shop.models import ShopItem
from tests.factories import make_question, make_subject, make_topic, make_user
from tests.test_audit_loop_battle_stress import auth


class PremiumTicketNotForCoinsTests(TestCase):
    def setUp(self):
        self.user, self.profile = make_user('shop_student', coins=5000)
        auth(self.client, self.user)
        self.client.get('/api/shop/')  # standart mahsulotlar (premium chipta ham) bazaga yoziladi

    def test_ticket_is_not_listed(self):
        self.assertTrue(ShopItem.objects.filter(slug='premium_test_unlock').exists())
        slugs = {i['slug'] for i in self._items(self.client.get('/api/shop/').json())}
        self.assertNotIn('premium_test_unlock', slugs)
        self.assertIn('streak_freeze', slugs)

    def test_ticket_cannot_be_bought(self):
        res = self.client.post('/api/shop/buy/premium_test_unlock/')
        self.assertNotEqual(res.status_code, 200)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.coins, 5000)
        self.assertFalse(self.profile.premium_mock_test_unlocked)

    @staticmethod
    def _items(payload):
        return [i for items in payload['categories'].values() for i in items]


class LoopWarmupAndGhostTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        subject = make_subject()
        self.topic = make_topic(subject=subject, title='Temuriylar')
        for i in range(20):
            make_question(subject=subject, topic=self.topic, body=f'savol {i}')
        self.user, _ = make_user('warmup_student')
        auth(self.client, self.user)

    def _stage_data(self):
        return self.client.get('/api/v1/loop/current/').json()['stage_data']

    def test_warmup_without_cheat_sheet_makes_no_topic_claims(self):
        warmup = self._stage_data()['warmup']
        self.assertFalse(warmup['is_topic_specific'])
        self.assertNotIn('har yili', warmup['cheat_sheet_content'])
        self.assertEqual(warmup['title'], 'Temuriylar')

    def test_warmup_uses_the_topics_cheat_sheet(self):
        TopicCheatSheet.objects.create(
            topic=self.topic,
            core_pills=[{'term': '1370', 'definition': "Amir Temur Balxda hukmdor deb e'lon qilindi"}],
            exam_traps=[{'wrong': '1365', 'correct': '1370', 'explanation': ''}],
        )
        warmup = self._stage_data()['warmup']
        self.assertTrue(warmup['is_topic_specific'])
        self.assertIn('1370', warmup['cheat_sheet_content'])
        self.assertEqual(warmup['bmb_traps'], ['1365 → 1370'])

    def test_ghost_opponent_is_labelled_as_a_recording(self):
        opponent = self._stage_data()['arena']['opponent']
        self.assertTrue(opponent['name'].startswith('Ghost raqib'))
        self.assertIn('jonli emas', opponent['title'])
