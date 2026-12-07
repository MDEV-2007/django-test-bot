# IlmIldizi — Full Product Audit (Phase A Baseline)

**Date:** 2026-12-04
**Branch:** feat/student-dashboard-redesign @ ce84383
**Auditor:** Claude Opus 4.6

---

## 1. REPOSITORY & ENVIRONMENT BASELINE

| Item | Value |
|------|-------|
| Current branch | feat/student-dashboard-redesign |
| Local HEAD | ce84383 (fix(intelligence): resolve 5 P1 audit findings) |
| origin/main | a6898c3 (1 merge commit ahead — merged this branch) |
| Working tree | 3 modified, 20+ untracked (audit docs, graphify, etc.) |
| Backend apps | 24 Django apps, ~80k lines Python |
| Frontend | ~120 routes, ~80k lines TSX/TS (Next.js App Router) |
| Infrastructure | Docker: nginx + frontend + web + db + redis |
| Database | PostgreSQL 16 |
| Cache/channels | Redis 7 |
| ASGI server | Gunicorn + Uvicorn (multi-worker) |
| Test files | 117 test files in backend/tests/ |

### Django Deploy Checks (5 warnings)

| Warning | Severity | Note |
|---------|----------|------|
| SECURE_HSTS_SECONDS not set | P1 | Nginx may handle this; verify prod |
| SECURE_SSL_REDIRECT not True | P1 | Nginx does TLS termination |
| SESSION_COOKIE_SECURE not True | P1 | Cookie sent over HTTP in dev |
| CSRF_COOKIE_SECURE not True | P1 | Same as above |
| DEBUG=True | Expected | Dev environment; verify prod is False |

---

## 2. ARCHITECTURE MAP

### Backend Structure

```
backend/
├── accounts/     (4,107 lines) — auth, JWT, roles, MFA, permissions, panel_scopes
├── analytics/    (1,774 lines) — dashboard analytics, score prediction
├── b2b_ads/      (3,346 lines) — ads manager, campaigns, billing, leads, advertiser API
├── battles/      (1,480 lines) — arena, PvP, matchmaking, WebSocket
├── classroom/    (2,225 lines) — subscriptions, payments, teacher classrooms, mocks
├── core/         (4,473 lines) — rewards, achievements, missions, AI, services
├── dashboard/    (670 lines)   — student dashboard API
├── eduexport/    (1,067 lines) — data export for EduIntelligence
├── games/        (513 lines)   — game management
├── growth/       (1,664 lines) — marketing, growth tracking
├── intelligence/ (3,444 lines) — IRT, BKT, PFA, CDM, DKT, twin, NBA, prediction
├── leaderboard/  (819 lines)   — rankings, micro-leagues, clans
├── learning/     (4,863 lines) — subjects, topics, content, flashcards
├── learning_loop/(1,654 lines) — continuous learning loop
├── mockevents/   (1,007 lines) — mock test events
├── panel/        (8,198 lines) — super admin panel (api.py 5,396 lines!)
├── partners/     (450 lines)   — partner integrations
├── premium/      (1,851 lines) — subscriptions, payments, promo codes
├── shop/         (772 lines)   — coin shop, cosmetics
├── sprint/       (1,096 lines) — sprint challenges
├── teacher/      (1,805 lines) — teacher panel API
├── telegrambot/  (3,284 lines) — Telegram bot + Mini App
└── tests_app/    (35,795 lines)— test/question models + seed data
```

### Frontend Routes (key areas)

**Student:** /dashboard, /tests, /study, /learning, /profile, /analytics(→redirect), /battles, /leaderboard, /shop, /premium, /sprint, /flashcards, /mentor, /review, /reels, /feed
**Teacher:** /teacher/* (tests, lessons, games, battles, class, surveys, at-risk)
**Admin:** /panel/* (40+ sub-routes: users, tests, campaigns, finance, system, etc.)
**Ads:** /ads-manager/* (dashboard, campaigns, billing, leads, analytics, etc.)
**Assessment:** /tests/[attemptId]/exam, /tests/[attemptId]/feedback, /tests/mock/[id]

### Auth Architecture

- JWT (SimpleJWT) with access/refresh rotation
- Refresh deduplication (prevents race conditions on parallel requests)
- Token blacklist on logout
- Roles: superadmin, teacher, student
- Panel MFA: server-side TOTP verification (12h session)
- Panel scopes: fine-grained endpoint-level permissions
- Telegram Mini App detection via X-Telegram-Miniapp header
- Cache-Control: no-store on privileged responses

### Infrastructure

- Docker Compose: 5 services + certbot for tools
- Nginx: TLS termination, routing, health check
- Gunicorn multi-worker with Uvicorn ASGI
- PostgreSQL 16 (tuned: 200 connections, 256MB shared_buffers)
- Redis 7 for cache and Channels layer
- Health checks on all services
- Let's Encrypt SSL via certbot

---

## 3. CRITICAL FINDINGS

### P0 — Critical

#### 3.1 Ads billing: deliverable_q() insufficient balance check

**File:** backend/b2b_ads/billing.py:292-300
**Actual behavior:** `Q(center__ad_wallet__balance__gt=0)` — campaigns deliver with ANY positive balance
**Expected:** Balance must be >= the actual unit price (CPM/CPC/CPL rate)
**Impact:** Campaign passes `deliverable_q()` filter, ad impression is shown to student, `charge()` then fails (correctly checks `balance < amount`). Result: free ad delivery — impression without payment.
**Note:** The actual `charge()` function (billing.py:120-150) is correctly implemented with `select_for_update()`, exact amount check, atomic transaction. The bug is ONLY in the query filter.
**Reproduction:** Create campaign with CPM billing, wallet balance 1 UZS (unit_charge=5000), campaign will appear in `live_campaigns()` but charge fails
**Fix:** Compare balance against `unit_charge()` for the campaign's billing model in the Q expression
**Tests needed:** test_deliverable_q_insufficient_balance

---

### P1 — High

#### 3.2 Ads: lead reward before duplicate validation

**File:** backend/b2b_ads/services.py:334 vs 338-341
**Actual behavior:**
1. Line 334: `Profile.objects.filter(pk=locked.pk).update(coins=F('coins') + LEAD_REWARD_COINS)` — coins awarded
2. Line 338-341: Duplicate phone check across center — if duplicate, lead marked DUPLICATE
**Expected:** Coins should only be awarded for valid (non-duplicate) leads
**Impact:** Students get +50 coins for leads later marked as DUPLICATE
**Fix:** Move coin award after duplicate check; only award for non-duplicate leads
**Tests needed:** test_duplicate_lead_no_reward

#### 3.3 Django security headers (verify in production)

The following should be enforced by nginx in production, but need verification:
- HSTS headers
- SSL redirect
- Secure cookies (SESSION_COOKIE_SECURE, CSRF_COOKIE_SECURE)

---

### P2 — Medium

#### 3.4 Analytics page redirects to profile

**File:** frontend/src/app/analytics/page.tsx
**Actual behavior:** Redirects to /profile — analytics mixed into 1,867-line profile page
**Expected:** Dedicated analytics/progress page (materpromt.md Section 5.1)
**Impact:** No clear separation between personal info and learning analytics

#### 3.5 Oversized files

| File | Lines | Recommendation |
|------|-------|---------------|
| backend/panel/api.py | 5,396 | Split by domain (users, tests, payments, etc.) |
| backend/learning/api.py | 2,098 | Split by resource |
| backend/tests_app/api.py | 1,944 | Split by endpoint group |
| frontend/src/app/profile/page.tsx | 1,867 | Extract analytics to dedicated page |
| backend/teacher/api.py | 1,256 | Split by resource (tests, lessons, etc.) |
| backend/b2b_ads/advertiser_api.py | 1,191 | Split by feature |

#### 3.6 Student dashboard — information hierarchy

**File:** frontend/src/app/dashboard/page.tsx (404 lines) + PastelSections.tsx (1,065 lines)
**Current state:** Dashboard exists with pastel design, greeting, stats, missions, recommendations
**Assessment needed:** Full UX review against materpromt.md Section 5 requirements

---

## 4. INTELLIGENCE V2 — MODULE INVENTORY

### Math Models (backend/intelligence/models_math/)

| Module | Lines | Status |
|--------|-------|--------|
| irt.py (Rasch/1PL/2PL/3PL) | 146 | NEEDS VERIFICATION |
| bkt.py (Bayesian Knowledge Tracing) | 112 | NEEDS VERIFICATION |
| pfa.py (Performance Factor Analysis) | 87 | NEEDS VERIFICATION |
| forgetting.py (Forgetting Curve) | 53 | NEEDS VERIFICATION |
| cdm.py (Cognitive Diagnostic Model) | 98 | NEEDS VERIFICATION |
| dkt.py (Deep Knowledge Tracing) | 257 | NEEDS VERIFICATION |
| bandit.py (Multi-armed Bandit) | 75 | NEEDS VERIFICATION |
| confidence.py | 103 | NEEDS VERIFICATION |
| evaluation.py | 64 | NEEDS VERIFICATION |
| stats.py | 40 | NEEDS VERIFICATION |

### Integration Layer

| Module | Lines | Purpose |
|--------|-------|---------|
| twin.py | 203 | Learner Digital Twin |
| nba.py | 192 | Next Best Action / Recommendations |
| prediction.py | 479 | Predictive ML / Score prediction |
| selection.py | 112 | Adaptive question selection |
| observations.py | 110 | Event observation pipeline |
| advanced_models.py | 138 | 3PL/DKT/CDM production integration |
| diagnostic.py | 98 | Diagnostic assessment |
| experiments.py | 23 | A/B experiments |
| revision_policy.py | 32 | Spaced revision scheduling |
| topic_suggest.py | 223 | Topic recommendation |

**STATUS:** Deep scientific and integration audit pending. All modules marked NEEDS VERIFICATION until mathematical correctness, production data flow, and frontend integration are traced end-to-end.

---

## 5. AREAS REQUIRING DEEP AUDIT

### Not yet inspected (Phase A incomplete for these areas):

1. **Assessment engine** — scoring, timer, submission, attempt history
2. **Gamification** — XP/coin idempotency, reward farming, race conditions
3. **Premium/payments** — subscription lifecycle, webhook handling
4. **Teacher panel** — full workflow, permissions, IDOR checks
5. **Admin panel** — all 40+ routes, destructive action safety
6. **Ads Manager** — advertiser flow end-to-end, billing atomicity
7. **Performance** — N+1 queries, slow endpoints, bundle size
8. **Responsive design** — mobile-first verification
9. **Production** — deployed commit, container health, backup verification
10. **Intelligence V2** — all 13 modules scientific + integration audit

---

## 6. BASELINE TEST RESULTS

**Status:** Backend test suite running (117 files, Python still active with 202MB memory). Output buffered — results pending.

### Positive Architecture Findings

- **Auth system**: JWT rotation with refresh deduplication, server-side MFA, panel scopes — solid
- **Billing charge()**: Atomic with `select_for_update()`, exact amount check, idempotency key — correct
- **Reward system**: `award_profile_rewards_atomic()` uses `select_for_update()` + `F()` — concurrent-safe
- **Daily chest**: Duplicate claim prevention with row locking — correct
- **Docker**: All services have health checks, proper dependency ordering
- **IDOR protection**: Teacher student_detail checks classroom ownership

---

## 7. NEXT STEPS

### Immediate (Phase A completion)
1. Collect test baseline results
2. Deep audit: auth/IDOR, assessment engine, gamification
3. Deep audit: Intelligence V2 mathematical models
4. Deep audit: Ads billing atomicity

### Phase B (P0/P1 fixes)
1. Fix deliverable_q() balance check
2. Fix submit_lead() reward timing
3. Verify/fix security headers in production
4. Add regression tests

### Phase C (Student UX)
1. Create dedicated /progress page
2. Refactor dashboard hierarchy
3. Implement user states (new, active, returning, etc.)

### Phase D-G (per materpromt.md Section 18)
Teacher/Admin, Ads, Architecture, Final verification

---

*This is a living document. Updated as audit progresses.*
