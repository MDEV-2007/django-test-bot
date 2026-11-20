# EduIntelligence eksporti (`eduexport`)

Faqat o'qiladigan, HMAC bilan imzolangan API: EduIntelligence o'z jadvali bo'yicha
ma'lumot tortadi (pull). To'liq shartnoma: EduIntelligence repo,
`docs/ILMILDIZI_EDUEXPORT_CONTRACT.md` (v1.5.0, draft).

## Holat

- Kod: `backend/eduexport/` (branch `feat/eduexport`). Testlar: `tests/test_eduexport.py`
  (faqat sintetik test ma'lumotlari).
- **Sozlanmagan = o'chiq** (404). Production'da yoqish, real o'quvchi ma'lumotini
  uzatish — alohida ruxsat va huquqiy tekshiruv (legal gate) talab qiladi.

## Endpointlar

`GET /api/eduexport/v1/<dataset>?cursor=&limit=` (`limit` 1–5000)

| Dataset | Qator | Kursor |
|---------|-------|--------|
| `assessment_attempts` | yakunlangan urinish | `(completed_at, id)` |
| `question_responses` | eksport qilingan urinishning javobi | `(attempt.completed_at, attempt_id, id)` |
| `labels` | fan / mavzu / test nomi, savol uchun neytral yorliq | `(tur, id)` |
| `deletions` | o'chirilgan o'quvchi psevdonimi | `id` |
| `invalidations` | eksportdan chiqqan urinish / o'chirilgan javob | `(txid, seq)` |
| `change_head` | o'zgarishlar oqimi boshlanadigan nuqta (yozuvsiz) | — |

`assessment_attempts` va `question_responses` uchun `mode=changes` — o'zgarishlar oqimi
(v1.2.0, G2; v1.4.0): kursor `(txid, seq)`, har bir sahifa o'zgargan urinishlarning **joriy**
holatini `source_revision` bilan qayta yuboradi.

Sarlavhalar: `X-EduExport-Key-Id`, `X-EduExport-Timestamp` (±300 s),
`X-EduExport-Signature = hex(HMAC-SHA256(secret, "GET\n<path>\n<sorted query>\n<ts>"))`.

`GET /api/eduexport/v1/manifest` (imzolangan) — `contract_version`, `is_synthetic`,
`max_page_size` va har bir dataset uchun `fields` (maydonlar ro'yxati) hamda `modes`.
EduIntelligence har sinxronizatsiya boshida uni tekshiradi; mos kelmasa hech narsa yuklamaydi.

Himoya (shartnoma v1.5.0 yozuvlari o'zgarmagan, faqat server tomoni):

- Faqat `limit`, `cursor`, `mode` parametrlari; boshqasi `400 unknown_parameter`.
- Maydonlar ro'yxati (`eduexport.export.FIELDS`): ro'yxatdan tashqari maydonli yozuv hech
  qachon yuborilmaydi (`500 field_allowlist`, log'da faqat dataset nomi).
- Kalit bo'yicha daqiqasiga `EDUEXPORT_RATE_LIMIT_PER_MINUTE` so'rov (standart 300, 0 = o'chiq);
  oshsa `429 rate_limited` va `Retry-After: 60`.
- Oddiy foydalanuvchi sessiyasi (hatto superuser) imzosiz kira olmaydi (`401`); POST/PUT/DELETE `405`.

## Nima chiqadi, nima chiqmaydi

- O'quvchi: `HMAC-SHA256(EDUEXPORT_PSEUDONYM_SECRET, "profile:<id>")` — qaytarib bo'lmaydi.
- Hech qachon: ism, username, email, telefon, Telegram/Google ID, avatar, viloyat, maktab,
  erkin matnli javoblar, AI izohlari, savol matni, javob kalitlari, tanlangan variant.
- Eksport qilinmaydi: yakunlanmagan, anti-cheat chetlatgan urinishlar; o'qituvchi, admin,
  staff va o'chirilgan (nofaol) akkauntlar; fansiz testlar.
- `grade_level = 0` (sinf saqlanmaydi); `response_time_ms = null` vaqt o'lchanmagan
  bo'lsa (shartnoma G1, v1.1.0).

## O'zgarishlarni kuzatish (G2, v1.2.0)

`tests_app_attempt` va `tests_app_attemptanswer` dagi har bir INSERT/UPDATE/DELETE
(yakunlangan urinishlar uchun) **ma'lumotlar bazasi trigger'lari** orqali
`eduexport_exportchange` ga yoziladi — `QuerySet.update()` va `save(update_fields=…)`
ham ushlanadi (AI qayta baholash, o'qituvchi tuzatishi, anti-cheat belgisi, muddat
bo'yicha yopilgan urinish). PostgreSQL: migratsiya `eduexport/0002`; SQLite (testlar):
har `migrate` dan keyin. Tozalash: `manage.py eduexport_prune_changes --keep-days 90`.

Iste'molchi tartibi: `change_head` → snapshot (eski kursorlar) → `mode=changes` va
`invalidations` shu head'dan.

### Tranzaksiya tartibi (v1.4.0)

O'zgarish `seq` (id) trigger ishlaganda beriladi, qator esa tranzaksiya commit bo'lganda
ko'rinadi — shuning uchun id'lar tartibsiz ko'rinadi: `seq=100` ni olgan tranzaksiya
`seq=101` dan keyin commit bo'lishi mumkin. Faqat `seq` bo'yicha yurgan iste'molchi 100 ni
hech qachon ko'rmasdi (v1.2.0 dagi xato).

v1.4.0 da har bir qator yozgan tranzaksiyaning id'sini (`txid`, `pg_current_xact_id()`)
saqlaydi. Oqim qatorlarni `(txid, seq)` tartibida va faqat
`txid < pg_snapshot_xmin(pg_current_snapshot())` bo'lganlarini beradi — ya'ni tugagan
tranzaksiyalarnikini. Ulardan pastda yangi qator paydo bo'lmaydi, shuning uchun kursor
bo'shliqsiz oldinga yuradi. Ochiq qolgan tranzaksiya undan keyingi o'zgarishlarni ham
vaqtincha ushlab turadi (yo'qotmaydi). `source_revision` = `txid` (o'qish tartibida
o'sadi); `change_head` = gorizont − 1. SQLite (testlar) da `txid = 0`, tartib = `seq`.

v1.2.0 dagi bir qismli `mode=changes`/`invalidations` kursorlari 400 qaytaradi:
iste'molchi `change_head` dan qayta boshlaydi. Oqim faqat asosiy (primary) bazadan
o'qilishi kerak.

### PostgreSQL semantikasi va chegaraviy holatlar

| Holat | Xulq | Asos |
|---|---|---|
| Kech commit (kichik id keyin commit) | o'tkazib yuborilmaydi; keyingi o'qishda keladi | horizon ostidagi tranzaksiyalar tugagan, yangi tranzaksiya kattaroq xid oladi |
| Rollback | qator yo'qoladi, oqim to'xtamaydi | trigger yozuvi tranzaksiya bilan birga bekor bo'ladi |
| Savepoint / ichki `atomic` | yuqori darajadagi xid yoziladi | `pg_current_xact_id()` top-level xid'ni qaytaradi |
| Uzoq **yozuvchi** tranzaksiya | undan keyingi barcha o'zgarishlar u tugaguncha **ushlanadi** (yo'qolmaydi) | xmin = eng eski ishlayotgan xid |
| Uzoq **faqat o'qiydigan** tranzaksiya (pg_dump, hisobot) | oqimni ushlamaydi | xid faqat birinchi yozuvda beriladi; xid'siz tranzaksiya snapshot xip/xmin ga kirmaydi |
| Klasterdagi boshqa bazadagi yozuvchi tranzaksiya | oqimni ushlaydi | snapshot xmin butun klaster bo'yicha |
| 2PC (`PREPARE TRANSACTION`) | COMMIT/ROLLBACK PREPARED gacha ushlaydi | prepared tranzaksiya ishlayotgan hisoblanadi |
| XID wraparound | muammo emas | `xid8` 64-bit (epoch bilan), qaytmaydi; `bigint` ga 2^63 gacha sig'adi |
| Hot standby / replica | ishlatilmaydi | o'qish primary'dan; standby'da `pg_current_xact_id()` chaqirib bo'lmaydi |
| `pg_upgrade` | xavfsiz | xid va epoch saqlanadi |
| `pg_dump` → yangi klasterga restore | xid hisoblagichi qaytadan boshlanadi | kursor horizon'dan oldinda bo'lsa 409 `cursor_ahead`; iste'molchi `change_head` dan qayta boshlaydi |

Operatsion tavsiyalar: `idle_in_transaction_session_timeout` (masalan 5 min) va uzoq
yozuvchi tranzaksiyalarni kuzatish — ular oqimni kechiktiradi. Lag'ni kuzatish:
`SELECT txid_current_snapshot()` dagi xmin bilan iste'molchi kursoridagi txid farqi.
Restore'dan keyin kursor hali horizon'dan pastda bo'lishi mumkin (agar yangi klaster
allaqachon o'sha xid'gacha yetgan bo'lsa) — shuning uchun har qanday dump/restore yoki
bazani almashtirishdan keyin iste'molchi holatini qo'lda reset qilish majburiy.

## O'chirish

`accounts/deletion.py` (o'quvchi o'zi o'chirsa) va `Profile` o'chirilishi (`pre_delete`
signal) `ExportTombstone` yozadi; `deletions` uni psevdonim sifatida beradi va o'sha
o'quvchining urinishlari eksportdan chiqadi.

## Yoqish (faqat ruxsatdan keyin)

```
EDUEXPORT_KEYS=eduintel:<>=32 belgi>
EDUEXPORT_PSEUDONYM_SECRET=<alohida sir>
EDUEXPORT_ALLOWED_IPS=<EduIntelligence IP>
```

Endpoint faqat SELECT bajaradi (`test_endpoint_never_writes`).

## Kontent versiyalari (G4, v1.3.0 / v1.5.0)

`question_responses.question_version` — javob baholangan savol versiyasi,
`assessment_attempts.assessment_version` — urinish boshlangandagi test versiyasi
(`NULL` = versiyalashdan oldingi javob). Versiya faqat kontent xeshi o'zgarganda oshadi.
Savolni tahrirlovchi har bir oqim (o'qituvchi muharriri, panel kalit tekshiruvi, admin)
avval savol qatorini qulflaydi (`tests_app.versioning.lock_question`), shuning uchun
parallel tahrirlar ketma-ket bajariladi va har biri o'z versiyasi va `QuestionRevision`
yozuvini oladi. v1.5.0 = v1.4.0 oqim tartibi + shu maydonlar.
Deploy'dan keyin bir marta: `manage.py backfill_question_versions` va
`manage.py backfill_answer_snapshots` (ikkalasi idempotent).

Qoida (M5, egasi qarori; EduIntelligence ADR 0012): savol mazmuni yoki javob kaliti
o'zgarsa EduIntelligence'da yangi item/versiya bo'ladi. Eski va yangi versiyalar alohida
saqlanadi va hech qachon avtomatik birlashtirilmaydi — versiyalashdan oldingi javoblar
(`question_version = NULL`) va 1-versiya ham. `QuestionRevision.snapshot` har versiyaning
to'liq mazmunini (variant id va tartibi bilan) saqlaydi; har bir javobning
`selection_snapshot` i o'quvchi aynan qaysi variantni tanlaganini saqlaydi (M4).
