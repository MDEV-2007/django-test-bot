# IlmIldizi — New Uzbek Alphabet Migration Plan

**Date:** 2026-12-08
**Branch:** `fix/full-product-audit-2026-12-07`
**Prerequisite:** Phase 1 audit (transliteration section §5)

---

## 1. CONTEXT

Uzbekistan is transitioning to a new Latin alphabet that replaces digraphs and apostrophe-based letters with dedicated Unicode characters shared with Turkish.

| Old Form | New Form | Unicode | Name |
|----------|----------|---------|------|
| `sh` | `ş` | U+015E / U+015F | S with cedilla |
| `ch` | `ç` | U+00C7 / U+00E7 | C with cedilla |
| `gʻ` / `g'` | `ğ` | U+011E / U+011F | G with breve |
| `oʻ` / `o'` | `ö` | U+00D6 / U+00F6 | O with diaeresis |
| tutuq belgisi (`ʼ`) | `ʼ` | U+02BC | Modifier letter apostrophe |

The IlmIldizi platform currently supports:
- **Latin (current standard):** sh, ch, oʻ, gʻ — source text throughout UI
- **Cyrillic:** automatic transliteration via `latinToCyrillic()`
- **New Uzbek:** NOT SUPPORTED (audit finding I5)

---

## 2. ARCHITECTURE DECISION

### Option A: Three-Script Toggle (Latin / Cyrillic / Yangi)
### Option B: Convert Source Text to New Alphabet, Keep Two-Way Toggle ✅

**Chosen: Option B.**

**Rationale:**
- New alphabet IS the future standard. Source text should use it.
- Two-way toggle (New Uzbek ↔ Cyrillic) is simpler than three-way.
- Current Latin (sh/ch/oʻ) becomes a legacy compatibility layer.
- Reduces long-term maintenance: one source format, one conversion direction.

**Migration path:**
1. Add `newUzbekToCyrillic()` and `cyrillicToNewUzbek()` functions
2. Add `oldLatinToNewUzbek()` conversion for source text migration
3. Convert all hardcoded UI strings from old Latin to new Uzbek
4. Update `ScriptDomSync` to handle new alphabet as source
5. Toggle becomes: **Yangi lotin** ↔ **Кирилл**
6. Keep `oldLatinToNewUzbek()` as fallback for backend strings not yet converted

---

## 3. FONT VERIFICATION

All 4 current fonts need verification for new Uzbek characters.

### 3.1 Characters to Verify

```
Uppercase: Ç Ğ Ö Ş
Lowercase: ç ğ ö ş
Apostrophe: ʼ (U+02BC)
```

### 3.2 Font Support Matrix

| Font | Ç/ç | Ğ/ğ | Ö/ö | Ş/ş | ʼ (U+02BC) | Source |
|------|-----|-----|-----|-----|------------|--------|
| Plus Jakarta Sans | ✅ | ✅ | ✅ | ✅ | Verify | Latin Extended subset |
| Bricolage Grotesque | ✅ | ✅ | ✅ | ✅ | Verify | Supports Turkish |
| Geist Mono | ✅ | ✅ | ✅ | ✅ | Verify | Full Latin Extended |
| Space Grotesk | ✅ | ✅ | ✅ | ✅ | Verify | Turkish subset |

**Note:** Ç, Ğ, Ö, Ş are shared with Turkish — all major Google Fonts include them in `latin-ext` subset. The risk is `ʼ` (U+02BC modifier letter apostrophe), which is in the "General Punctuation" range and may not be in all fonts. Fallback: use `'` (U+2019 right single quotation mark) which is universally supported and visually similar.

### 3.3 Verification Steps

1. Create test HTML page with all new characters in each font
2. Render at body text (16px) and heading (24px, 32px) sizes
3. Check for missing glyphs (tofu boxes)
4. Check kerning between new characters and common neighbors
5. Verify `ʼ` renders correctly inline (not as standalone)

---

## 4. TRANSLITERATION ENGINE CHANGES

### 4.1 Current Architecture

```
lib/transliterate.ts
├── latinToCyrillic(text)      Old Latin → Cyrillic
├── cyrillicToLatin(text)      Cyrillic → Old Latin
├── useTransliterate()         React hook returning t()
└── Zustand store              Script preference (localStorage)

components/ScriptDomSync.tsx   MutationObserver DOM transliteration
components/ScriptToggle.tsx    Oʻz/Ўз toggle button
```

### 4.2 New Architecture

```
lib/transliterate.ts
├── oldLatinToNewUzbek(text)   Old Latin → New Uzbek (source migration)
├── newUzbekToCyrillic(text)   New Uzbek → Cyrillic
├── cyrillicToNewUzbek(text)   Cyrillic → New Uzbek
├── useTransliterate()         React hook (unchanged API)
└── Zustand store              Script: 'latin' | 'cyrillic' (keep two values)

components/ScriptDomSync.tsx   Updated for new alphabet source
components/ScriptToggle.tsx    Updated labels: Oʻz/Ўз → Öz/Ўз
```

### 4.3 Conversion Functions

#### `oldLatinToNewUzbek(text: string): string`

One-time migration function. Converts old Latin source text to new alphabet.

```
Mapping (order matters — longest match first):
  "Sh" → "Ş"    "sh" → "ş"    "SH" → "Ş" (all-caps context)
  "Ch" → "Ç"    "ch" → "ç"    "CH" → "Ç"
  "O'" → "Ö"    "o'" → "ö"    "Oʻ" → "Ö"    "oʻ" → "ö"
  "G'" → "Ğ"    "g'" → "ğ"    "Gʻ" → "Ğ"    "gʻ" → "ğ"
  "ʼ"  → "ʼ"    (tutuq belgisi — same character, U+02BC)
```

**Edge cases:**
- "Shokolad" → "Şokolad" (Sh at word start)
- "mishap" → NOT "mişap" — this is English; protected by `data-no-translit`
- "O'ZBEKISTON" → "ÖZBEKISTON" (all-caps O')
- Proper nouns with English "sh": must be tagged `data-no-translit`

#### `newUzbekToCyrillic(text: string): string`

Primary runtime conversion. New Uzbek → Cyrillic.

```
Mapping:
  "Ş" → "Ш"    "ş" → "ш"
  "Ç" → "Ч"    "ç" → "ч"
  "Ö" → "Ў"    "ö" → "ў"    (Note: Oʻ maps to Ў in Cyrillic)
  "Ğ" → "Ғ"    "ğ" → "ғ"
  "ʼ" → "ъ"    (hard sign)

  Remaining: same mapping as current latinToCyrillic for
  single characters (A→А, B→Б, etc.) plus:
  "Yo" → "Ё"   "yo" → "ё"
  "Yu" → "Ю"   "yu" → "ю"
  "Ya" → "Я"   "ya" → "я"
  "Ye" → "Е" (word-initial) / "е" (elsewhere)
  "E"  → contextual (word-start: "Э", after vowel: "э", else: "е")
```

This function is simpler than `latinToCyrillic` because digraphs `sh/ch` no longer exist — `ş/ç` are single characters with direct Cyrillic mappings.

#### `cyrillicToNewUzbek(text: string): string`

Reverse for restoration when switching back to Latin mode.

```
Mapping:
  "Ш" → "Ş"    "ш" → "ş"
  "Ч" → "Ç"    "ч" → "ç"
  "Ў" → "Ö"    "ў" → "ö"
  "Ғ" → "Ğ"    "ғ" → "ğ"
  "ъ" → "ʼ"
  (remaining same as current cyrillicToLatin but with new chars)
```

### 4.4 ScriptDomSync Changes

Minimal changes needed:

1. Source text is now New Uzbek (after migration)
2. When script = 'cyrillic': apply `newUzbekToCyrillic()` instead of `latinToCyrillic()`
3. When script = 'latin': no-op (source text already in New Uzbek)
4. Restoration WeakMap: works same way (stores original New Uzbek text)

**Protected patterns update:**
- Keep all existing: @usernames, URLs, emails, abbreviations
- Add: brand name "IlmIldizi" (mixed case, specific rendering)

### 4.5 ScriptToggle Changes

Current: `Oʻz` / `Ўз`
New: `Öz` / `Ўз`

The toggle button label updates to use new alphabet character.

---

## 5. SOURCE TEXT MIGRATION

### 5.1 Scope

All hardcoded Uzbek text in frontend source files needs conversion from old Latin to new Uzbek.

**Files with Uzbek text (from audit §5.3):**

| Location | Type | Estimated strings |
|----------|------|-------------------|
| `ModernTopbar.tsx` PAGE_TITLES | Navigation labels | ~17 |
| `student-nav.ts` labels | Section names | 8 |
| Each page component | UI text, headings, descriptions | ~200+ |
| `lib/faq-data.ts` | FAQ questions and answers | ~30 |
| `page.tsx` (landing) | Marketing copy | ~50 |
| SEO metadata in layouts | Page titles, descriptions | ~20 |
| Error messages | Validation, empty states | ~40 |
| Toast messages | Success/error feedback | ~20 |

**Estimated total: 400+ unique strings.**

### 5.2 Migration Strategy

**Semi-automated approach:**

1. **Script:** Write `oldLatinToNewUzbek()` function
2. **Identify:** Grep all `.tsx`, `.ts` files for Uzbek text patterns:
   - Strings containing `sh`, `ch`, `oʻ`, `gʻ`, `o'`, `g'` in Uzbek words
   - String literals inside JSX elements
   - Object values in constant definitions
3. **Convert:** Run `oldLatinToNewUzbek()` on each identified string
4. **Review:** Manual review for false positives (English words with "sh", "ch")
5. **Commit:** One commit per file group for reviewability

### 5.3 False Positive Handling

Words NOT to convert (English/technical):
- "dashboard" — has "sh" but is English
- "flashcard" — has "sh"
- "push", "cache", "fetch" — technical terms
- Component names, CSS classes, variable names
- URL paths and slugs

**Rule:** Only convert strings that are inside JSX text nodes, object literal values used as labels/titles, and template literal strings meant for user display. Never convert code identifiers, imports, CSS, or URLs.

### 5.4 Backend Text

Backend returns Uzbek text in some API responses (test titles, subject names, etc.). These originate from database content created by teachers/admins.

**Approach:** Backend text stays in whatever script it was entered. The `ScriptDomSync` MutationObserver handles conversion at the DOM level, same as today. No backend migration needed for user-generated content.

For system-generated strings in backend (error messages, etc.): separate migration ticket, lower priority. Frontend `ScriptDomSync` covers these at display time.

---

## 6. TESTING PLAN

### 6.1 Unit Tests

| Test | Input | Expected Output |
|------|-------|-----------------|
| `oldLatinToNewUzbek("Salom, O'zbekiston!")` | Old Latin | `"Salom, Özbekiston!"` |
| `oldLatinToNewUzbek("Shaxsiy ma'lumotlar")` | sh + tutuq | `"Şaxsiy maʼlumotlar"` |
| `oldLatinToNewUzbek("Chempion")` | ch at start | `"Çempion"` |
| `oldLatinToNewUzbek("G'alaba")` | g' at start | `"Ğalaba"` |
| `newUzbekToCyrillic("Şaxsiy maʼlumotlar")` | New Uzbek | `"Шахсий маълумотлар"` |
| `newUzbekToCyrillic("Çempion")` | ç | `"Чемпион"` |
| `cyrillicToNewUzbek("Шахсий")` | Cyrillic | `"Şaxsiy"` |
| Roundtrip: new → cyrillic → new | Any text | Matches original |

### 6.2 Visual Tests

1. All 4 fonts render Ç, ç, Ğ, ğ, Ö, ö, Ş, ş, ʼ correctly
2. Navigation labels fit in sidebar and tab bar with new characters
3. Card titles don't overflow with wider characters
4. Mobile tab labels remain legible
5. Search works with new alphabet input

### 6.3 Integration Tests

1. Script toggle switches between New Uzbek and Cyrillic
2. ScriptDomSync converts dynamic API content
3. Protected patterns (URLs, abbreviations) not converted
4. `data-no-translit` elements skipped
5. localStorage persistence works (`ilm_uzbek_script`)
6. Cross-tab sync works

---

## 7. ROLLOUT STRATEGY

### Phase 4a: Engine (No Visible Change)

1. Add `oldLatinToNewUzbek()`, `newUzbekToCyrillic()`, `cyrillicToNewUzbek()` to `transliterate.ts`
2. Unit test all conversion functions
3. No UI changes yet — old Latin source text still used

### Phase 4b: Source Text Migration

1. Convert hardcoded strings in source files (semi-automated)
2. Manual review for false positives
3. Update `ScriptDomSync` to use `newUzbekToCyrillic()`
4. Update `ScriptToggle` label
5. Visual regression test all pages

### Phase 4c: Feature Flag

1. Add `new_uzbek_alphabet` feature flag
2. When enabled: new alphabet source + new toggle
3. When disabled: old Latin source + old toggle (backward compatibility)
4. Gradual rollout: admin-only → 10% → 50% → 100%

### Phase 4d: Cleanup

1. Remove old `latinToCyrillic()` and `cyrillicToLatin()` functions
2. Remove feature flag (always new alphabet)
3. Update documentation

---

## 8. TIMELINE

| Week | Task | Deliverable |
|------|------|-------------|
| Week 2 | Font verification, conversion functions, unit tests | `transliterate.ts` updated |
| Week 2 | Source text migration script | Automated converter tool |
| Week 3 | Convert all source files, manual review | All `.tsx/.ts` files updated |
| Week 3 | Update ScriptDomSync + ScriptToggle | Toggle working with new alphabet |
| Week 3 | Integration testing | Test report |

---

## 9. RISKS

| Risk | Impact | Mitigation |
|------|--------|------------|
| Font missing ʼ (U+02BC) | Broken apostrophe display | Fallback to U+2019, test early |
| False positive conversion | English words mangled | Manual review, protected pattern list |
| Backend text mixed scripts | Inconsistent display | ScriptDomSync handles at DOM level |
| Users confused by new alphabet | Usability | Feature flag for gradual rollout |
| Keyboard input missing Ö/Ş/Ç/Ğ | Can't type in search | Accept both old and new input, map old to new |

---

## 10. ACCEPTANCE CRITERIA

- [ ] All 3 conversion functions pass unit tests
- [ ] Roundtrip conversion (new → cyrillic → new) is lossless
- [ ] All 4 fonts render new characters at all sizes
- [ ] All hardcoded source strings converted to new alphabet
- [ ] ScriptToggle switches between Öz and Ўз
- [ ] ScriptDomSync converts dynamic content to Cyrillic
- [ ] Protected patterns (URLs, abbreviations, brands) not converted
- [ ] No English words accidentally converted
- [ ] Feature flag controls rollout
- [ ] All existing transliteration tests still pass


---

## 11. IMPLEMENTATION STATUS (2026-12-10)

Context: commit b1ffde6 reverted PR #70, which also removed the alphabet layer. Only the alphabet layer was restored from 7030858 and extended; the student hubs redesign stays reverted.

Standard (IlmIldizi house standard, not the official Uzbek Latin): A B Ç D E F G Ğ H I J K L M N O Ö P Q R S Ş T U V X Y Z ʼ.
Conversions: sh→ş, ch→ç, o'/oʻ/o‘/o`/o’→ö, g'/gʻ/g‘/g`/g’→ğ, any other apostrophe between letters→ʼ. Case is preserved (Sh→Ş, SH→Ş). Conversion is idempotent.

### What is done
- Engine `frontend/src/lib/ilm-alphabet.ts`: `ilmAlphabetConvert(text, { keep })`, rollout helpers, `isIlmPath`, and the DOM layer (`createIlmDomSession`, `isExcluded`). Presentation only: source text, API, DB and URLs are unchanged.
- Sync `frontend/src/components/IlmAlphabetSync.tsx`, mounted in the root layout after `ScriptDomSync`. It works on every route except `/panel`, `/teacher`, `/ads-manager` and `/design-system` (landing, auth, onboarding and all student routes). It handles text nodes plus the `placeholder`, `title` and `aria-label` attributes.
- It starts after `load` plus idle time, so it never touches DOM that React has not hydrated yet (this fixed a hydration mismatch in the root layout). One MutationObserver runs, and only while the mode is active. A node it already converted is skipped, and everything is restored when the flag, mode or route turns it off.
- Protection: URLs, emails, `@username`, `/api/…/` paths (two or more slashes), the IlmIldizi brand, acronyms (DTM, CEFR, XP; an all-caps word with SH/CH such as SHAHAR is converted), CamelCase, words with letters Uzbek Latin does not use (w, c without h, sch, ck), and a list of English roots (school, challenge, teacher, mishap, technology, …). Text in code, pre, kbd, input, textarea and contenteditable is skipped.
- Names: the current user's first name, last name and username are kept anywhere on the page (`keep` set). Other people's names and user-generated text carry `data-no-translit`: feed authors, stories, SOS question author and body, leaderboard, arena and battles opponents, buddy streak, viral duel, landing weekly leaderboard and reviews, test and mock authors, library book authors, reels author, public profile, Sidebar, Topbar, ProfileRail, loop arena, and the impersonation banner.
- ScriptToggle: when the alphabet is enabled for this user, the label reads "Yangi lotin", the button shows "Öz", and the aria-label and tooltip read "Yangi lotin yozuviga o'tish". Cyrillic mode works as before, and the two modes never run at the same time.
- Tests: `cd frontend && node --test tests/unit/ilm-alphabet.test.mjs` (16 tests, all passing).

### Rollout and rollback
- `NEXT_PUBLIC_ILM_ALPHABET_ROLLOUT` = `off` (default) | `admin` | `10` | `50` | `100`. It is read at build time.
- `admin`: superadmins only. `10`/`50`: FNV-1a(user.id) % 100 < N. Stages nest (a user in 10% stays in at 50%), superadmins always see it, and guests see it only at `100`.
- Rollback: set the variable back to `off` and rebuild the frontend. No data migration is involved.
- Production is still `off`. Moving to 100% needs the owner's explicit approval.

### Known limits
- An English word missing from the root list can still be converted (heuristic).
- A person's name rendered somewhere without `data-no-translit` (and not the current user's) is converted, for example "Shohruh" becomes "Şohruh".
- `document.title` (the browser tab) is not converted.
- Old-alphabet fallback strings inside name elements (such as `"O'quvchi"`) stay in the old alphabet.
