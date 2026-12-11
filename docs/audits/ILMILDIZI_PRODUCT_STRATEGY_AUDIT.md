# IlmIldizi — Mahsulot strategiyasi auditi

**Sana:** 2026-12-11. **Holat:** faqat o'qish. Prod raqamlari agregat ko'rinishda olingan ([Executive](ILMILDIZI_EXECUTIVE_AUDIT.md) §2).

---

## 1. Real mahsulot inventari (spec §1)

### 1.1 Backend (Django 6.1 + DRF, ASGI)

| Ilova | Python qatorlari* | Modellar | Vazifasi | Prod holati |
|---|---|---|---|---|
| tests_app | 34 092 (seed ma'lumot bilan) | 21 | Savol, test, urinish, revision, CEFR | Faol, asosiy |
| panel | 7 987 | 5 | Super admin API (`api.py` 5 396 qator), FeatureFlag, AIUsageLog | Faol |
| intelligence | 4 965 | 9 | BKT/IRT/PFA, Twin, NBA, eksperimentlar | Twin faol (`enable_learner_twin=True`) |
| learning | 4 057 | 17 | Mavzu, dars, flashcard, reels, feed, SOS, kitob | Faol (`library` o'chiq) |
| core | 4 064 | 17 | Missiyalar, badge, chest, flaglar, AI client | Faol |
| accounts | 3 572 | 3 | Auth, JWT, rol, MFA, referral | Faol |
| tutor | 3 313 | 7 | Ildizbek | Flaglar: `ildiz_ai_tutor`, `ildizbek_lessons`, `ildizbek_multimodal`, `ildizbek_sos` — hammasi `enabled=False, admin_only=True` |
| telegrambot | 3 228 | 2 | Bot, Mini App, eslatmalar | Faol |
| b2b_ads | 2 851 | 10 | Ads manager, billing, lidlar | `enable_b2b_ads=True`; CPM/CPC/CPL flaglari o'chiq |
| analytics | 2 289 | 4 | DailyActivity, ProductEvent, ball bashorati | Faol |
| classroom | 1 960 | 6 | O'qituvchi obunasi, pullik sinf | Prodda 0 obuna, 0 to'lov |
| teacher | 1 700 | 2 | O'qituvchi paneli | Faol (real o'qituvchilar soni noma'lum) |
| premium | 1 496 | 6 | Tariflar, to'lov, mock kreditlari | Tushum 0 |
| growth | 1 492 | 5 | Esse, kvota, viral duel, ghost replay | Faol |
| learning_loop | 1 465 | 2 | Kunlik 4 bosqichli halqa | 506 sikl / 30 kun |
| battles | 1 244 | 3 | Arena, WebSocket | 74/75 botga qarshi |
| sprint | 946 | 4 | Quiz sessiyalari, xatolar daftari | Faol |
| mockevents | 832 | 6 | Respublika mock tadbirlari | `republic_mock_enabled=True` |
| leaderboard, shop, games, partners, eduexport, dashboard | 300–820 tadan | — | Reyting, do'kon, o'yinlar, hamkorlar, EduIntelligence eksporti | partners o'chiq |

\* Migratsiyasiz `.py` qatorlari, `find | wc -l`.

**API:** `config/urls.py` 32 ta prefiksni ulaydi. Ular orasida `api/auth`, `api/tests`, `api/dashboard`, `api/tutor`, `api/panel`, `api/eduexport/v1` va boshqalar bor.
**WebSocket:** `ws/battles/matchmaking`, `ws/battles/lobby`, `ws/battles/<id>` va `ws/panel/notifications` (`config/asgi.py`).
**SSE:** tutor va mentor stream (`core/streaming.py`).
**Fon ishlari:** `core/background.py`dagi in-process ThreadPool (4 worker) va root crontab'dagi 14 ta management command. Ular orasida `intel_nightly` (01:30), `send_streak_reminders` (20:00), `send_daily_quiz` (19:00), mock sinxronizatsiyasi (har 5 daqiqa) va backup (03:15) bor.
**CI:** `.github/workflows/ci.yml` — backend testlari (SQLite + 4 ta Postgres suite), frontend build va typecheck, zaif bog'liqliklar tekshiruvi.
**Docker:** nginx, frontend, web (gunicorn + UvicornWorker, 4 worker), Postgres 16, Redis 7. Server: 4 CPU, 8 GB RAM, disk 78% band.

### 1.2 Feature flaglar (prod, 2026-12-11)

Ikki xil tizim ishlatiladi:

1. `panel.FeatureFlag` (29 kalit). Yoqilganlari: `ai_mentor`, `battles`, `flashcards`, `games`, `leaderboard`, `learning`, `otm_predictor`, `premium_enabled`, `mock_single_purchase_enabled`, `reels`, `republic_mock_enabled`, `shop`, `sprint`, `study`, `tests`. O'chiqlari: hamma Ildizbek flaglari, `learning_analytics`, `pro_max_enabled`, `mock_credit_system_enabled`, `library`, `partner_program_enabled`, `organizer_platform_enabled`, `b2b_insights_enabled`, `ads_cp*`.
2. `core.SystemFeatureFlags`. Yoqilganlari: `enable_learner_twin`, `enable_b2b_ads`, `enable_stress_simulator`, `enable_cheat_sheet_maps`, `enable_teacher_class_battles`. O'chiqlari: `enable_mastery_rewards`, `enable_parent_radar`.

### 1.3 Frontend (Next.js 16.4.5, React 19.2.8, Tailwind 4, Zustand)

Jami 146 ta `page.tsx`:
- `/panel` — 57 sahifa;
- `/teacher` — 20;
- `/ads-manager` — 19;
- `/tests` — 8;
- `/premium` — 4;
- qolganlari o'quvchi va ochiq sahifalar: `/`, `/login`, `/register`, `/onboarding`, `/dashboard`, `/mentor`, `/feed`, `/reels`, `/study`, `/learning`, `/flashcards`, `/sprint`, `/review`, `/battles`, `/leaderboard`, `/shop`, `/profile`, `/progress`, `/analytics`, `/library`, `/cefr`, `/dtm-test`, `/milliy-sertifikat`, `/fanlar/[slug]`, `/mavzular/[slug]`, `/testlar/[slug]`, `/faq`, `/u/...`, `/pay`, `/design-system`.

**Xulosa.** O'quvchi uchun ~35 sahifa, admin, o'qituvchi va reklama beruvchi uchun ~96 sahifa bor. Muhandislik kuchining katta qismi o'quvchining asosiy halqasiga emas, yordamchi panellarga ketgan.

### 1.4 Amalga oshirilgan va faqat rejalashtirilgan

| Narsa | Holat | Dalil |
|---|---|---|
| BKT Twin, knowledge map, NBA | Ishlaydi (prod) | 5 871 holat, 183 tavsiya |
| Unutish modeli | Kod bor, **kalibrlanmagan** (prior 0.25/0.8) | prod `ModelParameterSet`da `forgetting` yo'q |
| PFA, 2PL IRT | Parametrlar saqlangan; asosiy oqimda ishlatilmaydi | param set'lar: bkt, pfa, irt |
| DKT, CDM/DINA, 3PL | Faqat kod; evidence gate bloklaydi | `intelligence/advanced_models.py` |
| Ildizbek (chat, darslar, multimodal, SOS) | Kod tayyor, faqat adminlar uchun | flaglar; 1 foydalanuvchi |
| Video/audio darslar | Tarif matnida "tayyor bo'lgach" | plan features |
| Darslik sahifasi tahlili (landing va'dasi) | **Kodda yo'q** | backendda grep bo'sh; textbook RAG PDF kutmoqda |
| Ota-ona radari | O'chiq | `enable_parent_radar=False` |
| Mastery XP mukofoti | Kod bor, o'chiq | `enable_mastery_rewards=False` |
| Prerequisite grafi | Ma'lumot yo'q | `nba.py` 4-qoida faqat `Topic.order` |

## 2. Mahsulot strategiyasi (spec §2)

### 2.1 Hozirgi holat diagnozi

1. **Fokussizlik.** Platforma bir vaqtda quyidagilarning hammasi bo'lishga urinadi: test bazasi, AI tutor, ijtimoiy tarmoq (feed, reels, stories), o'yin (arena, games), reklama tarmog'i (ads manager), o'qituvchilar uchun SaaS (classroom) va hamkorlik dasturi. Prodda esa 30 kunda atigi 95 o'quvchi test yechgan.
2. **Haqiqiy kuchli tomon — Tarix.** Savollarning 84.7% va 30 kunlik testlarning 83% Tarixga to'g'ri keladi. Boshqa fanlarda 20–75 tadan savol bor. Mahsulot amalda "DTM/Milliy sertifikat Tarix tayyorgarligi".
3. **Trafik bor, ushlab qolish yo'q.** Oyiga 325 ta yangi ro'yxat bor, eng katta manba chatgpt.com (103). Lekin D7 7.7%. Muammo jalb qilishda emas, birinchi hafta qiymatida.
4. **Qiymat taklifi isbotlanmagan.** O'quvchi "ballim oshdi" degan dalilni ko'rmaydi. Tizimning o'zi ham buni o'lchamaydi (LI-03).

### 2.2 Tavsiya etilgan pozitsiya

"**Milliy sertifikat / DTM Tarixidan zaif mavzularingizni topib, ularni haqiqatan yopadigan yagona platforma.**" Avval bitta fanda isbotlash, keyin kengaytirish. Boshqa fanlar "beta" deb belgilanadi.

### 2.3 North Star metrikasi (o'qish qiymati)

**WLG — Weekly Learners with verified Gain.** Haftada o'qishdan real foyda olgan o'quvchilar soni. O'quvchi hisobga olinadi, agar:

- 7 kunda kamida 3 kun faol bo'lsa (WAL-3);
- kamida bitta mavzuda Twin `p_mastery` ≥ 10 foiz punktga oshgan bo'lsa;
- shu mavzuda `confidence` ≥ 0.4 bo'lsa;
- o'sish **kechiktirilgan tekshiruvda** (≥3 kundan keyingi revision yoki test javobi) tasdiqlangan bo'lsa.

Nega aynan shu: faollikni (WAL-3) va o'rganishni (kechiktirilgan mastery) birga talab qiladi. Bu metrikani XP farming yoki feed postlari bilan ko'tarib bo'lmaydi.

**Hozirgi qiymat:** hisoblanmaydi. WAL-3 = 11, demak WLG ≤ 11. Kechiktirilgan tekshiruv mexanizmi mavjud (RevisionItem `due_at`), lekin uni hisoblaydigan kod yo'q. **Ma'lumot yetishmaydi.**

Yordamchi metrikalar:
- aktivatsiya: 48 soat ichida ≥1 test va natija sahifasini ko'rish;
- D7;
- tavsiyani qabul qilish → 7 kunlik mastery o'zgarishi;
- izohli savollar ulushi;
- to'lovchi konversiyasi.

## 3. 12 ta foydalanuvchi yo'li (spec §3)

Belgilar: ✅ ishlaydi · ⚠️ qisman · ❌ yo'q. "Tracking gap" — kerakli event yo'q.

| # | Yo'l | Holat | Dalil | Tracking gap |
|---|---|---|---|---|
| 1 | Mehmon → landing | ✅ landing ishlaydi (brauzer). ⚠️ va'dalar kodga mos emas (MO-02) | `frontend/src/app/page.tsx` | `landing_view`, `cta_click` yo'q (faqat `SignupSource`) |
| 2 | Ro'yxatdan o'tish | ✅ web + Telegram + Google | `accounts/api*`; `SignupSource` | `signup_started`, `signup_completed` yo'q (jadvaldan tiklanadi) |
| 3 | Onboarding | ⚠️ 53.8% yakunlaydi; maqsad fani 53.8% | `has_seen_onboarding`, `target_subject` | `onboarding_step_*` yo'q |
| 4 | Birinchi test | ❌ asosiy uzilish: yangilarning 20.9% | `Attempt` | `test_started`, `test_abandoned` yo'q |
| 5 | Natija sahifasi | ✅ mavzu bo'yicha tahlil (`feedback` API `intelligence`) | memory PR #44; `/tests/[attemptId]/feedback` | `result_viewed` yo'q |
| 6 | Tavsiya (NBA) | ✅ ishlaydi; qabul 10.4% | `Recommendation` | ✅ shown/accepted/skipped bor; natija yo'q |
| 7 | O'rganish (dars, cheat sheet, tutor) | ⚠️ izohlarning 43.9% yo'q; tutor faqat admin uchun | `Question.explanation` | `explanation_viewed`, `lesson_completed` yo'q |
| 8 | Takrorlash (revision) | ⚠️ navbat 18 465, 30 kunda 270 javob | `RevisionItem` | `revision_session_*` yo'q |
| 9 | O'sish isboti | ❌ o'quvchiga "X mavzuda o'sding" deyilmaydi (knowledge map bor, delta yo'q) | `twin.knowledge_map` | yo'q |
| 10 | Bepul → premium | ❌ o'quvchi to'lovi 0; real 10 urinishdan 9 tasi rad etilgan, tekshiruv 7.8 kungacha cho'zilgan | `Payment` | `premium_view`, `paywall_view`, `checkout_view` bor; `payment_submitted`, `payment_rejected` eventlari yo'q (jadvalda bor) |
| 11 | Win-back | ❌ re-engagement 0 kishiga yuboriladi; streak xabari yolg'on (GR-01) | `telegrambot/services/streak_reminder.py` | yuborish natijasi faqat log faylida |
| 12a | Jamiyat (feed/SOS) | ⚠️ 54 SOS'dan 5 tasida izoh bor | `CommunityPost` | `post_created`, `comment_created` eventlari yo'q |
| 12b | AI tutor | ⚠️ faqat admin; 1 foydalanuvchi | `tutor.*` | `tutor_plan_*` bor; `tutor_message` yo'q (`AIUsageLog` bor) |

**Eng katta uzilish:** ro'yxat → birinchi test (79% yo'qoladi). Undan keyin birinchi test → 3 test (6.5%).

## 4. Raqobat tahlili (spec §15)

Faqat umumiy ma'lum, ommaviy mahsulot yondashuvlari keltirildi. Ichki metrikalar yoki raqamlar o'ylab topilmadi.

| Raqobatchi | Asosiy g'oya | IlmIldizida bormi | Bo'shliq |
|---|---|---|---|
| Duolingo | Juda qisqa kunlik sessiya, bitta aniq "keyingi dars" yo'li | ⚠️ Loop bor, lekin 60 daqiqalik va 4 bosqichli | Kunlik birlik juda uzun; dashboardda bitta yo'l yo'q |
| Khan Academy | Mastery darajalari, mavzu ketma-ketligi | ⚠️ Twin bor, prerequisite yo'q | Prerequisite grafi va mastery challenge yo'q |
| Quizlet | Flashcard + spaced repetition | ⚠️ Flashcard va Leitner bor | Revision qarzi nazoratsiz |
| Brilliant | Interaktiv, muammo orqali o'rganish | ⚠️ Ildizbek darslari (admin) | Ochiq emas |
| Coursera | Sertifikat va tuzilgan kurs | ❌ | "Rasmiy sertifikat" va'dasi xavfli (MO-02) |
| Quizizz | Sinf uchun jonli o'yin | ✅ Class battles, kunlik musobaqa | O'qituvchilarning real ishlatilishi o'lchanmagan |
| Instagram / Facebook | Feed, stories, reels | ✅ hammasi bor | Faollik o'qishga bog'lanmagan; foydalanuvchi bazasi kichik bo'lgani uchun feed bo'sh |

**Xulosa.** Ijtimoiy tarmoq funksiyalarini nusxalash 400 MAU bilan tarmoq effekti bermaydi. Duolingo/Khan yo'nalishi (bitta aniq kunlik yo'l + mastery isboti) IlmIldizining mavjud kodiga eng mos keladi.

## 5. Strategik tavsiyalar (ustuvorlik bo'yicha)

1. **Yangi modul qo'shishni 90 kunga muzlatish.** Ads, partners, classroom, games, stories uchun yangi ish qilinmaydi, faqat xatolar tuzatiladi.
2. **Tarixni "isbotlangan" fan qilish.** Hamma savolga ekspert ko'rgan izoh, hamma savolga mavzu tegi, Tarix uchun prerequisite.
3. **Birinchi 10 daqiqa.** Ro'yxatdan keyin darhol 7 savollik diagnostika, keyin "sizning 3 ta zaif mavzungiz" va bitta tugma.
4. **WLG'ni haftalik hisoblash.** `analytics` ichida bitta management command.
5. **Monetizatsiya:** bitta PRO tarifi (mocklar ichida), oddiy to'lov oqimi, keyin narx testi.
