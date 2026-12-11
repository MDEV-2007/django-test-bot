# IlmIldizi — 90 kunlik yo'l xaritasi (2026-12-12 → 2027-03-11)

**Asos:** [Executive audit](ILMILDIZI_EXECUTIVE_AUDIT.md) topilmalari.

**Tamoyillar:**
- 90 kun davomida yangi modul qo'shilmaydi;
- faqat asosiy halqa (test → tavsiya → o'rganish → takrorlash → o'sish isboti) va ishonch tiklanadi;
- har bir prod o'zgarishi (deploy, flag, cron, migratsiya) faqat egasining roziligi bilan.

**North Star:** WLG — haftada o'qishdan isbotlangan foyda olgan o'quvchilar ([strategiya §2.3](ILMILDIZI_PRODUCT_STRATEGY_AUDIT.md)).

**Maqsadlar (90-kun):**

| Ko'rsatkich | Hozir | 90-kun maqsadi |
|---|---|---|
| ≥1 test (yangilar) | 20.9% | 40% |
| D7 | 7.7% | 15% |
| WAL-3 | 11 | 40 |
| WLG | hisoblanmaydi | hisoblanadi, ≥20 |
| Izoh qamrovi (barcha faol savollar; Tarix alohida hisoblanmagan) | 56.1% | Tarix: 100% |
| Mavzusiz savollar | 35.1% | <5% |
| Real to'lovchilar | 0 | ≥10 |

---

## 1-bosqich: 1–15 kun — Ishonchni tiklash va o'lchashni boshlash

### 1.1 Streak va Telegram eslatmalarini tuzatish (GR-01, GR-02)
- **Natija:** nofaol foydalanuvchiga yolg'on "streak xavfda" xabari ketmaydi; re-engagement ishlaydi; bloklagan foydalanuvchiga yuborilmaydi.
- **Bog'liqlik:** yo'q.
- **Qabul mezonlari:**
  - samarali streak `last_active_date` < kecha bo'lsa 0;
  - streak saver faqat kecha faol bo'lganlarga;
  - re-engagement 3/7/21-kun, keyin to'xtaydi;
  - 403 dan keyin yuborish to'xtaydi.
- **Metrikalar:** yuborish xatolari (hozir 419/663), qaytgan foydalanuvchilar 24 soatda.
- **Xavflar:** streak ko'rsatkichi kamayishini foydalanuvchilar "jazo" deb qabul qilishi mumkin. Freeze mantig'i saqlanishi kerak.
- **Testlar:** `update_streak`/samarali streak uchun unit testlar (bo'shliq, freeze, bugun); `streak_reminder` uchun querylar (dry-run) testi.

### 1.2 Va'dalarni haqiqatga moslash (MO-02, UX-12, PR-01)
- **Natija:** landing, premium va tarif matnlarida faqat ishlaydigan imkoniyatlar qoladi; ball bashorati hamma joyda bir xil siyosatda.
- **Bog'liqlik:** egasining matn bo'yicha qarori.
- **Qabul mezonlari:**
  - "darslik sahifasi tahlili", "Rasmiy sertifikat", "5 daqiqada" olib tashlangan yoki to'g'rilangan;
  - dashboard va mentor bashorat bo'yicha bir xil gapiradi.
- **Metrikalar:** `premium_view` → `checkout_view` konversiyasi (asos).
- **Xavflar:** konversiya qisqa muddatda tushishi mumkin; uzoq muddatda ishonch oshadi.
- **Testlar:** frontend snapshot/matn testlari (agar mavjud bo'lsa); qo'lda tekshiruv.

### 1.3 AI konfiguratsiyasi (AI-01, EN-06)
- **Natija:** mavjud bo'lmagan modelga chaqiruv yo'q; tagging o'quvchi trafigi kvotasini yemaydi.
- **Qabul mezonlari:** `qwen/qwen3.6-27b` 404 xatolari 0; AI xato darajasi <3%.
- **Metrikalar:** `AIUsageLog` xato foizi (hozir 11.2%).
- **Xavflar:** env o'zgarishi `--force-recreate` talab qiladi (memory: `restart` yetmaydi).
- **Testlar:** model ro'yxati tekshiruvi uchun unit test (mock bilan).

### 1.4 SOS javob kaliti va XP (AI-04)
- **Natija:** qo'lda yaratilgan SOS'da kalit "muallif fikri" deb belgilangan, XP berilmaydi, Ildizbek izohi faqat bank savollari uchun.
- **Qabul mezonlari:** `community_auto_post_api` SOS uchun `+5 XP` faqat bank kalitida; `tutor/sos.py eligible()` qo'lda kiritilgan kalitni rad etadi.
- **Testlar:** `test_ildizbek_sos.py` ga holatlar qo'shiladi.

### 1.5 Minimal event sxemasi (DS-01)
- **Natija:** `signup_completed`, `onboarding_completed`, `test_started`, `test_completed`, `result_viewed`, `explanation_viewed`, `payment_submitted`, `payment_reviewed`, `notification_sent` yoziladi.
- **Bog'liqlik:** yo'q (mavjud `track_event` / `track_once`).
- **Qabul mezonlari:** har event serverda, `dedup_key` bilan; panel'da birinchi 7 kunlik funnel.
- **Xavflar:** jadval o'sishi — kichik hajm, muammo emas.
- **Testlar:** har event uchun bitta API testi.

### 1.6 Etika: lid uchun tanga (ET-01)
- **Natija:** reklama lidi uchun tanga berilmaydi.
- **Qabul mezoni:** `LEAD_REWARD_COINS` oqimi o'chirilgan; test yangilangan.
- **Xavf:** lidlar soni kamayadi (ads flaglari baribir o'chiq).

## 2-bosqich: 16–30 kun — Birinchi sessiya va kunlik birlik

### 2.1 Birinchi sessiya oqimi (GR-05, UX-02)
- **2026-12-11 yangilanish:** onboarding blitz (7 savol) + sprint allaqachon bor; yangi o'quvchilarning 70% savolga javob beradi. Ish endi faqat onboardingni tugatishni (176/326) oshirishda.
- **Natija:** ro'yxatdan keyin 7 savollik diagnostika → "3 ta zaif mavzu" → bitta NBA tugmasi.
- **Bog'liqlik:** 1.5 (eventlar), mavjud `/dashboard/diagnostic`.
- **Qabul mezonlari:** yangi foydalanuvchi 2 ta bosishda birinchi savolga yetadi (mobil).
- **Metrikalar:** ≥1 test (48 soat), `result_viewed`.
- **Xavflar:** onboarding qisqarishi `target_subject` to'ldirilishini kamaytirishi mumkin — diagnostikadan keyin so'ralsin.
- **Testlar:** Playwright yoki qo'lda e2e (yangi bog'liqlik qo'shmasdan, mavjud vositalar bilan).

### 2.2 Dashboard soddalashtirish (UX-01, UX-04)
- **Natija:** birinchi ekranda NBA kartasi (sabab, vaqt) va bugungi progress; Loop, missiyalar, grafiklar "Ko'proq" bo'limida.
- **Qabul mezonlari:** mobil birinchi ekranda asosiy CTA ko'rinadi; dashboard balandligi ≤2 ekran.
- **Metrikalar:** `recommendation_accepted / shown` (hozir 10.4%) → ≥25%.
- **Testlar:** vizual tekshiruv 375 px va 1280 px.

### 2.3 Revision limiti (LI-01, LE-01)
- **Natija:** kunlik revision 10–15 element, zaif mavzudan saralangan; NBA 1-qoidasi faqat limit bajarilmaganda ishlaydi.
- **Qabul mezonlari:** NBA tavsiyalarida revision ulushi <50%.
- **Metrikalar:** revision javoblari/30 kun (hozir 270); takrorlashdagi to'g'rilik.
- **Testlar:** `nba.decide` va revision queue unit testlari.

### 2.4 To'lov SLA (MO-01, MO-05)
- **Natija:** yangi to'lov 15 daqiqada ko'rilmasa, ops alert yuboriladi; rad etish sababi o'quvchiga ko'rsatiladi.
- **Qabul mezonlari:** median ko'rib chiqish vaqti <30 daqiqa.
- **Metrikalar:** `payment_reviewed.minutes_to_review`.

### 2.5 Mini App token va community throttle (FE-01, SE-02)
- **Qabul mezonlari:** Mini App 60 daqiqadan keyin ham refresh ishlaydi; community write throttle ishlaydi.
- **Testlar:** throttle API testi.

## 3-bosqich: 31–60 kun — Kontent va model ishonchliligi

### 3.1 Tarix kontentini yopish (CO-01, AI-03)
- **Natija:** Tarixning barcha faol savollarida mavzu tegi va ekspert ko'rgan izoh bor.
- **Bog'liqlik:** 1–2 ta real Tarix o'qituvchisi (`intel_reviewer add`); mavjud `/review` sahifasi.
- **Qabul mezonlari:** Tarix: mavzusiz 0, izohsiz 0, `SubjectReviewer` ≥1.
- **Metrikalar:** izoh qamrovi; `explanation_viewed` → keyingi urinishdagi to'g'rilik.
- **Xavflar:** ekspert topish (biznes); AI matnlaridagi faktik xatolar.
- **Testlar:** kontent validatsiya buyrug'i (mavzusiz/izohsiz savollarni sanaydi).

### 3.2 BKT qayta fit va unutish modeli (LI-02, LI-07)
- **Natija:** BKT Tarix uchun alohida fit qilingan; `recall_mastery` turli kunlardagi takrorlarni sanaydi; forgetting fit qilingan yoki NBA'ga ulanmagan.
- **Bog'liqlik:** 3.1 (teglar).
- **Qabul mezonlari:**
  - hold-out'da BKT log loss < baseline;
  - bo'lmasa UI'da foiz o'rniga 3 darajali ko'rsatkich.
- **Metrikalar:** AUC, log loss, Brier, ECE (`intel_benchmark`).
- **Xavflar:** model hali ham baseline'dan yomon bo'lishi mumkin — bu ham qimmatli natija.
- **Testlar:** `recall_mastery` uchun yangi unit testlar; mavjud intelligence testlari.

### 3.3 Tavsiya natijasini o'lchash (LI-03)
- **Natija:** har haftalik hisobot: qabul qilingan va qabul qilinmagan tavsiyalardan keyingi 7 kunlik mastery delta (nazorat guruhisiz ekani ko'rsatiladi).
- **Qabul mezoni:** `intel_*` management command + panel kartasi.

### 3.4 XP'ni o'qishga bog'lash (GA-01, GA-03)
- **Natija:** `enable_mastery_rewards` yoqiladi (3.1 dan keyin); Arena XP o'qish XP'sidan yuqori bo'lmaydi; post uchun XP o'rniga "foydali javob" mukofoti.
- **Xavflar:** faol o'yinchilar noroziligi.
- **Testlar:** mukofot qoidalari unit testlari.

## 4-bosqich: 61–90 kun — Isbot va monetizatsiya

### 4.1 WLG North Star (DS)
- **Natija:** WLG har hafta hisoblanadi va panel'da ko'rsatiladi; DailyActivity o'rniga o'qish faolligi ishlatiladi.
- **Qabul mezoni:** 4 haftalik qator mavjud; ta'rif `analytics` modulida versiyalangan.

### 4.2 Taklifni soddalashtirish va to'lov provayderi (MO-03)
- **Natija:** bitta PRO (AI + oyiga N mock) + alohida mock; avtomatik to'lov provayderi (`docs/payments-spec.md`) birinchi bosqichi.
- **Bog'liqlik:** 2.4; biznes qarori.
- **Qabul mezoni:** checkout'dan tasdiqgacha <5 daqiqa (avtomatik).
- **Metrikalar:** `checkout_view` → `payment_approved`, to'lovchilar soni.
- **Xavflar:** provayder shartnomasi va muddatlar.

### 4.3 Ildizbek beta (AI-02)
- **Natija:** o'qituvchi ko'rgan 50+ case golden set; 20–50 o'quvchilik beta, keyin flag bo'yicha qaror.
- **Qabul mezonlari:** golden set'da faktik xatolik <5%, injection case'lari 100% o'tadi.
- **Metrikalar:** tutor sessiyasidan keyingi NBA bajarilishi; foydalanuvchi bahosi.

### 4.4 Alifbo siyosati (I18N-01)
- **Natija:** foydalanuvchi tanlovi yoki kontentni ham konvertatsiya qilish — bitta ekranda aralashuv yo'q.
- **Bog'liqlik:** rasmiy holat bo'yicha mahsulot qarori.

### 4.5 Xavfsizlik (SE-01)
- **Natija:** CSP enforce rejimida (Report-Only davridan keyin); refresh token httpOnly cookie'ga ko'chirish rejasi tasdiqlangan.

---

## Muzlatilgan (90 kun)

Faqat xatolar tuzatiladi, yangi funksiya qo'shilmaydi: ads manager, partners, classroom, games, stories, reels kengaytmasi, DKT/CDM/3PL (evidence gate yopiq qoladi), yangi fanlar.

## Haftalik ritual

Har dushanba bitta jadval (read-only skript, `scripts/prod_product_metrics.py` asosida):
- WLG, WAL-3, D7;
- aktivatsiya;
- revision yuki;
- AI xato foizi;
- to'lov ko'rib chiqish vaqti.
