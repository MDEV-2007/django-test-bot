# Student UX Redesign — Work State

**Date:** 2026-12-08
**Branch:** `fix/full-product-audit-2026-12-07`
**Baseline commit:** `7d91394` (main)

---

## Phase 1 — Read-Only Audit

| Task | Status | Evidence |
|------|--------|----------|
| GitHub/repo inspection | Done | main @ 7d91394, clean working tree |
| Route discovery | Done | 38 student routes, 120+ total |
| Navigation audit | Done | 8 sections, 6 mobile tabs, 7 sidebar items |
| Design system audit | Done | 2 CSS files (2,681 lines), 4 fonts, 24 UI primitives |
| Transliteration audit | Done | Latin↔Cyrillic only, no new alphabet |
| Access control audit | Done | is_premium, is_unlocked, featureKey, ComingSoonFeature, SubscriptionGate |
| Page-level feature inventory | Done | 90+ features in STUDENT_FEATURE_PARITY.md, Section 12 in audit |
| Responsive audit | Done | No tablet breakpoint, 6 cramped tabs |

### Deliverables

- `docs/audits/STUDENT_EXPERIENCE_AUDIT.md` — Complete (12 sections, page-level inventory)
- `docs/audits/STUDENT_FEATURE_PARITY.md` — Complete (90+ features, 11 categories)

### Key findings

1. 6 mobile tabs — must reduce to 4
2. Two parallel design token systems (globals.css vs pastel-theme.css)
3. No new Uzbek alphabet support
4. Each page renders its own shell (no shared layout segment)
5. Study tools fragmented across 9 routes
6. 6+ test entry points

### Files changed
- `docs/audits/STUDENT_EXPERIENCE_AUDIT.md` (new)
- `docs/audits/STUDENT_FEATURE_PARITY.md` (new)
- `docs/audits/STUDENT_UX_WORK_STATE.md` (new)

### Tests executed
- None (read-only phase)

---

## Phase 2 — UX Architecture Proposal

| Task | Status | Evidence |
|------|--------|----------|
| Four-tab mobile navigation | Done | STUDENT_UX_ARCHITECTURE.md §2 |
| Desktop sidebar proposal | Done | STUDENT_UX_ARCHITECTURE.md §3 |
| Tablet navigation proposal | Done | STUDENT_UX_ARCHITECTURE.md §4 |
| Information architecture | Done | STUDENT_UX_ARCHITECTURE.md §5 |
| Feature placement matrix | Done | STUDENT_UX_ARCHITECTURE.md §6 (90+ features mapped) |
| Design system consolidation | Done | STUDENT_UX_ARCHITECTURE.md §8 |
| Unified shell architecture | Done | STUDENT_UX_ARCHITECTURE.md §7 |
| Uzbek alphabet migration plan | Done | UZBEK_ALPHABET_MIGRATION.md (10 sections) |

### Deliverables

- `docs/audits/STUDENT_UX_ARCHITECTURE.md` — Complete (15 sections)
- `docs/audits/UZBEK_ALPHABET_MIGRATION.md` — Complete (10 sections)

### Key decisions

1. Four-tab mobile: Bosh sahifa / O'rganish / Hamjamiyat / Profil
2. Two new hub pages: `/learn` and `/community` (thin routing + existing components)
3. Unified shell via Next.js route groups: `(student)/layout.tsx`
4. Adopt pastel tokens as primary, delete `pastel-theme.css`
5. Remove Space Grotesk font (save ~50-100KB)
6. New Uzbek: convert source text to new alphabet, two-way toggle (Öz/Ўз)
7. 14 old routes redirect to new hubs via Next.js middleware
8. Tablet breakpoint at 768px with icons-only sidebar + bottom bar

### Files changed
- `docs/audits/STUDENT_UX_ARCHITECTURE.md` (new)
- `docs/audits/UZBEK_ALPHABET_MIGRATION.md` (new)
- `docs/audits/STUDENT_UX_WORK_STATE.md` (updated)

### Next step
- Phase 2 review and approval
- Then Phase 3: implementation begins with unified shell + 4-tab navigation
