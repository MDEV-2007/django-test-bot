# IlmIldizi — O'sish va retention auditi

**Sana:** 2026-12-11. **Holat:** faqat o'qish. Dark pattern tavsiya qilinmaydi.

---

## 1. Raqamlar (prod)

| Bosqich | Qiymat | Izoh |
|---|---|---|
| Yangi ro'yxat, 30 kun | 325 | Barqaror oqim |
| Manbalar | chatgpt.com 103 (32%), telegram_bot 95, web 68, web_google 40, tarix_ads 8, seo_milliy 6, referral 3, seo_dtm 1 | AI qidiruv eng katta manba; referral deyarli yo'q |
| Onboarding yakunlangan | 53.8% | |
| ≥1 test yakunlangan | 20.9% | **Asosiy uzilish** |
| ≥3 test | 6.5% | |
| Learning loop boshlangan | 70.5% | Loop avtomatik yaratiladi; boshlash ≠ faollik |
| D1 / D7 / D30 | 18.3% / 7.7% / 2.7% | |
| WAU / WAL-3 | 106 / 11 | Haftalik faollarning ~10% i odatga ega |
| O'rtacha faol kun / MAU | 1.68 | Ko'pchilik oyiga 1–2 marta keladi |

## 2. Retention mexanizmlari inventari

| Mexanizm | Fayl | Prod holati |
|---|---|---|
| Streak + streak freeze | `accounts/models.py:289`, `shop.services.consume_freezes` | **Xato** (GR-01) |
| Streak saver (Telegram, 20:00) | `telegrambot/services/streak_reminder.py` | 244 yuborilgan, 419 xato (oxirgi run) |
| D1 activation (Telegram) | shu fayl, 2-blok | 23 yuborilgan |
| Re-engagement (3+ kun) | shu fayl, 3-blok | **0** — hech qachon ishlamaydi |
| Kunlik quiz (19:00), chest eslatmasi (12:00), buddy nudge (22:00) | crontab | Ishlaydi; natijasi o'lchanmaydi |
| Mikroligalar (haftalik) | `rollover_micro_leagues` | Ishlaydi |
| Referral | `accounts` `generate_referral_code` | 30 kunda 3 ro'yxat |
| Tutor reja eslatmalari | `tutor/management/commands/send_plan_reminders.py` | Cron'da yo'q |

## 3. GR-01: streak xatosi (P0) — batafsil

**Kod:**
- `Profile.update_streak()` streakni faqat foydalanuvchi **qaytib kelganda** hisoblaydi va kerak bo'lsa 1 ga tushiradi (`accounts/models.py:289-318`).
- Kunlik reset jarayoni yo'q. Natijada nofaol foydalanuvchining `streak` maydoni oxirgi qiymatida muzlab qoladi.

**Oqibat 1 — yolg'on xabar.** Streak saver shartlari: `telegram_id` bor, `streak > 0`, bugun faol emas, va bugun eslatma yuborilmagan (`streak_reminder.py:40-48`). Xabar matni: "⏳ **N kunlik ketma-ketligingiz bugun o'chib qolish xavfida!**" (`:62-65`).

Prod holati:

| Guruh | Soni |
|---|---|
| Telegramga ulangan, `streak > 0`, bugun faol emas | 579 |
| — shundan ≥3 kun nofaol | 575 |
| — shundan ≥14 kun nofaol | 530 |
| Telegramga ulangan, `streak = 0` | **0** |

Ya'ni bir necha hafta oldin to'xtagan foydalanuvchiga har kuni "streakingiz bugun o'chadi" deyiladi. Haqiqatda u allaqachon o'chgan va qaytganda 1 ga tushadi. **Bu yolg'on ma'lumot va ishonchni yo'qotadigan dark pattern** (qasddan bo'lmasa ham).

**Oqibat 2 — bloklashlar.** Oxirgi run'da 244 ta yuborilgan va 419 ta xato. Logda `Forbidden: bot was blocked by the user`. Bot bloklansa, Telegram orqali qayta jalb qilish kanali butunlay yo'qoladi.

**Oqibat 3 — re-engagement o'lik.** Re-engagement sharti `streak=0` (`:147-155`). Telegramga ulangan foydalanuvchilarda bunday holat yo'q, shuning uchun log doim "0 ta o'quvchi topildi" deydi.

**Tuzatish (kichik, S):**
1. "Samarali streak": `last_active_date` < kecha bo'lsa (va freeze yetmasa) 0 deb hisoblash — o'qishda yoki kechki cron'da.
2. Streak saver faqat **kecha faol bo'lib, bugun hali kirmagan** foydalanuvchilarga yuborilsin.
3. Re-engagement shartini `last_active_date` ga o'tkazish, chastotani cheklash (masalan 3, 7 va 21-kun, keyin to'xtash).
4. 403 (bloklangan) javobidan keyin `telegram_blocked_at` belgilanib, keyingi yuborishlar to'xtatilsin. Bu yangi maydon, ya'ni migratsiya talab qiladi. Muqobili: `StreakReminderLog` / kesh orqali.

## 4. Boshqa topilmalar

| ID | Topilma | Dalil | Ustuvorlik |
|---|---|---|---|
| GR-02 | **D1 activation xabari cheksiz.** Shart: ro'yxatdan 18+ soat oldin o'tgan va hech qachon test tugatmagan. Yuqori vaqt chegarasi yo'q; faqat kesh kaliti `retention:d1_act:<id>` takrorni to'xtatadi (TTL tekshirilmadi) | `streak_reminder.py:90-120` | P2 |
| GR-03 | **Win-back matnida FOMO bosimi:** "raqiblaringiz ancha oldinga o'tib ketishdi" | `streak_reminder.py:167-170` | P3 |
| GR-04 | Xabarlarning natijasi (yetkazildi, ochildi, qaytdi) bazada saqlanmaydi | faqat log fayllar | P2 |
| GR-05 | **Tuzatildi (2026-12-11 qayta tekshiruv):** "79% birinchi testni tugatmaydi" faqat `Attempt` jadvalini sanagan. Onboarding allaqachon 7 savollik blitz va sprintga olib boradi: 30 kunda yangi 326 o'quvchidan 227 tasi (70%) savolga javob bergan (blitz 232 foydalanuvchi). Qolgan muammo: onboardingni 176/326 tugatadi | `onboarding/page.tsx`, `DopamineOnboarding.tsx`, `sprint.QuizSession` | P2 |
| GR-06 | Referral deyarli ishlamaydi (30 kunda 3) | `SignupSource` | P3 |
| GR-07 | chatgpt.com eng katta manba — bu SEO/AI ko'rinishi ishlayotganini bildiradi. Kiruvchi sahifalar (`/fanlar`, `/mavzular`, `/testlar`) birinchi testga qanchalik olib borishi o'lchanmaydi | `source_funnel` bor, event yo'q | P2 |

## 5. Retention'ni o'stirish yo'llari (dark pattern'siz)

1. **Birinchi sessiya = 7 savollik diagnostika** (`/dashboard/diagnostic` mavjud) → "3 ta zaif mavzu" → bitta NBA tugmasi. Maqsad: ≥1 test 20.9% → 40%.
2. **Halol streak.** Faqat haqiqiy holatni aytish, eslatmalar soni cheklangan. Kechki eslatma uchun foydali taklif: "bugungi 5 daqiqalik takrorlash: 6 ta savol".
3. **O'sishni ko'rsatish.** Haftalik Telegram xulosasi: "bu hafta Tarixning 2 mavzusida o'sish" (faqat `confidence` yetarli bo'lsa).
4. **Revision yukini kamaytirish** (LE-01): qaytgan o'quvchi "312 ta xato" emas, "bugun 10 ta" ko'rsin.
5. **O'lchash.** Har xabar turi uchun `notification_sent` va keyingi 24 soatda qaytish. Shu bilan qaysi xabar foydali, qaysi biri bloklashga olib kelayotgani ko'rinadi.

## 6. Retention metrikalari (tavsiya)

| Metrika | Ta'rif | Hozir |
|---|---|---|
| Aktivatsiya | Ro'yxatdan 48 soat ichida ≥1 test + natija ko'rish | ≈20.9% (natija ko'rish eventi yo'q) |
| D7 o'qish retention'i | 6–8-kunda o'qish harakati (test, sprint yoki revision) | Hisoblanmaydi (DailyActivity = login) |
| WAL-3 | 7 kunda ≥3 o'qish kuni | 11 (login asosida) |
| WLG (North Star) | [Strategiya auditi §2.3](ILMILDIZI_PRODUCT_STRATEGY_AUDIT.md) | Hisoblanmaydi |
| Bot bloklash darajasi | Xatolar / yuborishlar | 419 / 663 ≈ 63% (oxirgi run, barcha xatolar bloklash emas — taxminiy) |
