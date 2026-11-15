# Monetizatsiya — rollout va rollback rejasi

Manba: `bizness.md` 16, 17, 21.5. Kod `main`da; bu hujjat flaglarni yoqish tartibi va
qaytarish yo'li haqida.

## Deploy

1. Deploy oldidan zaxira oling: panel → Tizim → Baza zaxirasi (yoki serverdagi backup skripti).
2. Pull qiling va `web` + `frontend` ni qayta quring (AGENTS.md buyrug'i). Migratsiyalar `web`
   ishga tushganda o'zi qo'llanadi.
3. `docker compose exec web python manage.py seed_premium_plans` — 29 900 / 89 000 / 9 000 narxlar.
4. Tekshirish: `/premium` sahifasi 3 ta faol tarifni ko'rsatadi (PRO MAX hali yashirin),
   `/panel/monetization` va `/panel/growth` → "Biznes KPI" ochiladi.

Deploy bilan darhol o'zgaradigan yagona xulq: **yangi PRO obunasi mock ochmaydi**. Migratsiya
paytida faol PRO bo'lganlar muddati tugaguncha eski huquqni saqlaydi (`legacy_pro_mock_until`).

## Flaglarni yoqish tartibi (panel → Funksiyalar)

Har bosqichdan keyin kamida bir hafta KPI va xatolarni (Sentry, Telegram alert) kuzating.

| # | Flag(lar) | Oldindan | Tekshiriladigan KPI |
|---|---|---|---|
| 1 | `mock_credit_system_enabled`, `pro_max_enabled` | PRO MAX narxini Panel → Tariflar'da tasdiqlang | Faol PRO MAX, kredit ishlatilishi |
| 2 | `organizer_platform_enabled` | Panel → Monetizatsiya → Mock tadbirlar → Tashkilotchi qo'shish | Mock sof natija, refundlar |
| 3 | `ads_cpl_enabled` (keyin `ads_cpc_enabled`, `ads_cpm_enabled`) | Panel → Monetizatsiya → Ads depozitlar → Reklama narxlari | Reklama tushumi, noto'g'ri hodisalar ulushi |
| 4 | `partner_program_enabled` | Hamkor shartnomasi, komissiya foizi | Hamkor komissiyalari |
| 5 | `b2b_insights_enabled` | Faol o'quvchilar soni guruh chegarasidan (AUDIENCE_MIN_BUCKET) katta | — |

## Rollback

- **Xulqni to'xtatish (birinchi yo'l):** flagni o'chiring. Bu faqat yangi xarid/berishni
  to'xtatadi — berilgan kreditlar, obunalar va ledger yozuvlari saqlanadi.
- **Kodni qaytarish:** oldingi commit'ga qaytib qayta quring. Migratsiyalar faqat yangi jadval
  va nullable/default maydon qo'shadi, eski kod ular bilan ishlay oladi — migratsiyani
  orqaga qaytarish shart emas. Ledger jadvallarini o'chirmang: ular pul tarixi.
- **PRO mock qoidasini qaytarish** kerak bo'lsa: `premium/entitlements.py::pro_unlocks_all_mocks`
  — bitta funksiya; ma'lumot migratsiyasi talab qilinmaydi.

## Monitoring

- Barcha superadmin API'lari (`IsSuperAdmin`: `/api/panel/`, `/api/v1/ads-admin/`,
  `/api/v1/partners/admin/`, `/api/mock-events/`, `/api/analytics/growth|business/`) server
  tomonda panel MFA talab qiladi (12 soat). Javob: 403 `{"code": "MFA_REQUIRED"}`; panel
  sahifasi o'zi MFA ekraniga qaytadi. Admin JWT bilan panel API'ni chaqiradigan skript
  bo'lsa, u endi ishlamaydi.
- Sentry: `b2b_ads.services` dagi "Ads charge xatosi" va `mockevents.signals` dagi
  "Sovrin ledgerga yozilmadi" loglari — har biri qo'lda tekshirilishi kerak.
- Hamyon balansi manfiy bo'la olmaydi (DB constraint); constraint xatosi Sentry'da chiqsa —
  parallel yechish bug'i, darhol tekshiring.

## Ochiq qarorlar (bizness.md 20)

To'lov provayderi (Click/Payme) tanlanmaguncha to'lovlar karta + skrinshot; spec'dagi to'lov
holatlari, webhook imzosi va avtomatik refund provayder bilan birga qilinadi. Referral bonus
vaqti, 6/12 oylik PRO narxi, essay narxi va tashqi publisher tarmog'i — biznes qarori kutadi.
