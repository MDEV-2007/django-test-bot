# IlmIldizi — Learning Intelligence ilmiy auditi

**Sana:** 2026-12-11. **Holat:** faqat o'qish.

**Qamrov:** `backend/intelligence/*` (IlmIldizi Learning Intelligence). EduIntelligence (`Desktop/edu-intelligence`, `backend/eduexport`) bu audit qamroviga kirmaydi va aralashtirilmadi. Modellar o'zgartirilmadi.

**Manbalar:**
- kod;
- prod `ModelParameterSet` metrikalari (bkt, pfa, irt; 2026-11-30 / 12-01 da fit qilingan);
- prod agregatlari;
- oldingi hujjatlar: `docs/audits/ILMILDIZI_INTELLIGENCE_VALIDATION.md`, `docs/intelligence/IMPLEMENTATION_STATUS.md`.

---

## 1. Asosiy xulosa

Matematika to'g'ri yozilgan, testlangan va halol belgilangan (`[HYPOTHESIS]`, `[ENG]`, evidence gate'lar). **Lekin prod ma'lumotida asosiy model — BKT — oddiy bazaviy chiziqdan (o'rtacha to'g'rilik) yaxshiroq bashorat qilmaydi.** Fit qilingan parametrlar grid chegarasiga yopishib qolgan. Unutish modeli umuman kalibrlanmagan. Tavsiyalarning o'qishga ta'siri o'lchanmaydi.

Oldingi validatsiya hujjati BKT haqida "Active, Sufficient" degan. **Prod metrikalari bunga zid.** Shuning uchun Learning Intelligence hozir "nom bilan mavjud, lekin isbotlanmagan" holatda. Kod ishlaydi, lekin uning chiqishi (mastery foizi) o'quvchi bilimini ishonchli aks ettirmaydi.

## 2. Prod model metrikalari (hold-out, vaqt bo'yicha bo'lingan)

Manba: `ModelParameterSet.metrics`, n = 627 test javob (BKT/PFA), 1 377 (IRT).

| Model | AUC | Log loss | Brier | Accuracy | Izoh |
|---|---|---|---|---|---|
| Baseline (doimiy ehtimol) | 0.500 | **0.674** | **0.240** | 0.609 | Taqqoslash nuqtasi |
| BKT, literatura priorlari | 0.551 | 0.818 | 0.290 | 0.553 | Baseline'dan yomonroq |
| **BKT, fit (prodda ishlatiladi)** | 0.541 | 0.695 | 0.248 | 0.619 | Log loss va Brier baseline'dan **yomonroq** |
| PFA | 0.558 | 0.664 | 0.239 | 0.561 | Baseline darajasida |
| Rasch (IRT) | 0.618 | 0.744 | 0.265 | 0.570 | 355 ta misfit item (outfit > 1.3) |
| 2PL (IRT) | 0.631 | 0.730 | 0.255 | 0.596 | 107 misfit; 918 item, 509 shaxs |

**Talqin:**
- BKT AUC 0.54 bo'lsa, u to'g'ri va xato javobni tasodifdan biroz yaxshiroq ajratadi. Log loss va Brier baseline'dan yomon, ya'ni BKT ehtimollari "hech narsa bilmaydigan" modelnikidan yomonroq kalibrlangan.
- Fit qilingan parametrlar: `p_init=0.1`, `p_learn=0.02`, `p_guess=0.3`, `p_slip=0.2`. To'rttalasi ham `GRID` chegarasida turibdi (`models_math/bkt.py` `GRID`). Bu model noto'g'ri tuzilganining klassik belgisi: "skill" (mavzu) juda keng va bir o'lchovli emas, yoki dalil juda kam.
- IRT (2PL) eng yaxshi diskriminatsiyaga ega (0.63). Bu item qiyinligi o'quvchi bilimidan ko'ra ko'proq ma'lumot berishini ko'rsatadi.
- Barcha modellar bir marta (2026-11-30 / 12-01) fit qilingan. Qayta kalibrlash (`intel_scheduled_calibration`) prod crontab'da yo'q.

## 3. Model bo'yicha baho

Har bir model uchun: formula, kirish, kalibrlash, cold start, validatsiya, prodda ishlatilishi, haqiqatan ishlaydimi.

### 3.1 BKT (Bayesian Knowledge Tracing)

- **Formula:** Corbett & Anderson (1995); kuzatuv og'irligi `w` likelihood'ni darajaga ko'taradi (`models_math/bkt.py`).
- **Kirish:**
  - test javoblari (`SOURCE_TEST`, 23 391 event);
  - sprint (1 317);
  - revision (149).
  - Arena chiqarib tashlangan (`intelligence/observations.py`).
- **Kalibrlash:** bitta global parametr to'plami, grid search MLE. Barcha mavzu va fanlar uchun bir xil (`twin.bkt_params()`).
- **Cold start:** `p_init=0.1`. Yangi o'quvchida mastery past boshlanadi; 0.95 gacha yetish uchun ko'p ketma-ket to'g'ri javob kerak (`p_learn=0.02`).
- **Validatsiya:** vaqt bo'yicha hold-out bor. Natija: baseline'dan yaxshi emas (§2).
- **Prodda:** ha. 5 871 holat, 571 o'quvchi. Knowledge map, NBA, tutor konteksti va Loop mavzu tanlovi uni ishlatadi.
- **Ishlaydimi:** **texnik jihatdan ha, ilmiy jihatdan isbotlanmagan.** Natijalar faqat "taxminiy" belgisi bilan ko'rsatilishi to'g'ri.
- **Sabablar (taxmin):**
  1. mavzu darajasi juda keng (75 mavzu, Tarixda ~26 ta);
  2. 35% savol mavzusiz;
  3. javob ketma-ketliklari qisqa (58% holat <3 javob).

### 3.2 Confidence (Beta posterior)

- **Formula:** `Beta(1+Σw·correct, 1+Σw·(1−correct))`, 95% interval kengligidan `1 − width` (`models_math/confidence.py`). Aniq kvantillar ishlatiladi. Bu yaxshi tanlov.
- **Kuzatuv:** modul `decay_rate` (eski dalilni susaytirish) ni qo'llab-quvvatlaydi, lekin Twin uni ishlatmaydi. `apply_observations` `evidence_alpha/beta` ga oddiy `+= weight` qiladi (`twin.py`). Natijada eski dalil hech qachon kuchsizlanmaydi: bir yil oldingi 10 ta javob ham "yuqori ishonch" beradi.
- **Mazmun:** confidence BKT mastery'ning ishonchi emas, **to'g'rilik darajasining** ishonchi. Ikki o'lchov aralashib ketmasligi kerak (UI'da "ishonch" faqat dalil miqdori sifatida tushuntirilsin).
- **Ishlaydimi:** ha, dalil miqdori indikatori sifatida.

### 3.3 Forgetting (unutish egri chizig'i)

- **Formula:** `R(t)=exp(−rate·t)`, `rate_n = base/(1+gain·n)` (`models_math/forgetting.py`). Muallif uni `[HYPOTHESIS]` deb belgilagan.
- **Kalibrlash:** **yo'q.** Prodda `forgetting` `ModelParameterSet` mavjud emas, shuning uchun prior qiymatlar (`base_rate=0.25`, `spacing_gain=0.8`) ishlatiladi. `intel_fit_forgetting` buyrug'i bor, lekin ishga tushirilmagan.
- **Konseptual xato (LI-02):** `recall_mastery` `n` sifatida `state.correct` ni oladi (`twin.py` `recall_mastery`). Bu barcha to'g'ri javoblar soni, shu jumladan bitta testning o'zidagilar. Spacing effekti esa *turli vaqtdagi* takrorlarga tegishli. Bitta testda 10 ta to'g'ri javob bergan o'quvchi uchun unutish tezligi 9 barobar kamayadi. Bu xotirani sezilarli oshirib ko'rsatadi.
- **Prodda:** faqat knowledge map ko'rinishida va adaptive revision eksperimentining "adaptive" qo'lida (13 o'quvchi). **NBA unutishni ishlatmaydi** (xom `p_mastery` bilan solishtiradi, `nba.py` 3-qoida).
- **Ishlaydimi:** **faqat nom bilan.** Kalibrlanmagan, kirish o'lchovi noto'g'ri.

### 3.4 PFA (Performance Factors Analysis)

- **Formula:** `sigmoid(β_k + γ·S + ρ·F)`; γ va ρ umumiy, β mavzu bo'yicha, L2 regulyarizatsiya (`models_math/pfa.py`).
- **Kalibrlash:** fit qilingan (γ = 0.61, ρ = −0.47).
- **Validatsiya:** AUC 0.558, log loss 0.664 — baseline darajasida.
- **Prodda:** **ishlatilmaydi** (faqat benchmark).
- **Ishlaydimi:** saqlangan, lekin qiymat bermaydi.

### 3.5 IRT (Rasch / 2PL / 3PL)

- **Formula:** MAP gradient ascent, θ va b uchun N(0,1) prior, a uchun log-normal (`models_math/irt.py`).
- **Kalibrlash:** 918 item, 509 shaxs, 28 479 javob. 2PL AUC 0.63. 107 ta misfit item tozalanmagan.
- **Prodda:**
  - diagnostika (`intelligence/diagnostic.py` θ va SE);
  - savol tanlash (`selection.py`, maqsad P(correct) ≈ 0.7);
  - Arena savollari (`battles/api.py:91`, `consumers.py:100`).
- **3PL:** evidence gate bloklaydi (500+ javobli item yo'q). Bu to'g'ri.
- **Ishlaydimi:** **qisman ha.** Eng foydali model, lekin bir marta fit qilingan va misfit item'lar bankda qolgan.
- Sertifikat ballini hisoblovchi `tests_app/services/rasch.py` alohida va bu auditda tekshirilmadi.

### 3.6 Knowledge map

- **Hisob:** 8 ta eng ko'p mashq qilingan mavzu, unutish bilan diskontlangan foiz, `is_estimate` (`confidence < 0.4`) (`twin.knowledge_map`).
- **Ishlaydimi:** ko'rsatish sifatida ha. Ammo §3.1 va §3.3 dagi sabablarga ko'ra foizlar ilmiy jihatdan ishonchsiz. "Taxminiy" belgisi shart.

### 3.7 NBA (Next Best Action)

- **Formula:** 5 ta deterministik qoida, birinchi mos kelgani tanlanadi:
  1. revision;
  2. diagnostika (`confidence < 0.4`);
  3. mashq (`p_mastery < 0.6`);
  4. yangi mavzu;
  5. aralash.
  - 24 soatlik skip cooldown (`intelligence/nba.py`).
- **Kuchli tomoni:** tushuntiriladigan, `explanation.candidates` loglanadi, `Recommendation` jadvali shown, accepted va skipped vaqtlarini saqlaydi.
- **Muammolar:**
  - **LI-01:** 1-qoida (revision) ustun. 18 465 faol element tufayli deyarli har doim revision chiqadi (183 tavsiyaning 99 tasi).
  - **LI-02:** 3-qoida unutishni hisobga olmaydi.
  - **LI-06:** 4-qoida prerequisite'siz, faqat `Topic.order` bo'yicha tanlaydi.
  - **LI-03:** natija maydoni yo'q. Qabul qilingan tavsiyadan keyin mastery o'zgardimi, saqlanmaydi.
  - `cross_subject_action` har bir fan uchun to'liq `decide()` chaqiradi (fanlar soni × ~6 so'rov). Hozircha 6 fan, shuning uchun kritik emas.
- **Prod:** 183 tavsiya, 19 qabul (10.4%), 7 o'tkazib yuborilgan.
- **Ishlaydimi:** **mexanik jihatdan ha.** Foydasi o'lchanmagan.

### 3.8 Adaptive revision (eksperiment)

- **Formula:** `days_until_due(max(p_mastery, 0.81), rate)`, [1, 60] kun oralig'ida (`intelligence/revision_policy.py`).
- **Muammo:** prior unutish parametrlari bilan va LI-02 dagi kirish xatosi bilan ishlaydi.
- **Eksperiment:** `adaptive-revision` RUNNING. adaptive 13 / leitner 14. Bu namunada hech qanday farqni aniqlab bo'lmaydi (ikki qo'lda ham 30 kunda bir necha o'nlab revision javobi).
- **Etika:** o'quvchilarning ko'pi voyaga yetmagan. Eksperimentga rozilik mexanizmi bu auditda tekshirilmadi (Not verified).
- **Ishlaydimi:** **xulosa chiqarish uchun yaroqsiz.**

### 3.9 Evidence gate'lar bilan bloklangan modellar (DKT, CDM/DINA, 3PL, bandit, predictive ML)

- Hammasi kodda bor va testlangan. Gate'lar `ready: False` qaytaradi (`advanced_models.py`, `intel_evidence_gates`).
- **Baho:** to'g'ri qaror. Ular prodga chiqarilmasligi kerak. Bu modellarni "mavjud imkoniyat" sifatida marketingda tilga olmaslik kerak.

## 4. Jamlanma

| Model | Prodda | Kalibrlangan | Baseline'dan yaxshi | Haqiqiy holat |
|---|---|---|---|---|
| BKT | Ha | Ha (grid chegarasida) | **Yo'q** | Nom bilan ishlaydi, isbotlanmagan |
| Confidence | Ha | — (analitik) | — | Dalil indikatori sifatida ishlaydi; decay ishlatilmaydi |
| Forgetting | Qisman (xarita, eksperiment) | **Yo'q** | Tekshirilmagan | Faqat nom bilan |
| PFA | Yo'q | Ha | Teng | Ishlatilmaydi |
| IRT 2PL | Ha (diagnostika, tanlov) | Ha (bir marta) | Ha (AUC 0.63) | Qisman ishlaydi |
| Knowledge map | Ha | — | — | Ko'rsatish ishlaydi, raqamlar ishonchsiz |
| NBA | Ha | Qoidalar | O'lchanmagan | Mexanik ishlaydi |
| Adaptive revision | Eksperiment | Yo'q | Aniqlab bo'lmaydi | Namuna juda kichik |
| DKT / CDM / 3PL | Yo'q (gate) | — | — | To'g'ri bloklangan |

## 5. Tavsiyalar

Modellar saqlanadi; faqat kalibrlash va kirishlar tuzatiladi.

1. **Ma'lumot birinchi (CO-01).** Barcha faol savollarga mavzu tegi (hozir 35.1% mavzusiz). Ekspert ko'rgan izohlar. Bunsiz har qanday model fit'i ma'nosiz.
2. **BKT'ni fan bo'yicha qayta fit qilish** (birinchi Tarix), grid'ni kengaytirib (`p_learn` 0.01–0.3, `p_guess` ≤ 0.35). Natija baseline'dan yaxshi bo'lmaguncha UI'da mastery foizi o'rniga "kam / o'rta / yaxshi" darajalari ko'rsatilsin.
3. **Forgetting:**
   - `recall_mastery` da `n` sifatida turli kunlardagi muvaffaqiyatli revision sonini olish (`RevisionAttempt` yoki `LearnerSkillEvent.observed_at` kunlari);
   - `intel_fit_forgetting` ni ishga tushirish;
   - fit bo'lmaguncha NBA'ga ulamaslik.
4. **Confidence decay.** `confidence.evidence(decay_rate=...)` ni Twin'da ishlatish yoki UI'da "oxirgi mashq: N kun oldin" deb ko'rsatish.
5. **NBA natijasi.** Qabuldan keyingi 7 kunlik mastery delta'si va keyingi test natijasi bo'yicha offline hisobot. `tutor/lessons.py` `learning_gain` naqshi tayyor, nazorat guruhisiz ekanini ham ko'rsatish kerak.
6. **IRT.** Misfit item'larni (107) kontent ko'rib chiqish navbatiga qo'yish. `intel_scheduled_calibration` ni oyiga bir marta cron'ga qo'shish (bu prod o'zgarishi, egasining roziligi kerak).
7. **Eksperiment.** Minimal namuna hisoblanmaguncha (masalan har qo'lda 200+ o'quvchi) xulosa chiqarmaslik. Voyaga yetmaganlar uchun rozilik siyosatini hujjatlash.
8. **Hujjatlar.** `ILMILDIZI_INTELLIGENCE_VALIDATION.md` dagi "BKT — Sufficient" bahosini prod metrikalariga moslab yangilash.
