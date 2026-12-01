"""Izohsiz savollar uchun AI qoralama izohlari.

AI 2-3 jumlalik izoh yozadi -> savolda `explanation_draft` (status `pending`) bo'lib turadi, o'quvchiga
ko'rinmaydi -> admin panelda o'qib tasdiqlaydi (`explanation` ga o'tadi) yoki rad etadi (qayta
yaratilmaydi). AI ishlamasa hech narsa yozilmaydi.
"""
import re

from django.utils.html import strip_tags

from .models import Question

PENDING, REJECTED = 'pending', 'rejected'
MIN_LEN, MAX_LEN = 40, 800
_CYRILLIC = re.compile(r'[Ѐ-ӿ]')

SYSTEM_PROMPT = (
    "Siz O'zbekistondagi Milliy sertifikat va DTM imtihonlariga tayyorlovchi tajribali o'qituvchisiz. "
    "Test savoli va uning to'g'ri javobi beriladi. Nega aynan shu javob to'g'ri ekanini 2-3 jumlada "
    "tushuntiring: asosiy fakt, sana yoki qoida. Faqat o'zbek tilida, lotin alifbosida, 'siz' murojaatida "
    "yozing. Kirish so'zlari, markdown va ro'yxatlarsiz. Ishonchingiz komil bo'lmagan faktni qo'shmang."
)


def candidates():
    """Izohsiz, qoralamasiz, rad etilmagan, to'g'ri varianti bor bir javobli faol savollar."""
    return (Question.objects.filter(is_archived=False, explanation='', explanation_draft_status='',
                                    question_type__in=Question.SINGLE_ANSWER_TYPES,
                                    choices__is_correct=True)
            .distinct().order_by('id'))


def clean_draft(text, allow_cyrillic=False):
    """AI javobini tekshiradi: juda qisqa/uzun yoki kirill harfli matn qabul qilinmaydi (None)."""
    text = re.sub(r'\s+', ' ', strip_tags(text or '')).strip().strip('"')
    if not (MIN_LEN <= len(text) <= MAX_LEN) or (not allow_cyrillic and _CYRILLIC.search(text)):
        return None
    return text


def draft_for(question, ask=None):
    """Bitta savol uchun qoralama matni yoki None (AI ishlamadi yoki javob yaroqsiz)."""
    if ask is None:
        from core.ai_client import ask_groq as ask
    correct = question.choices.filter(is_correct=True).first()
    if correct is None:
        return None
    options = '; '.join(strip_tags(c.text) for c in question.choices.all())
    reply = ask([
        {'role': 'system', 'content': SYSTEM_PROMPT},
        {'role': 'user', 'content': (f"Savol: {strip_tags(question.body)[:800]}\n"
                                     f"Variantlar: {options[:600]}\n"
                                     f"To'g'ri javob: {strip_tags(correct.text)[:200]}")},
    ], temperature=0.3, timeout=20)
    from intelligence.adapters import adapter_for
    return clean_draft(reply, adapter_for(question.subject)['validation'].get('allow_cyrillic', False))


def generate(limit, ask=None, max_failures=3):
    """`limit` tagacha savolga qoralama yozadi. AI ketma-ket `max_failures` marta javob bermasa
    to'xtaydi (provayder ishlamayapti yoki limit tugagan). (yozildi, o'tkazib yuborildi) qaytaradi."""
    written = skipped = failures = 0
    for question in candidates()[:limit]:
        text = draft_for(question, ask=ask)
        if text is None:
            skipped += 1
            failures += 1
            if failures >= max_failures:
                break
            continue
        failures = 0
        # Faqat hali bo'sh bo'lsa: shu orada admin izoh yozgan bo'lsa ustidan yozilmaydi.
        written += Question.objects.filter(pk=question.pk, explanation='', explanation_draft_status='').update(
            explanation_draft=text, explanation_draft_status=PENDING)
    return written, skipped


def approve(question, text=None):
    """Tasdiqlash: (tahrirlangan) qoralama `explanation` ga o'tadi."""
    final = (text if text is not None else question.explanation_draft).strip()
    if not final:
        raise ValueError("Izoh bo'sh bo'lmasligi kerak.")
    question.explanation = final
    question.explanation_draft = ''
    question.explanation_draft_status = ''
    question.save(update_fields=['explanation', 'explanation_draft', 'explanation_draft_status'])


def reject(question):
    question.explanation_draft = ''
    question.explanation_draft_status = REJECTED
    question.save(update_fields=['explanation_draft', 'explanation_draft_status'])
