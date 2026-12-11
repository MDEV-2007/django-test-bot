# IlmIldizi — Data science va analitika auditi

**Sana:** 2026-12-11. **Holat:** faqat o'qish. Prod'dan faqat agregat so'rovlar olindi, shaxsiy ma'lumot chop etilmadi.

---

## 1. Xulosa

Domen jadvallari boy va analitik uchun qimmatli: `Attempt`, `AttemptAnswer`, `RevisionAttempt`, `DailyActivity`, `SignupSource`, `Payment`, `LearnerSkillEvent`, `Recommendation`, `AIUsageLog`. Ammo **mahsulot event qatlami juda tor** (15 nom), **metrika ta'riflari versiyalanmagan** va **o'qish natijasi metrikasi (North Star) yo'q**. Ko'p savollarga javob olish mumkin, lekin buning uchun har safar skript yozish kerak bo'ladi.

## 2. Event tracking inventari

Manba: `backend/analytics/tracking.py:15-26`, `frontend/src/lib/analytics.ts`, prod `ProductEvent` (birinchi yozuv 2026-11-03).

| Event | Kim yozadi | Prod (hammasi): soni / foydalanuvchi |
|---|---|---|
| `recommendation_shown` | server (`nba.log_recommendation`) | 179 / 104 |
| `premium_view` | frontend (`premium/page.tsx:86`) | 63 / 19 |
| `recommendation_accepted` | server | 18 / 11 |
| `paywall_view` | server (`tests_app/api.py:383,389,1853`, `growth/views.py:115`) | 16 / 5 |
| `loop_open` | server (`/api/v1/loop/event/`) | 14 / 12 |
| `loop_warmup_continue` | server | 11 / 9 |
| `checkout_view` | frontend (`premium/checkout/[planId]/page.tsx:43`) | 8 / 4 |
| `recommendation_skipped` | server | 7 / 7 |
| `loop_exit` | server | 6 / 6 |
| `loop_completed` | server | 3 / 3 |
| `tutor_plan_generated` | server (`tutor/plans.py:392`) | 2 / 1 |
| `tutor_plan_accepted`, `tutor_task_completed`, `mastery_rewarded`, `parent_invoice_sent` | server | 0 |

**Kuzatuvlar:**
- `props` faqat `feature`, `plan_id`, `source` kalitlarini qabul qiladi (`ALLOWED_PROP_KEYS`). `track_once` orqali yuborilgan schema-versiyali proplar bundan tashqari — buni alohida tekshirish kerak (Not verified).
- `loop_open` 14 ta, lekin 30 kunda 506 ta loop sikli bor. Event sikllarning ~3% ini qamraydi. Demak event yuborish frontendning faqat bitta yo'lida bor, yoki u kech qo'shilgan (2026-11-29). **Loop funnel'ini eventlardan qurib bo'lmaydi.**

### 2.1 Yetishmayotgan eventlar (tracking gaps)

Quyidagilar domen jadvallaridan qisman tiklanadi (◐), yoki umuman tiklanmaydi (✗).

| Event | Nima uchun kerak | Tiklanadimi |
|---|---|---|
| `landing_view`, `cta_click` | Konversiya | ✗ (faqat `SignupSource`) |
| `signup_completed` | Aktivatsiya | ◐ (`Profile.created_at`) |
| `onboarding_step_viewed/completed` | Onboarding uzilishi | ✗ (faqat `has_seen_onboarding`) |
| `test_started`, `test_abandoned` | 79% uzilish sababi | ◐ (`Attempt.is_completed=False`) |
| `result_viewed` | Natijani ko'rganmi | ✗ |
| `explanation_viewed` | Xatodan o'rganish | ✗ (MASTER_PLAN'da A6 sifatida rejalashtirilgan) |
| `revision_session_started/completed` | Takrorlash yuki | ◐ (`RevisionAttempt`) |
| `tutor_message_sent` | Tutor faolligi | ◐ (`TutorMessage`, `AIUsageLog`) |
| `post_created`, `comment_created`, `sos_answered` | Jamiyat | ◐ (jadvallardan) |
| `payment_submitted`, `payment_approved/rejected` | To'lov voronkasi | ◐ (`Payment.status`, `reviewed_at`) |
| `notification_sent/opened` (Telegram) | Win-back | ✗ (faqat log fayl; `StreakReminderLog` faqat streak uchun) |

## 3. Mavjud metrikalar

| Tur | Mavjud hisoblash | Fayl | Holat |
|---|---|---|---|
| Faollik (DAU/WAU/MAU, WAL-3) | Ha | `analytics/growth.py` `activity_summary`; `scripts/prod_product_metrics.py` | Ishlaydi |
| Retention kogortalari | Ha | `analytics/growth.py` `retention_cohorts` | Ishlaydi |
| Aktivatsiya voronkasi | Ha | `analytics/growth.py` `activation_funnel` | Ishlaydi |
| Monetizatsiya voronkasi | Ha | `analytics/growth.py` `monetization_funnel`, `analytics/business.py` | Ma'lumot deyarli yo'q |
| Manba bo'yicha voronka | Ha | `source_funnel` | Ishlaydi |
| Loop voronkasi | Ha | `loop_funnel`, `scripts/prod_loop_funnel.py` | Event qamrovi past |
| O'quvchi o'qish KPI'lari (aniqlik, first-attempt, revision effekti) | Ha, ishonch belgisi bilan | `analytics/learning.py` (`reliability`, `_unavailable`) | Flag `learning_analytics` o'chiq |
| Eksperiment statistikasi | Ha (`two_proportion_p`) | `analytics/stats.py`, `intelligence/models_math/stats.py` | 1 eksperiment, namuna kichik |
| **North Star (o'qish natijasi)** | **Yo'q** | — | Rejalashtirish kerak |
| MRR, churn, LTV | Kod qisman (`revenue_between`) | `analytics/overview.py` | To'lovchi yo'q, ma'nosiz |

`analytics/learning.py` metodik jihatdan yaxshi yozilgan: formula, manba, oyna, `n` va `min_n` ko'rsatiladi; ma'lumot yetmasa "unavailable" qaytaradi. Bu yondashuvni product metrikalarga ham kengaytirish kerak.

## 4. Ma'lumot sifati

| ID | Muammo | Dalil | Ustuvorlik |
|---|---|---|---|
| DS-04 | **Metrika ta'riflari versiyalanmagan.** 2026-12-04 da yozilgan "D30 34.9%" bugungi shu skript natijasiga (2.7%) mos emas. Qaysi biri xato ekani hujjatlanmagan | memory snapshot vs `prod_product_metrics.py` | P1 |
| DS-02 | **Twin eventlari har kecha qayta yaratiladi.** `intel_nightly` → `rebuild` eventlarni o'chirib, qayta yozadi. Natijada `LearnerSkillEvent.created_at` va `id` har kecha o'zgaradi (24 857 eventning hammasi "oxirgi 30 kun" ichida). Vaqt qatori sifatida faqat `observed_at` ishonchli | `intelligence/twin.py` `rebuild`; crontab `intel_nightly`; log: "551 learner(s), 24351 event(s) applied" | P2 |
| DS-03 | **Tanga ledgeri chetlanishlari:** 97 610 va 41 365 (0 XP bilan). Manba bo'yicha ledger yig'indisi bilan solishtirilmagan | prod agregat | P2 |
| DS-05 | **Test va real ma'lumot aralash.** 19 to'lovdan 9 tasi test to'lovi (`void_test_payments` izohi bilan); yagona tasdiqlangan to'lov `teacher` rolidagi akkauntdan. Panel KPI'lari test yozuvlarini chiqarib tashlashi kerak | `premium.Payment.admin_note` | P2 |
| DS-06 | **`DailyActivity` faqat kirishni o'lchaydi** (`record_activity` profilga kirishda). "Faol kun" o'qish faolligini anglatmaydi; WAL-3 ga sahifani ochib chiqib ketganlar ham kiradi | `analytics/tracking.py` `record_activity` | P2 |
| DS-07 | **Kontent metadata bo'shliqlari:** 35.1% savol mavzusiz, 43.9% izohsiz. Mavzu bo'yicha har qanday tahlil ⅓ javoblarni yo'qotadi | prod `Question` | P1 |
| DS-08 | **Retention oynasi ±1 kun** (D7 = 6–8-kun). Bu sanoat ta'riflaridan farq qiladi. Hisobotda ko'rsatilishi kerak | `prod_product_metrics.py` izohi | P3 |
| DS-09 | **Telegram xabar natijalari bazada saqlanmaydi** (faqat log fayl; 419 xato). Win-back samaradorligini o'lchab bo'lmaydi | `/var/log/streak_reminders.log` | P2 |

## 5. Tavsiya etilgan minimal event sxemasi

Mavjud `track_event` / `track_once` va `SERVER_EVENTS` ro'yxatini kengaytirish yetarli; yangi bog'liqlik kerak emas.

```
signup_completed        {source}
onboarding_completed    {target_subject}
test_started            {test_id, kind}
test_completed          {test_id, kind, score_pct}
result_viewed           {attempt_id}
explanation_viewed      {question_id, source}
revision_session_done   {items, correct}
nba_completed           {recommendation_id, action_type}
tutor_message_sent      {mode}
post_created            {post_type}
comment_created         {post_type}
payment_submitted       {plan_id}
payment_reviewed        {plan_id, outcome, minutes_to_review}
notification_sent       {kind, ok}
```

Qoida: har bir event serverda, idempotent (`dedup_key`), `EVENT_SCHEMA_VERSION` bilan yozilsin.

## 6. North Star hisoblash rejasi (WLG)

1. **Kirish:**
   - `DailyActivity` — faqat o'qish harakati bo'lgan kunlar (DS-06): `Attempt`, `QuizSessionAnswer` yoki `RevisionAttempt` bo'lgan kun;
   - `LearnerSkillEvent` (`observed_at` bo'yicha).
2. **Hisob (haftalik):** o'quvchi WLG'ga kiradi, agar:
   - 7 kunda kamida 3 ta o'qish kuni bo'lsa;
   - kamida bitta mavzuda hafta boshi va oxiri orasida `p_mastery` ≥ 0.10 oshgan bo'lsa;
   - shu mavzuda `confidence` ≥ 0.4 bo'lsa;
   - shu mavzudagi kamida bitta to'g'ri javob oldingi to'g'ri javobdan ≥3 kun keyin berilgan bo'lsa (kechiktirilgan tekshiruv).
3. **Joylashuv:** `analytics/growth.py` ichida funksiya + management command; panel'da bitta raqam.
4. **Validatsiya:** WLG o'quvchilari bilan qolganlar orasida keyingi mock natijasini taqqoslash. Mock natijalari to'planganda bu metrika ball bilan bog'liqmi, tekshiriladi.

## 7. Ma'lumot yetishmayotgan joylar (ochiq aytilgan)

- Prod performance metrikalari (p95, xato %) yo'q. Sentry trace sample 0.
- Real imtihon natijalari (DTM/Milliy sertifikat) yo'q, shuning uchun hech qaysi ball bashorati kalibrlanmagan.
- To'lovchi foydalanuvchilar yo'q, shuning uchun MRR/churn/LTV hisoblanmaydi.
- Telegram xabarlarining ochilish yoki bosilish ma'lumoti yo'q.
