# EduIntelligence eksporti (`eduexport`)

Faqat o'qiladigan, HMAC bilan imzolangan API: EduIntelligence o'z jadvali bo'yicha
ma'lumot tortadi (pull). To'liq shartnoma: EduIntelligence repo,
`docs/ILMILDIZI_EDUEXPORT_CONTRACT.md` (v1.1.0, draft).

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

Sarlavhalar: `X-EduExport-Key-Id`, `X-EduExport-Timestamp` (±300 s),
`X-EduExport-Signature = hex(HMAC-SHA256(secret, "GET\n<path>\n<sorted query>\n<ts>"))`.

## Nima chiqadi, nima chiqmaydi

- O'quvchi: `HMAC-SHA256(EDUEXPORT_PSEUDONYM_SECRET, "profile:<id>")` — qaytarib bo'lmaydi.
- Hech qachon: ism, username, email, telefon, Telegram/Google ID, avatar, viloyat, maktab,
  erkin matnli javoblar, AI izohlari, savol matni, javob kalitlari, tanlangan variant.
- Eksport qilinmaydi: yakunlanmagan, anti-cheat chetlatgan urinishlar; o'qituvchi, admin,
  staff va o'chirilgan (nofaol) akkauntlar; fansiz testlar.
- `grade_level = 0` (sinf saqlanmaydi); `response_time_ms = null` vaqt o'lchanmagan
  bo'lsa (shartnoma G1, v1.1.0).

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
