# STUDENT EXPERIENCE AUDIT

> Phase 1 deliverable — IlmIldizi Master Product Experience Redesign
> Generated: 2026-12-07 | Branch: `fix/full-product-audit-2026-12-07`
> Scope: Every student-facing route, navigation, design system, transliteration, access control, responsive behavior

---

## 1. ROUTE INVENTORY

### 1.1 Primary Student Routes (28 routes)

| Route | Section | Auth | Feature Flag | API Endpoint(s) |
|-------|---------|------|-------------|-----------------|
| `/dashboard` | dashboard | Required | — | `/api/dashboard/home/` |
| `/dashboard/diagnostic` | dashboard | Required | — | `/api/dashboard/diagnostic/` |
| `/progress` | progress | Required | — | `/api/analytics/` |
| `/analytics` | progress | Required | — | `/api/analytics/` |
| `/tests` | tests | Required | `tests` | `/api/tests/` |
| `/tests/mock/[id]` | tests | Required | `tests` | `/api/tests/mock/{id}/` |
| `/tests/[attemptId]` | tests | Required | — | `/api/tests/attempts/{id}/` |
| `/tests/[attemptId]/exam` | tests | Required | — | `/api/tests/attempts/{id}/exam/` |
| `/tests/[attemptId]/feedback` | tests | Required | — | `/api/tests/attempts/{id}/feedback/` |
| `/tests/history` | tests | Required | — | `/api/tests/history/` |
| `/tests/revision` | study | Required | — | `/api/tests/revision/` |
| `/tests/mistakes` | study | Required | — | `/api/tests/mistakes/` |
| `/study` | study | — | `learning` | `/api/analytics/`, cheatsheet APIs |
| `/learning` | study | — | — | Redirects to `/study?tab=cheatsheets` |
| `/sprint` | tests | Required | — | `/api/v1/sprint/` |
| `/flashcards` | study | — | — | `/api/flashcards/` |
| `/library` | study | — | `library` | `/api/library/` |
| `/mentor` | study | Required | `ai_mentor` | `/api/mentor/chat/` (streaming SSE) |
| `/games/timeline` | study | — | `games` | `/api/games/timeline/` |
| `/games/map` | study | — | `games` | `/api/games/map/` |
| `/games/character` | study | — | `games` | `/api/games/character/` |
| `/feed` | feed | — | — | `/api/learning/feed/` |
| `/reels` | feed | — | `reels` | `/api/learning/feed/reels/` |
| `/battles` | battles | Required | `battles` | `/api/battles/` |
| `/leaderboard` | battles | — | `leaderboard` | `/api/leaderboard/` |
| `/profile` | profile | Required | — | `/api/auth/profile/`, `/api/shop/inventory/`, `/api/analytics/`, `/api/dashboard/knowledge/` |
| `/shop` | profile | — | `shop` | `/api/shop/` |
| `/shop/inventory` | profile | Required | — | `/api/shop/inventory/` |

### 1.2 Premium Routes (4 routes)

| Route | Auth | API |
|-------|------|-----|
| `/premium` | Required (redirects to `/register`) | `/api/premium/plans/` |
| `/premium/checkout/[planId]` | Required (redirects to `/register`) | `/api/premium/checkout/{planId}/` |
| `/premium/payment/[id]` | Required | `/api/premium/payments/{id}/` |
| `/premium/payments` | Required | `/api/premium/my-payments/` |

### 1.3 Specialized Routes (8 routes)

| Route | Section | Notes |
|-------|---------|-------|
| `/onboarding` | tests | 3-step carousel, subject/region selection, DopamineOnboarding |
| `/cefr` | tests | CEFR English exam portal |
| `/dtm-test` | tests | DTM-specific test entry |
| `/milliy-sertifikat` | tests | National Certificate test entry |
| `/review` | — | Admin/reviewer queue (403s non-reviewers) |
| `/pay/[token]` | — | Direct payment link |
| `/fanlar/[slug]` | — | Subject detail page |
| `/mavzular/[slug]` | — | Topic detail page |

### 1.4 Public Routes (no auth required)

| Route | Purpose |
|-------|---------|
| `/` | Landing page |
| `/login` | Login |
| `/register` | Registration |
| `/faq` | FAQ |
| `/design-system` | Internal design reference |

---

## 2. NAVIGATION ARCHITECTURE

### 2.1 Single Source of Truth

File: `frontend/src/lib/student-nav.ts`

8 sections defined: `dashboard`, `progress`, `tests`, `study`, `feed`, `battles`, `profile`, `premium`

**Active section detection:** `activeStudentSection(pathname)` uses longest-prefix matching. `/tests/revision` activates `study` (not `tests`) because prefix length 16 beats 6.

### 2.2 Mobile Bottom Tab Bar

File: `frontend/src/components/MobileTabBar.tsx`

- **6 tabs:** dashboard, study, tests, feed, battles, profile
- `premium` maps to `profile` tab: `activeId = current === 'premium' ? 'profile' : current`
- Hidden on `/teacher` and `/panel`
- Feature-flag filtered
- Spring-animated active indicator, tone-colored halo
- Max width 400px, floating pill, `backdrop-blur-xl`
- Telegram haptic on tap, API prefetch on touch start

### 2.3 Desktop Sidebar

File: `frontend/src/components/Sidebar.tsx`

- **7 items:** all sections except `premium`
- VIP card at bottom
- User card: avatar + cosmetics, XP bar, level, logout
- Teacher/Admin quick-links (conditional on role)
- ScriptToggle in mobile drawer footer
- Mobile drawer: spring-physics overlay

### 2.4 Top Bar

File: `frontend/src/components/layout/ModernTopbar.tsx`

- 17 route-to-title mappings
- Desktop: title + search (Cmd+K) + streak + bell + ScriptToggle + theme + avatar
- Mobile: logo + search + streak + bell + avatar
- NotificationsPanel inline
- Scroll-aware: transparent at top, blurred on scroll
- Immersive: hidden for `/reels`

### 2.5 Command Palette

File: `frontend/src/components/CommandPalette.tsx` — 12 items, feature-flag gated, fuzzy search

### 2.6 Navigation Findings

| ID | Finding | Severity |
|----|---------|----------|
| NAV-1 | 6 mobile tabs too many for thumb-reach | UX |
| NAV-2 | Progress/analytics unreachable on mobile without sidebar | Gap |
| NAV-3 | Premium maps silently to profile — no visual cue | UX |
| NAV-4 | Desktop sidebar has no premium link in main nav | UX |
| NAV-5 | `/learning` redirect to `/study` adds a round trip | Perf |

---

## 3. DESIGN SYSTEM

### 3.1 Token Architecture

**Base** (`globals.css`): Brand `#2D6A4F` emerald, reward `#E9C46A` gold, semantic tones, surface/text/shadow tokens, dark mode via `@custom-variant dark`.

**Pastel overlay** (`pastel-theme.css`): `.theme-pastel` / `.ps-shell`, heritage palette (`--ps-ink: #0C3B3A`, `--ps-paper: #FFFDF8`, `--ps-purple: #0B8A78` teal), gradient bg, overrides globals, dark variant.

### 3.2 Layout Shells

| Class | Used In | Purpose |
|-------|---------|---------|
| `page-shell` | Most pages | Standard max-width container |
| `page-shell-narrow` | Premium checkout/payment | Narrow reading width |
| `ModernAppLayout` | Dashboard, progress, mentor | AppShell + sidebar offset |
| `AppShell` | Most pages | Sidebar + TopBar + TabBar |

### 3.3 Component Library

- **Primitives:** Card, Button, Badge, Dialog, Input, Tabs, Separator, Skeleton, Progress, Avatar, Slider (shadcn)
- **Student:** CosmeticAvatar, CosmeticBadge, StudentSpiderRadar, PageHero, Celebration, DailyChestModal
- **Motion:** Reveal, StatNumber, Framer Motion
- **Brand:** IlmIcon stickers, Ildizbek mascot, HeritageBackdrop
- **Kit:** Panel, PanelLabel, PanelLink, Pill, IconTile, Bar, EmptyNote, PageHeader

### 3.4 Design Findings

| ID | Finding | Severity |
|----|---------|----------|
| DS-1 | `--ps-purple` is teal `#0B8A78` — naming mismatch | Naming |
| DS-2 | Two layout shells with inconsistent sidebar offset | Consistency |
| DS-3 | Hardcoded iOS colors (`#007AFF`, `#34C759`, `#FF3B30`) alongside CSS vars | Consistency |
| DS-4 | No shared page transition pattern | Consistency |
| DS-5 | Two card styles: `.ios-card` vs `.ps-card` | Consistency |

---

## 4. TRANSLITERATION

### 4.1 Current: Latin <-> Cyrillic only

File: `frontend/src/lib/transliterate.ts`. Zustand store `ilm_uzbek_script`, `useTransliterate()` hook, compound char handling, `data-no-translit` for brand elements.

### 4.2 New Uzbek Alphabet

**Does not exist. Must be built from scratch.** Needs new character mappings (Ch->new, G'->new, O'->new, Sh->new). Impacts all UI strings + API text.

### 4.3 Findings

| ID | Finding | Severity |
|----|---------|----------|
| TR-1 | No new Uzbek alphabet support | Gap (Phase 4) |
| TR-2 | Inconsistent `useTransliterate()` usage across pages | Gap |

---

## 5. ACCESS CONTROL

### 5.1 Auth Guards

10 pages have explicit `authReady && !access` redirects. Many others rely on API 401 with no redirect.

### 5.2 Premium Gating

`is_premium` on profile. Gates: mock tests (`is_unlocked`), library books, profile badge. Does NOT gate: navigation, sprint, flashcards, games, mentor, feed, battles, leaderboard, shop.

### 5.3 Feature Flags

9 flags: `tests`, `learning`, `battles`, `library`, `reels`, `games`, `ai_mentor`, `shop`, `leaderboard`.

### 5.4 Findings

| ID | Finding | Severity |
|----|---------|----------|
| AC-1 | Inconsistent redirect targets (login vs register) | UX |
| AC-2 | Many pages lack client-side auth redirects | UX |
| AC-3 | `/review` relies solely on API 403 | Minor |

---

## 6. PAGE-LEVEL AUDIT

### 6.1 Dashboard
`ModernAppLayout`, `/api/dashboard/home/`. Profile stats, missions, suggested topic, upcoming mocks, knowledge map, NBA, daily chest.

### 6.2 Tests
`AppShell`, `/api/tests/`. Catalog with subject filter, search, mode bento, mock schedule, premium gating on lock icon.

### 6.3 Study
`AppShell`, `/api/analytics/`. Pomodoro timer, ambient sounds (5 types), AI study missions from real mastery, cheat sheets, subject nav.

### 6.4 Feed
`AppShell`, `/api/learning/feed/`. Social feed (5 post types), reactions, comments, stories bar, B2B ads, auto-share, report.

### 6.5 Battles
`AppShell`, `/api/battles/` + 3 WebSockets. AI + live PvP, class battles (PIN), viral duels (Telegram), ELO, ghost battles, stake coins. State machine: idle->searching->live->result.

### 6.6 Progress
`ModernAppLayout`, `/api/analytics/` + predict. Full analytics: accuracy, scores, charts, radar, mastery, DTM prediction + history, CEFR.

### 6.7 Profile (1868 lines)
`theme-pastel` + `AppShell`. 5 APIs. 4 tabs: stats (duplicates progress), posts, inventory (duplicates /shop/inventory), activity. Plus: edit modal, referral, logout, delete account.

### 6.8 Premium Flow
`/premium` -> `/premium/checkout/[planId]` (upload receipt) -> `/premium/payment/[id]` (polls 4s) -> approved/rejected. Pastel payments list at `/premium/payments`.

### 6.9 Shop
Rarity tiers, categories, buy/equip/unequip. Standalone inventory at `/shop/inventory`. Duplicate inventory in profile.

### 6.10 Other Pages
Sprint (neural sprint + offline fallback), flashcards (deck catalog), library (books + premium), mentor (AI SSE chat), games (3 types), reels (TikTok-style), leaderboard (micro-leagues), onboarding (3-step), review (admin queue).

---

## 7. RESPONSIVE BEHAVIOR

Tailwind mobile-first. MobileTabBar `lg:hidden`. Sidebar visible `lg:+`, drawer on mobile. 214 responsive utilities across 84 files. Two layout patterns (`AppShell` raw vs `ModernAppLayout`) cause inconsistent sidebar offset.

---

## 8. CRITICAL FINDINGS SUMMARY

### High Priority
- **NAV-1:** 6 mobile tabs, spec requires 4
- **NAV-2:** Progress unreachable on mobile
- **TR-1:** No new Uzbek alphabet
- **DS-2:** Two layout shells, inconsistent offset

### Medium Priority
- **AC-1/AC-2:** Inconsistent auth guards
- **DS-3/DS-5:** Mixed color and card systems

### Content Duplication
- Progress analytics duplicated in profile stats tab
- `/shop/inventory` duplicated in profile inventory tab
- Knowledge map in both dashboard and profile

---

## 9. API DEPENDENCY MAP

| API | Pages |
|-----|-------|
| `/api/auth/profile/` | Profile, Sidebar |
| `/api/analytics/` | Progress, Study, Profile |
| `/api/dashboard/home/` | Dashboard |
| `/api/dashboard/knowledge/` | Dashboard, Profile |
| `/api/tests/` | Tests, Mentor |
| `/api/shop/`, `/api/shop/inventory/` | Shop, Inventory, Profile |
| `/api/learning/feed/` | Feed, Reels, Profile |
| `/api/battles/` | Battles |
| `/api/leaderboard/` | Leaderboard |
| `/api/premium/plans/`, `/api/premium/my-payments/` | Premium, Payments |
| `/api/system/feature-flags/` | All flag-gated UI |
| `/api/dashboard/notifications/` | AppShell (60s poll) |

WebSockets: 3 for Battles. SSE: Mentor chat.

---

## 10. DEEP LINKS

| Entry | Handler |
|-------|---------|
| `/battles?duel={token}` | ViralDuelModal |
| `/battles?pin={pin}` | ClassBattleStudentModal |
| `/premium/checkout/{planId}?test={testId}` | Mock test checkout |
| `/register?next={url}` | Post-registration redirect |
| Telegram `start_param=duel_{token}` | Battles via Telegram WebApp |

---

*Read-only audit. No code changes. No features removed.*
