from PIL import Image, UnidentifiedImageError

# Payment screenshots are user uploads shown to admins — cap the size, and verify the
# ACTUAL bytes decode as one of these raster formats. The client-supplied Content-Type
# header used to be the only check here, but that header is just whatever the browser (or
# an attacker) claims in the multipart request — trivially spoofed. A file could be renamed/
# labeled "image/jpeg" while actually being an SVG or HTML document with an embedded
# <script>; Django's FileResponse later guesses the Content-Type from the stored filename's
# extension and serves it *inline*, so an admin clicking "view screenshot" to review a
# payment would have that script execute in their authenticated session — a stored-XSS path
# straight to admin-account compromise. Confirmed exploitable in a security review before
# this fix (an evil.svg with content_type spoofed to image/jpeg sailed through and was later
# served back as Content-Type: image/svg+xml, inline, script intact).
MAX_SCREENSHOT_BYTES = 15 * 1024 * 1024  # 15 MB
ALLOWED_IMAGE_FORMATS = {
    'JPEG': ('jpg', 'image/jpeg'),
    'MPO': ('jpg', 'image/jpeg'),
    'PNG': ('png', 'image/png'),
    'WEBP': ('webp', 'image/webp'),
}


def validate_screenshot(screenshot):
    """Returns (error_message, None) if the upload is invalid, else (None, safe_extension).

    Verifies the upload really decodes as one of ALLOWED_IMAGE_FORMATS via Pillow —
    never trusts the client-supplied Content-Type or the uploaded filename's extension.
    """
    if screenshot.size > MAX_SCREENSHOT_BYTES:
        return "Rasm hajmi juda katta (maksimal 15 MB). Kichikroq skrinshot yuklang.", None
    try:
        screenshot.seek(0)
        with Image.open(screenshot) as img:
            img.verify()
        # verify() leaves the Image object unusable for further reads — reopen fresh
        # to read the now-trusted format.
        screenshot.seek(0)
        with Image.open(screenshot) as img:
            fmt = img.format
    except (UnidentifiedImageError, OSError, ValueError):
        return "Faqat haqiqiy rasm fayllari (JPG, PNG, WEBP) qabul qilinadi.", None
    finally:
        screenshot.seek(0)
    if fmt not in ALLOWED_IMAGE_FORMATS:
        return "Faqat JPG, PNG yoki WEBP formatidagi rasmlar qabul qilinadi.", None
    return None, ALLOWED_IMAGE_FORMATS[fmt][0]


def clean_receipt_id(raw):
    """Chek / tranzaksiya raqami: bo'shliq va tire olib tashlanadi, katta harf.
    Qaytadi: (xato, raqam). Bir xil chekni turli yozilishda qayta yuborib bo'lmasin."""
    import re
    value = re.sub(r'[\s\-]', '', str(raw or '')).upper()
    if not value:
        return "Chek (tranzaksiya) raqamini kiriting — u to'lov chekida yoki bank ilovasida ko'rsatilgan.", ''
    if len(value) < 4 or len(value) > 64 or not re.fullmatch(r'[0-9A-Z#/._]+', value):
        return "Chek raqami noto'g'ri. Faqat raqam va harflar (4–64 belgi).", ''
    return None, value


def receipt_already_used(receipt_id, provider='card'):
    from .models import Payment
    return Payment.objects.filter(provider=provider, provider_transaction_id=receipt_id).exclude(
        status='rejected').exists()


def seed_plans_if_needed():
    """Yetishmayotgan tariflarni yaratadi (har `/api/premium/plans/` so'rovida chaqiriladi).

    MUHIM: tarif NOM bo'yicha emas, `(plan_type, duration_days)` juftligi bo'yicha
    qidiriladi — ta'rif `premium/plan_catalog.py` faylida.

    Nega: ilgari bu funksiya `get_or_create(name=...)` ishlatardi. Tarif nomi
    o'zgargan zahoti (management komanda orqali ham, admin panelda qo'lda ham) u
    tarifni "yo'q" deb hisoblab, ESKI nom, ESKI narx va eski matn bilan yangi qator
    yaratardi — natijada katalogda ikki xil narxli ikkita bir xil tarif chiqardi.
    Endi nomni bemalol o'zgartirsa bo'ladi.

    Mavjud qatorlarga TEGILMAYDI: admin panelda qo'lda qo'yilgan narx bu yerdan
    ustidan yozilmasligi kerak (mazmunni yangilash uchun `seed_premium_plans`
    komandasi bor)."""
    from .plan_catalog import sync_plans

    sync_plans(update_existing=False)












# ── Ota-ona to'lov havolasi ────────────────────────────────────────────────
# Ota-ona farzandining akkauntiga kirmaydi: havolada imzolangan token bor, u qaysi
# o'quvchi va qaysi tarif uchun to'lov ekanini aytadi. Token soxtalashtirib bo'lmaydi
# (SECRET_KEY bilan imzolangan) va 14 kundan keyin eskiradi.
PARENT_CHECKOUT_SALT = 'premium.parent-checkout'
PARENT_CHECKOUT_MAX_AGE = 14 * 24 * 3600


def _parent_signer():
    from django.core import signing
    # sep='.': standart ':' URL'da %3A ga kodlanib, Next.js'da ikki marta kodlanardi.
    return signing.TimestampSigner(salt=PARENT_CHECKOUT_SALT, sep='.')


def make_parent_checkout_token(profile, plan):
    return _parent_signer().sign_object({'s': profile.id, 'p': plan.id}, compress=True)


def read_parent_checkout_token(token):
    """(profile, plan) yoki None — token buzilgan, eskirgan yoki tarif o'chirilgan bo'lsa."""
    from django.core import signing
    from accounts.models import Profile
    from .models import SubscriptionPlan
    try:
        data = _parent_signer().unsign_object(token, max_age=PARENT_CHECKOUT_MAX_AGE)
    except signing.BadSignature:
        return None
    profile = Profile.objects.select_related('user').filter(id=data.get('s')).first()
    plan = SubscriptionPlan.objects.filter(id=data.get('p'), is_active=True).first()
    if not profile or not plan:
        return None
    return profile, plan
