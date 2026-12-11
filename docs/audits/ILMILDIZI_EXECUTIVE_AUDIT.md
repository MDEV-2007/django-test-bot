# IlmIldizi — Ijroiya audit xulosasi (Executive Audit)

**Sana:** 2026-12-11
**Kod holati:** lokal `fix/feed-sos-comments` @ f51b1a8. `origin/main` va prod @ 0e4c411. Farq faqat `backend/tutor/sos.py` va uning testi (7 qator).
**Usul:** faqat o'qish. Kod o'qildi; prod bazasidan faqat agregat so'rovlar olindi (`ssh ilmildizi`, `manage.py shell`). Lokal dev serverda brauzer bilan UI tekshirildi (test hisobi `tutor_demo`).
**O'zgartirilmagan narsalar:** production kod, migratsiya, feature flag, real foydalanuvchi ma'lumoti. Commit, push va deploy qilinmadi.

Bog'liq hisobotlar:
[Mahsulot strategiyasi](ILMILDIZI_PRODUCT_STRATEGY_AUDIT.md) ·
[UI/UX](ILMILDIZI_UI_UX_AUDIT.md) ·
[O'quv tajribasi](ILMILDIZI_LEARNING_EXPERIENCE_AUDIT.md) ·
[Data science](ILMILDIZI_DATA_SCIENCE_AUDIT.md) ·
[Learning Intelligence](ILMILDIZI_LEARNING_INTELLIGENCE_AUDIT.md) ·
[AI / Ildizbek](ILMILDIZI_AI_AUDIT.md) ·
[O'sish va retention](ILMILDIZI_GROWTH_RETENTION_AUDIT.md) ·
[Monetizatsiya](ILMILDIZI_MONETIZATION_AUDIT.md) ·
[Muhandislik va xavfsizlik](ILMILDIZI_ENGINEERING_SECURITY_AUDIT.md) ·
[90 kunlik yo'l xaritasi](ILMILDIZI_90_DAY_ROADMAP.md)

---

## 1. Asosiy xulosa (bir paragraf)

IlmIldizi texnik jihatdan katta va puxta platforma. U 24 ta Django ilova, 146 ta Next.js sahifa va 135 ta backend test faylidan iborat. Unda BKT/IRT asosidagi Learner Twin, NBA, AI tutor, Arena, feed, reels, ads manager va panel bor. Lekin **mahsulot o'quvchiga o'qish qiymatini isbotlay olmayapti va pul ishlamayapti.** Prod raqamlari:

- D7 retention 7.7%, D30 2.7%;
- 7 kunda kamida 3 kun faol bo'lganlar (WAL-3) 1 202 o'quvchidan 11 tasi;
- yangi foydalanuvchilarning atigi 20.9% birinchi testni tugatadi;
- o'quvchidan bir marta ham tasdiqlangan to'lov kelmagan; 2026-11-02 dan beri real to'lov urinishi bo'lmagan.

Funksiyalar soni o'sgan, lekin asosiy halqa zaif. Halqa: "test → natija → aniq tavsiya → o'rganish → takrorlash → o'sish isboti". Bu halqani ta'minlaydigan kontent (izohlar, mavzu teglari) va o'lchov (eventlar, natija tracking) yetarli emas.

Bundan tashqari prodda **ishonchni buzayotgan aniq xato** bor. Streak hech qachon nolga tushmaydi. Shu sabab 14 kundan ortiq kirmagan 530 foydalanuvchiga har kuni "streak bugun o'chib qolish xavfida" degan yolg'on xabar ketmoqda. Qayta jalb qilish xabari esa umuman ishlamayapti.

## 2. Prod raqamlari (2026-12-11, faqat o'qish, agregat)

| Ko'rsatkich | Qiymat | Manba |
|---|---|---|
| Jami o'quvchi | 1 202 | `Profile(role=student)` |
| Yangi ro'yxat, 30 kun / 7 kun | 325 / 73 | `scripts/prod_product_metrics.py` |
| DAU / WAU / MAU | 8 / 106 / 402 | `analytics.DailyActivity` |
| WAL-3 (7 kunda ≥3 faol kun) | 11 | shu skript |
| MAU bo'yicha o'rtacha faol kun / oy | 1.68 | shu skript |
| D1 / D7 / D30 | 18.3% / 7.7% / 2.7% | shu skript (±1 kun oyna) |
| 30 kunlik yangilar: onboarding / ≥1 test / ≥3 test | 53.8% / 20.9% / 6.5% | shu skript |
| Ro'yxat manbasi, 30 kun | chatgpt.com 103, telegram_bot 95, web 68, web_google 40, referral 3 | `SignupSource` |
| Yakunlangan testlar, 30 kun | 252 (95 o'quvchi), shundan Tarix 208 | `Attempt` |
| Premium mock urinishlari, 30 kun | 0 | `Attempt(test__is_premium)` |
| Learning loop sikllari / sandiq olingan | 506 / 10 (2.0%) | `DailyLearningLoop` |
| Battle / botga qarshi | 75 / 74 | `Battle` |
| Revision navbati: faol / o'zlashtirilgan | 18 465 / 1 193 (612 o'quvchi) | `RevisionItem` |
| Revision javoblari, 30 kun | 270 | `RevisionAttempt.answered_at` |
| To'lovlar (hammasi) | 19 ta: 9 tasi test to'lovi (`void_test_payments`), 10 tasi real. Real 10 tadan 1 tasi tasdiqlangan (rol: teacher, 150 000 so'm, 2026-10-29), 9 tasi rad etilgan. 2026-11-02 dan beri real to'lov urinishi yo'q | `premium.Payment` |
| O'quvchi tushumi (hammasi) | 0 so'm | shu |
| Faol savollar / izohsiz / mavzusiz | 1 675 / 736 (43.9%) / 588 (35.1%) | `Question` |
| Tarix ulushi savol bankida | 1 418 / 1 675 (84.7%) | `Question` |
| Twin holatlari / o'quvchi / <3 javobli holat | 5 871 / 571 / 3 403 (58%) | `LearnerSkillState` |
| NBA tavsiyalari: ko'rsatilgan / qabul / o'tkazilgan | 183 / 19 / 7 | `Recommendation` |
| Ildizbek: suhbat / xabar / foydalanuvchi | 9 / 26 / 1 | `tutor.*` |
| AI chaqiruvlari, 30 kun: jami / xato | 4 036 / 453 (11.2%), taxminan $3.36 | `panel.AIUsageLog` |
| SOS postlar / kamida 1 izohli | 54 / 5 | `CommunityPost` |
| Izoh / reaksiya, 30 kun | 3 / 6 | shu |
| Streak > 0, Telegramga ulangan, ≥14 kun nofaol | 530 | `Profile.streak` |
| Oxirgi streak eslatmasi: yuborilgan / xato | 244 / 419 | `/var/log/streak_reminders.log` |

**Ma'lumot ishonchliligi haqida.** Xotirada saqlangan 2026-12-04 snapshotida "D30 34.9%" deyilgan. Shu skript bugun 2.7% beradi. Demak o'sha raqam noto'g'ri hisoblangan yoki boshqa ta'rif bilan olingan. Bu yerda faqat bugungi natija ishlatildi (qarang: DS-04).

## 3. Eng muhim topilmalar (P0/P1)

| ID | Muammo | Dalil | Ustuvorlik |
|---|---|---|---|
| GR-01 | Streak hech qachon 0 ga tushmaydi. Nofaol foydalanuvchilarga har kuni yolg'on "streak xavfda" xabari boradi. Re-engagement shartida `streak=0` bor, shuning uchun u hech kim uchun ishlamaydi | `accounts/models.py:289` `update_streak` streakni faqat qaytganda nolga tushiradi. `telegrambot/services/streak_reminder.py:40-60`, `:147-160`. Prod: 530 ta ≥14 kun nofaol, `streak=0` lar soni 0. Log: Streak 244, Xatolik 419, Re-engagement 0 | **P0** |
| ST-01 | O'qish qiymati isbotlanmagan: D30 2.7%, WAL-3 = 11 | 2-bo'lim | **P0** |
| MO-01 | O'quvchidan tushum yo'q. Real 10 ta to'lov urinishidan 9 tasi rad etilgan; 4 tasi 3–7.8 kun kutgan (sahifada "5–15 daqiqa" va'da qilingan). Premium mock 30 kunda 0 marta ochilgan | `premium.Payment` (`created_at`→`reviewed_at`), `frontend/src/app/premium/page.tsx:173,459` | **P0** |
| CO-01 | Kontent bazasi o'qish halqasini ko'tara olmaydi: 43.9% savol izohsiz, 35.1% mavzusiz, 84.7% Tarix | `Question` agregatlari | **P0** |
| LI-01 | Revision qarzi: 18 465 ta faol element, 30 kunda 270 ta takrorlash. NBA 1-qoidasi doim "revision"ni tanlaydi | `tests_app/api.py:1335-1360`, `intelligence/nba.py` `decide()`. 183 tavsiyadan 99 tasi revision | P1 |
| LI-07 | Prodda ishlayotgan BKT oddiy bazaviy chiziqdan yaxshi emas: hold-out AUC 0.54; log loss 0.695 (baseline 0.674); Brier 0.248 (baseline 0.240). Fit qilingan parametrlar grid chegarasida. Mastery foizlari ilmiy jihatdan ishonchsiz | prod `ModelParameterSet('bkt').metrics`; `intelligence/models_math/bkt.py` `GRID` | P1 |
| AI-04 | SOS'da javob kalitini muallif o'zi kiritadi. Ovoz beruvchi shu kalit bo'yicha "to'g'ri/xato" va +5 XP oladi, Ildizbek esa shu kalitni asoslaydi | `learning/api.py:1699-1712,1926-1952`; `tutor/sos.py:105-110` | P1 |
| LI-02 | Unutish modeli prodda kalibrlanmagan. "Muvaffaqiyatli takrorlash" o'rniga to'g'ri javoblar soni ishlatiladi. NBA unutishni umuman hisobga olmaydi | `intelligence/twin.py` `recall_mastery` (`state.correct`). Prod `ModelParameterSet`: faqat bkt, pfa, irt. `nba.py` xom `p_mastery` bilan ishlaydi | P1 |
| LI-03 | Tavsiyalarning o'qishga ta'siri o'lchanmaydi. `Recommendation`da natija maydoni yo'q, qabul qilish 10.4% | `intelligence/models.py:78-103` | P1 |
| DS-01 | Event tracking juda tor: 15 ta nom, frontend faqat 2 tasini yuboradi. Ro'yxat, onboarding, test boshlanishi, natija ko'rish, tutor va SOS eventlari yo'q | `analytics/tracking.py:15-26`, `frontend/src/lib/analytics.ts` | P1 |
| MO-02 | Marketing va'dalari kod bilan mos emas: "har bir savoldan keyingi darslik sahifasi tahlili" (backendda yo'q), bitta mock tarifida "Rasmiy sertifikat" | `frontend/src/app/page.tsx` landing; prod `SubscriptionPlan.features_list`; backendda grep natijasi bo'sh | P1 |
| PR-01 | Ball bashorati bir-biriga zid: dashboard `estimated_dtm_score`ni ko'rsatadi, mentor esa "model tekshirilmagan, ko'rsatilmaydi" deydi, landing "OTM bashorati"ni reklama qiladi | `analytics/prediction.py`, `frontend/src/app/dashboard/page.tsx:360`, `/mentor` sahifa matni | P1 |
| AI-01 | AI ishonchliligi: 30 kunda 11.2% xato. 59 ta chaqiruv mavjud bo'lmagan `qwen/qwen3.6-27b` modeliga ketgan, nightly tagging Groq kunlik limitini (200k TPD) tugatadi | `AIUsageLog`, `/var/log/ilmildizi-intel-nightly.log` | P1 |
| SE-01 | JWT `localStorage`da saqlanadi va CSP yo'q. XSS bo'lsa, akkaunt to'liq egallanadi | `frontend/src/lib/auth-store.ts:93`; `deploy/`, `next.config.ts`da `Content-Security-Policy` topilmadi | P1 |
| ET-01 | Voyaga yetmaganlar telefon raqamini reklama beruvchiga +50 tanga evaziga beradi. Vasiy roziligi o'quvchining o'zi bosadigan belgi | `b2b_ads/services.py:286-344`, `b2b_ads/views.py:78-79` | P1 |
| UX-01 | Dashboard haddan tashqari yuklangan: 10 dan ortiq raqobatlashuvchi blok, mobil sahifa 4 794 px. Birinchi test tugmasi mobil ekranda ko'rinmaydi | Brauzer (lokal, 375×812) | P1 |
| DS-04 | Metrikalar versiyalanmagan. Twin eventlari har kecha qayta yaratiladi, shuning uchun vaqt qatori sifatida yaroqsiz | `intelligence/twin.py` `rebuild`, crontab `intel_nightly`. Hamma 24 857 event "oxirgi 30 kun"ga tushadi | P1 |

To'liq, takrorlanmagan ro'yxat 5-bo'limda.

## 4. Sohalar bo'yicha baho (0–10)

Ishonch darajalari:
- **Verified**: kod va/yoki prod ma'lumot bilan tasdiqlangan;
- **Partially**: qisman tekshirilgan;
- **Inferred**: bilvosita xulosa;
- **Not verified**: tekshirilmagan.

| Soha | Baho | Asosiy dalil | Ishonch |
|---|---|---|---|
| Mahsulot strategiyasi va fokus | 3 | Juda ko'p yo'nalish (ads, partners, classroom, battles, reels) bor, lekin asosiy halqa isbotlanmagan. D30 2.7% | Verified |
| Aktivatsiya va onboarding | 3 | Yangilarning 20.9% birinchi testni tugatadi | Verified |
| Retention | 2 | D7 7.7%, WAL-3 11. Streak/re-engagement xatosi | Verified |
| O'quv tajribasi (mastery, SRS) | 4 | Leitner + BKT bor, lekin revision qarzi katta, unutish modeli kalibrlanmagan | Verified |
| Learning Intelligence (ilmiy) | 4 | Matematika to'g'ri va testlangan, lekin prod BKT baseline'dan yaxshi emas (AUC 0.54), unutish modeli kalibrlanmagan, 58% holat <3 javob | Verified |
| AI tutor (Ildizbek) | 5 | Prompt himoyasi, fallback, limitlar bor. Prodda 1 foydalanuvchi; golden set o'qituvchi tomonidan ko'rilmagan | Partially |
| Kontent sifati | 2 | 43.9% izohsiz, 35.1% mavzusiz, subject reviewer 0 ta | Verified |
| Social / jamiyat | 3 | 54 SOS, 5 tasida izoh bor. O'qish natijasi bilan bog'lanmagan | Verified |
| Geymifikatsiya | 4 | Ko'p mexanika bor. XP o'qishni emas, faollikni mukofotlaydi; tanga bo'yicha keskin chetlanishlar | Partially |
| Monetizatsiya | 1 | O'quvchi tushumi 0; real to'lovlarning 9/10 rad etilgan; tekshiruv kunlab cho'ziladi | Verified |
| Analitika / data | 3 | 15 ta event; domen jadvallari boy, lekin event qatlami tor | Verified |
| Backend arxitekturasi | 7 | Puxta: atomic, select_for_update, idempotentlik, testlar. Katta monolit fayllar | Verified |
| Frontend arxitekturasi | 6 | Next 16, Zustand, DOMPurify. Token kaliti xatosi, ba'zi sahifalar katta | Partially |
| Infratuzilma va ops | 7 | Backup + offsite, Sentry, UptimeRobot, cron flock. Disk 78% | Verified |
| Xavfsizlik | 6 | MFA, HSTS, throttle (auth), CSRF. CSP yo'q, JWT localStorage'da, community'da rate limit yo'q | Partially |
| Performance | ? | Prod latency metrikasi yo'q (faqat AI o'rtacha 967 ms) | Not verified |
| Accessibility | 5 | Nomsiz tugma va alt'siz rasm 0 ta (dashboard). 7 ta kichik tap target, axe ishlatilmagan | Partially |
| i18n / alifbo | 5 | Render paytida transliteratsiya; kontent va `<title>` eski lotinda, bir ekranda aralash | Verified (lokal) |

## 5. Master topilmalar jadvali (takrorlanmagan)

Murakkablik: S = kichik (1–2 kun), M = o'rta (≤1 hafta), L = katta (>1 hafta).

| ID | Soha | Muammo | Dalil | Foydalanuvchiga ta'siri | Biznesga ta'siri | Ustuvorlik | Murakkablik | Tavsiya |
|---|---|---|---|---|---|---|---|---|
| GR-01 | Retention | Streak 0 ga tushmaydi; yolg'on "xavfda" xabari; re-engagement ishlamaydi | `accounts/models.py:289`; `telegrambot/services/streak_reminder.py:40-60,147-160`; prod 530 / 0; log 244/419/0 | Yolg'on bosim, spam | Bot bloklanadi (419 xato), Telegram kanali yo'qoladi | P0 | S | Streak ko'rsatkichini o'qishda hisoblash (`last_active_date` < kecha bo'lsa 0). Streak saver faqat kecha faol bo'lganlarga. Re-engagement shartini `last_active_date` bo'yicha qilish. 403 olgan foydalanuvchini belgilab, yubormaslik |
| ST-01 | Strategiya | Asosiy halqa isbotlanmagan; D30 2.7% | 2-bo'lim | O'quvchi natija ko'rmaydi | O'sish to'xtaydi | P0 | L | North Star metrikasi va 90 kunlik fokus (roadmap). Yangi modul qo'shishni to'xtatish |
| MO-01 | Monetizatsiya | O'quvchi tushumi 0; real to'lovlarning 9/10 rad etilgan, ko'rib chiqish 3–7.8 kungacha cho'zilgan (va'da 5–15 daqiqa) | `Payment`: 10 real (1 approved, teacher), 9 test; `reviewed_at` farqi; `premium/page.tsx:173,459` | Pul to'lagan kunlab kutadi | Daromad yo'q, ishonch yo'qoladi | P0 | M | Tekshiruv SLA va Telegram alert; rad etish sabablarini (`admin_note`) majburiy qilish; ilg'or bosqichda avtomatik to'lov provayderi |
| CO-01 | Kontent | 736 izohsiz, 588 mavzusiz savol; 84.7% Tarix | `Question` agregatlari | Xatodan o'rganib bo'lmaydi | Boshqa fanlar bo'yicha va'da bajarilmaydi | P0 | L | Izohlarni ekspert tekshiruvidan o'tkazish (SubjectReviewer — 0 ta); landingda faqat Tarixni kuchli deb ko'rsatish |
| LI-01 | O'qish | Revision qarzi 18 465 | `tests_app/api.py:1335-1360`; `nba.py` 1-qoida | Cheksiz "N ta xato" ro'yxati | Motivatsiya tushadi | P1 | M | Kunlik revision limiti (masalan 10–15); eski elementlarni ustuvorlik bo'yicha saralash; NBA'da `due_count` chegarasi |
| LI-02 | Learning Intelligence | Unutish modeli kalibrlanmagan; `state.correct` takrorlash deb olinadi; NBA unutishni bilmaydi | `twin.py` `recall_mastery`; prod param set'lar ro'yxati; `nba.py` | Noto'g'ri "o'zlashtirilgan" holati | Tavsiya sifati past | P1 | M | Faqat turli kunlardagi takrorlarni sanash; `intel_fit_forgetting`ni RevisionAttempt bilan ishga tushirish; NBA 3-qoidasida `recall_mastery` |
| LI-03 | Learning Intelligence | Tavsiya natijasi o'lchanmaydi | `Recommendation` modelida outcome yo'q | — | Learning value isbotlanmaydi | P1 | M | Qabuldan keyingi 7 kun ichidagi mastery o'zgarishini hisoblaydigan offline hisobot (`tutor/lessons.py` `learning_gain` naqshi bo'yicha) |
| LI-07 | Learning Intelligence | Prod BKT baseline'dan yaxshi emas (AUC 0.54, log loss 0.695 vs 0.674); parametrlar grid chegarasida | `ModelParameterSet('bkt').metrics` | Noto'g'ri mastery foizlari | Tavsiyalar asossiz | P1 | M | Mavzu teglaridan keyin fan bo'yicha qayta fit; baseline'dan yaxshi bo'lmaguncha foiz o'rniga 3 daraja |
| AI-04 | AI / Social | SOS kalitini muallif kiritadi; XP va AI izohi shu kalitga tayanadi | `learning/api.py:1699-1712,1926-1952`; `tutor/sos.py` | Noto'g'ri javob "to'g'ri" deb o'rgatiladi | Ishonch | P1 | S | Qo'lda kiritilgan SOS'da XP va AI izohi yo'q; bank savollarida kalit bankdan |
| LI-04 | Learning Intelligence | 58% Twin holati <3 javobga tayanadi; barcha mavzular uchun bitta global BKT parametri | prod; `twin.py` `bkt_params()` | "Taxminiy" belgisi ko'p | Ishonch past | P2 | M | Mavzu tegini ko'paytirish (CO-01) birinchi; per-subject parametr faqat dalil yetganda |
| LI-05 | Learning Intelligence | adaptive-revision eksperimenti juda kichik (13 va 14) | `ExperimentAssignment` | — | Noto'g'ri xulosa xavfi | P2 | S | Quvvat hisobi; minimal namuna yetmaguncha xulosa chiqarmaslik |
| LI-06 | Learning Intelligence | Prerequisite ma'lumotlari yo'q; yangi mavzu faqat `Topic.order` bo'yicha tanlanadi | `nba.py` 4-qoida | Mantiqsiz ketma-ketlik | — | P2 | M | Tarix uchun ekspert prerequisite ro'yxati |
| DS-01 | Analitika | 15 ta event; funnel eventlari yo'q | `analytics/tracking.py`; frontend 2 chaqiruv | — | Qaror qabul qilib bo'lmaydi | P1 | M | Minimal event sxemasi (DS hisobotida 20 ta event) |
| DS-02 | Analitika | Twin eventlari har kecha o'chirilib qayta yoziladi | `twin.py` `rebuild`; `intel_nightly` | — | Vaqt qatori va audit yo'qoladi | P2 | M | Nightly faqat yangi kuzatuvlarni qo'llasin; to'liq rebuild faqat versiya o'zgarganda |
| DS-03 | Analitika | Tanga bo'yicha chetlanishlar (97 610; 41 365 tanga 0 XP bilan) | prod agregat | Leaderboard/shop adolati | Iqtisod buziladi | P2 | S | Tanga ledgerini auditlash (manba bo'yicha yig'indi) |
| DS-04 | Analitika | Metrika ta'riflari versiyalanmagan (D30 34.9% va 2.7%) | memory snapshot va bugungi skript | — | Noto'g'ri qarorlar | P1 | S | Metrika ta'riflarini bitta faylda (`analytics/metrics.py`) saqlash va snapshot'larga versiya qo'yish |
| PR-01 | Ishonch | Ball bashorati sahifalar orasida zid | `analytics/prediction.py`; dashboard; mentor | Chalkash | Ishonch yo'qoladi | P1 | S | Bitta siyosat: kalibrlanmaguncha ballni hamma joyda "taxminiy oraliq" sifatida ko'rsatish yoki hamma joyda yashirish |
| MO-02 | Monetizatsiya | Bajarilmaydigan va'dalar ("darslik sahifasi", "Rasmiy sertifikat", "video darslar tayyor bo'lgach") | landing; plan features | Aldangan his | Qaytarish/reputatsiya | P1 | S | Matnlarni haqiqiy imkoniyatlarga moslash |
| MO-03 | Monetizatsiya | Qiymat zinapoyasi chalkash: PRO mock ochmaydi, PRO MAX DBda aktiv, lekin flag o'chiq | `premium/entitlements.py:24-40`, `:63-67`; prod flags | Nima sotib olayotganini tushunmaydi | Konversiya past | P2 | S | 2 tarif: Bepul va PRO (mocklar ichida); PRO MAX'ni olib tashlash |
| MO-04 | Monetizatsiya | MRR/churn/LTV hisoblanmaydi (to'lovchi yo'q) | `analytics/revenue*`; 0 tushum | — | — | P3 | S | To'lovchi paydo bo'lganda hisobotlar |
| AI-01 | AI | 11.2% xato; mavjud bo'lmagan model; TPD tugaydi | `AIUsageLog`; nightly log | Javob yo'q / sifat past | Xarajat va obro' | P1 | S | Model ro'yxatini startup'da tekshirish; tagging va o'quvchi trafigiga alohida kvota |
| AI-02 | AI | Ildizbek amalda sinalmagan (1 foydalanuvchi); golden set ko'rib chiqilmagan | prod tutor jadvallari; `tutor/eval/golden_set.json` | — | Ishga tushirish xavfi | P2 | M | O'qituvchi tomonidan ko'rilgan 50+ case; beta 20–50 o'quvchi |
| AI-03 | AI | AI izohlar va SOS javoblari ekspert tekshiruvisiz (reviewer 0) | `SubjectReviewer` 0; memory: Tarixdagi faktik xatolar | Noto'g'ri bilim | Huquqiy/obro' xavfi | P1 | M | Faqat tasdiqlangan izohlarni "izoh" sifatida ko'rsatish; AI matnlarida ogohlantirish saqlansin |
| SO-01 | Social | SOS ishlamaydi (5/54 izohli); 30 kunda izohlar soni 3 | `CommunityPost` | Yordam olmaydi | Feed qiymatsiz | P2 | M | SOS'ni Ildizbek javobi + tasdiqlangan izoh bilan yopish; feed'ni o'qish natijalariga bog'lash |
| SO-02 | Social | Post uchun +15 XP; community endpointlarida throttle yo'q | `learning/api.py:1343`; `settings.py:553` | Spam | Moderatsiya yuki | P2 | S | XPni faqat foydali deb belgilangan javob uchun berish; scope throttle |
| SO-03 | Moderatsiya | Bitta `child_safety` shikoyati postni darhol yashiradi | `learning/api.py:2093` | Suiiste'mol | — | P3 | S | Saqlansin, lekin bitta foydalanuvchining shikoyat sonini cheklash |
| GA-01 | Geymifikatsiya | Kunlik vazifalarda Arena +200 XP, dars +100 XP; 75 battle'dan 74 tasi botga qarshi | UI (lokal); `Battle` | O'qish o'rniga faollik | — | P2 | S | XPni mastery o'sishiga bog'lash (`enable_mastery_rewards` OFF) |
| GA-02 | Geymifikatsiya | Learning loop sandig'i 2% siklda olinadi | `DailyLearningLoop` | Halqa juda uzun (60 daqiqa) | — | P2 | M | 15 daqiqalik bitta raund = to'liq sikl |
| UX-01 | UI/UX | Dashboard yuklangan; mobil 4 794 px | brauzer | Nima qilishni bilmaydi | Aktivatsiya past | P1 | M | Bitta asosiy CTA (NBA) + 2–3 ikkinchi darajali blok |
| UX-02 | UI/UX | Tur (tour) har sahifada qayta chiqadi va kontentni yopadi | brauzer: `/dashboard`, `/feed` | Bezovta | — | P3 | S | Birinchi ko'rishdan keyin serverda saqlash |
| I18N-01 | i18n | Yangi alifbo faqat UI'da; kontent va `<title>` eski lotinda; bir ekranda aralash | brauzer `/feed` (SOS kartasi), tab sarlavhasi | O'qish qiyin | Professional ko'rinish yo'q | P2 | M | Yo kontentni ham konvertatsiya qilish, yo foydalanuvchiga tanlov berish. Alifboning rasmiy holati tekshirilmagan |
| FE-01 | Frontend | Telegram Mini App refresh tokenni boshqa kalitga yozadi | `TelegramProvider.tsx:92-93` va `auth-store.ts:62-63` | 60 daqiqadan keyin sessiya muammosi (taxmin) | Mini App retention | P2 | S | `setSession` ishlatish |
| SE-01 | Xavfsizlik | JWT localStorage'da + CSP yo'q | yuqorida | XSS = akkaunt o'g'irlanishi | — | P1 | M | Avval CSP (report-only), keyin httpOnly refresh cookie |
| SE-02 | Xavfsizlik | Community/tutor endpointlarida DRF throttle yo'q | `settings.py:553` ("global throttle yo'q") | Spam | DB yuki | P2 | S | `throttle_scope` qo'shish |
| ET-01 | Etika/huquq | Voyaga yetmaganlar raqamini tanga evaziga reklama beruvchiga berish | `b2b_ads/services.py` | Shaxsiy ma'lumot xavfi | Huquqiy xavf | P1 | S | Lid uchun tangani olib tashlash; vasiy tasdig'ini haqiqiy qilish (masalan ota-ona Telegram tasdig'i) |
| EN-01 | Muhandislik | CI testlari asosan SQLite'da, prod Postgres | `.github/workflows/ci.yml` | — | Prodga xos xatolar o'tib ketadi | P2 | M | To'liq suite'ni Postgres'da ham ishlatish |
| EN-02 | Muhandislik | Fon ishlari in-process ThreadPool'da; to'lib qolsa tashlab yuboriladi | `core/background.py` | Kechikkan mastery | — | P3 | S | Hozircha yetarli; nightly backfill'ni monitoring qilish |
| EN-03 | Muhandislik | Ikki xil flag tizimi; `admin_only` superadmin uchun `is_enabled`ni chetlab o'tadi; `.update()` keshni tozalamaydi | `tutor/flags.py`, `panel/models.py:181`, `core.SystemFeatureFlags` | — | Noto'g'ri rollout | P2 | S | Hujjatlash + panelda holatni aniq ko'rsatish |
| EN-04 | Muhandislik | `panel/api.py` 5 396 qator | `wc -l` | — | Xatolik ehtimoli | P3 | L | Faqat tegilganda bo'laklarga ajratish |
| OP-01 | Ops | Server diski 78% to'lgan | `df -h` | — | To'lib qolsa ishdan chiqadi | P2 | S | Media/log rotatsiya, alert |
| A11Y-01 | Accessibility | Mobil dashboardda 7 ta <32px tap target; to'liq audit yo'q | brauzer JS tekshiruvi | Motorikasi cheklanganlar uchun qiyin | — | P3 | S | axe + 44px qoida |

## 6. Kuchli tomonlar (adolat uchun)

- Pul operatsiyalari puxta: atomic, `select_for_update`, idempotentlik kalitlari (`premium/entitlements.py`, `b2b_ads/billing.py`).
- Learning Intelligence halol yozilgan. Taxminlar `[HYPOTHESIS]`, `[ENG]` deb belgilangan, UI'da "taxminiy" yorlig'i bor, evidence gate'lar DKT/CDM/3PL'ni bloklaydi (`intelligence/advanced_models.py`).
- Tutor suhbatlari o'qish dalili sifatida hisoblanmaydi. Bu to'g'ri qaror (`tutor/lessons.py:286-306`). Prompt injection'ga qarshi qoidalar va ma'lumotni `<<< >>>` bilan ajratish bor (`tutor/chat.py:27-60,146-163`).
- Ops yetuk: shifrlangan backup + Backblaze B2 (bugun "backup ok"), Sentry, Telegram ops alert, cron'da `flock`.
- Mentor ball bashoratini "tekshirilmagan" deb ochiq aytadi. Bu ishonch uchun to'g'ri yondashuv (faqat boshqa sahifalarga ham yoyish kerak).

## 7. Nima qilish kerak (qisqa)

1. **1–15 kun:** GR-01 (streak), MO-02 va PR-01 (va'dalar), AI-01 (model konfiguratsiyasi), DS-01 (minimal eventlar).
2. **16–30 kun:** dashboardni bitta asosiy harakatga qisqartirish (UX-01), revision limiti (LI-01), to'lov oqimi (MO-01).
3. **31–90 kun:** Tarix kontentini ekspert bilan to'ldirish, unutish modelini kalibrlash, tavsiya natijasini o'lchash, North Star bo'yicha haftalik hisobot.

Batafsil: [ILMILDIZI_90_DAY_ROADMAP.md](ILMILDIZI_90_DAY_ROADMAP.md).

## 8. Cheklovlar

- Prod performance metrikalari (p95 latency, xato foizi) olinmadi. Bunday metrika manbasi yo'q (Sentry faqat xatolar uchun, trace 0).
- UI tekshiruvi lokal dev serverda va lokal test ma'lumotlarida qilindi. Prod UI login bilan ochilmadi.
- Panel (`/panel`) MFA talab qiladi, brauzerda tekshirilmadi.
- Raqobatchilar haqida faqat umumiy ma'lum yondashuvlar ishlatildi. Ularning ichki metrikalari keltirilmadi.
