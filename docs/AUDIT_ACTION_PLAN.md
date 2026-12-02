# IlmIldizi — Audit Action Plan

**Date:** 2026-12-03  
**Source:** `docs/COMPREHENSIVE_PLATFORM_AUDIT.md`

---

## P0 — Critical: Security, Data Integrity, Production Blockers

| ID | Problem | Priority | Module | Proposed Solution | Dependencies | Acceptance Criteria |
|----|---------|----------|--------|-------------------|-------------|-------------------|
| P0-01 | 50+ `dangerouslySetInnerHTML` sites with no frontend sanitization — stored XSS risk if any backend write path bypasses nh3 | P0 | Frontend (all apps) | Install DOMPurify. Create `<SafeHtml html={} />` component. Replace all 50+ occurrences. | npm install dompurify | Zero raw `dangerouslySetInnerHTML` in codebase; all HTML renders through SafeHtml |
| P0-02 | Real payment card number (4198 1300 0131 6933) hardcoded as settings fallback — in git history | P0 | `config/settings.py:141-142` | Remove default fallback. Add production guard like SECRET_KEY. Rotate the compromised card. | Card holder action required | No card numbers in source; env var required in production; old card cancelled |
| P0-03 | JWT token passed in WebSocket URL query string — leaks via logs/history/referrer | P0 | `frontend/src/lib/ws-client.ts:17`, `backend/config/ws_auth.py` | Switch to first-message auth: connect without token, send `{"type":"auth","token":"..."}` as first WS message, verify server-side before joining groups | Backend + frontend coordinated change | Token not visible in URL, server logs, or browser history |

---

## P1 — High: Major Functionality & Architecture Issues

| ID | Problem | Priority | Module | Proposed Solution | Dependencies | Acceptance Criteria |
|----|---------|----------|--------|-------------------|-------------|-------------------|
| P1-01 | Zero frontend tests for 142 pages | P1 | Frontend | Add vitest + React Testing Library. Write tests for: (1) auth flow, (2) api-client fetch/refresh/error, (3) test-taking submit, (4) SafeHtml component | npm install -D vitest @testing-library/react | CI runs frontend tests; critical paths covered |
| P1-02 | `panel/api.py` is 5,396 lines / 142 functions — god file | P1 | `backend/panel/api.py` | Split into domain modules: `users_api.py`, `questions_api.py`, `analytics_api.py`, `payments_api.py`, `settings_api.py`, `content_api.py`. URL routing already supports includes. | None — mechanical refactor | panel/api.py < 500 LOC (dispatcher only); each domain file < 800 LOC |
| P1-03 | Dashboard API executes ~48 DB queries per cache miss | P1 | `backend/panel/api.py:72-400` | Replace per-day COUNT loops with single aggregated query using `.values('started_at__date').annotate()`. Increase cache TTL to 300s. | None | Single query per stat type; cache miss < 500ms |
| P1-04 | No CD pipeline — manual SSH deployment | P1 | `.github/workflows/` | Add `deploy.yml`: on push to main (after CI passes), SSH to Contabo, run documented deploy commands. Add Telegram deploy notification. | SSH key as GitHub secret | Push to main auto-deploys after CI; Telegram notification on success/failure |
| P1-05 | Root `loading.tsx` returns null — blank screen during transitions | P1 | `frontend/src/app/loading.tsx` | Add minimal branded skeleton (logo + pulse animation) | None | Route transitions show branded loading state |
| P1-06 | `payments_grant_api` full `.save()` without locking — race condition | P1 | `backend/panel/api.py:1564-1576` | Replace `profile.save()` with `Profile.objects.filter(pk=profile.pk).update(is_premium=grant, premium_mock_test_unlocked=grant)` | None | Atomic field update; no full-row save |
| P1-07 | No monitoring/APM beyond Sentry | P1 | DevOps | Add UptimeRobot (free tier) for `/healthz` endpoint. Add container resource monitoring (docker stats → Telegram alert script in cron). | UptimeRobot account | Uptime alerts within 5 min of downtime; daily resource report |
| P1-08 | No password reset / account recovery | P1 | `backend/accounts/` | Implement Telegram-based OTP reset (most users auth via Telegram anyway). Send OTP to linked Telegram account, verify, allow password change. | Telegram bot already exists | Users with linked Telegram can reset password via bot |

---

## P2 — Medium: Performance, UX & Maintainability

| ID | Problem | Priority | Module | Proposed Solution | Dependencies | Acceptance Criteria |
|----|---------|----------|--------|-------------------|-------------|-------------------|
| P2-01 | File uploads have no extension validation; media served without Content-Disposition | P2 | Backend models + nginx | Add `FileExtensionValidator` to all FileField/ImageField. Add `Content-Disposition: attachment` or serve from separate subdomain. | None | Only allowed extensions accepted; uploaded files don't execute in browser |
| P2-02 | 50+ AllowAny endpoints — wide public API surface | P2 | Various backend apps | Audit each AllowAny endpoint. Document intentionally public ones. Switch remaining to `IsAuthenticatedOrReadOnly`. | None | AllowAny endpoints documented; no unintentional data exposure |
| P2-03 | AI grading failure silently passes — ungraded written answers | P2 | `backend/tests_app/api.py` | Add retry queue: on Groq failure, mark attempt as `grading_pending`. Background task retries 3x. After exhaustion, flag for manual review in panel. | Background task system | No silently ungraded answers; panel shows pending-grading queue |
| P2-04 | No battle reconnection handling — connection drop = loss | P2 | `backend/battles/consumers.py` | Store battle state in Redis with 60s reconnect window. On disconnect, start countdown. On reconnect with same battle_id + user, rejoin group and restore state. | Redis state management | Reconnecting within 60s resumes battle |
| P2-05 | No push/web notifications | P2 | Frontend + Backend | Add web push via service worker + VAPID keys. Send push on: new test results, battle challenges, streak reminders. | VAPID key pair, SW already registered | Push notifications delivered for key events |
| P2-06 | No periodic task scheduler | P2 | Backend | Add django-crontab or Celery Beat. Schedule: (1) clean expired premiums daily, (2) auto-finish abandoned attempts after 24h, (3) badge evaluation nightly, (4) cert renewal check weekly. | pip install django-crontab | Scheduled tasks run automatically; no manual cleanup needed |
| P2-07 | Two parallel design token systems (--brand vs --ps-*) | P2 | Frontend CSS | Map pastel tokens to core brand tokens: `--ps-purple` → `--brand`, etc. Gradually replace --ps-* references. | Design decision on canonical values | Single token system; all components reference same variables |
| P2-08 | SSL cert renewal relies on manual cron | P2 | Server | Verify renew-cert.sh in crontab. Add cert expiry monitoring (Sentry cron or openssl check → Telegram alert at 14 days before expiry). | Server access | Cert renewal automated; alert fires 14 days before expiry |
| P2-09 | No staging environment | P2 | DevOps | Create docker-compose.staging.yml. Use separate subdomain (staging.ilmildizi.uz) on same VPS or cheap second VPS. | Domain config, possibly second VPS | Changes tested on staging before production |
| P2-10 | 9 tests_app views missing explicit @permission_classes | P2 | `backend/tests_app/api.py` | Add `@permission_classes([IsAuthenticated])` to all 9 views | None | 1:1 ratio of @api_view to @permission_classes |
| P2-11 | Monolithic page components (battles 1149 LOC, feed 1529 LOC) | P2 | Frontend | Extract sub-components: BattleArena, BattleResults, BattleChat from battles/page.tsx. FeedPost, FeedComposer, FeedFilters from feed/page.tsx. | None | No page component > 500 LOC |
| P2-12 | Unbounded in-memory API cache | P2 | `frontend/src/lib/api-cache.ts` | Add LRU eviction with 200-entry cap | None | Cache never exceeds 200 entries; oldest evicted first |
| P2-13 | No linting in CI | P2 | `.github/workflows/ci.yml` | Add `ruff check .` for Python, `npx eslint .` for frontend | pip install ruff; npm install -D eslint | CI fails on lint errors |
| P2-14 | `global-error.tsx` hardcoded dark theme mismatches design | P2 | `frontend/src/app/global-error.tsx` | Inline CSS variables from design system (can't use Tailwind in global-error) | None | Error page matches brand look |
| P2-15 | No email infrastructure | P2 | Backend | Add Django email backend (SES/Mailgun/SMTP). Priority: password reset, payment receipts, weekly digest. | Email service account | Email sending works; password reset via email available |

---

## P3 — Low: Refinements & Optimizations

| ID | Problem | Priority | Module | Proposed Solution | Dependencies | Acceptance Criteria |
|----|---------|----------|--------|-------------------|-------------|-------------------|
| P3-01 | Sidebar `user?: any` type | P3 | `frontend/src/components/Sidebar.tsx:23` | Change to `user?: Profile \| null` | None | Type-safe user prop |
| P3-02 | 15 raw `<img>` tags instead of next/image | P3 | Various frontend pages | Replace with `next/image` for automatic optimization | None | Zero raw `<img>` for user-visible images |
| P3-03 | z-index escalation without centralized scale | P3 | Frontend CSS | Define z-index tokens: `--z-dropdown: 10`, `--z-sidebar: 20`, `--z-modal: 30`, `--z-toast: 40` | None | All z-index values use CSS variables |
| P3-04 | No `md:` breakpoint in dashboard | P3 | `frontend/src/app/dashboard/page.tsx` | Add `md:` responsive adjustments for 768-1023px | None | Dashboard readable on tablet |
| P3-05 | Dead `tab_switches_count` field on Attempt | P3 | `backend/tests_app/models.py` | Remove field via migration | None | Only `tab_switch_count` exists |
| P3-06 | Badge evaluation runs synchronously on every profile view | P3 | `backend/accounts/api.py`, `core/achievements.py` | Cache badge state in Redis (5min TTL). Run evaluation async via background.submit(). Move `seed_badges()` to migration/startup. | None | Profile load doesn't trigger badge evaluation; badges refresh within 5min |
| P3-07 | 4 font families loaded eagerly | P3 | `frontend/src/app/layout.tsx` | Load Geist Mono and Space Grotesk only on pages that use them (via CSS @font-face in page-level styles) | None | Fewer network requests on pages not using those fonts |
| P3-08 | Module-scoped mutable state in AppShell | P3 | `frontend/src/components/AppShell.tsx:17-19` | Move `cachedUnreadCount`/`lastNotifsFetch` to Zustand store or useRef | None | No module-scope mutation; state tied to component lifecycle |
| P3-09 | Redundant Django GZipMiddleware (nginx handles it) | P3 | `backend/config/settings.py:227` | Remove `django.middleware.gzip.GZipMiddleware` from MIDDLEWARE | None | Only nginx compresses; no double-compression |
| P3-10 | `user_attempts` aggregation iterates queryset 3x in Python | P3 | `backend/panel/api.py:179-187` | Use DB-level `Count('id', filter=Q(...))` in single aggregate | None | Single DB query instead of 3 Python iterations |
| P3-11 | Daily chain requires all 3 activities — high friction | P3 | `backend/core/` | Make configurable: 2-of-3 or admin-settable threshold | Product decision | Chest unlock rate improves; configurable via panel |
| P3-12 | Django admin at standard `/admin/` path | P3 | `backend/config/urls.py:37` | Rename to non-standard path (e.g., `/ilm-admin/`) | None | Scanners don't find admin; MFA still required |
| P3-13 | No auto-submit for expired test attempts | P3 | Backend | Add management command or scheduler job: auto-finish attempts where `started_at + time_limit + grace < now()` and `is_completed=False` | P2-06 (scheduler) | Abandoned attempts auto-finished within 24h |
| P3-14 | `payment_reject_api` non-atomic | P3 | `backend/panel/api.py:1552-1560` | Use `Payment.objects.filter(pk=p.pk, status='pending').update(status='rejected')` pattern | None | Atomic rejection consistent with approval path |
| P3-15 | Bot battle reward cap shows no message | P3 | `backend/battles/api.py` + Frontend | Return `daily_limit_reached: true` in response; show "Daily bot battle reward limit reached" toast | None | Users understand why they got 0 coins |

---

## Implementation Order

```
Week 1:  P0-01, P0-02, P1-05, P1-06, P2-10, P2-14, P3-01, P3-05, P3-09
Week 2:  P1-02, P1-07, P2-01, P2-13, P3-10, P3-14
Week 3:  P0-03, P1-01 (start), P1-03, P2-08, P2-12
Week 4:  P1-04, P1-08, P2-06, P2-07
Month 2: P2-03, P2-04, P2-05, P2-09, P2-11, P2-15
Month 3: P1-01 (ongoing), P3-02 through P3-15
```

**Total estimated effort:** ~6-8 weeks for P0-P2 with a single developer.
