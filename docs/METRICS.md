# IlmIldizi metrika ta'riflari

Bitta manba: har bir raqam shu ta'rif bo'yicha va `scripts/prod_product_metrics.py`
skripti bilan olinadi. Ta'rif o'zgarsa — avval shu fayl, keyin skript. Hisobotda
raqam yonida sana va skript nomi yoziladi.

Ishga tushirish (faqat o'qiydi):

```
cat scripts/prod_product_metrics.py | ssh ilmildizi "cd /opt/ilmildizi && docker compose exec -T web python manage.py shell -c 'import sys; exec(sys.stdin.read())'"
```

## Faollik

| Metrika | Ta'rif | Manba |
|---|---|---|
| Faol kun | `analytics.DailyActivity` qatori: o'quvchi shu kuni saytga kirdi (`record_activity`, autentifikatsiyada). **O'qishni emas, kirishni o'lchaydi.** | `analytics/tracking.py` |
| DAU / WAU / MAU | Bugun / oxirgi 7 / oxirgi 30 kunda kamida bitta faol kuni bor `role='student'` o'quvchilar | `DailyActivity` |
| WAL-3 | Oxirgi 7 kunda ≥3 turli faol kuni bor o'quvchilar | `DailyActivity` |

## Retention

| Metrika | Ta'rif |
|---|---|
| D1 / D7 / D30 | Kogorta: `DailyActivity` yozilishi boshlangan kundan keyin ro'yxatdan o'tgan va ro'yxatdan N kun o'tgan o'quvchilar. Ulush: ro'yxat kunidan keyingi (N-1)…(N+1)-kunlardan birida (D1 uchun 1–2-kun) faol bo'lganlar. |

2026-12-04 da yozilgan "D30 34.9%" shu skriptning 2026-12-11 natijasiga (2.7%) zid; qaysi
ta'rif bilan olingani noma'lum, shuning uchun u ishlatilmaydi.

## Aktivatsiya (oxirgi 30 kunda ro'yxatdan o'tganlar)

| Metrika | Ta'rif |
|---|---|
| Onboarding tugatgan | `Profile.has_seen_onboarding=True`; 2026-12-11 dan boshlab vaqti `ProductEvent onboarding_completed` da |
| ≥1 savolga javob | Yakunlangan `Attempt` **yoki** javobli `sprint.QuizSession` (blitz, sprint, loop). Asosiy aktivatsiya ko'rsatkichi. |
| ≥1 test yakunlagan | Faqat `Attempt.is_completed=True` — onboarding blitzini sanamaydi, shuning uchun aktivatsiyani kam ko'rsatadi |
| Natijani ko'rgan | `ProductEvent result_view` (2026-12-11 dan) |

Voronka (skriptdagi "VORONKA" bo'limi) qadamlari va manbasi: ro'yxat — `User.date_joined`;
onboarding — `has_seen_onboarding` / `onboarding_completed`; birinchi javob — `Attempt` yoki
`QuizSession`; test boshlandi — `Attempt.started_at`; test yakunlandi — `Attempt.completed_at`;
natija — `result_view`; tariflar — `premium_view`; checkout — `checkout_view`; to'lov —
`Payment.created_at`; tasdiq — `Payment.reviewed_at`. Jadvalda vaqti bor qadamlar uchun
alohida event yozilmaydi (ikki manba bir-biridan farq qilib qolmasin).

## Monetizatsiya

| Metrika | Ta'rif |
|---|---|
| Tushum | `premium.Payment status='approved'`, `profile.role='student'`. `void_test_payments` bilan bekor qilingan test to'lovlari `rejected` bo'ladi va sanalmaydi. |
| To'lovni ko'rib chiqish vaqti | `reviewed_at - created_at`; 15 daqiqadan uzoq `pending` — ops chatga ogohlantirish (`remind_pending_payments`) |
| Voronka | `ProductEvent`: `premium_view` → `checkout_view` → `Payment` yaratildi → `approved` |

## O'qish

| Metrika | Ta'rif |
|---|---|
| Takrorlash | `RevisionAttempt` soni; kunlik me'yor `DAILY_REVISION_CAP` (15) |
| Tavsiya natijasi | `manage.py intel_recommendation_outcomes`: tavsiyadan keyingi 7 kunda maqsad mavzudagi javoblar, aniqlik, o'zlashtirish o'zgarishi; qabul qilingan va qilinmaganlar yonma-yon. Kuzatuv ma'lumoti, sabab-oqibat emas. |
| WLG (North Star) | 7 kunlik oynada kamida bitta "tiklangan" savoli bor o'quvchilar: avval (oldingi kunda) xato javob berilgan savolga shu oynada to'g'ri javob — testda (`AttemptAnswer`) yoki takrorlashda (`RevisionAttempt`). Faqat kuzatilgan javoblar, BKT ishlatilmaydi (u hali oddiy o'rtachadan yaxshi emas, audit LI-07). Bir kunda xato-to'g'ri sanalmaydi (shunchaki javobni eslab qolish). Skript: "WLG" bo'limi, oxirgi 4 hafta. |
