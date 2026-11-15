"""O'zbekiston hududlari — `Profile.region` uchun qat'iy ro'yxat.

Ilgari region erkin matn edi ("Toshkent", "toshkent sh.", "Tashkent" — uch xil hudud bo'lib
sanalardi), shu sabab Ads hududiy nishonlash va Insights statistikasi ishonchsiz edi.
Endi faqat shu 14 qiymat saqlanadi; eski matnlar `normalize_region` bilan moslashtiriladi.
"""
import re

REGIONS = [
    "Toshkent shahri",
    "Toshkent viloyati",
    "Andijon",
    "Buxoro",
    "Farg'ona",
    "Jizzax",
    "Xorazm",
    "Namangan",
    "Navoiy",
    "Qashqadaryo",
    "Samarqand",
    "Sirdaryo",
    "Surxondaryo",
    "Qoraqalpog'iston",
]

REGION_REWARD_COINS = 5

# Kalit — tozalangan matn ichida qidiriladigan o'zak (lotin va kirill). Tartib muhim:
# "toshkent vil" "toshkent" dan oldin tekshiriladi.
_ALIASES = [
    ("Toshkent viloyati", ("toshkentviloyat", "toshkentvil", "tashkentregion", "tashkentoblast",
                           "ташкентскаяобласть", "тошкентвилоят")),
    ("Toshkent shahri", ("toshkent", "tashkent", "ташкент", "тошкент")),
    ("Andijon", ("andijon", "andijan", "андижан", "андижон")),
    ("Buxoro", ("buxoro", "bukhara", "buhara", "бухара", "бухоро")),
    ("Farg'ona", ("fargona", "fergana", "farg'ona", "фергана", "фаргона")),
    ("Jizzax", ("jizzax", "jizzakh", "jizax", "джизак", "жиззах")),
    ("Xorazm", ("xorazm", "khorezm", "xorezm", "urganch", "хорезм", "хоразм")),
    ("Namangan", ("namangan", "наманган")),
    ("Navoiy", ("navoiy", "navoi", "навои", "навоий")),
    ("Qashqadaryo", ("qashqadaryo", "kashkadarya", "qarshi", "кашкадарья", "кашкадарё")),
    ("Samarqand", ("samarqand", "samarkand", "самарканд", "самарқанд")),
    ("Sirdaryo", ("sirdaryo", "syrdarya", "guliston", "сырдарья", "сирдарё")),
    ("Surxondaryo", ("surxondaryo", "surkhandarya", "termiz", "сурхандарья", "сурхондарё")),
    ("Qoraqalpog'iston", ("qoraqalpog", "karakalpak", "nukus", "каракалпак", "қорақалпоғ")),
]


def normalize_region(raw):
    """Erkin matndan kanonik hudud yoki '' (aniqlab bo'lmasa). Faqat "Toshkent" deyilsa —
    shahar deb olinadi (eng ko'p uchraydigan holat); viloyat uchun "viloyat" so'zi kerak."""
    text = str(raw or '').strip()
    if not text:
        return ''
    if text in REGIONS:
        return text
    key = re.sub(r"[\s\-._,ʻʼ‘’`'\"]", '', text.lower())
    for canonical, stems in _ALIASES:
        if any(stem.replace("'", '') in key for stem in stems):
            return canonical
    return ''


def set_profile_region(profile, raw):
    """Profil hududini o'rnatadi. Qaytadi: (xato | None, mukofot berildimi).
    Bo'sh qiymat — hududni o'chirish. Birinchi marta to'ldirilganda bir martalik tanga."""
    region = normalize_region(raw)
    if str(raw or '').strip() and not region:
        return "Hududni ro'yxatdan tanlang.", False
    was_empty = not profile.region
    profile.region = region
    rewarded = False
    if region and was_empty:
        from core.reward_caps import claim_once
        if claim_once(profile.pk, 'region_set', 'once'):
            profile.add_coins(REGION_REWARD_COINS)
            rewarded = True
    return None, rewarded
