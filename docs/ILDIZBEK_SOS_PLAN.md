# Ildizbek — Hamjamiyatdagi SOS savollarga javob (reja)

Holat: reja. Kod yozilmagan. Sana: 2026-12-11.

## 1. Faktlar (prod, 2026-12-11)

- Oxirgi 30 kunda 57 post; jami 107. Turlari: SOS 54, yutuq 19, test natijasi 18, sertifikat 16.
- 54 SOS savoldan 50 tasida bitta ham izoh yo'q; 30 kunda jami 2 izoh.
- Lekin SOS so'rovnomalarida jami 216 ovoz bor: odamlar ovoz beradi, izoh yozmaydi.
  Demak "javobsiz" degani "to'g'ri variantni tushuntiradigan odam yo'q" degani, "hech kim ko'rmaydi" emas.
- SOS manbalari: test 19, sprint 16, blitz 14, stress 2, noma'lum 3.
  SOS test yechish paytida chiqariladi.
- `poll_data` ichida bular saqlanadi: savol matni, variantlar, `correct_option`, `explanation` (54 dan 31 tasida bor), `author_reveal_at`.
- Mavjud himoya (`CommunityPost.public_poll_data`):
  - to'g'ri javob faqat ovoz berganga ko'rinadi;
  - muallifga esa `author_reveal_at` dan keyin ko'rinadi (SOS yaratilgandan 3 soat keyin).
  - Sabab: SOS test paytida javob kalitiga aylanmasin.
- Izohlar `CommunityPostComment` (oddiy foydalanuvchi FK). Ular hamma uchun bir xil ko'rinadi.
- Izoh bildirishnomasi bor: `background.submit(send_post_comment_notification, ...)`.

## 2. Asosiy xavf: test paytida javob kaliti

Ildizbek oddiy izoh yozsa, izoh hammaga ochiq bo'ladi. U test hali tugamagan muallifga ham, ovoz bermaganlarga ham to'g'ri javobni aytib qo'yadi.
Natijada mavjud anti-cheat qoidasi buziladi.

Shuning uchun AI javobi oddiy izoh **bo'lmaydi**. U postga biriktirilgan alohida tushuntirish bo'ladi va xuddi `correct_option` kabi yashiriladi:
- ovoz berganga ko'rinadi;
- muallifga `author_reveal_at` dan keyin ko'rinadi;
- qolganlarga "Ovoz bering — Ildizbek tushuntirishini ko'rasiz" ko'rinadi.

Bu ovoz berishga qo'shimcha sabab ham beradi.

## 3. Yechim

### Backend
1. **Saqlash** — `poll_data['ai_explanation']`, migratsiyasiz. Maydonlari:
   - `text`, `model`, `prompt_version`, `created_at`, `helpful`, `not_helpful`.
   - `poll_data` JSONField allaqachon bor va `public_poll_data` uni yashirish yo'lini beradi.
   - Taxmin: alohida jadval kerak emas, chunki bitta postga bitta AI javob bo'ladi.
2. **Yaratish** — `tutor/sos.py` `answer_sos(post_id)`:
   - kirish: savol matni, variantlar, to'g'ri variant va rasmiy `explanation`;
   - rasm bo'lsa, vision modeli ishlatiladi (`GROQ_VISION_MODEL`);
   - prompt qoidalari:
     - qisqa (≤ 900 belgi), "nega to'g'ri" va "nega boshqalari xato";
     - rasmiy izohga zid gapirmaydi;
     - bilmasa "Ma'lumot yetarli emas" deydi;
     - KaTeX formatida formula;
   - muallifning shaxsiy natijalari (Twin, xatolar) **kirmaydi**, chunki javob ommaviy;
   - fan ko'rsatmasi `subject_slug` bo'yicha mavjud `teaching`/prompt qismidan olinadi;
   - `core.ai_client` orqali yangi task turi `sos_answer` (model nomlari `core/ai_models.py` da qoladi);
   - `AIUsageLog` ga yoziladi.
3. **Qachon ishga tushadi** (ikkala yo'l ham `answer_sos` ni chaqiradi):
   - **Navbat:** management buyruq `answer_sos_questions`, cron har 10 daqiqada:
     - `post_type='sos_question'`;
     - `created_at` 15 daqiqadan eski, 7 kundan yosh;
     - `is_hidden=False`;
     - `ai_explanation` yo'q;
     - eng ko'pi 20 ta.
   - **Darhol:** "Ildizbekdan tushuntirish so'rash" tugmasi. Uni faqat ovoz bergan yoki (reveal'dan keyin) muallif bosadi.
     - endpoint `POST /api/tutor/sos/<post_id>/`, sinxron, natija qaytariladi.
4. **Idempotentlik** — `select_for_update(of=('self',))` va "`ai_explanation` bormi?" tekshiruvi. Ikki parallel chaqiruv ikkita javob yozmaydi. Muvaffaqiyatsiz LLM chaqiruvi hech narsa yozmaydi.
5. **Cheklovlar:**
   - flag `ildizbek_sos` (admin_only bilan boshlanadi);
   - kunlik umumiy limit `ILDIZBEK_SOS_DAILY` (sukut 100), `cache` hisoblagichi;
   - darhol tugma foydalanuvchi AI chat kvotasidan 1 ta oladi (`ai_quota_allowed`);
   - shikoyati bor yoki yashirilgan postga javob yo'q;
   - shikoyat tushsa, AI javobi ham yashiriladi (post yashirilganda u ko'rinmaydi).
6. **Ko'rsatish** — `public_poll_data` ga `ai_explanation` qo'shiladi:
   - `correct_option` ko'rinsa, `text` bilan to'liq;
   - aks holda `{'locked': True}`.
7. **Baho** — `POST /api/tutor/sos/<post_id>/feedback/` `{helpful: bool}`. Bitta foydalanuvchi bitta ovoz beradi (`voters` ro'yxati `poll_data` da, javobda chiqmaydi).
   - `tutor_eval` / `_quality_stats` ga "SOS helpful %" qo'shiladi.

### Frontend (`/feed`, SOS karta)
- So'rovnoma ostida "🤖 Ildizbek tushuntirishi · AI, xato qilishi mumkin" bloki.
  Formula va markdown uchun mavjud `MentorMessage` ishlatiladi.
- Qulflangan holat: "Ovoz bering — tushuntirish ochiladi".
- Javob yo'q va ruxsat bor bo'lsa: "Ildizbekdan so'rash" tugmasi.
- Pastda "Foydali / Foydali emas" tugmalari.
- AI bloki odam izohlaridan alohida turadi, shuning uchun odam izohlarini bosib qo'ymaydi.

### Bildirishnoma
- AI javob yozilganda muallifga Telegram/push xabari yuboriladi, lekin faqat `author_reveal_at` dan keyin.
  Navbat buyrug'i shuni tekshiradi; reveal'gacha xabar kechiktiriladi.

## 4. Testlar (`tests/test_ildizbek_sos.py`)
- Ovoz bermagan foydalanuvchi va reveal'dan oldingi muallif `text` ni ko'rmaydi (feed API orqali).
- Ovoz bergan foydalanuvchi va reveal'dan keyingi muallif `text` ni ko'radi.
- Navbat: 15 daqiqadan yosh post, yashirilgan post va javobi bor post o'tkazib yuboriladi.
- Ikki marta chaqirilganda bitta javob yoziladi; LLM xatosida hech narsa yozilmaydi.
- Flag o'chiq bo'lsa, endpoint 404/403 qaytaradi va navbat hech narsa qilmaydi.
- Kunlik limit ishlaydi; darhol tugma kvota oladi.
- Promptda muallifning shaxsiy ma'lumoti yo'q.
- Feedback: bitta foydalanuvchi bitta ovoz.

## 5. Bosqichlar (PR)
1. **PR A (backend):**
   - `tutor/sos.py`, `ai_explanation` ni `public_poll_data` da yashirish;
   - navbat buyrug'i, endpointlar, flag, limit;
   - testlar.
2. **PR B (frontend):** SOS kartadagi AI bloki, tugma va baho.
3. **Server** (egasi "ha" degandan keyin):
   - deploy;
   - flag `ildizbek_sos` admin_only;
   - cron qatori `answer_sos_questions`;
   - eski 50 ta javobsiz SOS uchun bir martalik ishga tushirish.

## 6. Ochiq savollar (egasi uchun)
- Kunlik umumiy limit (100) va darhol tugma kvotadan olinishi ma'qulmi?
- Javobsiz eski SOS'larga (50 ta) bir martada javob yozilsinmi yoki faqat yangilariga?
- Mavjud rasmiy `explanation` bo'lsa ham AI tushuntirishi kerakmi?
  Taklif: ha, lekin rasmiy izohga asoslangan qisqa "nega" bo'lsin.

## 7. Qilinmaydi
- Hamjamiyatda alohida chatbot (`/mentor` ni takrorlaydi).
- AI ning oddiy izoh sifatida yozilishi (anti-cheat buziladi).
- Muallifning shaxsiy natijalarini ommaviy javobga qo'shish.
