"""Ildizbek (IlmIldizi maskoti) rasmi bilan Telegram xabari yuborish.

Rasmlar `telegrambot/assets/ildizbek/<mood>.jpg` da (800x800, och yashil fon) —
frontend'dagi `public/images/ildizbek/*.webp` dan olingan. Telegram sendPhoto WebP'ni
foto sifatida ishonchli qabul qilmaydi, shuning uchun JPG.

Rasm yuborilmasa (fayl yo'q, Telegram rad etdi), xuddi shu matn oddiy xabar bo'lib
ketadi — eslatma hech qachon yo'qolmaydi."""
from pathlib import Path

from telegrambot.client import send_message, send_photo

ASSETS = Path(__file__).resolve().parent / 'assets' / 'ildizbek'

# Telegram foto izohi (caption) chegarasi.
CAPTION_LIMIT = 1024


def send_mascot_message(chat_id, mood, text, reply_markup=None, parse_mode='HTML'):
    """`mood`: missing | surprised | wilted | comeback | hero | happy."""
    photo = ASSETS / f'{mood}.jpg'
    if photo.exists() and len(text) <= CAPTION_LIMIT:
        res = send_photo(chat_id, str(photo), caption=text, reply_markup=reply_markup, parse_mode=parse_mode)
        if res.get('ok'):
            return res
    return send_message(chat_id, text, reply_markup=reply_markup, parse_mode=parse_mode)
