# Learning Loop — production funnel diagnostikasi

Sana: 2026-11-29. Manba: prod bazasi, `scripts/prod_loop_funnel.py` (faqat o'qiydi, agregat).
Faqat `role='student'`. Prodda barcha 490 sikl oxirgi 30 kun ichida yaratilgan, shuning uchun
"30 kun" va "butun davr" natijalari bir xil. Kodga o'zgartirish kiritilmagan.

## 1. Bosqich qanday yoziladi (kod bo'yicha)

| Bosqich | Serverda izi | Ishonchlilik |
|---|---|---|
| Loop yaratilgan | `DailyLearningLoop` qatori. **`GET /api/v1/loop/current/` da avtomatik yaratiladi** — dashboarddagi `MagneticLoopCard` ochilishi bilan (`useContinuousLoop.ts:545`). | Faqat "dashboardni ochgan" degani |
| Shpargalka ko'rilgan | **Yo'q.** Loop modalini ochish yozilmaydi; karta va modal bir xil GET so'rovini yuboradi | Ma'lumot yo'q |
| Shpargalkadan sprintga o'tilgan | `current_stage >= STAGE_2_SPRINT` ("Tayyorman, sprintga start!" bosilgan) | Aniq |
| Sprint boshlangan | `QuizSessionAnswer` (sprint sessiyasi), ≥1 javob | Aniq |
| Sprint tugatilgan | `current_stage >= STAGE_3_CLEANUP` | Aniq |
| Xatolar bosqichiga kirgan | `current_stage >= STAGE_3` va `session_mistakes_ids` bo'sh emas | Aniq |
| Xatolar: kartochka bilan ishlash | **Yo'q.** Kartani ag'darish/tozalash faqat klientda | Ma'lumot yo'q |
| Xatolar tugatilgan | `current_stage >= STAGE_4_ARENA` va xatolar bo'lgan | Aniq |
| Arena boshlangan | Arena sessiyasida ≥1 javob | Aniq |
| Arena tugatilgan = loop yakunlangan | `current_stage = STAGE_5_COMPLETED` | Aniq |
| Mukofot | `is_chest_claimed` | Aniq |

`current_stage` bir qator ichida faqat oldinga siljiydi (`AdvanceStageView` 409 bilan himoyalangan);
fan almashtirish faqat `STAGE_1` da qatorni qayta o'rnatadi; sessiya javoblari o'chirilmaydi —
shuning uchun "bosqichga yetgan" = `current_stage` dan keyingi bosqichlar, tarix yo'qolmaydi.

## 2. Funnel (prod)

| # | Bosqich | Sikl | % oldingi | O'quvchi | % oldingi | % jami |
|---|---|---|---|---|---|---|
| 1 | Loop yaratilgan (dashboard avtomatik) | 490 | – | 259 | – | 100% |
| 2 | Shpargalka ko'rilgan | **ma'lumot yo'q** | | | | |
| 3 | Shpargalkadan sprintga o'tilgan | 43 | 8.8% | 19 | **7.3%** | 7.3% |
| 4 | Sprint boshlangan (≥1 javob) | 33 | 76.7% | 19 | 100% | 7.3% |
| 5 | Sprint tugatilgan | 34 | 103%¹ | 14 | 73.7% | 5.4% |
| 6 | Xatolar bosqichiga kirgan | 33 | 97.1% | 13 | 92.9% | 5.0% |
| – | Xatolar: kartochka bilan ishlash | **ma'lumot yo'q** | | | | |
| 7 | Xatolar bosqichi tugatilgan | 31 | 93.9% | 12 | 92.3% | 4.6% |
| 8 | Arenaga kirgan | 32 | 103%² | 13 | 108%² | 5.0% |
| 9 | Arena boshlangan (≥1 javob) | 25 | 78.1% | 13 | 100% | 5.0% |
| 10 | Arena tugatilgan = loop yakunlangan | 18 | 72.0% | 8 | **61.5%** | 3.1% |
| 11 | Mukofot berilgan | 13 | 72.2% | 8 | 100% | 3.1% |

¹ Server sprintdan javobsiz o'tishga ruxsat beradi (javobsiz savol xato sanaladi) — 1 sikl shunday.
² Xatosiz sprint 3-bosqichni chetlab to'g'ridan-to'g'ri arenaga o'tadi.

Qo'shimcha:
- 1-sikllar (469): 442 tasi `STAGE_1_WARMUP` da turibdi, 6 — sprintda, 2 — xatolarda, 8 — arenada, 11 — yakunlangan.
- Sprintda qolgan 9 sikl: 2 tasida 0 javob, 5 tasida 1–3 javob, 2 tasida 4–6 javob. Hamma savolga javob berib, bosqich o'tmagani — 0.
- **Arenada qolgan 14 sikl: 7 tasida 0 javob, 7 tasida hamma arena savoliga javob berilgan, lekin bosqich yakunlanmagan.**
- Yakunlangan 18 sikldan 6 tasi mukofotsiz (`effort_ok=False`).
- Restart qilingan sikllar: 21.
- Tugatilgan sprint davomiyligi (1-javobdan oxirgisigacha), median: **1.1 daqiqa** 12 savolga (~5.5 s/savol).
- Loop yaratilgandan birinchi sprint javobigacha, median: 2.1 daqiqa.
- Sprint 12 savol (UI "15 savol" deydi), arena 5 savol.

## 3. Eng ko'p chiqib ketish qayerda

1. **Dashboard kartasi → sprintga start: 259 dan 19 o'quvchi (7.3%). 240 o'quvchi yo'qoladi —
   jami yo'qotishning 95% dan ortig'i.** Bu oraliq ikki qadamdan iborat: (a) kartani bosib modalni
   ochish, (b) shpargalkani o'qib "Tayyorman" bosish. **Ular orasidagi bo'linish bazada yo'q** —
   o'quvchilar kartani umuman bosmayaptimi yoki shpargalkada tashlab ketyaptimi, aytib bo'lmaydi.
2. **Arena → yakun: 13 dan 8 (61.5%).** Sikllar bo'yicha 25 dan 18. Bu yerda yo'qotishning yarmi
   (7 sikl) — o'quvchi barcha savolga javob bergan, lekin yakun serverga yetib bormagan.
3. **Sprint boshlangan → tugatilgan: 19 dan 14 (73.7%).** Qolganlarning ko'pi 1–3 savoldan keyin chiqqan.

Sprintni boshlagan o'quvchilardan 8/19 = **42%** loopni oxiriga yetkazadi. Ya'ni "boshlaganlar"
ichida loop o'rtacha ishlaydi; asosiy muammo — boshlanmasligi.

## 4. Ildiz sabablar

### RC1. Loop boshlanmaydi — sabab o'lchanmagan (asosiy, ~95% yo'qotish)
Isbotlangan: 92.7% o'quvchi hech qachon "Tayyorman" ni bosmagan. Isbotlanmagan: qaysi qadamda.
Koddagi omillar (har ikki qadamga ta'sir qilishi mumkin):
- Kartani bosmaslik: dashboardda ~20 blok bor, loop ulardan biri (Product Audit M2).
- Shpargalkada tashlab ketish: `_build_stage_data` dagi shpargalka **barcha mavzular uchun bir xil
  umumiy matn** ("har yili o'rtacha 2-3 ta savol tushadi", "layfxak") — `learning_loop/views.py:359-381`.
  Mavzuga xos shpargalka uchun `core.TopicCheatSheet` / `get_or_generate_topic_cheat_sheet` mavjud,
  lekin loopda ishlatilmaydi. 90 soniyalik taymer va 5 bosqichli stepper ishni uzun ko'rsatadi.
- Metrikaning o'zi: loop GET da yaratilgani uchun "65% loop boshlagan" (Product Audit 0.1) noto'g'ri edi.
  To'g'ri raqam: **7.3%**.

### RC2. Yakun klientning kechiktirilgan so'roviga bog'liq (isbotlangan, 7 sikl)
Oxirgi arena javobidan keyin `advance-stage` darhol yuborilmaydi: `startAutoplayTransition` 3 soniyalik
"tramplin" ko'rsatadi, so'rov faqat taymer tugagach yoki "o'tkazib yuborish" bosilganda ketadi
(`ContinuousLoopController.tsx:344-348`, `useContinuousLoop.ts:641-670`). Shu 3 soniyada modal
yopilsa, Telegram WebApp yopilsa, sahifadan chiqilsa yoki tarmoq xatosi bo'lsa — server yakunni
bilmaydi. O'quvchi esa "tugatdim" deb o'ylaydi. Ishonchli fakt: 7 ta arenada hamma savol javoblangan,
bosqich `STAGE_4` da qolgan. Aynan qaysi yo'l bilan uzilgani bazada yo'q.
Sprint uchun shu xavf bor, lekin prodda 0 holat.

Raqibga yutqazib chiqib ketish bu holatni tushuntirmaydi: qolgan 7 sikldan 3 tasida o'quvchi
raqibni yutgan yoki durang qilgan. Yakunlangan 18 sikldan esa 12 tasi yutqazgan — ya'ni yutqazganlar
ham odatda yakunlaydi. Bu klient tomonidagi uzilishni (RC2) qo'llab-quvvatlaydi.

### RC3. Davom ettirib bo'lmaydi (kod bo'yicha isbotlangan, ta'siri o'lchanmagan)
Sprint va arenadagi joriy savol indeksi faqat React holatida (`ContinuousLoopController.tsx:60-80`).
Modal qayta ochilsa sprint 1-savoldan boshlanadi; serverdagi javoblar `duplicate` bo'lib qaytadi, ya'ni
o'quvchi javob bergan savollarini qayta bosib chiqishi kerak. Bu chiqib ketgandan keyin qaytishni
qimmatlashtiradi.

### RC4. Qasos savollari sprintni siqib chiqaradi va mukofotni yo'qotadi (isbotlangan, 6/6)
Mukofotsiz yakunlangan **6 siklning hammasida** sabab bir xil: sprintda 12 savoldan faqat 3–5 tasiga
javob berilgan (server talabi ≥6 noyob javob), arenada esa 5/5. Mexanizm: xato javobda klient shu
savolning "qasos" nusxasini 3 pozitsiya keyinga qo'shadi, sprint esa **ro'yxatdagi pozitsiya bo'yicha 12 da
to'xtaydi** (`proceedSprintToNext`: `sprintIndex + 1 < 12`, `ContinuousLoopController.tsx:263`).
Qasos nusxasi bir xil `question_id` — noyob javoblar soni o'smaydi, asl savollar esa 12 dan tashqariga
surilib qoladi. Natija: **ko'p xato qiladigan, ya'ni eng zaif o'quvchi** 4 bosqichni o'tadi, lekin
mukofotsiz qoladi va sababini ko'rmaydi. Klient chegarasi (pozitsiya) va server sharti (noyob savol)
bir-biriga mos emas.

### Kuzatuv (sabab emas, sifat signali)
Sprint median 1.1 daqiqa 12 savolga — taxminan 5.5 s/savol. Tarix savollari uchun bu tez; taxmin bilan
bosishni ko'rsatishi mumkin. O'rganish sifatini alohida tekshirish kerak.

## 5. Tuzatish rejasi (tartib bilan)

| # | Ish | Nima o'zgaradi | Isbot / test |
|---|---|---|---|
| 1 | **O'lchash** (RC1): `ProductEvent.CLIENT_EVENTS` ga `loop_open` (modal ochildi), `loop_warmup_continue`, `loop_exit` (`props.source` = bosqich) | RC1 ni ikki qadamga ajratish | 7 kunlik ma'lumot: karta→modal va modal→sprint konversiyasi |
| 2 | **Serverda yakunlash** (RC2): oxirgi sprint/arena javobi kelganda `LoopAnswerView` bosqichni shu tranzaksiyada siljitadi; klientdagi 3 s tramplin faqat animatsiya | Yakun tarmoq/yopilishga bog'liq bo'lmaydi | Unit test: barcha arena javoblari → `STAGE_5`, mukofot bir marta; prodda "hamma javob, yakun yo'q" = 0 |
| 3 | **Davom ettirish** (RC3): `stage_data` ga javob berilgan savol id lari; klient birinchi javobsiz savoldan boshlaydi | Qaytgan o'quvchi qolgan joyidan davom etadi | Test: 5 javobdan keyin GET → 6-savoldan |
| 4 | **Kirishni qisqartirish** (RC1): shpargalka mavzuga xos (`TopicCheatSheet`) yoki 1 ekranli 3 fakt; dashboard kartasidan bir bosishda sprint; "15 savol" → haqiqiy son | Boshlash ehtimoli | A/B: karta→sprint ≥25% (hozir 7.3%) |
| 5 | **Sprint chegarasini noyob savollarga o'tkazish** (RC4): sprint barcha asl savollar javoblanmaguncha tugamaydi; qasos nusxalari limitga kirmaydi (yoki limit 6 noyob savol) | Zaif o'quvchi mukofotni yo'qotmaydi | Test: 7 xato bilan sprint → ≥6 noyob javob → mukofot; prodda mukofotsiz yakun 6/18 → 0 |

Tartib sababi: 1 bo'lmasa 4 ning ta'sirini o'lchab bo'lmaydi; 2, 3 va 5 kichik, xavfsiz va isbotlangan
(5 ni 2 bilan birga qilish mumkin — ikkalasi ham sprint/arena yakunlash mantig'i).
Maqsad (4 hafta): sprintga o'tish 7.3% → 25%, boshlaganlardan yakunlash 42% → 70%.

## 6. Qolib ketgan 7 sikl (prod, `scripts/prod_stuck_arena_check.py`, 2026-11-29)

| loop_id | Sana | Sikl | Arena javob | Sprint javob (noyob) |
|---|---|---|---|---|
| 23 | 2026-11-04 | 1 | 5/5 | 0 |
| 68 | 2026-11-05 | 1 | 5/5 | 7 |
| 51 | 2026-11-05 | 1 | 5/5 | 9 |
| 83 | 2026-11-06 | 1 | 5/5 | 8 |
| 81 | 2026-11-06 | 1 | 5/5 | 8 |
| 121 | 2026-11-07 | 3 | 5/5 | 6 |
| 105 | 2026-11-07 | 1 | 5/5 | 9 |

- Hammasi 2026-11-04 — 11-07 oralig'ida; bugungi sikl yo'q. Yangi kod faqat bugungi siklni yopadi,
  shuning uchun bu qatorlarga deploydan keyin ham tegilmaydi.
- 6 tasida mukofot sharti (sprint ≥6, arena ≥2) bajarilgan — server yakunni olganida mukofot
  berilgan bo'lardi. loop 23 da sprint javobi 0 — mukofot baribir berilmasdi.
- 11-07 dan keyin bunday holat yo'q. Sababi tekshirilmagan (o'sha kunlardagi frontend o'zgarishi
  yoki shunchaki arenaga yetganlar kamayishi bo'lishi mumkin).
- Kompensatsiya qilish-qilmaslik — mahsulot qarori; bazaga qo'lda yozilmagan.
