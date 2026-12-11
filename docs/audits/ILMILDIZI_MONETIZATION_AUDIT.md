# IlmIldizi — Monetizatsiya auditi

**Sana:** 2026-12-11. **Holat:** faqat o'qish.

---

## 1. Haqiqiy holat (prod)

| Ko'rsatkich | Qiymat |
|---|---|
| `premium.Payment` jami | 19 |
| — test to'lovlari (`admin_note`: "Test to'lov — pul olinmagan (void_test_payments)") | 9 |
| — real urinishlar | 10 (2026-10-27 … 2026-11-02) |
| — real tasdiqlangan | 1 (rol: **teacher**, 150 000 so'm, 2026-10-29) |
| — real rad etilgan | 9 |
| Real to'lov ko'rib chiqish vaqti (`reviewed_at − created_at`) | 0–30 daqiqa: 6 ta; 3.4 kun, 6.7 kun, 6.7 kun, 7.8 kun: 4 ta |
| O'quvchilardan tushum (hammasi) | **0 so'm** |
| 2026-11-02 dan keyingi real to'lov urinishlari | 0 |
| Hozir premium faol o'quvchilar | 1 |
| Tanga bilan mock ochganlar | 2 |
| Premium mock urinishlari, 30 kun | 0 |
| Premium test to'plamlari | 3 / 1 350 |
| Funnel eventlari (noyob foydalanuvchi, hammasi) | `premium_view` 19 → `paywall_view` 5 → `checkout_view` 4 |
| `classroom` (pullik sinf): obuna / to'lov | 0 / 0 |
| Ads: CPM/CPC/CPL flaglari | Hammasi o'chiq |

**Xulosa.** Monetizatsiya hali boshlanmagan. Funnel tepasi juda tor: 30 kunda 19 kishi premium sahifani ko'rgan. To'lov jarayoni ham ishonchsiz: 10 ta real urinishdan 4 tasi 3–8 kun javobsiz qolgan, sahifa esa "5–15 daqiqa" va'da qiladi.

## 2. Tariflar va huquqlar (entitlements vs marketing)

Manbalar: `premium/entitlements.py`; prod `SubscriptionPlan.features_list`; `frontend/src/app/premium/page.tsx`.

| Tarif | Narx | Haqiqiy huquq (kod) | Marketing va'dasi | Mos keladimi |
|---|---|---|---|---|
| PRO — Oylik / 6 oylik / 12 oylik | 29 900 / 90 000 / 150 000 | `ai_tier='pro'`: 150 chat/kun, 20 dars, 20 multimodal; mocklar **ochilmaydi** (`pro_unlocks_all_mocks` faqat legacy uchun) | "AI Mentor: kuniga 150 savol (obunasiz: 30 ta)" | ✅ |
| | | Stress zali, esse limitlari | "Stress zali cheksiz (obunasiz 1 marta)", "AI esse cheksiz (obunasiz 1 ta)" | Tekshirilmadi (`growth` kvotalari) |
| | | — | "Video va audio darslar tayyor bo'lgach — qo'shimcha to'lovsiz ochiladi" | ⚠️ Kelajak va'dasi; kontent yo'q |
| Alohida test | 9 000 | Bitta premium mock'ga umrbod kirish | "Rasmiy sertifikat" | ❌ IlmIldizi rasmiy sertifikat bera olmaydi. "Rasmiy" so'zi davlat imtihoni bilan adashtiradi |
| PRO MAX — Oylik | 89 000 | DBda `is_active=True`, lekin `pro_max_enabled` va `mock_credit_system_enabled` o'chiq, shuning uchun sotuvda yo'q (`plan_on_sale`) | 8 mock kredit/oy | Ko'rinmaydi |
| Premium sahifasi bloklari | — | — | "100% rasmiy format", "To'lovdan so'ng 5 daqiqada", "QR sertifikat — tasdiqlangan natija hujjati" | ❌ "5 daqiqa" real jarayonga zid; "tasdiqlangan hujjat" huquqiy jihatdan noaniq |
| Landing | — | — | "har bir savoldan keyingi darslik sahifasi tahlili" | ❌ kodda yo'q |

## 3. Topilmalar

| ID | Topilma | Ustuvorlik |
|---|---|---|
| MO-01 | O'quvchi tushumi 0; real to'lovlarning 9/10 rad etilgan; ko'rib chiqish 3–7.8 kungacha cho'zilgan | P0 |
| MO-02 | Bajarilmaydigan yoki chalg'ituvchi va'dalar (yuqoridagi ❌ qatorlar) | P1 |
| MO-03 | Qiymat zinapoyasi chalkash: PRO mock ochmaydi, ammo mock — imtihonga tayyorlanuvchi uchun asosiy qiymat. Alohida mock 9 000, PRO 29 900 esa mock'siz | P2 |
| MO-05 | To'lov jarayoni qo'lda: karta o'tkazmasi + chek skrinshoti + moderator. SLA va navbat alerti yo'q | P1 |
| MO-06 | `Payment` jadvalida test va real yozuvlar aralash; KPI'lar ularni ajratishi kerak | P2 |
| MO-04 | MRR, churn, LTV: kod qisman bor (`analytics/overview.py` `revenue_between`, `analytics/business.py` `premium_kpis`), lekin hisoblash uchun ma'lumot yo'q | P3 |
| MO-07 | Ads monetizatsiyasi tayyor (billing, wallet), lekin flaglar o'chiq. Lid uchun o'quvchiga +50 tanga va voyaga yetmaganlar ma'lumoti etik xavf tug'diradi (ET-01) | P1 (etika) |

## 4. MRR / churn / LTV

- **MRR:** 0. Yagona tasdiqlangan to'lov o'qituvchi rolidagi akkauntdan, 12 oylik PRO (150 000 so'm, ≈12 500 so'm/oy ekvivalenti). Bu o'quvchi daromadi emas.
- **Churn:** hisoblab bo'lmaydi (obunachilar yo'q).
- **LTV:** hisoblab bo'lmaydi.
- **Ma'lumot yo'qligi ochiq qayd etiladi.** Bu metrikalar uchun panel ko'rsatkichlari test yozuvlarini chiqarib tashlashi va ≥30 to'lovchi to'planguncha "ma'lumot yetarli emas" deb ko'rsatishi kerak.

## 5. Tavsiyalar

1. **To'lov ishonchi (14 kun).**
   - Yangi to'lov 15 daqiqada ko'rilmasa, ops Telegram'ga alert yuborish (mavjud OPS bot);
   - sahifadagi "5 daqiqa"ni real SLA bilan almashtirish;
   - rad etishda sabab (`admin_note`) majburiy bo'lsin va o'quvchiga ko'rsatilsin.
2. **Va'dalarni tuzatish (7 kun).** "Rasmiy sertifikat" → "IlmIldizi natija hujjati". "Darslik sahifasi tahlili" olib tashlansin. "Video darslar" — sana ko'rsatilmaguncha olib tashlansin.
3. **Soddaroq taklif (30–60 kun).** Bitta PRO: AI limitlari + oyiga N ta mock. Alohida mock saqlansin. PRO MAX DB'da `is_active=False` qilinsin (bu panel orqali bajariladi, egasining qarori).
4. **Qiymat isbotidan keyin narx.** WLG metrikasi bo'yicha o'sish ko'rinmaguncha narx testlari ma'nosiz. Avval to'lov oqimi va aktivatsiya tuzatiladi.
5. **Avtomatik to'lov provayderi** (Click/Payme va h.k.): `docs/payments-spec.md` mavjud. Bu katta ish (L), 61–90 kun oralig'iga tegishli.
