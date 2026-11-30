# IlmIldizi — Product Audit (1-bosqich)

Sana: 2026-11-29. Asos: `main` (c2c004a) kodi, `docs/audit/STUDENT_AUDIT.md` (2026-11-03),
prod bazasi (agregat raqamlar, 0.1-bo'lim). 1–2 va M-bo'limlardagi ba'zi kontent raqamlari
lokal bazadan — prod raqami farq qilsa, 0.1-bo'lim ustun.

Har modul uchun 6 savol: **Bor** · **Qanday bo'lishi kerak** · **Muammo** · **Yetishmaydi** ·
**10/10 uchun** · **Isbot (test)**.

---

## 0. Asosiy xulosa (bir sahifada)

1. **Mahsulot hajmi biznesdan 5–10 baravar katta.** 22 ta Django ilova, ~110 model,
   o'quvchi menyusida 16 ta bo'lim, alohida Super Admin, O'qituvchi, Ads Manager, Mock
   tashkilotchi, Partner panellari. Bitta asoschi uchun bu — fokus emas, tarqoqlik.
2. **Kontentning o'zi fokusni aytib turibdi.** Prodda 2243 savoldan **1851 tasi (83%)
   Tarix**, 30 kunlik testlarning 81% Tarix. Ya'ni mahsulot amalda
   "Tarix — Milliy sertifikat / DTM" platformasi, lekin interfeys 7 fanli umumiy platforma
   kabi gapiradi.
3. **Avvalgi auditdagi eng xavfli P0'lar (soxta natija, soxta lenta, sprint bahosi,
   battle tugmasi) asosan tuzatilgan.** Qolgan: landing/OG rasmda "178.4" namunasi,
   tangaga premium mock chiptasi (450 tanga), kontent sifati (40% savol tushuntirishsiz).
4. **O'lchash yo'q — shuning uchun "isbotlangan" narsa ham yo'q.** `ProductEvent`
   faqat 4 ta hodisani yozadi (`paywall_view`, `premium_view`, `checkout_view`,
   `parent_invoice_sent`). Aktivatsiya voronkasi (ro'yxat → onboarding → 1-test →
   2-kun qaytish), D30, kontent sifati signallari umuman yozilmaydi. D1/D7 kogorta
   (`analytics/growth.py`) bor — bu yaxshi asos.
5. **"Adaptiv" va "AI learning path" hozircha nom, mexanizm emas.** Loop mavzusi =
   "oxirgi xato qilingan savolning mavzusi" evristikasi (`learning_loop/views.py:309-338`).
   "Spaced repetition" deck'da (`RevisionItem`) takrorlash sanasi/interval yo'q — faqat
   `mastered` bayrog'i. IRT/Elo/bilim grafi yo'q.
6. **Savolda manba yo'q.** `Question` modelida `source`, `verified_by`, `verified_at`
   maydonlari yo'q; o'quvchi savoldagi xatoni xabar qila olmaydi (faqat community
   postlarda report bor). "Ishonchli manbali baza" da'vosini hozir isbotlab bo'lmaydi.

**Tavsiya etiladigan fokus (gipoteza, tasdiqlash kerak):**
> *"Tarixdan Milliy sertifikat / DTMga tayyorlanayotgan 10–11-sinf o'quvchisi uchun:
> 10 daqiqalik diagnostika → har kuni 15 daqiqalik shaxsiy mashg'ulot → har hafta
> real ball prognozi o'sishini ko'rish."*

North Star metrika taklifi: **haftasiga ≥3 kun mashq qilgan o'quvchilar soni (WAL-3)**,
yordamchi — 4 haftada prognoz ballining o'rtacha o'sishi.

---

## 0.1 Prod raqamlari (2026-11-29, `scripts/prod_product_metrics.py`)

Faqat o'quvchilar (`role='student'`). `DailyActivity` 2026-08-23 dan yoziladi.

| Ko'rsatkich | Qiymat | Izoh |
|---|---|---|
| Jami o'quvchi | 1080 | 30 kunda +280, 7 kunda +75, kuniga ~10 |
| DAU / WAU / MAU | 16 / 107 / 371 | DAU/MAU = 4% — "kundalik odat" yo'q |
| **WAL-3** (7 kunda ≥3 faol kun) | **6** | North Star hozir deyarli nol |
| Oyiga o'rtacha faol kun | 1.84 | |
| D1 / D7 / D30 | 18.3% / 8.0% / 2.6% | Maqsad: 40 / 20 / 10 |
| Onboarding ko'rgan (30 kunlik yangilar) | 50.7% | Yarmi onboardingga ham yetmaydi |
| ≥1 test yakunlagan | 22.1% | **Aktivatsiyadagi eng katta yo'qotish** |
| ≥3 test yakunlagan | 6.8% | |
| Learning loop boshlagan | ~~65.0%~~ **7.3%** | 65% — dashboard ochilganda avtomatik yaratilgan qatorlar edi; haqiqiy start (sprintga o'tish) 259 dan 19 o'quvchi — `LOOP_FUNNEL_2026-11-29.md` |
| Loop yakunlangan (o'quvchi) | **8 / 19 boshlagan (42%)** | Asosiy yo'qotish boshlashda, yakunlashda emas |
| Maqsad fani tanlangan | 39.6% | |
| Testlar fan bo'yicha (30 kun) | Tarix 207 / 255 (81%) | Ona tili 24, Matematika 14 |
| Battle | 69, shundan 66 botga qarshi | Jonli PvP amalda ishlatilmaydi |
| Revision deck faol / o'zlashtirilgan | 16 943 / 1199 (7%) | Deck to'planadi, tozalanmaydi |
| **Tasdiqlangan to'lovlar (jami)** | **2 ta, 105 000 so'm, 1 ta to'lovchi** | Monetizatsiya isbotlanmagan |
| 30 kun to'lov statuslari | 1 approved, **6 pending**, 3 rejected, 1 skrinshot kutilmoqda | 6 ta to'lov ko'rib chiqilmagan |
| Paywall → premium → checkout (noyob) | 3 → 13 → 3 | |
| Premium mock urinishlari (30 kun) | 0 | 3 ta premium to'plam |
| Faol savollar | 2243 (Tarix 1851 = 83%) | Ona tili 135, Matematika 90, Ingliz 75 |
| Tushuntirishsiz savollar | 899 (40%) | |
| Test to'plamlari | 1300 | Savol sonidan ko'p ko'rinadi — avtomatik yaratilganlarini tekshirish kerak |
| "Demo savol" | 0 | Prodda yo'q — tuzatish ro'yxatidan olindi |

**Ro'yxatdan o'tish manbalari (30 kun, 251 tasi belgilangan):** chatgpt.com **88 (35%)**,
telegram_bot 74, web 53, web_google 22, tarix_ads 7, seo_milliy 3, referral 2, seo_dtm 2.

### Raqamlar nimani aytadi

1. **Taxmin tasdiqlandi: muammo retention va aktivatsiyada.** Har 100 yangi o'quvchidan 22 tasi
   bitta test yechadi, 3 tasi 30-kunda qaytadi. Yangi funksiya emas, birinchi 10 daqiqa va
   birinchi hafta tuzatilishi kerak.
2. **Learning loop deyarli boshlanmaydi.** Loop olgan 259 o'quvchidan 19 tasi (7.3%) sprintga o'tadi,
   boshlaganlarning 42% yakunlaydi. Batafsil: `LOOP_FUNNEL_2026-11-29.md`.
3. **Eng katta o'sish kanali — kutilmagan: ChatGPT (35%).** Odamlar ChatGPT'dan "Milliy
   sertifikat tarix test" so'rab IlmIldizi'ga kelmoqda. Bu kanal bepul va o'smoqda — AI
   qidiruv uchun kontent (GEO) strategik ustuvorlik bo'lishi kerak. Referal (2) va reklama (7)
   deyarli ishlamaydi.
4. **Fokus raqam bilan tasdiqlandi:** testlarning 81% va kontentning 83% Tarix.
5. **Monetizatsiya hozir nol:** 1080 o'quvchidan 1 ta to'lovchi. Bundan tashqari **6 ta to'lov
   ko'rib chiqilmay turibdi** — bu bugun hal qilinadigan ops muammosi (pul va ishonch yo'qotilmoqda).
6. **Jonli PvP, premium mock, revision deck** — ishlatilmayapti yoki noto'g'ri ishlayapti;
   "yashirish/birlashtirish" tavsiyasi raqam bilan tasdiqlandi.

---

## 1. Inventar: nima bor va qaysi qatlamga tegishli

| Qatlam | Modullar | Hukm |
|---|---|---|
| **Yadro (qiymat)** | tests_app (test, exam, natija), learning_loop, sprint/xatolar, analytics (mastery, prognoz), mentor (AI) | Kuchaytirish |
| **Retention dvigateli** | core (missiyalar, streak, sandiq, bildirishnoma), telegrambot, leaderboard | Soddalashtirish, yadroga bog'lash |
| **Chalg'ituvchi** | battles + growth (ghost arena, viral duel, live republic), games, feed/community, reels, library, shop bezaklari | Yashirish yoki muzlatish |
| **Monetizatsiya** | premium (tarif, PRO MAX kredit, promo), classroom to'lovlari, mockevents, b2b_ads, partners | Bittasini isbotlash, qolganini muzlatish |
| **Ichki / ops** | panel, teacher, eduexport, dashboard (admin) | Saqlash, yangi ish qo'shmaslik |

Lokal raqamlar: 7 fan, 22 mavzu, 66 test to'plami, 1108 savol, 22 dars, 6 reel, 0 kitob.

---

## 2. Modullar bo'yicha audit

### M1. Landing + Onboarding + Diagnostika
- **Bor:** Landing (Registon hero, BentoGrid, interaktiv savol), 7 savollik "Dofamin Blits"
  onboarding, natija endi haqiqiy javoblardan (`DopamineOnboarding.tsx:262`). `Profile.target_subject` bor.
- **Qanday bo'lishi kerak:** 60 soniyada "bu nima va menga nima beradi" tushunarli; onboarding
  fan, maqsad (sertifikat/DTM), imtihon sanasi va maqsad ballni so'raydi; 10–15 savollik
  diagnostika mavzular bo'yicha boshlang'ich xaritani beradi.
- **Muammo:** Landingda 7 fan va ko'p funksiya sanaladi — asosiy va'da yo'qoladi. "178.4"
  namunasi landing, hero quiz va OG rasmda (`BentoGrid.tsx:71`, `HeroInteractiveQuiz.tsx:116`,
  `opengraph-image.tsx:191`) — "namuna" deb yozilgan, lekin OG rasmda izoh yo'q.
  Onboarding maqsad/sana/hududni so'ramaydi. 7 savol mavzu xaritasi uchun yetmaydi.
- **Yetishmaydi:** `Profile`da `exam_date`, `target_score` yo'q. Diagnostika natijasi
  mastery'ning boshlang'ich nuqtasi sifatida saqlanmaydi.
- **10/10:** Bitta va'dali landing (Tarix + sertifikat). Onboarding: fan → maqsad → sana →
  10–15 savollik diagnostika (har mavzudan 1–2) → "zaif 3 mavzu + 1-kunlik reja" ekrani.
- **Isbot:** 5 ta begona o'quvchiga landingni 10 soniya ko'rsatib "bu nima?" deb so'rash
  (≥4/5 to'g'ri javob). Voronka: ro'yxat → onboarding tugatish ≥70%, → 1-mashg'ulot ≥60%.

### M2. Dashboard ("keyingi qadam")
- **Bor:** `app/dashboard/page.tsx` da ~20 komponent: PastelHero, StatBento, MagneticLoopCard,
  MissionsCard, NextSteps, IldizbekCard, Chest, UpcomingCard, RegionPrompt, Notifications...
- **Qanday bo'lishi kerak:** Ochilganda bitta katta tugma — "Bugungi 15 daqiqa"; ostida
  progress (prognoz ball, streak) va ko'pi bilan 2 ta ikkinchi darajali blok.
- **Muammo:** Hamma narsa bir vaqtda "muhim". Loop, missiyalar, sandiq, tavsiyalar, duel,
  reklama — foydalanuvchi qaror qilishi kerak, mahsulot emas.
- **Yetishmaydi:** "Bugungi reja tugadi" holati (foydalanuvchiga to'xtash nuqtasi).
- **10/10:** 3 blok: (1) Bugungi mashg'ulot CTA, (2) Ball prognozi + haftalik o'sish,
  (3) streak/kalendar. Qolgani — profil yoki alohida sahifa.
- **Isbot:** Dashboarddan asosiy CTA bosish ulushi (event kerak) ≥60%; A/B: hozirgi vs 3-blok.

### M3. Test dvigateli (tests_app) — platforma yuragi
- **Bor:** Kuchli: MCQ, matching, guruh savollar, gap_fill, TFNG, writing, ExamSection,
  CEFR imtihon ekrani, PDF/JSON import, `content_version`/`content_hash`, `QuestionRevision`,
  attempt row-lock, natija va AI feedback. 33k qator kod.
- **Qanday bo'lishi kerak:** Real imtihon formatiga 1:1 mos simulyatsiya; har savol manbali,
  tekshirilgan, tushuntirishli.
- **Muammo:** Texnik jihatdan eng yetuk modul, lekin kontent bilan bog'liq ishonch dalillari
  yo'q (M8). Natija sahifasida ~15 CTA (STUDENT_AUDIT §5).
- **Yetishmaydi:** Savol bo'yicha statistika (qiyinlik indeksi = to'g'ri javob ulushi,
  diskriminatsiya) — `difficulty` hozir qo'lda qo'yilgan matn, hammasi "O'rtacha".
- **10/10:** Har savol uchun empirik qiyinlik (p-value) va "shubhali savol" bayrog'i
  (p < 0.15 yoki diskriminatsiya manfiy). Natija sahifasi: ball → zaif mavzular → 1 CTA
  ("xatolarni ishlash").
- **Isbot:** Har oyda shubhali savollar ro'yxati < 3%; natija sahifasidan "xatolarni ishlash"
  bosish ≥40%.

### M4. AI feedback + Mentor
- **Bor:** `AIFeedback` (zaif/kuchli mavzu, tavsiya, prognoz), AI mentor chat (Groq),
  AI ishlatish logi va kvotalari, open-answer grading.
- **Qanday bo'lishi kerak:** AI tavsiyasi aniq harakatga aylanadi ("Mavzu X dan 10 savol —
  boshlash"), tili toza o'zbekcha, "siz" murojaati.
- **Muammo:** Tavsiyalar matn sifatida qoladi, keyingi mashg'ulotga avtomatik ulanmaydi.
  Avval kirill harflar va "sen" murojaati qayd etilgan.
- **Yetishmaydi:** AI javob sifati bahosi (foydalanuvchi 👍/👎), hallucination nazorati
  (tarix faktlari uchun manbaga tayanish).
- **10/10:** AI = rejalashtiruvchi: diagnostika + xatolar asosida ertangi mashg'ulotni tuzadi.
  Mentor javoblari savolning `explanation` va manbasiga tayanadi.
- **Isbot:** 👍 ulushi ≥80%; 50 ta tasodifiy mentor javobini ustoz tekshiradi — fakt xatosi ≤2%.

### M5. Xatolar ustida ishlash (sprint, revision, mistakes, flashcards)
- **Bor:** `RevisionItem`, `UserMistakeNotebook`, sprint "qasos" rejimi, flashcard "Xatolar banki",
  `/tests/mistakes`, `/tests/revision`. Sprint bahosi tuzatilgan, javob serverda tekshiriladi.
- **Qanday bo'lishi kerak:** Bitta "Xatolarim" joyi; savol to'g'ri vaqtda qaytadi (1, 3, 7, 14 kun).
- **Muammo:** 3–4 ta parallel "xatolar" tushunchasi. `RevisionItem`da `due_at`/interval yo'q —
  bu spaced repetition emas, oddiy ro'yxat.
- **Yetishmaydi:** Takrorlash jadvali, unutish egri chizig'i, "bugun takrorlash kerak: N ta".
- **10/10:** Bitta deck, Leitner/SM-2 (5 quti yetarli) — `due_at`, `box` maydonlari. Kundalik
  mashg'ulot avtomatik ravishda bugungi takrorlashlarni qo'shadi.
- **Isbot:** Takrorlangan savollarda 2-urinish to'g'ri javob ulushi ≥70%; 14 kundan keyin
  saqlanish ≥60%.

### M6. Learning Loop + kundalik missiyalar + streak
- **Bor:** `DailyLearningLoop`, EcoTree, missiyalar, sandiq, streak freeze, buddy streak,
  Telegram eslatma. Mavzu tanlash: `target_subject` → oxirgi xato → eng ko'p savolli fan.
- **Qanday bo'lishi kerak:** Bu M2 dagi "Bugungi 15 daqiqa"ning o'zi: takrorlash (M5) +
  zaif mavzudan yangi savollar + 1 qisqa tushuntirish, oxirida aniq "bugun tugadi".
- **Muammo:** Loop, missiyalar, sandiq, streak, EcoTree — 5 ta parallel motivatsiya tizimi.
  Avtoplay 2-raundni o'zi boshlaydi. Tanga/XP mukofoti o'rganishdan ko'ra ko'p "o'ynash"ni
  rag'batlantiradi.
- **Yetishmaydi:** Mastery'ga asoslangan mavzu tanlash; kunlik maqsad (savol soni/daqiqa).
- **10/10:** Bitta kundalik sikl + streak. Missiya/sandiq = shu siklning bir qismi, alohida emas.
- **Isbot:** D1 ≥40%, D7 ≥20%, D30 ≥10% (Uzbekiston EdTech uchun kuchli ko'rsatkich);
  WAL-3 haftalik o'sishi.

### M7. O'quvchi analitikasi + ball prognozi
- **Bor:** `compute_mastery`, skill radar, CEFR ko'nikmalar, `ScorePrediction`, score history.
- **Qanday bo'lishi kerak:** O'quvchi va ota-ona bitta raqamni kuzatadi: "prognoz ball
  N, o'tgan haftadan +X". Prognoz kalibrlangan (real imtihon natijasi bilan solishtirilgan).
- **Muammo:** Prognoz formulasi real natijalar bilan tasdiqlanmagan — bu eng kuchli
  potensial moat, hozir eng zaif isbot.
- **Yetishmaydi:** Real sertifikat/DTM natijasini yig'ish (o'quvchi imtihondan keyin kiritadi).
- **10/10:** Imtihondan keyin "Haqiqiy natijangizni kiriting" oqimi → prognoz xatosi (MAE) har
  mavsumda hisoblanadi va ochiq e'lon qilinadi.
- **Isbot:** ≥100 real natija, MAE ≤ 8 ball (189 lik shkala). Bu — investor uchun eng kuchli slayd.

### M8. Kontent (savollar, mavzular, darslar, reels, kutubxona)
- **Bor:** 1108 savol (90% Tarix), 22 mavzu, 22 dars, 6 reel, 0 kitob. Import pipeline,
  versiyalash, admin tahrir.
- **Qanday bo'lishi kerak:** Har savol: manba (darslik, sahifa / rasmiy test), tushuntirish,
  kim va qachon tekshirgani, empirik qiyinlik. Xato topilsa — 48 soatda tuzatiladi.
- **Muammo:** `Question`da manba/tekshiruvchi maydoni yo'q. O'quvchi xato xabar qila olmaydi.
  Avvalgi auditda: 916 variantda harf matnga yopishgan, mavzudan tashqari savollar, "Demo savol"
  seed (`panel/.../seed_panel_demo.py:63`). Reels/kutubxona/darslar deyarli bo'sh, lekin menyuda.
- **Yetishmaydi:** `source`, `verified_by`, `verified_at` maydonlari; "Savolda xato bor"
  tugmasi + panelda navbat; Tarix mavzular xaritasi (DTM/sertifikat spetsifikatsiyasiga mos).
- **10/10:** Tarix bo'yicha spetsifikatsiyaning har bandi ≥30 tekshirilgan savol bilan
  qoplangan; boshqa fanlar "tez orada" deb ochiq aytiladi.
- **Isbot:** Qoplash jadvali (band × savol soni); xato xabarlari 1000 javobga < 1; o'rtacha
  tuzatish vaqti < 48 soat.

### M9. Gamifikatsiya iqtisodi (XP, tanga, do'kon, sandiq, badge)
- **Bor:** Coin shop, streak freeze (150), premium mock chiptasi (450 tanga), Zoom chipta,
  bezaklar, sandiq, badge'lar, lucky bonus, rush penalty. Row-lock va atomik yechish to'g'ri.
- **Qanday bo'lishi kerak:** Mukofot faqat o'rganish xatti-harakati uchun; pul bilan sotiladigan
  narsa tangaga olinmaydi (yoki juda qimmat).
- **Muammo:** Pullik mock tangaga olinadi — premium qiymatini yeydi. Iqtisod balansi
  (kuniga qancha tanga topiladi vs narxlar) hujjatlashtirilmagan.
- **Yetishmaydi:** Tanga inflyatsiya monitoringi (kunlik chiqarilgan/yondirilgan).
- **10/10:** Premium chiptani do'kondan olib tashlash yoki narxni ≥ 2 hafta faol o'qish darajasiga
  ko'tarish. Panelda tanga balansi grafigi.
- **Isbot:** Premium konversiya do'kon o'zgarishidan oldin/keyin; tanga emissiya/yondirish ≈ 1.

### M10. Ijtimoiy va musobaqa (battles, arena, leaderboard, feed, games, viral duel)
- **Bor:** Jonli PvP (WebSocket), ghost arena, sinf battle, viral duel, live republic event,
  leaderboard (kesh), community feed, tarix o'yinlari (xarita, tarixiy shaxs).
- **Qanday bo'lishi kerak:** Ijtimoiy qism o'sish kanali bo'lishi kerak: do'stni duelga taklif =
  yangi foydalanuvchi.
- **Muammo:** Foydalanuvchi kam bo'lganda jonli PvP va feed bo'sh ko'rinadi (bo'sh xona effekti).
  Ghost raqib "Jonli" deb ko'rsatilgan. O'yinlarda fan tablari bor, kontent faqat Tarix.
- **Yetishmaydi:** Duel taklifi K-faktorini o'lchash (taklif → ro'yxat).
- **10/10:** Bitta mexanika qoldiriladi: **"Do'stingni duelga chaqir" (havola orqali, asinxron)**.
  Feed, reels, library, live republic — kontent/auditoriya bo'lguncha yashiriladi.
- **Isbot:** Duel havolasidan ro'yxatdan o'tish konversiyasi ≥15%; K-faktor ≥0.3.

### M11. Monetizatsiya (premium, PRO MAX kredit, to'lovlar)
- **Bor:** Tariflar, promo kod, karta o'tkazma to'lovlari + chek ID, mock kreditlar, paywall
  voronkasi (paywall → premium → checkout → payment).
- **Qanday bo'lishi kerak:** Bitta aniq pullik qiymat: "Haftalik to'liq mock + batafsil tahlil +
  shaxsiy reja". Qaytalanuvchi to'lov (oylik).
- **Muammo:** Ko'p tarif/kredit/chipta/esse/pass — o'quvchi va ota-ona chalkashadi. Avtomatik
  takroriy to'lov yo'q (karta o'tkazma qo'lda tasdiqlanadi) — "recurring revenue" yo'q.
- **Yetishmaydi:** Ota-onaga yo'naltirilgan taklif (to'lovchi — ota-ona) va ota-ona hisoboti
  (`ParentConnection` bor — undan foydalanish kerak). Narx testi.
- **10/10:** 1 bepul + 1 pullik tarif. Ota-onaga haftalik Telegram hisobot → to'lov havolasi.
  Click/Payme orqali avtomatik obuna.
- **Isbot:** Faol o'quvchidan pullikka ≥3%, 2-oy yangilanish ≥60%, LTV/CAC ≥3.

### M12. B2B (o'qituvchi, classroom, mockevents, ads, partners, o'quv markazlari)
- **Bor:** O'qituvchi paneli + obuna + revenue-share ledger, mock tashkilotchilar + hisob-kitob,
  Ads Manager (hamyon, depozit, lead, dispute, team), partner komissiyalari, o'quv markaz
  lidlari. ~8000+ qator kod.
- **Qanday bo'lishi kerak:** B2B — B2C traction'dan keyin. Agar B2B'dan boshlansa — bitta
  segment (o'quv markazi) va bitta mahsulot (o'quvchilar natijalari dashboardi).
- **Muammo:** 5 ta B2B mahsulot, birorta mijoz bilan tasdiqlangani hujjatlashtirilmagan.
  Bu — "kod yozilgan, lekin biznes emas" muammosining eng aniq misoli.
- **Yetishmaydi:** 10 ta o'quv markazi bilan suhbat natijasi; to'lashga tayyorlik.
- **10/10:** Muzlatish (kod qoladi, yangi ish yo'q). 10 markazga pilot: "o'quvchilaringiz
  IlmIldizi'da — siz natijalar dashboardini olasiz". 3 ta to'lovchi markaz bo'lmaguncha yangi
  B2B funksiya yo'q.
- **Isbot:** 10 suhbatdan ≥3 tasi pullik pilotga rozi.

### M13. Telegram bot + bildirishnomalar
- **Bor:** Bot, majburiy kanal, kunlik kanal posti, streak eslatma, broadcast, mock natija yuborish.
- **Qanday bo'lishi kerak:** O'zbekistonda asosiy qaytarish kanali. Shaxsiy: "Bugun 12 ta
  takrorlash kutyapti, 15 daqiqa".
- **Muammo:** Eslatma samaradorligi o'lchanmaydi (yuborildi → ochildi → mashq qildi).
- **10/10:** Har eslatmada deep-link + `source=tg_reminder`; ota-onaga haftalik hisobot.
- **Isbot:** Eslatmadan keyin 24 soatda mashq qilish ≥25%.

### M14. Mahsulot analitikasi (o'lchash)
- **Bor:** `DailyActivity` (DAU/WAU/MAU), D1/D7 kogortalar, monetizatsiya voronkasi, signup source,
  premium/mock/ads KPI.
- **Muammo:** Faqat 4 ta `ProductEvent`. Aktivatsiya, dashboard CTA, loop tugatish, duel taklif,
  eslatma ochilishi — yozilmaydi. D30 yo'q.
- **10/10:** `CLIENT_EVENTS` ga ~10 ta hodisa: `onboarding_complete`, `diagnostic_complete`,
  `daily_session_start/complete`, `mistake_review_complete`, `duel_invite_sent/accepted`,
  `reminder_open`, `question_report`. Panelda aktivatsiya voronkasi + D30.
- **Isbot:** Har haftalik qaror (yashirish/qo'shish) shu raqamlarga tayangan bo'lishi.

### M15. Admin / ops / eksport
- **Bor:** Kuchli: MFA, audit log, feature flag, rollar, broadcast, AI usage log, backup,
  eduexport (change feed, versiyalar), Sentry, deploy runbook.
- **Hukm:** Texnik jihatdan 7–8/10. Yangi ish emas — yuqoridagi modullarga xizmat qiladi
  (masalan, savol xato navbati, tanga balansi grafigi).

---

## 3. Qoldirish / yashirish / muzlatish

| Harakat | Nima |
|---|---|
| **Kuchaytirish** | Onboarding+diagnostika, kundalik mashg'ulot (loop+takrorlash), test/mock, ball prognozi, Telegram eslatma, ota-ona hisoboti |
| **Birlashtirish** | sprint + mistakes + revision + flashcard xatolar → "Xatolarim"; loop + missiya + sandiq → bitta kundalik sikl |
| **Yashirish (feature flag)** | feed, reels, library, games (boshqa fan tablari), live republic, jonli PvP lobby, shop bezaklari |
| **Muzlatish (yangi ish yo'q)** | b2b_ads, mockevents, partners, classroom revenue-share |
| **Tuzatish** | 6 ta kutilayotgan to'lovni ko'rib chiqish (bugun), premium chiptani do'kondan olish, OG rasmdagi 178.4, ghost "Jonli" yorlig'i |

Feature flag tizimi (`panel.FeatureFlag`, `system_feature_flags_api`) bor — yashirish kod
o'chirmasdan qilinadi.

---

## 4. Yangilangan ball (dalil bilan)

| Yo'nalish | Oldin | Hozir | Asos |
|---|---|---|---|
| Muammo va bozor | 8 | 8 | O'zgarmagan |
| Mahsulot imkoniyatlari | 8 | 8 | Ko'p, lekin bu endi muammo |
| Texnologiya | 7 | 8 | MFA, row-lock, audit, eksport, 969 test |
| UX va fokus | 5 | 4 | 16 bo'lim, 20 blokli dashboard, 7 fan va'dasi 90% Tarix kontentida |
| Marketing va o'sish | 4 | 4 | 30 kunda +280; 35% ChatGPT'dan, referal 2, reklama 7 |
| Retention | 3 | 3 | D1 18% / D7 8% / D30 2.6%, WAL-3 = 6, loop tugatish 2.6% |
| Monetizatsiya | 2 | 1 | 1080 o'quvchidan 1 to'lovchi, jami 105 000 so'm; 6 to'lov ko'rib chiqilmagan |
| Jamoa va boshqaruv | 3 | 3 | O'zgarmagan |
| Moat | 3 | 3 | Prognoz kalibrlanmagan, kontent manbasiz |

---

## 5. Keyingi 30 kun (tartib bilan)

0. **Bugun:** 6 ta pending to'lovni panelda ko'rib chiqish.
1. **O'lchash (3 kun):** 10 ta hodisa + aktivatsiya voronkasi + D30 panelda. Har hafta
   `scripts/prod_product_metrics.py` ni qayta ishga tushirib, 0.1-jadvalni yangilash.
2. **Aktivatsiya va loop (1 hafta):** yangi o'quvchi 1-test/loopni tugatishi 22% → 50%;
   loop tugatish 2.6% → 40% (loopni 10–15 daqiqaga qisqartirish, avtoplayni olib tashlash).
   **ChatGPT kanali:** tarix mavzulari bo'yicha ochiq, indekslanadigan sahifalar (GEO).
3. **Fokus qarori:** "Tarix — sertifikat/DTM". Landing, onboarding, menyu shunga moslanadi;
   yashirish ro'yxati flag orqali.
4. **Kontent ishonchi:** `source/verified_by/verified_at` + "Savolda xato" tugmasi + panel navbati;
   empirik qiyinlik hisoblash.
5. **Kundalik sikl:** Leitner takrorlash (`due_at`, `box`) + loop'ga ulash + 3 blokli dashboard.
6. **Ota-ona + to'lov:** haftalik Telegram hisobot → bitta pullik tarif.
7. **10 ta o'quvchi bilan intervyu, 10 ta o'quv markazi bilan suhbat** — kod emas, isbot.

## 6. Tekshirilmagan

- Retention `DailyActivity` ga tayanadi (2026-08-23 dan, ya'ni deploy sanasidan; 1080 dan 1070 o'quvchi
  shu sanadan keyin ro'yxatdan o'tgan). Faollik = saytga kirish, mashq qilish emas — haqiqiy
  "o'rganish retention"i bundan ham past bo'lishi mumkin.
- 1300 test to'plami (savol sonidan ko'p) — qanchasi avtomatik yaratilgani tekshirilmagan.
- Mobil/Telegram WebApp ichida qayta o'tish (STUDENT_AUDIT 2026-11-03 dan beri) qilinmagan.
- STUDENT_AUDIT dagi har bir P1/P2 holati alohida qayta tekshirilmagan — faqat P0 lar.
