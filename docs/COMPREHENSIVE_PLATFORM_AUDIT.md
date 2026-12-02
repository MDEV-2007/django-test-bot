# IlmIldizi — Comprehensive Platform Audit

**Date:** 2026-12-03  
**Auditor:** Automated multi-domain audit (4 parallel investigation agents)  
**Branch:** `feat/student-dashboard-redesign` (based on latest `main`)  
**Methodology:** Read-only. Code analysis, graph queries, targeted file inspection. No production access, no destructive commands.

---

## 1. Executive Summary

IlmIldizi is a **mature EdTech platform** for Uzbek students built on Django 6.1 + Next.js 16, deployed via Docker Compose on a Contabo VPS. The platform is remarkably complete: 140+ frontend pages, 25+ Django apps, 1,156 backend tests, and full E2E code paths for registration, test-taking, gamification, PvP battles, premium monetization, admin/teacher panels, B2B ads, and AI-powered learning intelligence.

**Overall Platform Score: 7.3/10**

| Domain | Score | Verdict |
|--------|-------|---------|
| UI/UX Design | 6.5/10 | Good design tokens, two parallel systems, tablet gap |
| Frontend | 6.5/10 | Strong API layer, zero tests, XSS risk |
| Backend | 7.5/10 | Solid architecture, one god file, good data integrity |
| Database | 8.0/10 | Proper indexes, constraints, atomic currency ops |
| Security | 7.5/10 | Strong auth/hardening, file upload gaps, card in source |
| Product Completeness | 8.0/10 | Nearly all features work E2E |
| DevOps | 7.5/10 | Excellent Docker/nginx/backup, no CD, no monitoring |

**Top 3 Risks:**
1. `dangerouslySetInnerHTML` without frontend sanitization (50+ sites) — mitigated by backend `nh3` sanitizer but violates defense-in-depth
2. Payment card number hardcoded as settings fallback — in git history permanently
3. Zero frontend tests for 142 pages — any refactor risks silent breakage

---

## 2. Existing Architecture Overview

### Stack
- **Frontend:** Next.js 16.4.5, React 19.2.8, Tailwind CSS 4, Zustand 5, Radix/shadcn, Recharts, Framer Motion
- **Backend:** Django 6.1.3, DRF 3.18.3, Django Channels (Daphne/ASGI), SimpleJWT
- **Database:** PostgreSQL 16-alpine (tuned: 200 connections, 256MB shared_buffers)
- **Cache/PubSub:** Redis 7-alpine (session, cache, Channels layer)
- **Server:** Gunicorn + Uvicorn workers (4 workers default), nginx 1.27-alpine reverse proxy
- **Infra:** Docker Compose on single Contabo VPS, Let's Encrypt SSL, Certbot

### Application Map (25+ Django Apps)
| App | Purpose |
|-----|---------|
| `accounts` | Auth (JWT, Google, Telegram), Profile, referrals |
| `tests_app` | Questions, TestSets, Attempts, CEFR exams |
| `learning` | Subjects, topics, lessons, flashcards, reels, library |
| `intelligence` | Learner Twin (BKT), NBA, topic suggestions, AI mentor |
| `battles` | WebSocket PvP (matchmaking, lobby, battle consumers) |
| `panel` | Super Admin API (5,396-line monolith) |
| `teacher` | Teacher panel API |
| `classroom` | Paid classes, subscriptions, payouts |
| `premium` | Premium plans, payments, promo codes |
| `shop` | Coin shop, inventory, equipped items |
| `core` | Badges, daily missions, background tasks, HTML sanitizer |
| `analytics` | Overview KPIs, activity tracking, score prediction |
| `dashboard` | Student home API |
| `leaderboard` | Redis-cached rankings |
| `growth` | Arena views, engagement features |
| `b2b_ads` | Education center campaigns, ad wallet, leads |
| `partners` | Referral program, commissions |
| `mockevents` | Competitive mock exam events |
| `sprint` | Quick quiz sessions (Redis-based) |
| `games` | Timeline, Map, Character educational games |
| `telegrambot` | Bot commands, retention reminders, webhooks |
| `eduexport` | HMAC-signed data export for EduIntelligence |
| `learning_loop` | Continuous learning loop |
| `media` | File storage (avatars, questions, payments, backups) |

### Frontend Structure
- 142 route pages (~122 client components)
- 159 component files across 20+ domain folders
- 27 lib modules (api-client, auth, cache, ws, features)
- 3 Zustand stores (auth, features, transliterate)
- 4 custom hooks (useContinuousLoop 901 LOC, useExamAntiCheat, useNeuralSprint, useTheme)

---

## 3. UI/UX Design Audit

### Design System
- **Tokens:** Two parallel systems — `globals.css` (--brand, --accent, --reward) for student app and `pastel-theme.css` (--ps-*) for dashboard redesign. Both independently well-constructed but diverge.
- **Typography:** 4 font families (Plus Jakarta Sans, Bricolage Grotesque, Geist Mono, Space Grotesk) all loaded eagerly on every page.
- **Components:** Radix/shadcn primitives used consistently. 274 aria attributes across 159 components.
- **z-index:** No centralized scale. Values range from z-30 to z-[100] ad hoc.

### Findings

| ID | Severity | Finding | Impact |
|----|----------|---------|--------|
| UX-01 | HIGH | Root `loading.tsx` returns `null` — blank screen during route transitions | Poor perceived performance |
| UX-02 | HIGH | `global-error.tsx` hardcoded dark theme mismatches pastel design | Unbranded error experience |
| UX-03 | MEDIUM | No `md:` breakpoint in dashboard — tablet gap (768-1023px) | Cramped/stretched tablet layout |
| UX-04 | MEDIUM | Two parallel design token systems (--brand vs --ps-*) | Maintenance burden, inconsistency risk |
| UX-05 | MEDIUM | z-index escalation without centralized scale | Overlapping layers, accessibility issues |
| UX-06 | LOW | 15 raw `<img>` tags instead of `next/image` | Missing optimization, slow LCP |
| UX-07 | LOW | 4 fonts loaded eagerly (Geist Mono/Space Grotesk not needed on every page) | Extra network requests |

---

## 4. Frontend Audit

### Architecture
Strong API client architecture with token refresh mutex, SWR-style caching with dedup, Telegram auto-re-auth, cross-tab localStorage sync. Well-engineered for the Telegram Mini App use case.

### Findings

| ID | Severity | Finding | File(s) | Impact |
|----|----------|---------|---------|--------|
| FE-01 | CRITICAL | `dangerouslySetInnerHTML` without DOMPurify — 50+ sites | Multiple (see §Security) | XSS if any backend write path skips `nh3` sanitizer |
| FE-02 | CRITICAL | JWT token in WebSocket URL query string | `lib/ws-client.ts:17` | Token leaks via logs, history, referrer |
| FE-03 | HIGH | Zero frontend tests (no jest/vitest/RTL) | — | No regression safety for 142 pages |
| FE-04 | HIGH | Monolithic pages: battles (1149 LOC), feed (1529 LOC), useContinuousLoop (901 LOC) | Various | Hard to maintain, test, review |
| FE-05 | HIGH | Sidebar accepts `user?: any` type | `components/Sidebar.tsx:23` | Type safety broken for core navigation |
| FE-06 | MEDIUM | No code splitting — only 3 pages use dynamic imports | — | Large initial bundles |
| FE-07 | MEDIUM | Unbounded in-memory API cache (no eviction) | `lib/api-cache.ts` | Memory growth in long sessions |
| FE-08 | MEDIUM | Module-scoped mutable state in AppShell | `components/AppShell.tsx:17-19` | State leaks between remounts |
| FE-09 | MEDIUM | `formatRichText` doesn't sanitize input | `lib/utils.ts:33-47` | Contributes to XSS chain |
| FE-10 | LOW | No form validation library | Various forms | Inconsistent validation |

### Positives
- API client: timeout, retry, dedup, error i18n, auth refresh with mutex
- Feature flags: server-driven with client cache, cross-tab sync
- SEO: structured data (FAQ, Organization, WebSite, SoftwareApplication), OpenGraph
- Error boundaries: both error.tsx and global-error.tsx exist
- Proper 404 page with brand UI and quick links

---

## 5. Backend Audit

### Architecture
25+ Django apps with clear domain boundaries. Intelligence layer cleanly separated with BKT/IRT algorithms. Business logic mostly in view functions (fat views pattern) with some service extraction.

### Findings

| ID | Severity | Finding | File(s) | Impact |
|----|----------|---------|---------|--------|
| BE-01 | HIGH | `panel/api.py` is 5,396 lines / 142 functions | `panel/api.py` | Maintenance nightmare, merge conflict magnet |
| BE-02 | HIGH | `dashboard_api` executes ~48 DB queries per cache miss | `panel/api.py:72-400` | 2-5s response on cold cache |
| BE-03 | MEDIUM | `payments_grant_api` does full `profile.save()` without locking | `panel/api.py:1564-1576` | Race condition: concurrent ops can reset coins/streak |
| BE-04 | MEDIUM | `payment_reject_api` non-atomic (inconsistent with approve path) | `panel/api.py:1552-1560` | Double-reject race (low practical impact) |
| BE-05 | MEDIUM | 9 of 25 `tests_app/api.py` views lack explicit `@permission_classes` | `tests_app/api.py` | Relies on default; future settings change could open them |
| BE-06 | MEDIUM | No persistent task queue — `ThreadPoolExecutor` only | `core/background.py` | Tasks lost on restart, no retry |
| BE-07 | MEDIUM | `user_attempts` aggregation iterates queryset 3x in Python | `panel/api.py:179-187` | Scales poorly at 10K+ users |
| BE-08 | LOW | Duplicate `tab_switches_count` / `tab_switch_count` fields | `tests_app/models.py` | Confusion; `tab_switches_count` is dead code |
| BE-09 | LOW | `learning/api.py` (2,098 LOC) and `tests_app/api.py` (1,944 LOC) also large | — | Approaching split threshold |

### Positives
- 152 `transaction.atomic` usages — payment, referral, MFA, billing all wrapped
- `add_xp()`/`add_coins()` use `select_for_update + F()` expressions — race-safe
- ReferralBonus uses `OneToOneField` — DB-level double-credit prevention
- 37+ `select_related` usages in panel alone — good join discipline
- HTML sanitization via `nh3` (Rust-based, allowlist) before storage
- Fail-fast production guards (refuses insecure config at boot)

---

## 6. Database Audit

### Schema Quality: 8/10

| ID | Severity | Finding | Impact |
|----|----------|---------|--------|
| DB-01 | POSITIVE | Comprehensive composite indexes on Attempt, SubjectScore, Profile | Covers main query patterns |
| DB-02 | POSITIVE | `unique_together` on SubjectScore, BuddyPair, DailyRewardClaim, DailyMissionProgress | Data integrity at DB level |
| DB-03 | POSITIVE | `BigAutoField` default — no integer overflow risk | Future-proof |
| DB-04 | LOW | Question model has no composite indexes | Minimal impact — accessed via FK |

### Migration Safety
- CI runs `makemigrations --check --dry-run` to catch missing migrations
- Concurrency tests run on PostgreSQL specifically
- No dangerous data migrations found in recent history

---

## 7. Security Audit

### Authentication & Authorization: 9/10
- JWT with 60min access / 14-day refresh, rotation + blacklisting
- MFA (TOTP) on admin panel with 12-hour window
- Panel scopes for granular admin permissions
- Brute-force lockout on login
- Google OAuth + Telegram HMAC verification
- Rate limiting on auth endpoints (60/min auth, 120/hr register)

### Findings

| ID | Severity | Finding | File(s) | Impact |
|----|----------|---------|---------|--------|
| SEC-01 | MEDIUM | Real payment card number hardcoded as settings fallback | `config/settings.py:141-142` | Financial exposure via git history |
| SEC-02 | MEDIUM | 50+ `dangerouslySetInnerHTML` relies entirely on backend `nh3` | Multiple frontend files | XSS if any write path bypasses sanitizer |
| SEC-03 | MEDIUM | 50+ `AllowAny` endpoints — wide public API surface | Various apps | Need audit for unintended data leaks |
| SEC-04 | MEDIUM | `FileField` uploads have no extension validation | Various models | Could upload .html/.svg with JS |
| SEC-05 | MEDIUM | Media served without `Content-Disposition` header | nginx config | Uploaded files could execute in browser |
| SEC-06 | LOW | GZipMiddleware redundant (nginx already gzips) + theoretical BREACH | `config/settings.py:227` | Minimal; remove Django middleware |
| SEC-07 | LOW | Django admin at standard `/admin/` path | `config/urls.py:37` | Scanners find it; mitigated by MFA + rate limit |
| SEC-08 | LOW | `formatRichText` un-escapes `&lt;br&gt;` to `<br>` | `lib/utils.ts:33-43` | Minimal — only `<br>` tags |

### Clean Areas (No Issues Found)
- SQL injection: ORM-only for user-facing queries, no string interpolation in raw SQL
- SSRF: All outbound requests to fixed API URLs (Telegram, Groq, Ollama)
- CSRF: Only 3 exemptions, all justified with token verification
- CORS: Explicit origin list, no wildcards
- Dependencies: Current versions, CI runs pip-audit and npm audit
- Production hardening: HSTS, secure cookies, SSL redirect, nosniff, X-Frame DENY

---

## 8. Product & Functional Audit

### Feature Completeness Matrix

| Feature | Status | Findings |
|---------|--------|----------|
| Registration & Onboarding | ✅ Working (3 auth methods) | No password reset, no email verification |
| Student Learning | ✅ Working (subjects, lessons, flashcards, reels, library) | `/learning` is just redirect to `/study` |
| Assessment/Tests | ✅ Working (MCQ, written, CEFR, anti-cheat, AI grading) | AI grading failure silently passes; no auto-submit on expiry |
| Gamification | ✅ Working (coins, XP, streaks, chest, missions, badges, shop) | Daily chain requires all 3 activities — high friction |
| PvP Battles | ✅ Working (WebSocket, matchmaking, challenges) | No reconnection handling — drop = loss |
| Premium/Payments | ✅ Working (plans, manual screenshot verification) | No payment gateway; fully manual |
| Admin Panel | ✅ Working (50+ pages, MFA, scopes, audit log) | 5,396-line god file |
| Teacher Panel | ✅ Working (50+ endpoints, class mgmt, test creation) | — |
| Analytics | ✅ Working (KPIs, predictions, activity tracking) | Dashboard swallows errors silently |
| Notifications | ✅ Working (in-app, Telegram bot, broadcasts) | No push/web notifications |
| Intelligence/AI | ✅ Working (Learner Twin, NBA, A/B tests, mentor) | Reviewer role exists but no experts assigned |
| Leaderboard | ✅ Working (Redis-cached) | Minimal (1 endpoint, 84 LOC) |
| B2B Ads | ✅ Working (18 pages, campaigns, wallet, fraud) | Possibly over-built for current scale |
| Sprint/Games | ✅ Working | — |
| Classroom | ✅ Working (subscriptions, payouts, mock scheduling) | — |
| Mock Events | ✅ Working (full event lifecycle) | — |
| EduExport | ✅ Working (HMAC-signed) | — |

### Key Gaps

| ID | Severity | Gap | Impact |
|----|----------|-----|--------|
| PROD-01 | MEDIUM | No email infrastructure at all | No password reset, no email notifications, no receipts |
| PROD-02 | MEDIUM | No push/web notifications | Students only see notifications when they open the app |
| PROD-03 | MEDIUM | AI grading failure silently passes | Ungraded written answers with no retry |
| PROD-04 | MEDIUM | No battle reconnection handling | Connection drop = auto-loss |
| PROD-05 | MEDIUM | No periodic task scheduler for cleanup | Expired premiums, abandoned attempts not auto-cleaned |
| PROD-06 | MEDIUM | Manual-only payment verification | Slow; bottleneck as user count grows |
| PROD-07 | LOW | No auto-submit for expired test attempts | Abandoned attempts stay incomplete forever |
| PROD-08 | LOW | Badge evaluation runs synchronously on every profile view | Performance concern at scale |
| PROD-09 | LOW | Daily chain requires all 3 activities to unlock chest | High friction for casual students |

---

## 9. DevOps & Production Audit

### Infrastructure: 8/10

| ID | Severity | Finding | Impact |
|----|----------|---------|--------|
| OPS-01 | HIGH | No CD pipeline — manual SSH deployment only | Human error risk, no audit trail |
| OPS-02 | MEDIUM | No monitoring/APM beyond Sentry error tracking | No resource alerts, no uptime monitoring |
| OPS-03 | MEDIUM | SSL cert renewal relies on manual cron setup | Missed renewal = site down |
| OPS-04 | MEDIUM | No staging environment | Changes go directly CI → production |
| OPS-05 | LOW | No linting in CI (ruff/eslint) | Code quality drift |
| OPS-06 | LOW | Redundant GZip (Django + nginx both compress) | Wasted CPU |

### Positives
- **Docker:** Non-root runtime, healthchecks on all 5 services, `.dockerignore` blocks secrets, CI verifies no secrets in build context
- **Nginx:** `server_tokens off`, security headers, sensitive media paths blocked, admin rate-limited, WebSocket log suppression (JWT in URL)
- **Backup:** Atomic staging, AES-256 encryption, SHA-256 verification, off-site copy, 14-day retention, Telegram failure alerts, restore script
- **CI:** Backend tests (parallel + PostgreSQL concurrency), frontend build + typecheck, pip-audit + npm audit, migration check
- **Postgres:** Tuned (200 connections, 256MB shared_buffers, 16MB work_mem)

---

## 10. Critical Findings (All CRITICAL + HIGH)

| # | ID | Severity | Domain | Finding |
|---|-----|----------|--------|---------|
| 1 | FE-01/SEC-02 | CRITICAL | Security/Frontend | 50+ `dangerouslySetInnerHTML` without frontend sanitization |
| 2 | FE-02 | CRITICAL | Security/Frontend | JWT token in WebSocket URL query string |
| 3 | FE-03 | HIGH | Frontend | Zero frontend tests for 142 pages |
| 4 | BE-01 | HIGH | Backend | `panel/api.py` 5,396-line monolith |
| 5 | BE-02 | HIGH | Backend | Dashboard API ~48 queries per cache miss |
| 6 | OPS-01 | HIGH | DevOps | No CD pipeline — manual deployment |
| 7 | FE-04 | HIGH | Frontend | Monolithic page components (1000+ LOC) |
| 8 | UX-01 | HIGH | UI/UX | Root loading.tsx returns null — blank transitions |
| 9 | FE-05 | HIGH | Frontend | Sidebar `user?: any` breaks type safety |
| 10 | UX-02 | HIGH | UI/UX | Global error page mismatches design system |

---

## 11. Technical Debt

| Category | Debt Items | Estimated Effort |
|----------|-----------|-----------------|
| **God files** | panel/api.py (5,396 LOC), learning/api.py (2,098), tests_app/api.py (1,944) | 2-3 days mechanical refactor |
| **Dead code** | `tab_switches_count` field (never read) | 1 hour + migration |
| **Dual design tokens** | globals.css vs pastel-theme.css divergence | 1-2 days to unify |
| **Missing sanitization** | No DOMPurify anywhere in frontend | 2-4 hours |
| **Missing tests** | Zero frontend tests, no E2E tests | Ongoing (weeks) |
| **Lint debt** | No ruff/eslint in CI | 2-4 hours setup |

---

## 12. Performance Bottlenecks

| # | Bottleneck | Current Mitigation | Fix |
|---|-----------|-------------------|-----|
| 1 | Dashboard API ~48 queries | 60s Redis cache | Aggregate queries: single COUNT per date range |
| 2 | `user_attempts` 3x Python iteration | None | DB-level CASE/WHEN aggregation |
| 3 | Badge evaluation on every profile view | None | Cache badge state; async evaluation |
| 4 | 4 font families loaded on every page | font-display: swap | Load mono/grotesk only where needed |
| 5 | No code splitting (142 pages) | Next.js automatic per-page splitting | Add `next/dynamic` for heavy modals/charts |
| 6 | Unbounded API cache | None | Add LRU eviction (100-200 entries max) |

---

## 13. Missing or Incomplete Features

| Feature | Status | Priority |
|---------|--------|----------|
| Password reset | Not implemented | HIGH — user recovery |
| Email notifications | No email backend at all | MEDIUM — depends on Telegram-first strategy |
| Push/web notifications | Not implemented | MEDIUM — engagement |
| Payment gateway integration | Manual screenshots only | MEDIUM — scales poorly |
| Battle reconnection | Not implemented | MEDIUM — UX |
| Auto-submit expired tests | Not implemented | LOW — cleanup |
| Auto-clean expired premiums | Not implemented | LOW — relies on dynamic check |
| Staging environment | Not configured | MEDIUM — deployment safety |

---

## 14. Recommended Architecture Improvements

1. **Add DOMPurify** — single `SafeHtml` component for all 50+ `dangerouslySetInnerHTML` sites
2. **Split panel/api.py** — continue existing pattern (overview_api.py, marketing_api.py, etc.)
3. **Add frontend test foundation** — vitest + RTL for critical paths (auth, api-client, test-taking)
4. **Implement CD pipeline** — GitHub Actions → SSH deploy with error checking and notifications
5. **Add uptime monitoring** — UptimeRobot/Healthchecks.io free tier
6. **Unify design tokens** — map pastel tokens to core brand tokens
7. **Add periodic scheduler** — django-crontab or Celery Beat for cleanup tasks
8. **WebSocket auth migration** — first-message auth pattern instead of URL query string
9. **File upload validation** — `FileExtensionValidator` + `Content-Disposition: attachment` on media
10. **Remove card number from settings.py** — require env var, rotate card

---

## 15. Prioritized Remediation Roadmap

### Phase 1: Security Hardening (1-2 days)
- Add DOMPurify / `SafeHtml` component
- Remove hardcoded card number from settings; rotate card
- Add `FileExtensionValidator` to file upload fields
- Add `Content-Disposition: attachment` to nginx media location

### Phase 2: Stability & Monitoring (2-3 days)
- Add uptime monitoring (UptimeRobot free tier)
- Create deployment script with error checking
- Verify SSL cert renewal cron exists
- Add ruff + eslint to CI
- Remove redundant Django GZipMiddleware

### Phase 3: Code Quality (1-2 weeks)
- Split `panel/api.py` into domain modules
- Add vitest + RTL with tests for auth flow, api-client, test-taking
- Fix `payments_grant_api` race condition (use `.update()` instead of `.save()`)
- Add explicit `@permission_classes` to 9 tests_app views
- Remove dead `tab_switches_count` field
- Fix root `loading.tsx` to show skeleton/loader
- Align `global-error.tsx` with design system

### Phase 4: Product Gaps (2-4 weeks)
- Implement password reset (via Telegram OTP or email)
- Add battle reconnection window
- Add AI grading retry queue for failed answers
- Add periodic cleanup scheduler (expired premiums, abandoned attempts)
- Optimize dashboard API queries (aggregate instead of loop)
- Unify design token systems

### Phase 5: Scale Preparation (1-2 months)
- CD pipeline (GitHub Actions)
- Staging environment
- Payment gateway integration (Click/Payme)
- Push/web notification infrastructure
- Migrate background tasks to Celery/RQ
- Frontend code splitting for heavy pages
- WebSocket auth migration (first-message pattern)

---

## Limitations

- **No live production inspection**: Server state (crontab, cert expiry, disk, running processes) not checked
- **No runtime profiling**: No Lighthouse, bundle analysis, or database EXPLAIN plans
- **No E2E testing**: Feature completeness judged by code path analysis, not actual execution
- **Backend .env not read**: Secret values intentionally not inspected
- **Telegram bot webhook flow**: Not audited in depth
- **Ads billing correctness**: Not traced end-to-end
