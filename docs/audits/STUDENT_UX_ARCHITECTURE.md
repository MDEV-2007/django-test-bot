# IlmIldizi — Student UX Architecture Proposal (Phase 2)

**Date:** 2026-12-08
**Branch:** `fix/full-product-audit-2026-12-07`
**Baseline:** Phase 1 audit (`STUDENT_EXPERIENCE_AUDIT.md`, `STUDENT_FEATURE_PARITY.md`)

---

## 1. DESIGN PRINCIPLES

1. **Simplify the experience, not the product.** Every existing feature survives. We reorganize, not remove.
2. **Four-tab mobile, grouped sidebar desktop.** Reduce cognitive load on small screens, provide full navigation on large screens.
3. **One shell, one token system.** Merge `AppShell` and `ModernAppLayout` into a single shared layout. Merge `globals.css` and `pastel-theme.css` into one unified token set.
4. **Progressive disclosure.** Show overview first, detail on demand. Hub pages (O'rganish, Hamjamiyat) are gateways to deeper features.
5. **Alphabet-ready text.** All user-facing strings through a single transliteration pipeline that supports Latin, Cyrillic, and New Uzbek.

---

## 2. FOUR-TAB MOBILE NAVIGATION

### 2.1 Tab Structure

```
┌──────────┬──────────┬──────────┬──────────┐
│  Bosh    │ O'rgan-  │ Hamja-   │  Profil  │
│ sahifa   │  ish     │ miyat    │          │
│ 🏠       │ 📚       │ 🔥       │ 👤       │
└──────────┴──────────┴──────────┴──────────┘
```

| # | ID | Label | Icon | Tone | Route | Contains |
|---|-----|-------|------|------|-------|----------|
| 1 | `home` | Bosh sahifa | LayoutDashboard | sky | `/dashboard` | Dashboard, diagnostic, daily missions, progress preview |
| 2 | `learn` | O'rganish | BookOpen | amber | `/learn` | Tests, study, flashcards, library, mentor, sprint, games, revision, mistakes, cheat sheets, CEFR, DTM, national cert |
| 3 | `community` | Hamjamiyat | Users | rose | `/community` | Feed, reels, battles, leaderboard |
| 4 | `profile` | Profil | User | sky | `/profile` | Profile, achievements, shop, settings, premium |

### 2.2 Tab Design Spec

- **Labels visible** (not icon-only). Short 1-word labels below icons. Fixes audit finding I3.
- **Touch target:** min 48x48dp per tab (4 tabs at 360px = 90px each, well above 48dp minimum).
- **Active indicator:** colored dot below icon (keep current spring animation).
- **Tab bar style:** keep floating pill with backdrop blur. Remove `max-w-[400px]` — full width minus horizontal padding.
- **Safe area:** keep `env(safe-area-inset-bottom)`.
- **Feature flags:** `learn` tab always visible (contains tests which are core). `community` tab hidden only if both `battles` and `reels` flags are off.

### 2.3 Route Ownership (Prefix Map)

```typescript
const MOBILE_TABS = [
  {
    id: 'home',
    href: '/dashboard',
    prefixes: ['/dashboard'],
  },
  {
    id: 'learn',
    href: '/learn',
    prefixes: [
      '/learn', '/tests', '/study', '/learning', '/flashcards',
      '/library', '/mentor', '/sprint', '/review', '/games',
      '/dtm-test', '/cefr', '/milliy-sertifikat',
    ],
  },
  {
    id: 'community',
    href: '/community',
    prefixes: ['/community', '/feed', '/reels', '/battles', '/leaderboard'],
  },
  {
    id: 'profile',
    href: '/profile',
    prefixes: ['/profile', '/shop', '/premium', '/onboarding', '/faq'],
  },
];
```

### 2.4 New Hub Pages Required

Two new hub pages act as landing/discovery pages for consolidated tabs:

#### `/learn` — O'rganish Hub

A single discovery page replacing the current 6+ scattered entry points. Layout:

```
┌─────────────────────────────────────────┐
│  Hero: Continue where you left off      │
│  (last test, last study session, etc.)  │
├────────────┬────────────┬───────────────┤
│  Sinovlar  │  O'rganish │  Takrorlash   │
│  (Tests)   │  (Study)   │  (Revision)   │
├────────────┴────────────┴───────────────┤
│  Subject grid (top-level entry)         │
├─────────────────────────────────────────┤
│  Quick access cards:                    │
│  • Sprint  • Flashcards  • AI Mentor   │
│  • Library • DTM Test    • CEFR        │
│  • Games   • Nat. Cert   • Mistakes    │
├─────────────────────────────────────────┤
│  Recommended for you (AI-powered)       │
└─────────────────────────────────────────┘
```

**Segmented control tabs at top:**
1. **Sinovlar** — Test catalog (current `/tests` content)
2. **O'rganish** — Study tools (current `/study` content)
3. **Takrorlash** — Revision + mistakes (current `/tests/revision` + `/tests/mistakes`)

**Quick access cards:** Direct links to Sprint, Flashcards, AI Mentor, Library, DTM, CEFR, National Cert, Games, Mistakes notebook. Each card shows feature-flag gating.

**Subject grid:** Subjects from `/api/tests/` as primary discovery path.

**API calls:** `/api/dashboard/home/` (for continue-where-left-off), `/api/tests/` (subject catalog), `/api/analytics/` (recommendations).

#### `/community` — Hamjamiyat Hub

```
┌─────────────────────────────────────────┐
│  Tabs: Lenta | Reels | Arena | Reyting  │
├─────────────────────────────────────────┤
│  (tab content renders here)             │
└─────────────────────────────────────────┘
```

**Segmented control tabs:**
1. **Lenta** — Feed (current `/feed` content, component: `CommunityTabs`)
2. **Reels** — Short video content (current `/reels`)
3. **Arena** — Battles (current `/battles`)
4. **Reyting** — Leaderboard (current `/leaderboard`)

No new API needed — each tab loads its existing data source.

### 2.5 Route Migration Map

Old routes MUST remain functional via redirects or dual-serving:

| Old Route | New Primary | Redirect Type |
|-----------|-------------|---------------|
| `/tests` | `/learn?tab=tests` | Client redirect (Next.js middleware) |
| `/study` | `/learn?tab=study` | Client redirect |
| `/learning` | `/learn?tab=study` | Client redirect (was already redirecting to `/study`) |
| `/flashcards` | `/learn?tab=study` → flashcards | Client redirect |
| `/library` | `/learn?tab=study` → library | Client redirect |
| `/mentor` | `/learn?tab=study` → mentor | Client redirect |
| `/sprint` | `/learn` (sprint card) | Client redirect |
| `/review` | `/learn?tab=revision` | Client redirect |
| `/dtm-test` | `/learn` (DTM card) | Client redirect |
| `/cefr` | `/learn` (CEFR card) | Client redirect |
| `/milliy-sertifikat` | `/learn` (nat cert card) | Client redirect |
| `/feed` | `/community?tab=feed` | Client redirect |
| `/reels` | `/community?tab=reels` | Client redirect |
| `/battles` | `/community?tab=arena` | Client redirect |
| `/leaderboard` | `/community?tab=leaderboard` | Client redirect |
| `/shop` | `/profile` → shop section | Client redirect |
| `/premium` | `/profile` → premium section | Client redirect |
| `/progress` | `/dashboard` → stats section | Client redirect |
| `/analytics` | `/dashboard` → stats section | Client redirect |

**Deep link preservation:** `/tests/[attemptId]`, `/tests/[attemptId]/exam`, `/tests/[attemptId]/feedback`, `/tests/mock/[id]`, `/premium/checkout/[planId]`, `/premium/payment/[id]`, `/premium/payments`, `/shop/inventory`, `/games/*` — all keep working via existing route segments. Only the index pages redirect.

**Implementation:** Next.js `middleware.ts` handles redirects. Old routes preserved for 6 months minimum, then can be removed.

---

## 3. DESKTOP SIDEBAR NAVIGATION

### 3.1 Grouped Sidebar Structure

Replace flat 7-item list with grouped sections:

```
┌─────────────────────────┐
│  🌱 IlmIldizi           │  ← Brand header (keep)
│  Intellektual Ta'lim    │
├─────────────────────────┤
│                         │
│  ASOSIY                 │  ← Group label
│  🏠 Bosh sahifa         │
│  📊 Statistika          │  ← /progress (stays separate on desktop)
│                         │
│  TA'LIM                 │  ← Group label
│  📚 O'rganish           │  ← /learn hub
│  📝 Sinovlar            │  ← /tests (direct, not hub)
│  🧠 Takrorlash          │  ← /tests/revision + /tests/mistakes
│                         │
│  JAMOA                  │  ← Group label
│  🔥 Hamjamiyat          │  ← /community hub
│  ⚔️ Arena               │  ← /battles (direct)
│  🏆 Reyting             │  ← /leaderboard (direct)
│                         │
│  SHAXSIY                │  ← Group label
│  👤 Profil              │
│  🛍️ Do'kon             │  ← /shop
│                         │
├─────────────────────────┤
│  👑 VIP Obuna           │  ← VIP card (keep)
├─────────────────────────┤
│  [avatar] Username      │  ← Profile card with XP (keep)
│  Level 12 · 3400 XP     │
│  [logout]               │
└─────────────────────────┘
```

### 3.2 Desktop-Specific Behaviors

- **Statistics stays top-level on desktop.** Mobile merges it into Dashboard (progress preview cards), desktop keeps it as a full-page destination.
- **Tests + Revision visible directly** in sidebar (not hidden behind hub). Desktop has room.
- **Arena + Leaderboard visible directly.** Mobile merges into Hamjamiyat; desktop shows each.
- **Shop stays separate** in sidebar. Mobile merges into Profile.
- **Collapsible sidebar:** New feature. At `lg:` (1024px), sidebar collapses to icons-only (64px). Hover or click expands to full 256px. Saves content width.
- **Conditional links:** Teacher panel, Admin panel (keep current behavior — shown based on role).

### 3.3 Desktop Sidebar Data Structure

```typescript
type SidebarGroup = {
  label: string;
  items: StudentSection[];
};

const DESKTOP_SIDEBAR_GROUPS: SidebarGroup[] = [
  {
    label: 'Asosiy',
    items: [
      studentSection('home'),      // Bosh sahifa
      studentSection('progress'),  // Statistika
    ],
  },
  {
    label: "Ta'lim",
    items: [
      studentSection('learn'),     // O'rganish hub
      studentSection('tests'),     // Sinovlar (direct)
      studentSection('revision'),  // Takrorlash
    ],
  },
  {
    label: 'Jamoa',
    items: [
      studentSection('community'), // Hamjamiyat hub
      studentSection('battles'),   // Arena (direct)
      studentSection('leaderboard'), // Reyting
    ],
  },
  {
    label: 'Shaxsiy',
    items: [
      studentSection('profile'),   // Profil
      studentSection('shop'),      // Do'kon
    ],
  },
];
```

---

## 4. TABLET NAVIGATION (768–1024px)

Currently no tablet adaptation (audit finding C3). Proposal:

### 4.1 Tablet Breakpoint

| Breakpoint | Width | Navigation |
|------------|-------|------------|
| Mobile | <768px | 4-tab bottom bar + drawer sidebar |
| Tablet | 768–1023px | 4-tab bottom bar + icons-only sidebar (64px) |
| Desktop | ≥1024px | Collapsible sidebar (256px/64px) |

### 4.2 Tablet Behavior

- **Bottom bar:** Same 4 tabs as mobile, with labels.
- **Sidebar:** Icons-only (collapsed) mode, 64px width. Shows same groups as desktop but icon-only. Hover reveals full label tooltip.
- **Content area:** Gets more horizontal space than mobile (768px - 64px sidebar = 704px).
- **Bottom bar + sidebar coexist** on tablet. Sidebar provides quick desktop-like navigation; bottom bar provides thumb-reachable access.

### 4.3 Implementation

New Tailwind breakpoint `md:` (768px) behavior:
- Bottom bar: visible (same as mobile)
- Sidebar: visible in collapsed mode (icons-only, 64px)
- Content: `ml-16` (64px offset)

At `lg:` (1024px):
- Bottom bar: hidden
- Sidebar: expanded (256px)
- Content: `ml-64` (256px offset)

---

## 5. INFORMATION ARCHITECTURE

### 5.1 Complete Route Tree

```
/                           Landing (public, SSR)
├── /dashboard              Home (authenticated)
│   └── /diagnostic         Learning diagnostic
├── /learn                  O'rganish Hub (NEW)
│   ├── ?tab=tests          Test catalog (was /tests)
│   ├── ?tab=study          Study tools (was /study)
│   └── ?tab=revision       Revision + mistakes
├── /tests
│   ├── /[attemptId]        Test detail
│   │   ├── /exam           Active test solving
│   │   └── /feedback       AI feedback
│   ├── /history            Test history
│   ├── /mistakes           Mistakes notebook
│   ├── /revision           Spaced revision
│   └── /mock/[id]          Mock exam detail
├── /study                  Focus room (redirects from /learn)
├── /flashcards             Flashcard decks
├── /library                Textbook library
├── /mentor                 AI mentor chat
├── /sprint                 Sprint challenge
├── /games
│   ├── /timeline           Timeline game
│   ├── /character          Character game
│   └── /map                Map game
├── /community              Hamjamiyat Hub (NEW)
│   ├── ?tab=feed           Feed (was /feed)
│   ├── ?tab=reels          Reels (was /reels)
│   ├── ?tab=arena          Battles (was /battles)
│   └── ?tab=leaderboard    Leaderboard (was /leaderboard)
├── /feed                   → redirect to /community?tab=feed
├── /reels                  → redirect to /community?tab=reels
├── /battles                → redirect to /community?tab=arena
├── /leaderboard            → redirect to /community?tab=leaderboard
├── /profile                Personal profile
├── /shop                   Coin shop
│   └── /inventory          User inventory
├── /premium                Subscription plans
│   ├── /checkout/[planId]  Plan checkout
│   ├── /payment/[id]       Payment status
│   └── /payments           Payment history
├── /progress               Statistics (desktop direct, mobile via dashboard)
├── /onboarding             New user flow
├── /faq                    FAQ
├── /dtm-test               → redirect to /learn?entry=dtm
├── /cefr                   → redirect to /learn?entry=cefr
├── /milliy-sertifikat      → redirect to /learn?entry=national
├── /login                  Auth
├── /register               Auth
├── /fanlar/[slug]          SEO subject pages
├── /testlar/[slug]         SEO test pages
└── /mavzular/[slug]        SEO topic pages
```

### 5.2 Route Changes Summary

| Type | Count | Details |
|------|-------|---------|
| New routes | 2 | `/learn`, `/community` |
| Redirected routes | 14 | Old index pages redirect to new hubs |
| Unchanged routes | 22+ | Deep links, detail pages, auth, SEO, admin, teacher |
| Removed routes | 0 | Nothing removed |

---

## 6. FEATURE PLACEMENT MATRIX

Maps every feature from `STUDENT_FEATURE_PARITY.md` to its new location.

### 6.1 Navigation & Shell Features

| ID | Feature | New Location | Change |
|----|---------|--------------|--------|
| NAV-01 | Desktop sidebar | Grouped sidebar (Section 3) | Restructured with groups |
| NAV-02 | Mobile bottom tab (6→4) | 4-tab bar (Section 2) | Reduced, labels added |
| NAV-03 | Mobile sidebar drawer | Keep, update items to match grouped sidebar | Minor |
| NAV-04 | Top bar | Keep, fix page title mapping (complete all routes) | Minor |
| NAV-05 | Search (⌘K) | Keep in topbar | No change |
| NAV-06 | Notifications panel | Keep in topbar | No change |
| NAV-07 | Streak counter + modal | Keep in topbar | No change |
| NAV-08 | Script toggle | Topbar (desktop) + **mobile topbar** (new) | Fix: visible on mobile |
| NAV-09 | Dark/light toggle | Topbar (desktop) + **mobile topbar** (new) | Fix: visible on mobile |
| NAV-10 | Teacher panel link | Sidebar (conditional) | No change |
| NAV-11 | Admin panel link | Sidebar (conditional) | No change |
| NAV-12 | VIP card | Sidebar bottom | No change |
| NAV-13 | User profile card | Sidebar bottom | No change |
| NAV-14 | Buddy streak modal | Merged into unified shell | Fix: works on all pages |
| NAV-15 | Impersonation stop | Merged into unified shell | Fix: works on all pages |
| NAV-16 | Cosmetic theme | Merged into unified shell | No change |

### 6.2 Dashboard Features

| ID | Feature | New Location | Change |
|----|---------|--------------|--------|
| DASH-01–12 | All dashboard features | `/dashboard` | No change to dashboard page |

Dashboard page content unchanged. Only navigation to it changes (Tab 1: Bosh sahifa).

### 6.3 Test Features

| ID | Feature | New Location | Change |
|----|---------|--------------|--------|
| TEST-01 | Test discovery | `/learn?tab=tests` | Moved into Learn hub |
| TEST-02 | Subject filtering | `/learn?tab=tests` | Same component, new parent |
| TEST-03–06 | Test attempt/solving/results | `/tests/[id]/*` | No change (deep links) |
| TEST-07 | Test history | `/tests/history` | No change |
| TEST-08 | Mistakes notebook | `/learn?tab=revision` | Moved into Revision tab |
| TEST-09 | Spaced revision | `/learn?tab=revision` | Moved into Revision tab |
| TEST-10 | Mock exam registration | `/tests/mock/[id]` | No change (deep link) |
| TEST-11 | Sprint challenge | `/learn` quick access card | Entry from hub |
| TEST-12 | DTM entry | `/learn` quick access card | Entry from hub |
| TEST-13 | CEFR entry | `/learn` quick access card | Entry from hub |
| TEST-14 | National cert entry | `/learn` quick access card | Entry from hub |
| TEST-15 | Test review | `/learn?tab=revision` | Grouped with revision tools |

### 6.4 Study & Learning Features

| ID | Feature | New Location | Change |
|----|---------|--------------|--------|
| STU-01 | Focus room (Pomodoro) | `/learn?tab=study` → Focus | Same component, new parent |
| STU-02 | Zen mode | `/learn?tab=study` → Focus | No change |
| STU-03 | Ambient sounds | `/learn?tab=study` → Focus | No change |
| STU-04 | AI recommendations | `/learn` hero section | Promoted to hub level |
| STU-05 | StudyOverview | `/learn?tab=study` | Same component |
| STU-06 | 60s cheat sheets | `/learn?tab=study` → Cheatsheets | Same component |
| STU-07 | Cheat sheet modal | `/learn?tab=study` | No change |
| STU-08 | Smart flashcards | `/flashcards` (direct) | Hub card links here |
| STU-09 | Custom decks | `/flashcards` | No change |
| STU-10 | Textbook library | `/library` (direct) | Hub card links here |
| STU-11 | Premium book gating | `/library` | No change |
| STU-12 | AI mentor chat | `/mentor` (direct) | Hub card links here |
| STU-13–15 | Games | `/games/*` (direct) | Hub card links here |
| STU-16 | Redirect /learning | Redirect to `/learn?tab=study` | Updated target |
| STU-17 | Study session XP | No change | No change |
| STU-18 | Study nav tabs | Absorbed into `/learn` hub tabs | Replaced by hub |

### 6.5 Community & Social Features

| ID | Feature | New Location | Change |
|----|---------|--------------|--------|
| SOC-01 | Community feed | `/community?tab=feed` | Moved into Community hub |
| SOC-02 | Post composer | `/community?tab=feed` | Same component |
| SOC-03 | Reels | `/community?tab=reels` | Moved into Community hub |

### 6.6 Arena & Competition Features

| ID | Feature | New Location | Change |
|----|---------|--------------|--------|
| ARE-01 | 1v1 PvP battles | `/community?tab=arena` | Moved into Community hub |
| ARE-02 | Matchmaking | `/community?tab=arena` | Same component |
| ARE-03 | Leaderboard | `/community?tab=leaderboard` | Moved into Community hub |
| ARE-04 | Battle history | `/community?tab=arena` | Same component |

### 6.7 Statistics, Profile, Premium, Shop, Other

| ID | Feature | New Location | Change |
|----|---------|--------------|--------|
| STAT-01–04 | All analytics | `/progress` (desktop) / `/dashboard` preview (mobile) | Mobile gets preview |
| PRO-01–06 | All profile | `/profile` | No change |
| PAY-01–04 | All premium | `/premium/*` | No change, accessed from Profile |
| SHOP-01–03 | All shop | `/shop/*` | No change, accessed from Profile |
| OTH-01–07 | All other | No change | No change |

### 6.8 Feature Placement Verification

| Metric | Value |
|--------|-------|
| Total features in parity doc | 90+ |
| Features with new location assigned | 90+ |
| Features removed | 0 |
| Features with broken API | 0 |
| Features with broken deep link | 0 |
| New features added | 0 (only hub pages) |

---

## 7. UNIFIED SHELL ARCHITECTURE

### 7.1 Problem

Two shells exist: `AppShell` and `ModernAppLayout`. Each page imports one. Features diverge (audit C1).

### 7.2 Solution: Single Shared Layout

Replace per-page shell with Next.js App Router layout segments:

```
app/
├── layout.tsx              Root layout (providers, fonts, global CSS)
├── (public)/               Public routes group
│   ├── layout.tsx          Minimal shell (no sidebar/tabs)
│   ├── page.tsx            Landing
│   ├── login/
│   └── register/
├── (student)/              Student routes group
│   ├── layout.tsx          ★ UNIFIED SHELL (sidebar + topbar + tabs)
│   ├── dashboard/
│   ├── learn/
│   ├── community/
│   ├── tests/
│   ├── study/
│   ├── flashcards/
│   ├── library/
│   ├── mentor/
│   ├── sprint/
│   ├── games/
│   ├── profile/
│   ├── shop/
│   ├── premium/
│   ├── progress/
│   └── ...
├── (immersive)/            Full-screen routes (no shell)
│   ├── layout.tsx          No navigation
│   └── tests/[id]/exam/    Test-solving mode
├── panel/                  Admin panel (own shell)
├── teacher/                Teacher panel (own shell)
└── ads-manager/            Ads panel (own shell)
```

### 7.3 Unified Shell Component

`(student)/layout.tsx` renders ONE shell:

```typescript
export default function StudentLayout({ children }) {
  return (
    <CosmeticTheme>
      <Sidebar />
      <ModernTopbar />
      <main className="page-shell">{children}</main>
      <MobileTabBar />
      <CommandPalette />
      <StreakModal />
      <BuddyStreakModal />
      <ImpersonationBanner />
    </CosmeticTheme>
  );
}
```

**Fixes:**
- BuddyStreakModal works on all pages (was ModernAppLayout only)
- Impersonation stop button works on all pages (was AppShell only)
- Shell never unmounts on navigation — state preserved
- Topbar, sidebar, tabs render once — no duplicate mounting

### 7.4 Migration Path

1. Create `(student)/layout.tsx` with unified shell
2. Remove `<AppShell>` and `<ModernAppLayout>` wrappers from each page, one by one
3. Each page becomes just its content (no shell import)
4. Delete `AppShell.tsx` and `ModernAppLayout.tsx` after all pages migrated
5. Verify: impersonation, buddy streak, notifications work on every route

---

## 8. DESIGN SYSTEM CONSOLIDATION

### 8.1 Problem

Two CSS token systems (audit finding C4, I8):
- `globals.css` (1298 lines): `--brand: #2D6A4F` (emerald)
- `pastel-theme.css` (1383 lines): `--brand: #0B8A78` (teal)

### 8.2 Decision: Adopt Pastel as Primary

Pastel theme was the most recent design iteration (Emerald Studio redesign, merged Nov 2026). Adopt pastel tokens as the single source of truth.

### 8.3 Unified Token Set

Merge into a single `globals.css`:

```css
:root {
  /* Brand */
  --brand: #0B8A78;
  --brand-light: #E6F5F2;
  --brand-dark: #065C50;

  /* Surfaces */
  --bg-page: #F4F5FA;
  --surface-card: #FFFFFF;
  --surface-card-alt: #FFFDF8;

  /* Reward */
  --reward: #F2B632;

  /* Text */
  --text-primary: #1A1A2E;
  --text-secondary: #64748B;
  --text-tertiary: #94A3B8;

  /* Radii (keep existing) */
  --radius-tile: 20px;
  --radius-card: 28px;
  --radius-hero: 36px;

  /* Typography (keep existing 8-step scale) */
  /* ... */
}

[data-theme="dark"] {
  --brand: #34D399;
  --bg-page: #0F172A;
  --surface-card: #1E293B;
  /* ... */
}
```

### 8.4 Font Consolidation

Current: 4 font families (200-400KB). Proposal: reduce to 3.

| Keep | Font | Usage |
|------|------|-------|
| Yes | Plus Jakarta Sans | Body text (primary) |
| Yes | Bricolage Grotesque | Display headings |
| Yes | Geist Mono | Code, keyboard hints |
| **Remove** | Space Grotesk | Was pastel-only numbers — replace with Plus Jakarta Sans |

Savings: ~50-100KB. Space Grotesk used only for large numbers on dashboard — Plus Jakarta Sans numeric figures work fine.

### 8.5 Delete pastel-theme.css

After merging tokens into `globals.css`:
1. Remove `pastel-theme.css` import from `layout.tsx`
2. Remove all `.theme-pastel` and `.ps-shell` selectors
3. Update components using `variant="pastel"` to use default tokens
4. Delete `pastel-theme.css`

---

## 9. TOPBAR IMPROVEMENTS

### 9.1 Complete Page Title Mapping

Replace incomplete `PAGE_TITLES` array with function:

```typescript
function pageTitle(pathname: string): string {
  const TITLES: Record<string, string> = {
    '/dashboard': 'Bosh sahifa',
    '/dashboard/diagnostic': 'Diagnostika',
    '/learn': "O'rganish",
    '/tests': 'Sinovlar',
    '/tests/history': 'Test tarixi',
    '/tests/mistakes': 'Xatolar daftari',
    '/tests/revision': 'Takrorlash',
    '/study': 'Fokus xonasi',
    '/flashcards': 'Flashcardlar',
    '/library': 'Kutubxona',
    '/mentor': 'AI Mentor',
    '/sprint': 'Sprint',
    '/community': 'Hamjamiyat',
    '/feed': 'Lenta',
    '/reels': 'Reels',
    '/battles': 'Arena',
    '/leaderboard': 'Reyting',
    '/profile': 'Profil',
    '/shop': "Do'kon",
    '/shop/inventory': 'Inventar',
    '/premium': 'VIP Obuna',
    '/premium/payments': "To'lovlar tarixi",
    '/progress': 'Statistika',
    '/games/timeline': 'Tarix sayohati',
    '/games/character': 'Shaxslar',
    '/games/map': 'Xarita',
    '/faq': "Ko'p so'raladigan savollar",
    '/onboarding': 'Boshlash',
    '/review': "Ko'rib chiqish",
  };
  // Exact match first, then prefix match
  if (TITLES[pathname]) return TITLES[pathname];
  for (const [prefix, title] of Object.entries(TITLES)) {
    if (pathname.startsWith(prefix + '/')) return title;
  }
  return '';
}
```

### 9.2 Mobile Topbar: Add Script + Theme Toggles

Current mobile topbar: brand mark, search, streak, bell, avatar.

New mobile topbar: brand mark, search, streak, bell, **script toggle (compact)**, avatar.

Script toggle on mobile: small `Oʻz/Ўз` pill inline, 32px height. Theme toggle: in profile/settings page (not topbar — save space).

---

## 10. PREMIUM AND ACCESS CONTROL MATRIX

No changes to access control logic. Matrix for reference:

| Feature | Free | Premium | Paid/Event | Flag | Gate |
|---------|------|---------|------------|------|------|
| Dashboard | ✅ | ✅ | — | — | Auth |
| Test solving | ✅ (most) | ✅ (all) | — | `tests` | `is_premium` per test |
| Mock exams | — | ✅ (credits) | ✅ (buy) | `tests` | `is_unlocked` |
| Study/Focus | ✅ | ✅ | — | `study` | Auth |
| Flashcards | ✅ | ✅ | — | `flashcards` | Auth |
| Library | ✅ (some) | ✅ (all) | — | `library` | `is_premium` per book |
| AI Mentor | ✅ (quota) | ✅ (more) | — | `ai_mentor` | `consume_ai_quota` |
| Sprint | ✅ | ✅ | — | `sprint` | Auth |
| Feed | ✅ | ✅ | — | — | Auth |
| Reels | ✅ | ✅ | — | `reels` | Auth |
| Battles | ✅ | ✅ | — | `battles` | Auth |
| Leaderboard | ✅ | ✅ | — | `leaderboard` | Auth |
| Shop | ✅ (coins) | ✅ | — | `shop` | Auth |
| Games | ✅ | ✅ | — | `games` | Auth |
| Profile | ✅ | ✅ | — | — | Auth |
| Statistics | ✅ | ✅ | — | — | Auth |

**No premium features are moved, hidden, or made harder to reach.** Premium gates remain on the same objects (tests, books, mock events).

---

## 11. RESPONSIVE DESIGN SPECIFICATION

### 11.1 Breakpoint System

| Token | Width | Columns | Gutter | Navigation |
|-------|-------|---------|--------|------------|
| `xs` | 0–479px | 1 | 16px | 4-tab bar |
| `sm` | 480–767px | 1–2 | 16px | 4-tab bar |
| `md` | 768–1023px | 2–3 | 24px | 4-tab bar + icon sidebar |
| `lg` | 1024–1279px | 3 | 24px | Collapsible sidebar |
| `xl` | 1280px+ | 3–4 | 32px | Full sidebar |

### 11.2 Content Max Width

- `page-shell`: `max-w-4xl` (896px) — most pages
- `page-shell-wide`: `max-w-7xl` (1280px) — dashboard, hub pages

### 11.3 Bottom Padding

Unified: `pb-24 md:pb-4 lg:pb-4`. Mobile gets space for tab bar (96px). Desktop/tablet with expanded sidebar gets minimal padding.

---

## 12. PAGE COMPOSITION STRATEGIES

### 12.1 Hub Pages (New)

`/learn` and `/community` are **thin routing pages** — they own a segmented control and render existing page components as tabs:

```typescript
// /learn/page.tsx
function LearnHub() {
  const [tab, setTab] = useQueryState('tab', 'tests');
  return (
    <>
      <LearnHero />
      <SegmentedControl
        tabs={['tests', 'study', 'revision']}
        active={tab}
        onChange={setTab}
      />
      {tab === 'tests' && <TestsCatalog />}
      {tab === 'study' && <StudyRoom />}
      {tab === 'revision' && <RevisionTools />}
      <QuickAccessGrid />
    </>
  );
}
```

Existing page components (`TestsCatalog`, `StudyRoom`, etc.) extracted from current pages with zero logic changes. Only shell wrapping removed.

### 12.2 Existing Pages

No internal restructuring. Pages keep their current component tree, API calls, state management. Only change: remove `<AppShell>` / `<ModernAppLayout>` wrapper.

### 12.3 Immersive Pages

Test-solving (`/tests/[id]/exam`) renders with no shell (no sidebar, tabs, topbar). Currently handles this by not wrapping in AppShell. With layout groups, it goes in `(immersive)/` group with empty layout.

---

## 13. IMPLEMENTATION PHASES

### Phase 3: Navigation & Shell (Week 1–2)

1. Create `(student)/layout.tsx` with unified shell
2. Create `(public)/layout.tsx` and `(immersive)/layout.tsx`
3. Update `student-nav.ts` with new section structure
4. Build new `MobileTabBar` (4 tabs, labels)
5. Build grouped `Sidebar`
6. Build tablet sidebar (collapsed mode)
7. Update `ModernTopbar` (complete titles, mobile script toggle)
8. Migrate pages out of per-page shell wrappers
9. Set up route redirects in middleware

### Phase 4: New Uzbek Alphabet (Week 2–3)

See `UZBEK_ALPHABET_MIGRATION.md` (separate document).

### Phase 5: Hub Pages & Design System (Week 3–4)

1. Merge CSS token systems
2. Remove `pastel-theme.css`
3. Remove Space Grotesk font
4. Build `/learn` hub page
5. Build `/community` hub page
6. Wire up tab-based routing in hubs

### Phase 6: Integration Testing (Week 4–5)

1. Verify every feature from parity doc works
2. Verify all deep links
3. Verify all API integrations
4. Verify premium/access gates
5. Responsive testing at all breakpoints
6. Transliteration testing (Latin, Cyrillic, New Uzbek)

### Phase 7: Quality Verification (Week 5)

1. Visual regression screenshots
2. Performance audit (Lighthouse)
3. Accessibility audit
4. Cross-browser testing
5. Final parity sign-off

---

## 14. RISK REGISTER

| Risk | Impact | Mitigation |
|------|--------|------------|
| Hub pages slow (multiple data sources) | Latency | Lazy-load tab content, prefetch on hover |
| Old route redirects break SEO | Search ranking | Use 301 permanent redirects, update sitemap |
| Unified shell increases initial bundle | Slower first load | Code-split sidebar for mobile (drawer only) |
| Tablet sidebar conflicts with tab bar | Confusing UX | User test at 768px breakpoint before commit |
| Font removal breaks pastel numbers | Visual regression | Verify Plus Jakarta Sans numeric rendering |
| Students confused by new layout | Engagement drop | Gradual rollout with feature flag |

---

## 15. ACCEPTANCE CRITERIA

Phase 2 is approved when:

- [ ] Four-tab mobile navigation defined with complete route ownership
- [ ] Desktop grouped sidebar defined with section structure
- [ ] Tablet navigation breakpoint defined
- [ ] Every feature from STUDENT_FEATURE_PARITY.md has "New Location"
- [ ] No feature removed
- [ ] All deep links and URL params preserved
- [ ] Premium/access control unchanged
- [ ] Unified shell architecture defined
- [ ] Design token consolidation plan defined
- [ ] Implementation phases ordered and scoped
- [ ] Risk register complete

**All criteria met in this document.**
