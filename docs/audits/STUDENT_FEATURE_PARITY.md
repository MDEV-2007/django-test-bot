# IlmIldizi — Student Feature Parity Inventory

**Date:** 2026-12-07
**Branch:** `fix/full-product-audit-2026-12-07`

This document tracks every student-facing feature to ensure zero loss during the redesign.

---

## Feature Registry

### Navigation & Shell

| ID | Feature | Current Route | Current Component | API | Access | New Location | Status |
|----|---------|---------------|-------------------|-----|--------|--------------|--------|
| NAV-01 | Desktop sidebar | Global | `Sidebar.tsx` | — | All | TBD | Pending |
| NAV-02 | Mobile bottom tab bar (6 tabs) | Global | `MobileTabBar.tsx` | — | All | 4-tab redesign | Pending |
| NAV-03 | Mobile sidebar drawer | Global | `Sidebar.tsx` | — | All | TBD | Pending |
| NAV-04 | Top bar with page title | Global | `ModernTopbar.tsx` | — | All | TBD | Pending |
| NAV-05 | Search (⌘K command palette) | Global | `CommandPalette.tsx` | — | All | TBD | Pending |
| NAV-06 | Notifications panel | Global | `NotificationsPanel.tsx` | `/api/dashboard/notifications/` | Auth | TBD | Pending |
| NAV-07 | Streak counter + modal | Global | `StreakModal.tsx` | — | Auth | TBD | Pending |
| NAV-08 | Script toggle (Latin/Cyrillic) | Sidebar + Topbar | `ScriptToggle.tsx` | — | All | TBD | Pending |
| NAV-09 | Dark/light theme toggle | Topbar | `ModernTopbar.tsx` | — | All | TBD | Pending |
| NAV-10 | Teacher panel quick link | Sidebar | `Sidebar.tsx` | — | Teacher | TBD | Pending |
| NAV-11 | Admin panel quick link | Sidebar | `Sidebar.tsx` | — | Superadmin | TBD | Pending |
| NAV-12 | VIP subscription card | Sidebar | `Sidebar.tsx` | — | All | TBD | Pending |
| NAV-13 | User profile card (XP bar) | Sidebar | `Sidebar.tsx` | — | Auth | TBD | Pending |
| NAV-14 | Buddy streak modal | Dashboard | `BuddyStreakModal.tsx` | — | Auth | TBD | Pending |
| NAV-15 | Impersonation stop button | Topbar | `AppShell.tsx` | `/api/panel/stop-impersonation/` | Admin | TBD | Pending |
| NAV-16 | Cosmetic theme application | Global | `CosmeticTheme.tsx` | — | Auth | TBD | Pending |

### Dashboard (`/dashboard`)

| ID | Feature | Component | API | Access | New Location | Status |
|----|---------|-----------|-----|--------|--------------|--------|
| DASH-01 | PastelHero greeting | Dashboard page | `/api/dashboard/home/` | Auth | TBD | Pending |
| DASH-02 | ChestReadyBanner (daily reward) | Dashboard page | `/api/dashboard/home/` | Auth | TBD | Pending |
| DASH-03 | NextSteps (NBA recommendations) | Dashboard page | `/api/dashboard/home/` | Auth | TBD | Pending |
| DASH-04 | StatBento (8 stats grid) | Dashboard page | `/api/dashboard/home/` | Auth | TBD | Pending |
| DASH-05 | MissionsCard (daily missions) | Dashboard page | `/api/dashboard/home/` | Auth | TBD | Pending |
| DASH-06 | UpcomingCard (scheduled events) | Dashboard page | `/api/dashboard/home/` | Auth | TBD | Pending |
| DASH-07 | KnowledgeMapCard | Dashboard page | `/api/dashboard/home/` | Auth | TBD | Pending |
| DASH-08 | MagneticLoopCard | Dashboard page | `/api/dashboard/home/` | Auth | TBD | Pending |
| DASH-09 | RegionPrompt | Dashboard page | — | Auth | TBD | Pending |
| DASH-10 | URL params: buddy, open_buddy, open_chest, notifications | Dashboard page | — | Auth | TBD | Pending |
| DASH-11 | Diagnostic quiz flow | `/dashboard/diagnostic` | `/api/dashboard/diagnostic/start/`, `/api/dashboard/diagnostic/score/` | Auth | TBD | Pending |
| DASH-12 | SmartB2BSuggestionCard | Dashboard page | — | Auth | TBD | Pending |

### Tests

| ID | Feature | Current Route | API | Access | New Location | Status |
|----|---------|---------------|-----|--------|--------------|--------|
| TEST-01 | Test discovery/browsing | `/tests` | `/api/tests/` | Auth | TBD | Pending |
| TEST-02 | Subject-based filtering | `/tests` | `/api/tests/` | Auth | TBD | Pending |
| TEST-03 | Test attempt start | `/tests` | `/api/tests/*/start/` | Auth | TBD | Pending |
| TEST-04 | Active test solving (exam) | `/tests/[id]/exam` | `/api/tests/*/` | Auth | TBD | Pending |
| TEST-05 | Test results/feedback | `/tests/[id]/feedback` | `/api/tests/*/feedback/` | Auth | TBD | Pending |
| TEST-06 | Test attempt detail | `/tests/[id]` | `/api/tests/*/` | Auth | TBD | Pending |
| TEST-07 | Test history | `/tests/history` | `/api/tests/history/` | Auth | TBD | Pending |
| TEST-08 | Mistakes notebook | `/tests/mistakes` | `/api/tests/mistakes/` | Auth | TBD | Pending |
| TEST-09 | Spaced revision | `/tests/revision` | `/api/tests/revision/` | Auth | TBD | Pending |
| TEST-10 | Mock exam registration | `/tests/mock/[id]` | `/api/mockevents/*/` | Auth/Paid | TBD | Pending |
| TEST-11 | Sprint challenge | `/sprint` | `/api/sprint/` | Auth | TBD | Pending |
| TEST-12 | DTM test entry | `/dtm-test` | — | Auth | TBD | Pending |
| TEST-13 | CEFR test entry | `/cefr` | — | Auth | TBD | Pending |
| TEST-14 | National certificate entry | `/milliy-sertifikat` | — | Auth | TBD | Pending |
| TEST-15 | Test review | `/review` | — | Auth | TBD | Pending |

### Study & Learning

| ID | Feature | Current Route | API | Access | New Location | Status |
|----|---------|---------------|-----|--------|--------------|--------|
| STU-01 | Focus room (Pomodoro timer) | `/study?tab=focus` | `/api/learning/study/start/`, `/api/learning/study/complete/` | Auth | TBD | Pending |
| STU-02 | Zen/fullscreen mode | `/study` | — | Auth | TBD | Pending |
| STU-03 | Ambient sound mixer (5 sounds) | `/study` | — | Auth | TBD | Pending |
| STU-04 | AI mission recommendations | `/study` | `/api/analytics/` | Auth | TBD | Pending |
| STU-05 | StudyOverview (subject cards + weak topics) | `/study` | `/api/analytics/` | Auth | TBD | Pending |
| STU-06 | 60s cheat sheets | `/study?tab=cheatsheets` | — | Auth | TBD | Pending |
| STU-07 | TopicCheatSheetView modal | `/study` | — | Auth | TBD | Pending |
| STU-08 | Smart flashcards (deck system) | `/flashcards` | `/api/learning/flashcards/` | Auth | TBD | Pending |
| STU-09 | Custom flashcard decks | `/flashcards` | — | Auth | TBD | Pending |
| STU-10 | Textbook library (PDFs) | `/library` | `/api/learning/library/` | Auth+Flag(`library`) | TBD | Pending |
| STU-11 | Premium book gating | `/library` | — | Premium | TBD | Pending |
| STU-12 | AI mentor chat (streaming) | `/mentor` | `/api/learning/mentor/chat/` | Auth | TBD | Pending |
| STU-13 | Timeline game | `/games/timeline` | — | Auth | TBD | Pending |
| STU-14 | Character game | `/games/character` | — | Auth | TBD | Pending |
| STU-15 | Map game | `/games/map` | — | Auth | TBD | Pending |
| STU-16 | Redirect `/learning` → `/study?tab=cheatsheets` | `/learning` | — | All | TBD | Pending |
| STU-17 | Study session XP rewards (server-calculated) | `/study` | `/api/learning/study/complete/` | Auth | TBD | Pending |
| STU-18 | Study nav: Darslar / Fokus xonasi / Flashcards / Takrorlash | `/study` | — | Auth | TBD | Pending |

### Community & Social

| ID | Feature | Current Route | API | Access | New Location | Status |
|----|---------|---------------|-----|--------|--------------|--------|
| SOC-01 | Community feed (5 post types) | `/feed` | `/api/learning/feed/` | Auth | TBD | Pending |
| SOC-02 | Post composer (text + image + stickers) | `/feed` | — | Auth | TBD | Pending |
| SOC-03 | FeedStoriesBar | `/feed` | — | Auth | TBD | Pending |
| SOC-04 | CommunityTabs (shared with reels) | `/feed`, `/reels` | — | Auth | TBD | Pending |
| SOC-05 | SOS question cards | `/feed` | — | Auth | TBD | Pending |
| SOC-06 | Certificate cards | `/feed` | — | Auth | TBD | Pending |
| SOC-07 | Targeted ad banners | `/feed` | — | Auth | TBD | Pending |
| SOC-08 | Auto-share modal | `/feed` | — | Auth | TBD | Pending |
| SOC-09 | Comments with nested replies | `/feed` | — | Auth | TBD | Pending |
| SOC-10 | Likes, sharing, bookmarks | `/feed`, `/reels` | — | Auth | TBD | Pending |
| SOC-11 | Report post dialog | `/feed` | — | Auth | TBD | Pending |
| SOC-12 | Image lightbox | `/feed` | — | Auth | TBD | Pending |
| SOC-13 | Reels (TikTok-style vertical swipe) | `/reels` | — | Auth+Flag(`reels`) | TBD | Pending |
| SOC-14 | Interactive quiz overlay on reels | `/reels` | — | Auth | TBD | Pending |
| SOC-15 | SmartB2BSuggestionCard | `/feed` | — | Auth | TBD | Pending |

### Arena & Competition

| ID | Feature | Current Route | API | Access | New Location | Status |
|----|---------|---------------|-----|--------|--------------|--------|
| ARE-01 | 1v1 PvP battles (AI + live) | `/battles` | WebSocket (MatchmakingConsumer) | Auth+Flag(`battles`) | TBD | Pending |
| ARE-02 | Live matchmaking with timeout | `/battles` | WebSocket | Auth | TBD | Pending |
| ARE-03 | Ghost battle arena | `/battles` | — | Auth | TBD | Pending |
| ARE-04 | Class battle with PIN | `/battles` | — | Auth | TBD | Pending |
| ARE-05 | Viral duel sharing (deep link token) | `/battles` | — | Auth | TBD | Pending |
| ARE-06 | ELO rating system | `/battles` | — | Auth | TBD | Pending |
| ARE-07 | Coin stakes on battles | `/battles` | — | Auth | TBD | Pending |
| ARE-08 | Online users list + challenges | `/battles` | WebSocket (LobbyConsumer) | Auth | TBD | Pending |
| ARE-09 | 3 battle tabs: 1v1, class, leaderboard | `/battles` | — | Auth | TBD | Pending |
| ARE-10 | Leaderboard XP rankings | `/leaderboard` | `/api/leaderboard/` | Auth+Flag(`leaderboard`) | TBD | Pending |
| ARE-11 | Cosmetic avatars on leaderboard | `/leaderboard` | — | Auth | TBD | Pending |
| ARE-12 | Region/school grouping | `/leaderboard` | — | Auth | TBD | Pending |

### Statistics & Analytics

| ID | Feature | Current Route | API | Access | New Location | Status |
|----|---------|---------------|-----|--------|--------------|--------|
| STAT-01 | Full analytics dashboard | `/progress` | `/api/analytics/` | Auth | TBD | Pending |
| STAT-02 | Subject mastery radar | `/progress` | `/api/analytics/` | Auth | TBD | Pending |
| STAT-03 | Topic-level mastery | `/progress` | `/api/analytics/` | Auth | TBD | Pending |
| STAT-04 | Learning predictions | `/progress` | `/api/analytics/predict/` | Auth | TBD | Pending |

### Profile & Account

| ID | Feature | Current Route | API | Access | New Location | Status |
|----|---------|---------------|-----|--------|--------------|--------|
| PRO-01 | Personal profile (name, avatar, stats) | `/profile` | `/api/profile/me/` | Auth | TBD | Pending |
| PRO-02 | XP, level, coins, streak display | `/profile` | — | Auth | TBD | Pending |
| PRO-03 | Badges (unlocked + locked + rarity) | `/profile` | — | Auth | TBD | Pending |
| PRO-04 | CosmeticAvatar with equipped items | `/profile` | — | Auth | TBD | Pending |
| PRO-05 | Recent test attempts list | `/profile` | — | Auth | TBD | Pending |
| PRO-06 | Recent battles list | `/profile` | — | Auth | TBD | Pending |
| PRO-07 | KnowledgeTree visualization | `/profile` | — | Auth | TBD | Pending |
| PRO-08 | StudentSpiderRadar (skill radar) | `/profile` | `/api/analytics/` | Auth | TBD | Pending |
| PRO-09 | KnowledgeMapCard | `/profile` | — | Auth | TBD | Pending |
| PRO-10 | GrowthCard + WeeklyFocus | `/profile` | — | Auth | TBD | Pending |
| PRO-11 | Referral system (code + telegram deep link + stats) | `/profile` | — | Auth | TBD | Pending |
| PRO-12 | AudioToggle setting | `/profile` | — | Auth | TBD | Pending |
| PRO-13 | ThemeToggle setting | `/profile` | — | Auth | TBD | Pending |
| PRO-14 | ScriptToggle setting | `/profile` | — | Auth | TBD | Pending |
| PRO-15 | DeleteAccount | `/profile` | — | Auth | TBD | Pending |
| PRO-16 | Premium status display (Crown/Lock) | `/profile` | — | Auth | TBD | Pending |
| PRO-17 | ELO rating display | `/profile` | — | Auth | TBD | Pending |
| PRO-18 | Logout | Sidebar | — | Auth | TBD | Pending |

### Premium & Payments

| ID | Feature | Current Route | API | Access | New Location | Status |
|----|---------|---------------|-----|--------|--------------|--------|
| PAY-01 | Plan comparison | `/premium` | `/api/premium/plans/` | All | TBD | Pending |
| PAY-02 | Plan checkout | `/premium/checkout/[id]` | — | Auth | TBD | Pending |
| PAY-03 | Payment status | `/premium/payment/[id]` | — | Auth | TBD | Pending |
| PAY-04 | Payment history | `/premium/payments` | — | Auth | TBD | Pending |

### Shop & Economy

| ID | Feature | Current Route | API | Access | New Location | Status |
|----|---------|---------------|-----|--------|--------------|--------|
| SHOP-01 | Coin shop browse (categories) | `/shop` | `/api/shop/` | Auth+Flag(`shop`) | TBD | Pending |
| SHOP-02 | Item purchase (coins) | `/shop` | `/api/shop/buy/{slug}/` | Auth | TBD | Pending |
| SHOP-03 | Equip/unequip cosmetics | `/shop` | `/api/shop/equip/{slug}/`, `/api/shop/unequip/{slug}/` | Auth | TBD | Pending |
| SHOP-04 | User inventory | `/shop/inventory` | — | Auth | TBD | Pending |
| SHOP-05 | Rarity system (common/rare/epic/legendary) | `/shop` | — | Auth | TBD | Pending |
| SHOP-06 | Smart initial tab selection | `/shop` | — | Auth | TBD | Pending |
| SHOP-07 | Coin balance sync after purchase | `/shop` | — | Auth | TBD | Pending |

### Other

| ID | Feature | Current Route | API | Access | New Location | Status |
|----|---------|---------------|-----|--------|--------------|--------|
| OTH-01 | Onboarding flow | `/onboarding` | — | New users | TBD | Pending |
| OTH-02 | FAQ | `/faq` | — | All | TBD | Pending |
| OTH-03 | Telegram channel gate | Global | `/api/auth/subscription/` | Telegram users | TBD | Pending |
| OTH-04 | Landing page | `/` | `/api/premium/public-plans/` | Public | TBD | Pending |
| OTH-05 | SEO subject pages | `/fanlar/[slug]` | — | Public | TBD | Pending |
| OTH-06 | SEO test pages | `/testlar/[slug]` | — | Public | TBD | Pending |
| OTH-07 | SEO topic pages | `/mavzular/[slug]` | — | Public | TBD | Pending |

---

---

## Feature Count Summary

| Section | Count |
|---------|-------|
| Navigation & Shell | 16 |
| Dashboard | 12 |
| Tests | 15 |
| Study & Learning | 18 |
| Community & Social | 15 |
| Arena & Competition | 12 |
| Statistics & Analytics | 4 |
| Profile & Account | 18 |
| Premium & Payments | 4 |
| Shop & Economy | 7 |
| Other | 7 |
| **Total** | **128** |

---

## API Endpoints Referenced

| Endpoint | Method | Features |
|----------|--------|----------|
| `/api/dashboard/home/` | GET | DASH-01 through DASH-10 |
| `/api/dashboard/diagnostic/start/` | POST | DASH-11 |
| `/api/dashboard/diagnostic/score/` | POST | DASH-11 |
| `/api/dashboard/notifications/` | GET | NAV-06 |
| `/api/analytics/` | GET | STAT-01..04, STU-04..05, PRO-08 |
| `/api/analytics/predicted-score/` | GET | STAT-04 |
| `/api/analytics/score-history/` | GET | STAT-04 |
| `/api/tests/` | GET | TEST-01..03 |
| `/api/tests/*/start/` | POST | TEST-03 |
| `/api/tests/*/feedback/` | GET | TEST-05 |
| `/api/tests/history/` | GET | TEST-07 |
| `/api/tests/mistakes/` | GET | TEST-08 |
| `/api/tests/revision/` | GET | TEST-09 |
| `/api/mockevents/*/` | GET | TEST-10 |
| `/api/v1/sprint/subjects/` | GET | TEST-11 |
| `/api/v1/sprint/questions/` | GET | TEST-11 |
| `/api/learning/study/start/` | POST | STU-01 |
| `/api/learning/study/complete/` | POST | STU-01, STU-17 |
| `/api/learning/flashcards/` | GET | STU-08 |
| `/api/learning/library/` | GET | STU-10 |
| `/api/learning/mentor/chat/` | POST | STU-12 |
| `/api/learning/feed/` | GET | SOC-01 |
| `/api/premium/plans/` | GET | PAY-01 |
| `/api/shop/` | GET | SHOP-01 |
| `/api/shop/{action}/{slug}/` | POST | SHOP-02..03 |
| `/api/profile/me/` | GET | PRO-01 |
| `/api/leaderboard/` | GET | ARE-10 |
| `/api/panel/features/public/` | GET | Feature flags (all) |
| `/api/panel/stop-impersonation/` | POST | NAV-15 |
| WebSocket (MatchmakingConsumer) | WS | ARE-01..02 |
| WebSocket (LobbyConsumer) | WS | ARE-08 |

---

## Deep Links & URL Parameters (Must Preserve)

| Route | Parameter | Purpose |
|-------|-----------|---------|
| `/dashboard` | `?buddy=X` | Open buddy streak |
| `/dashboard` | `?open_buddy=1` | Open buddy modal |
| `/dashboard` | `?open_chest=1` | Open daily chest |
| `/dashboard` | `?notifications=1` | Open notifications |
| `/study` | `?tab=cheatsheets\|games\|library\|focus` | Select study tab |
| `/study` | `?topic_id=N` | Open cheat sheet for topic |
| `/sprint` | `?autostart=1` | Auto-start sprint |
| `/sprint` | `?subject=X&count=N` | Pre-configure sprint |
| `/sprint` | `?topic_id=N&topic_title=X` | Topic-focused sprint |
| `/sprint` | `?tab=X&from=X` | Tab selection, origin tracking |
| `/learning` | `?topic_id=N` | Topic cheat sheet (redirects to /study) |
| `/tests` | (search params) | Subject filter, search query |

---

## Parity Rules

1. Every feature ID must have a "New Location" before implementation begins
2. No feature moves without verifying API dependency preservation
3. Deep links and query parameters must remain functional
4. Access control must match current behavior exactly
5. Status transitions: Pending → Planned → Implemented → Verified
6. 128 features total — zero allowed to be dropped during redesign
7. Feature flags must continue to work for all gated features
8. WebSocket connections (battles) must be preserved exactly
9. Premium/payment flows must not be interrupted
10. Redirect stubs (`/analytics` → `/progress`, `/learning` → `/study`) must continue working or be replaced with equivalent redirects
