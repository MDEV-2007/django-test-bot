# IlmIldizi — UI/UX auditi

**Sana:** 2026-12-11.
**Usul:** lokal dev (Next.js :3500 + Django :8001), lokal test ma'lumotlari, test o'quvchi `tutor_demo`. Desktop va mobil (375×812) ko'rinishlar. Alifbo rollout lokalda yoqilgan.

**Belgilar:**
- **[B]** — brauzerda tekshirilgan;
- **[K]** — faqat kod asosida;
- **[T]** — taxmin, brauzerda tekshirilmagan.

Ustuvorlik:
- P0 — o'qish yoki pulni bloklaydi;
- P1 — asosiy metrikaga kuchli ta'sir qiladi;
- P2 — sezilarli noqulaylik;
- P3 — sayqal.

---

## 1. Umumiy topilmalar

| ID | Topilma | Dalil | Ustuvorlik |
|---|---|---|---|
| UX-01 | **Dashboard haddan tashqari yuklangan.** Bir sahifada quyidagilar bor: 4 test turi, "Rejani yangilash taklifi", haftalik reja, kunlik vazifalar (XP bilan), Respublika mock, natijalar grafigi, 60 daqiqalik marafon (4 bosqich, "Sirli sandiq", "Boss sinovi", "Chinor darajasi"), seriya, XP, tanga, aniqlik va reyting. Har biri o'z "keyingi qadami"ni taklif qiladi | [B] `/dashboard`: sahifa matnida 15+ CTA; mobil hujjat balandligi 4 794 px (≈6 ekran) | P1 |
| UX-02 | **Mobil ekranda birinchi harakat ko'rinmaydi.** Birinchi ekranni katta hero rasm va onboarding turi egallaydi; "To'liq test" tugmasi pastda qoladi | [B] 375×812 skrinshot | P1 |
| UX-03 | **Tur (tour) har bo'limda chiqadi** (`/dashboard` 1/6, `/feed` 1/4, `/tests` 1/7) va kontentni yopadi | [B] | P3 |
| UX-04 | **Uchta raqobatlashuvchi "nima qilay" tizimi:** NBA/reja (Ildizbek), Learning Loop marafoni, kunlik missiyalar. Bular bir-biriga bog'lanmagan | [B] dashboard; [K] `intelligence/nba.py`, `learning_loop/views.py`, `core/models.py` DailyMission | P1 |
| UX-05 | **Ball bashorati turli sahifalarda zid.** Dashboard ballni ko'rsatadi, mentor "ko'rsatilmaydi, tekshirilmagan" deydi, landing "OTM bashorati"ni reklama qiladi | [B] `/mentor` matni; [K] `dashboard/page.tsx:360` | P1 |
| UX-06 | **Nomlash chalkash:** tab sarlavhasi "VIP obuna", hero "IlmIldizi One PRO", tariflar "PRO", nav'da "VIP Obuna" | [B] `/premium` | P2 |
| UX-07 | **Bir nechta sahifada umumiy SEO sarlavhasi** ("DTM Test Yechish Onlayn & …"): `/analytics`, `/learning`, `/progress`, `/review`. Tab va ekran o'quvchi uchun sahifani ajratib bo'lmaydi | [B] HTML `<title>` | P3 |
| UX-08 | **Alifbo aralashuvi:** UI matni yangi alifboda (ş, ç, ö), lekin kontent (savol matni) va `<title>` eski lotinda. Masalan `/feed` SOS kartasida "böyiça" va "bo'lishi" yonma-yon turadi, tab "Bosh sahifa", sidebar esa "Boş sahifa" | [B] | P2 |
| UX-09 | **Matn xatolari:** "IlmIldizi ga xuş kelibsiz" (qo'shimcha ajratib yozilgan) | [B] tur matni | P3 |
| UX-10 | **Mobilda kichik tap target'lar:** dashboardda 7 ta element <32 px | [B] JS o'lchovi | P3 |
| UX-11 | **Feed'da post uchun "+15 XP" chaqirig'i.** Mazmunsiz postlarni rag'batlantiradi (lokal feed'dagi "dadad" kabi postlar test ma'lumoti, lekin mexanika prodda ham bor) | [B] `/feed`; [K] `learning/api.py:1343` | P2 |
| UX-12 | **Premium sahifasidagi va'dalar** ("To'lovdan so'ng 5 daqiqada", "5–15 daqiqa ichida", "QR sertifikat — tasdiqlangan natija hujjati", "100% rasmiy format") real jarayonga mos emas: prodda tekshiruv 3–7.8 kunga cho'zilgan | [B] `/premium`; [K] `premium/page.tsx:171-174,459`; prod `Payment.reviewed_at` | P1 |
| UX-13 | Bo'sh holatlar halol ko'rsatiladi ("Bu hafta hali natija yo'q", "Ball bashorati ko'rsatilmaydi: …"). Bu ijobiy | [B] | — |

## 2. Marshrutlar bo'yicha baho

Baho — umumiy UX holati (0–10). Ustuvorlik — eng jiddiy topilma.

| Marshrut | Tekshiruv | Baho | Asosiy kuzatuv | Ustuvorlik |
|---|---|---|---|---|
| `/` (landing) | [B] desktop | 7 | Kuchli vizual, aniq CTA. Kodda yo'q va'da: "har bir savoldan keyingi darslik sahifasi tahlili" | P1 (MO-02) |
| `/register`, `/login` | [K] | ? | Telegram va Google oqimlari bor. Brauzerda tekshirilmadi | — |
| `/onboarding` | [K] sahifa 200 | ? | 30 kunlik yangilarning 53.8% yakunlaydi (prod). UI ko'rilmadi | P1 (aktivatsiya) |
| `/dashboard` | [B] desktop + mobil | 4 | UX-01, UX-02, UX-04 | P1 |
| `/tests` | [B] desktop | 6 | "Test rejimini tanlang" aniq. Tur kontentni yopadi | P3 |
| `/tests/[id]/exam`, `/feedback` | [K] | ? | Natija sahifasida mavzu tahlili bor (PR #44) | — |
| `/mentor` | [B] mobil | 7 | Rejimlar (O'qituvchi, Sokratik, Imtihon, Tezkor), fan tanlovi, "Ildizbek xato qilishi mumkin" ogohlantirishi. Mobilda rejim chiplari gorizontal scroll'da kesiladi | P3 |
| `/feed` | [B] mobil | 4 | Reklama, SOS va postlar aralash. Hafta yetakchilari bo'sh. "+15 XP" | P2 |
| `/premium` | [B] desktop | 5 | Narxlar aniq, FAQ bor. UX-06, UX-12 | P1 |
| `/study`, `/learning`, `/flashcards`, `/sprint`, `/review`, `/progress`, `/analytics` | [B] faqat HTTP 200 va sarlavha | ? | UX-07; vizual tekshiruv qilinmadi | [T] |
| `/battles`, `/leaderboard`, `/shop`, `/reels`, `/profile` | [B] HTTP 200 | ? | Vizual tekshiruv qilinmadi | [T] |
| `/panel/*` (57) | — | ? | MFA talab qiladi, tekshirilmadi | — |
| `/teacher/*` (20), `/ads-manager/*` (19) | — | ? | Tekshirilmadi | — |

## 3. Asosiy oqim bo'yicha kognitiv yuk (dashboard)

Lokal dashboard'da o'quvchi bir vaqtda ko'radigan narsalar:

1. "Bugun yana 3 ta vazifa qoldi. Bajarib, seriyani saqlang"
2. Test turini tanlang (4 karta)
3. Rejani yangilash taklifi (Qabul / Hozircha yo'q)
4. Haftalik o'quv reja (0/1 vazifa)
5. Kunlik seriya, XP, aniqlik, reyting
6. Kunlik vazifalar (Milliy sertifikat testi +150 XP, Arena jangi +200 XP, Dars o'qish +100 XP)
7. Respublika mock
8. Natijalar dinamikasi
9. 60 daqiqalik marafon: 4 bosqich, "Sirli Sandiq", "Boss sinovi", daraxtga "suv"

**Muammo.** Bu ro'yxatda mahsulotning o'z "eng yaxshi keyingi harakati" (NBA) bloklardan biri bo'lib yo'qolib ketadi. Kunlik vazifalar esa Arena'ni o'qishdan qimmatroq baholaydi.

**Tavsiya (minimal):**
- birinchi ekranda bitta karta: NBA harakati, sababi va taxminiy vaqti;
- ikkinchi qatorda seriya va bugungi progress;
- qolganlari "Ko'proq" bo'limiga.

Yangi komponent shart emas: mavjud `DailyPlanCard` va NBA payload'i yetarli.

## 4. Accessibility (spec §14)

| Tekshiruv | Natija | Ishonch |
|---|---|---|
| Nomsiz `button` (matn, `aria-label` va `title` yo'q) | 0 (dashboard) | Verified (lokal) |
| `alt`siz `img` | 0 (dashboard) | Verified (lokal) |
| Tap target <32 px | 7 (mobil dashboard) | Verified (lokal) |
| Gorizontal overflow (375 px) | Yo'q | Verified (lokal) |
| Kontrast (to'q fon ustida och-kulrang matn) | Ba'zi ikkinchi darajali matnlar och ko'rinadi, o'lchanmadi | Inferred |
| Klaviatura navigatsiyasi, focus ko'rinishi, ekran o'quvchi | Tekshirilmadi | Not verified |
| `prefers-reduced-motion` (ko'p animatsiya) | Tekshirilmadi | Not verified |

Tavsiya: CI'ga `@axe-core/playwright` qo'shish *yangi bog'liqlik* bo'ladi. Shuning uchun avval qo'lda axe tekshiruvi va 5 ta asosiy sahifa uchun checklist qilinsin.

## 5. i18n va alifbo

- **Uchta matn holati mavjud:** eski lotin (sh, ch, o', g'), kirill (`frontend/src/lib/transliterate.ts` `latinToCyrillic`) va yangi "IlmIldizi alifbosi" (`frontend/src/lib/ilm-alphabet.ts`, `IlmAlphabetSync.tsx`).
- **Prod holati:** alifbo `NEXT_PUBLIC_ILM_ALPHABET_ROLLOUT` build argumenti bilan yoqiladi. Prod qiymati bu auditda tekshirilmadi.
- **Asosiy muammo — I18N-01.** Transliteratsiya faqat UI qatlamida qilinadi. Bazadagi kontent (savollar, izohlar, postlar), tab sarlavhasi va Telegram xabarlari eski lotinda qoladi. Natijada bir ekranda ikki alifbo aralashadi.
- **Aniqlanmagan.** Yangi alifboning rasmiy huquqiy holati va joriy etish muddati bu auditda tekshirilmadi. `docs/audits/UZBEK_ALPHABET_MIGRATION.md` "o'tish jarayonida" deydi, lekin manba keltirmaydi. Ommaviy imtihonga tayyorlanayotgan o'quvchi uchun imtihon materiallari qaysi alifboda ekani muhim. Bu masala mahsulot qarori sifatida tasdiqlanishi kerak.
- **Tavsiya.** Foydalanuvchiga tanlov berish (standart: imtihon materiallari alifbosi). Kontent ham shu tanlovga mos ko'rsatilsin, aks holda yangi alifbo faqat bezak bo'lib qoladi.

## 6. Tavsiyalar (ustuvorlik bo'yicha)

1. **P1.** Dashboard: bitta asosiy harakat (NBA) va qolganlarini yig'ish. Mobilda hero rasmni kichraytirish.
2. **P1.** Premium va landing matnlarini haqiqiy jarayonga moslash (UX-12, MO-02).
3. **P1.** Ball bashorati bo'yicha yagona siyosat (UX-05).
4. **P2.** Alifbo: kontentga ham qo'llash yoki tanlov berish.
5. **P3.** Tur bir marta ko'rsatilsin (holat serverda saqlansin). Sahifa sarlavhalari va tap target'larni tuzatish.
