"""Ildizbek 2.0 Phase 5: image/voice gates (flag, paid tier, configured model), upload
validation, exam overview without score prediction."""
import io
from datetime import timedelta
from unittest import mock

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone
from PIL import Image

from panel.models import FeatureFlag
from tutor.context import build_context, render_for_prompt
from tutor.models import TutorMessage

from .test_tutor import TutorBase, enable_twin


def png(size=(40, 30)):
    buf = io.BytesIO()
    Image.new('RGB', size, (200, 10, 10)).save(buf, 'PNG')
    return SimpleUploadedFile('q.png', buf.getvalue(), content_type='image/png')


@override_settings(GROQ_API_KEY='k', GROQ_VISION_MODEL='vision-m', GROQ_STT_MODEL='stt-m')
class MultimodalTests(TutorBase):
    def setUp(self):
        super().setUp()
        FeatureFlag.objects.filter(key='ildizbek_multimodal').update(is_enabled=True, admin_only=False)
        cache.clear()

    def make_pro(self):
        self.profile.is_premium = True
        self.profile.premium_expires_at = timezone.now() + timedelta(days=10)
        self.profile.save()

    def post_image(self, upload=None, **extra):
        return self.client.post('/api/tutor/chat/image/', {'image': upload or png(), 'message': 'Shuni yech', **extra},
                                format='multipart')

    def test_free_tier_is_refused_on_the_server(self):
        r = self.post_image()
        self.assertEqual((r.status_code, r.json()['code']), (403, 'premium_required'))
        self.assertTrue(self.client.get('/api/tutor/status/').json()['multimodal_locked'])

    def test_flag_off_is_refused(self):
        self.make_pro()
        FeatureFlag.objects.filter(key='ildizbek_multimodal').update(is_enabled=False)
        cache.clear()
        self.assertEqual(self.post_image().status_code, 403)

    @override_settings(GROQ_VISION_MODEL='')
    def test_unconfigured_model_is_not_pretended(self):
        self.make_pro()
        self.assertEqual(self.post_image().status_code, 503)
        self.assertFalse(self.client.get('/api/tutor/status/').json()['image'])

    def test_image_question_goes_to_vision_model_and_is_not_stored(self):
        self.make_pro()
        self.assertTrue(self.client.get('/api/tutor/status/').json()['image'])
        with mock.patch('core.ai_client.ask_groq', return_value='Yechim: 42') as ask:
            r = self.post_image()
        self.assertEqual((r.status_code, r.json()['reply']), (200, 'Yechim: 42'))
        messages, kwargs = ask.call_args[0][0], ask.call_args[1]
        self.assertEqual(kwargs['model'], 'vision-m')
        parts = messages[-1]['content']
        self.assertTrue(parts[1]['image_url']['url'].startswith('data:image/jpeg;base64,'))  # re-encoded
        texts = list(TutorMessage.objects.filter(profile=self.profile).values_list('text', flat=True))
        self.assertEqual(texts, ['[Rasm] Shuni yech', 'Yechim: 42'])
        self.assertFalse(any('base64' in t for t in texts))

    def test_bad_uploads(self):
        self.make_pro()
        fake = SimpleUploadedFile('q.png', b'not an image', content_type='image/png')
        self.assertEqual(self.post_image(fake).status_code, 400)
        gif = SimpleUploadedFile('q.gif', b'GIF89a', content_type='image/gif')
        self.assertEqual(self.post_image(gif).status_code, 400)

    def test_other_learners_conversation_is_404(self):
        from tutor.models import TutorConversation

        from .factories import make_user
        self.make_pro()
        _, other = make_user('img_other')
        conv = TutorConversation.objects.create(profile=other, title='x')
        with mock.patch('core.ai_client.ask_groq', return_value='x'):
            self.assertEqual(self.post_image(conversation=conv.id).status_code, 404)

    def test_voice_transcription_returns_text_for_review(self):
        self.make_pro()
        audio = SimpleUploadedFile('v.webm', b'\x1aE\xdf\xa3', content_type='audio/webm')
        with mock.patch('core.ai_client.transcribe_audio', return_value='Fotosintez nima?') as tr:
            r = self.client.post('/api/tutor/chat/transcribe/', {'audio': audio}, format='multipart')
        self.assertEqual(r.json(), {'text': 'Fotosintez nima?'})
        self.assertEqual(tr.call_args[0][2], 'audio/webm')

    def test_daily_multimodal_limit(self):
        from premium.entitlements import AI_LIMITS
        self.make_pro()
        with mock.patch.dict(AI_LIMITS['pro'], {'multimodal_per_day': 1}), \
                mock.patch('core.ai_client.ask_groq', return_value='ok'):
            self.assertEqual(self.post_image().status_code, 200)
            self.assertEqual(self.post_image().status_code, 429)


class ExamOverviewTests(TutorBase):
    def test_exam_overview_from_real_data_without_prediction(self):
        enable_twin()
        self.weak_state(self.topic, p=0.3, conf=0.6)
        data = self.client.get('/api/tutor/exam/').json()
        self.assertIsNone(data['prediction'])
        subj = data['subjects'][0]
        self.assertEqual(subj['weak_topics'][0]['title'], 'Amir Temur')
        self.assertTrue(any(s['kind'] == 'timed' for s in subj['steps']))

    def test_tutor_context_never_contains_a_score_prediction(self):
        from analytics.models import ScorePrediction
        ScorePrediction.objects.create(profile=self.profile, predicted_percent=70, predicted_dtm=150,
                                       confidence=0.3, sample_size=10)
        text = render_for_prompt(build_context(self.profile, self.subject))
        self.assertNotIn('150', text)
        self.assertNotIn('DTM ball', text)


class TranscribeClientTests(TutorBase):
    @override_settings(GROQ_API_KEY='k', GROQ_STT_MODEL='stt-m')
    def test_sends_configured_model_and_uzbek(self):
        from core import ai_client
        resp = mock.Mock(status_code=200)
        resp.json.return_value = {'text': ' salom '}
        with mock.patch('core.ai_client.requests.post', return_value=resp) as post:
            self.assertEqual(ai_client.transcribe_audio(b'x', 'v.webm', 'audio/webm'), 'salom')
        self.assertEqual(post.call_args[1]['data']['model'], 'stt-m')
        self.assertEqual(post.call_args[1]['data']['language'], 'uz')

    @override_settings(GROQ_API_KEY='k', GROQ_STT_MODEL='')
    def test_not_configured_returns_none(self):
        from core import ai_client
        self.assertIsNone(ai_client.transcribe_audio(b'x', 'v.webm', 'audio/webm'))
