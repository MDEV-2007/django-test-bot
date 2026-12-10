"""Image questions and voice input (flag ildizbek_multimodal, paid tiers, configured models).

Uploads are validated, re-encoded (drops EXIF/metadata and anything that is not a real
image) and never stored: the image goes to the vision model once, only the text of the
exchange is kept in the chat history.
"""
import base64
import io

from django.conf import settings

MAX_IMAGE_BYTES = 4 * 1024 * 1024
MAX_IMAGE_SIDE = 1600
IMAGE_TYPES = {'image/jpeg', 'image/png', 'image/webp'}
MAX_AUDIO_BYTES = 10 * 1024 * 1024
AUDIO_TYPES = {'audio/webm', 'audio/ogg', 'audio/mpeg', 'audio/mp4', 'audio/wav', 'audio/x-wav', 'audio/m4a',
               'audio/x-m4a'}


class UploadError(Exception):
    """Student-facing message."""


def image_data_url(upload):
    """Validated, re-encoded JPEG as a data URL."""
    from PIL import Image, UnidentifiedImageError
    if upload.content_type not in IMAGE_TYPES:
        raise UploadError("Faqat JPG, PNG yoki WEBP rasm yuboring.")
    if upload.size > MAX_IMAGE_BYTES:
        raise UploadError("Rasm 4 MB dan katta bo'lmasin.")
    try:
        img = Image.open(upload)
        img.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise UploadError("Rasmni o'qib bo'lmadi.") from exc
    img = img.convert('RGB')
    img.thumbnail((MAX_IMAGE_SIDE, MAX_IMAGE_SIDE))
    out = io.BytesIO()
    img.save(out, 'JPEG', quality=85)  # new file: no EXIF, no original bytes
    return 'data:image/jpeg;base64,' + base64.b64encode(out.getvalue()).decode()


def check_audio(upload):
    ctype = (upload.content_type or '').split(';')[0]
    if ctype not in AUDIO_TYPES:
        raise UploadError("Bu audio formati qo'llab-quvvatlanmaydi.")
    if upload.size > MAX_AUDIO_BYTES:
        raise UploadError("Audio 10 MB dan katta bo'lmasin.")
    return ctype


def vision_model():
    from core import ai_models
    models = ai_models.task_models('vision')
    return models[0] if settings.GROQ_API_KEY and models else None
