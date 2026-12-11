# IlmIldizi — O'quv tajribasi auditi ("Duolingo darajasi" mezoni bilan)

**Sana:** 2026-12-11. **Holat:** faqat o'qish. Kod va prod agregatlari ishlatildi.

---

## 1. Qisqa xulosa

IlmIldizida o'qish tajribasining barcha qismlari bor: diagnostika, Leitner revision, flashcard, sprint, kunlik halqa, AI tutor, mastery xaritasi. Lekin ular bitta ketma-ket yo'lga birlashmagan, va eng muhim qism — **xatodan o'rganish** — kontent yetishmasligi sababli zaif.

Duolingo darajasidagi tajribaning uch sharti bor:

1. bitta qisqa kunlik birlik;
2. takrorlash yuki nazorat ostida;
3. o'sish ko'rinadi.

IlmIldizi hozircha uchalasini ham bajarmaydi.

## 2. Mastery

| Jihat | Holat | Dalil |
|---|---|---|
| Mastery o'lchovi | BKT `p_mastery` (Twin), forgetting bilan diskontlangan (faqat xaritada) | `intelligence/twin.py` `knowledge_map`, `recall_mastery` |
| "O'zlashtirilgan" chegarasi | `p_mastery ≥ 0.95` va `confidence ≥ 0.4` (Twin); UI'da ≥95% | `twin.py` `MASTERY_P`, `LOW_CONFIDENCE` |
| Dalil zichligi | 5 871 holatning 58% (3 403 tasi) 3 tadan kam javobga tayanadi; ≥5 javob — 1 346 | prod |
| Mavzu qamrovi | 588 faol savol (35.1%) mavzusiz, ya'ni Twin'ga umuman kirmaydi | prod `Question.topic=None` |
| O'sish ko'rsatilishi | Xarita joriy foizni ko'rsatadi; "o'tgan haftaga nisbatan" delta yo'q | `knowledge_map` javobi |

**Xulosa.** Mastery modeli bor, lekin ko'p o'quvchida u "taxminiy" holatda. Dalil kam bo'lgani uchun shunday bo'lishi to'g'ri, lekin bu o'quvchiga motivatsiya bermaydi.

## 3. Spaced repetition (takrorlash)

**Mexanizm.** Leitner qutilari `BOX_DAYS = [0, 1, 3, 7]` (`tests_app/revision.py:12`). 4 ta ketma-ket to'g'ri javobdan keyin (≈11 kun) element "o'zlashtirilgan" bo'ladi va boshqa qaytmaydi. Xato javob elementni 0-qutiga qaytaradi.

**Qanday to'ladi.** Testdagi har bir xato javob `RevisionItem` yaratadi yoki uni 0-qutiga tushiradi, `due_at=None` bilan (`tests_app/api.py:1335-1360`). Sprint ham shunday qiladi (`sprint/services.py:70`).

**Prod holati:**

| Ko'rsatkich | Qiymat |
|---|---|
| Faol (o'zlashtirilmagan) elementlar | 18 465 |
| O'zlashtirilgan | 1 193 |
| Egalari | 612 o'quvchi (≈30 element / o'quvchi) |
| 30 kunlik revision javoblari | 270 |

**Muammolar:**

- **LE-01 (P1) — revision qarzi.** Navbat to'lish tezligi bo'shash tezligidan bir necha barobar katta. NBA 1-qoidasi "N ta xatoni takrorlash vaqti keldi" har doim g'olib chiqadi (`intelligence/nba.py` `decide`). Shu sabab 183 tavsiyaning 99 tasi revision. O'quvchi tugamaydigan ro'yxatni ko'radi. Bu Duolingo'dagi "review overload" muammosining aynan o'zi.
- **LE-02 (P2) — "o'zlashtirilgan" juda erta va qaytmaydi.** 11 kundan keyin element hech qachon qayta tekshirilmaydi. Imtihon bir necha oydan keyin bo'lsa, unutish nazoratdan chiqib qoladi.
- **LE-03 (P2) — testdagi xato darhol revision bo'ladi.** O'quvchi izohni ko'rmagan bo'lishi mumkin. 43.9% savolda izoh umuman yo'q. Izohsiz takrorlash bilim bermaydi, faqat javobni yodlatadi.

**Tavsiya (kichik o'zgarishlar):**
- kunlik revision sessiyasi 10–15 element bilan cheklansin;
- elementlar Twin `recall_mastery` bo'yicha eng zaif mavzudan saralansin;
- NBA 1-qoidasi faqat "bugungi limit hali bajarilmagan" holatida ishlasin;
- "o'zlashtirilgan" elementlar 30 va 90 kunda bir martadan qayta tekshirilsin (`BOX_DAYS` kengaytirish).

## 4. Kunlik birlik va oqim

| Birlik | Davomiylik | Prod natijasi | Kuzatuv |
|---|---|---|---|
| Learning Loop | "60 daqiqalik marafon", 3 raund × 4 bosqich | 506 sikl / 30 kun, sandiq faqat 10 tasida (2%) | Juda uzun; tugatish ehtimoli past |
| NBA tavsiyasi | 3.5–10 daqiqa (`DURATION`) | 183 ko'rsatilgan, 19 qabul qilingan | Yaxshi o'lcham, lekin dashboard'da yo'qoladi |
| Kunlik vazifalar | 3 ta vazifa (test, arena, dars) | prod natija yo'q | XP o'qishni emas, faollikni baholaydi |
| Tezkor test | 7 savol, 3 daqiqa | — | Eng yaxshi aktivatsiya birligi; ro'yxatdan keyin darhol taklif qilish kerak |

**Tavsiya.** Kunlik birlik = bitta NBA sessiyasi (≈5–10 daqiqa). Loop'ning birinchi raundi (15 daqiqa) to'liq sikl hisoblansin.

## 5. Geymifikatsiya zararlari

| ID | Zarar | Dalil | Ustuvorlik |
|---|---|---|---|
| GA-01 | **XP faollik uchun beriladi, o'qish uchun emas.** Arena +200 XP, dars +100 XP, Milliy test +150 XP. Mastery uchun XP (`enable_mastery_rewards`) o'chiq | UI (lokal); `twin.py` `_mastery_reward`; prod flag | P2 |
| GA-03 | **Ijtimoiy XP farming.** Post uchun +15 XP (kunlik limit bor) | `learning/api.py:1343`, `:1793` | P2 |
| GA-04 | **Tanga iqtisodida chetlanishlar.** Eng ko'p tangaga ega o'quvchida 97 610 tanga; ikkinchisida 41 365 tanga 0 XP bilan, ya'ni o'qish faolligisiz. Manbasi aniqlanmadi | prod agregat | P2 |
| GA-05 | **Streak yolg'oni.** Streak hech qachon 0 ga tushmaydi; nofaol foydalanuvchiga "N kunlik streakingiz bugun o'chib qolish xavfida" xabari boradi. Haqiqatda streak allaqachon uzilgan va qaytganda 1 ga tushadi | `accounts/models.py:289`; `telegrambot/services/streak_reminder.py:62-65` | **P0** (GR-01) |
| GA-06 | **Leaderboard bosimi.** Re-engagement matni: "raqiblaringiz ancha oldinga o'tib ketishdi". Bu FOMO ohangi; hozircha xato tufayli yuborilmaydi | `streak_reminder.py:167-170` | P3 |
| GA-07 | **Botga qarshi "Arena".** 75 battle'dan 74 tasi bot bilan. Ijtimoiy raqobat aslida yo'q, lekin XP eng yuqori | prod `Battle` | P3 |
| GA-08 | **Streak multiplier.** Streak 30+ bo'lsa tanga 2× (`stability_multiplier`). Seriya o'qish sifatidan qat'i nazar mukofotlanadi | `accounts/models.py:268-280` | P3 |

**Printsip.** Mukofot o'lchanadigan o'qish natijasiga bog'lansin: Twin'da mastery o'sishi yoki kechiktirilgan to'g'ri javob. `enable_mastery_rewards` mexanizmi tayyor, faqat CO-01 (mavzu teglari) hal qilingandan keyin yoqilishi kerak. Aks holda mukofot Tarixdan boshqa fanlarda deyarli ishlamaydi.

## 6. Feedback va izohlar

- **Izoh qamrovi.** 736 / 1 675 faol savolda izoh yo'q (43.9%). Izohsiz savolda Loop `"Kalit atama va mantiqiy bog'liqlikni eslab qoling."` kabi umumiy matn ko'rsatadi (`learning_loop/views.py:594`). Bu o'qish emas, to'ldiruvchi matn.
- **AI izohlar.** AI tomonidan yaratilgan izohlar "tekshirilmagan" belgisi bilan ko'rsatiladi (PR #28/#29). Ekspert reviewer'lar soni 0 (`SubjectReviewer`). Oldingi tekshiruvda Groq Tarix izohlarida faktik xatolar topilgan (2026-12-01). **Xavf:** o'quvchi noto'g'ri faktni o'rganadi.
- **Tavsiya.** Tarix bo'yicha 1–2 ta haqiqiy o'qituvchini reviewer qilish (`intel_reviewer add`). Izohsiz savollarni test aylanmasidan vaqtincha chiqarish yoki ularni pastroq ustuvorlik bilan berish.

## 7. Tutor va o'qish (qisqa)

- Ildizbek javoblari Twin'ga dalil sifatida yozilmaydi; dars ichidagi tekshiruvlar ham hisobga olinmaydi (`tutor/lessons.py:286-306`). **Bu to'g'ri.**
- `learning_gain` darsdan keyingi 7 kunlik mastery o'zgarishini o'lchaydi va "nazorat guruhisiz — sababiy emas" deb ochiq aytadi. Prodda dars 6 ta, namuna yetarli emas.

## 8. Duolingo darajasiga yetish uchun minimal yo'l

1. Kunlik birlik: 1 ta NBA sessiyasi, 5–10 daqiqa, aniq oxiri bilan.
2. Revision limiti va saralash (LE-01).
3. Har sessiya oxirida: "bugun X mavzuda +Y%" (Twin delta, `confidence` yetarli bo'lsa).
4. Tarix izohlarini 100% ga yetkazish (ekspert tekshiruvi bilan).
5. XP'ni mastery'ga bog'lash va streak xatosini tuzatish.
