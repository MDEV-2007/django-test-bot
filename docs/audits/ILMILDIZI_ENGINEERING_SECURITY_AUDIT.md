# IlmIldizi — Muhandislik, infratuzilma, performance va xavfsizlik auditi

**Sana:** 2026-12-11. **Holat:** faqat o'qish. Serverda faqat o'qish buyruqlari ishlatildi (`docker compose ps`, `crontab -l`, `tail` loglar, `df`, `free`).

Keraksiz refaktor, mikroservis va yangi bog'liqliklar tavsiya qilinmaydi.

---

## 1. Arxitektura xulosasi

| Qatlam | Holat | Dalil |
|---|---|---|
| Backend | Django 6.1 + DRF monolit, 24 ilova, ASGI (gunicorn + 4 UvicornWorker) | `docker-compose.yml:115` |
| Ma'lumotlar bazasi | Postgres 16; `CONN_MAX_AGE=60` | `config/settings.py:281-290` |
| Kesh / channels | Redis 7 | `settings.py:314-336` |
| Real-time | Channels WebSocket (battles, panel notifications); SSE (tutor, mentor) | `config/asgi.py`, `core/streaming.py` |
| Fon ishlari | In-process `ThreadPoolExecutor` (4 worker, navbat 200; to'lsa ish tashlab yuboriladi) + 14 ta cron buyrug'i | `core/background.py`; `crontab -l` |
| Frontend | Next.js 16.4.5, React 19.2.8, Zustand, Tailwind 4; 146 sahifa | `frontend/package.json` |
| CI | Backend testlari (SQLite) + 4 ta Postgres suite, frontend build va typecheck, zaif bog'liqliklar | `.github/workflows/ci.yml` |
| Testlar | 135 fayl, ≈1 415 ta `def test_` | `backend/tests/` |
| Server | 4 CPU, 8 GB RAM (5.5 GB bo'sh), disk 96 GB'dan 75 GB band (78%) | `free -m`, `df -h` |
| Konteynerlar | db, redis, nginx, web, frontend — hammasi healthy | `docker compose ps` |
| Backup | Har kecha shifrlangan DB (6.6 MB) + media (155 MB) + offsite B2 — 2026-12-11 "backup ok" | `/var/log/ilmildizi-backup.log` |
| Monitoring | Sentry (faqat xatolar, `traces_sample_rate=0`), UptimeRobot, Telegram ops alert | `settings.py:616-630`; memory |

**Umumiy baho.** Backend 7/10, frontend 6/10, infra 7/10. Pul, qulflash va idempotentlik bo'yicha kod sifati yuqori. Asosiy xavflar quyidagilar: bitta katta fayllar, SQLite asosidagi CI, va frontend token saqlash usuli.

## 2. Muhandislik topilmalari

| ID | Topilma | Dalil | Ustuvorlik | Tavsiya |
|---|---|---|---|---|
| EN-01 | CI asosan SQLite'da ishlaydi; prod Postgres. Faqat 4 ta suite Postgres'da | `ci.yml` (`DEBUG: True`, "Tests run on SQLite") | P2 | To'liq suite'ni Postgres'da kechasi yoki `main` push'ida ishlatish |
| EN-03 | Ikki xil flag tizimi (`panel.FeatureFlag`, `core.SystemFeatureFlags`). `tutor.flags.flag_on` da `admin_only=True` bo'lsa superadmin `is_enabled=False` holatida ham o'tadi. `premium.flag_enabled` esa `admin_only`ni e'tiborsiz qoldiradi. `QuerySet.update()` keshni (`CACHE_KEY_ALL`) tozalamaydi | `tutor/flags.py:9-20`; `premium/entitlements.py:43-48`; `panel/models.py:181-220` | P2 | Semantikani hujjatlash; panel'da "kim ko'radi" ustunini ko'rsatish |
| EN-04 | Katta fayllar: `panel/api.py` 5 396 qator, `learning/api.py` 2 097, `tests_app/api.py` 1 944 | `wc -l` | P3 | Faqat tegilganda bo'laklash |
| EN-02 | Fon ishlari (Twin yangilanishi, AI feedback) jarayon ichida. Deploy yoki restart'da navbat yo'qoladi; Twin nightly rebuild bilan tiklanadi | `core/background.py` | P3 | Hozirgi hajm uchun yetarli. `intel_nightly` muvaffaqiyatini monitoring qilish |
| EN-05 | Twin nightly to'liq rebuild: har kecha 24k eventni o'chirib qayta yozadi (o'quvchi soni o'sishi bilan chiziqli o'sadi) | `intel_nightly` log: "551 learner(s), 24351 event(s)" | P2 | Inkremental qo'llash; to'liq rebuild faqat versiya o'zgarganda |
| EN-06 | Mavjud bo'lmagan Groq modeli env'da qolgan (59 ta 404) | `AIUsageLog` | P1 | Startup tekshiruvi (AI auditi) |
| EN-07 | `qwen/qwen3.8-27b` kodda default sifatida yozilgan (`settings.py:152,162`, `core/ai_models.py:23`, `sprint/views.py:203`). Model nomlari bir necha joyda takrorlanadi | grep | P3 | Bitta joydan o'qish (`settings.GROQ_MODEL`) |
| FE-01 | Telegram Mini App login access tokenni to'g'ri kalitga yozadi (`setAccess` orqali), lekin refresh tokenni `ilm_refresh` kalitiga yozadi. `api-client` esa `ilmildizi_refresh` ni o'qiydi, shuning uchun Mini App sessiyasida refresh yo'q | `components/TelegramProvider.tsx:92-93`; `lib/auth-store.ts:62-63,90-107`; `lib/api-client.ts:65` | P2 | `state.setSession(access, refresh, user)` ishlatish |
| EN-08 | SOS ovozi `poll_data` JSON'ni qulfsiz o'qib-yozadi (lost update) | `learning/api.py:1940-1946` | P3 | `select_for_update` |
| OP-01 | Disk 78% band | `df -h` | P2 | Docker image/log tozalash, 85% da alert |
| OP-02 | `intel_scheduled_calibration` va `send_plan_reminders` cron'da yo'q (kod bor) | `crontab -l` | P3 | Egasining qarori bilan qo'shish |

## 3. Performance (spec §13)

**Prod performance metrikalari yo'q.** Sentry'da trace o'chiq (`SENTRY_TRACES_SAMPLE_RATE=0`), APM ham yo'q. Shuning uchun p50/p95 latency va xato foizi bu auditda **keltirilmaydi va taxmin qilinmaydi**.

Mavjud yagona o'lchovlar:
- AI chaqiruvi o'rtacha 967 ms, birinchi token 646 ms (`AIUsageLog`, 30 kun).
- Server resurslari: RAM ≈30% band. Hozirgi trafikda (DAU 8) yuk muammosi kutilmaydi.

Kod darajasidagi xavflar (Inferred):
- `nba.cross_subject_action` har fan uchun to'liq `decide()` chaqiradi (fanlar soni × ~6 so'rov);
- `community_feed_api` va dashboard katta payload'lar (dashboard HTML ~90 KB, lokal);
- Twin nightly rebuild chiziqli o'sadi.

Tavsiya: `SENTRY_TRACES_SAMPLE_RATE=0.05` (konfiguratsiya o'zgarishi, yangi bog'liqlik emas) va nginx `$request_time` logi bilan p95 ni o'lchash.

## 4. Xavfsizlik

### 4.1 Kuchli tomonlar (tasdiqlangan)

- Production'da `DEBUG=False` default, `SECRET_KEY` tekshiruvi, HSTS (nginx + Django), `nosniff`, `Referrer-Policy`, `X_FRAME_OPTIONS=DENY` (`settings.py:481-497`, `deploy/docker/app_routes.inc:11-16`).
- Panel MFA (TOTP, server tomonida), panel scope'lari, `AuditAwareJWTAuthentication`, token blacklist.
- Auth throttle (`auth` 60/min, `register` 120/soat, `auth_refresh` 240/min), `NUM_PROXIES=1`; admin login'da nginx `limit_req`.
- To'lov va kreditlar: `select_for_update`, unikal cheklovlar, idempotentlik (`premium/entitlements.py`).
- Rich HTML DOMPurify orqali (`components/SafeHtml.tsx`), mentor formulalari KaTeX (`trust:false`).
- EduExport HMAC imzosi, sozlanmasa 404 qaytaradi (`config/urls.py`).
- Multimodal yuklash: MIME va o'lcham tekshiruvi, rasm kichraytiriladi (`tutor/multimodal.py:12-47`).

### 4.2 Topilmalar

| ID | Topilma | Dalil | Ustuvorlik | Tavsiya |
|---|---|---|---|---|
| SE-01 | **JWT (access + refresh) `localStorage`da, va Content-Security-Policy yo'q.** XSS topilsa, 14 kunlik refresh token o'g'irlanadi | `lib/auth-store.ts:93-94`; `deploy/`, `next.config.ts`, `proxy.ts` da CSP yo'q; 15 ta `dangerouslySetInnerHTML` (ko'pi sanitizatsiya qilingan yoki statik JSON-LD) | P1 | 1) CSP'ni `Report-Only` bilan boshlash; 2) refresh tokenni httpOnly cookie'ga ko'chirish (katta ish) |
| SE-02 | **Community va tutor endpointlarida DRF throttle yo'q** (global throttle ataylab o'chirilgan). Post, izoh, ovoz, shikoyat va story'larni skript bilan ko'p yuborish mumkin | `settings.py:553` izohi; `learning/api.py` community funksiyalari | P2 | `ScopedRateThrottle` (`community_write` masalan 20/min) |
| SE-03 | **Bitta `child_safety` shikoyati postni darhol yashiradi.** Bu xavfsizlik uchun to'g'ri tanlov, lekin suiiste'mol qilinishi mumkin: har kim istalgan postni yashira oladi | `learning/api.py:2090-2095` | P3 | Saqlash; bitta foydalanuvchining kunlik `child_safety` shikoyatlarini cheklash |
| ET-01 | **Voyaga yetmaganlar shaxsiy ma'lumoti va rag'bat.** O'quvchi ism va telefonini o'quv markaziga yuborganda +50 tanga oladi. "Vasiy roziligi" — o'quvchining o'zi bosadigan belgi | `b2b_ads/services.py:286-344`; `b2b_ads/views.py:78-79` | P1 | Tanga rag'batini olib tashlash; vasiy tasdig'i alohida kanal orqali; huquqshunos bilan ko'rib chiqish |
| SE-04 | `client_max_body_size 150M` barcha marshrutlar uchun | `deploy/docker/app_routes.inc:8` | P3 | Faqat yuklash endpointlari uchun katta limit |
| SE-05 | `X-XSS-Protection` eskirgan sarlavha (zararsiz) | `app_routes.inc:12` | P3 | — |
| SE-06 | Sentry webhook faqat path token bilan himoyalangan | `config/urls.py` izohi | P3 | Token uzunligi va rotatsiyasi hujjatlangan (memory) — qabul qilinadi |

**Tekshirilmagan:** `/panel` MFA oqimi brauzerda, IDOR testlari (oldingi audit `docs/audit/06-api-permissions.md` bor), dependency CVE natijalari (CI'da tekshiruv bor, natijasi ko'rilmadi).

## 5. Tavsiyalar (ustuvorlik bo'yicha)

1. **P1.** Groq model konfiguratsiyasini startup'da tekshirish (EN-06).
2. **P1.** CSP (Report-Only) — nginx'da bitta `add_header`.
3. **P1.** ET-01: lid uchun tanga rag'batini o'chirish.
4. **P2.** FE-01: Mini App refresh token — bir qatorli tuzatish.
5. **P2.** Community uchun scope throttle.
6. **P2.** CI: to'liq suite'ni Postgres'da.
7. **P2.** Disk alerti, Sentry trace 5%.
8. **P3.** Flag semantikasini hujjatlash; katta fayllarni faqat tegilganda bo'lish.
