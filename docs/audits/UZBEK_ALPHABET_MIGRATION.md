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

## 11. IMPLEMENTATION STATUS (2026-12-09)

Qaror: maxsus IlmIldizi standarti (rasmiy Lotin emas). Alifbo: A a, B b, Ç ç, D d, E e, F f, G g, Ğ ğ, H h, I i, J j, K k, L l, M m, N n, O o, Ö ö, P p, Q q, R r, S s, Ş ş, T t, U u, V v, X x, Y y, Z z, ʼ.

- Engine: `src/lib/ilm-alphabet.ts` (`ilmAlphabetConvert`). Faqat taqdim qatlami; ma'lumotlar bazasi va manba matn o'zgarmaydi.
- Himoya: URL, e-pochta, @username, qisqartmalar (XP, DTM), IlmIldizi brendi, CamelCase, inglizcha ildizlar (dashboard, flashcard, push, cache, chat, ...).
- Tests: `node --test tests/unit/ilm-alphabet.test.mjs` (9 test, o'tdi).
- Rollout: `NEXT_PUBLIC_ILM_ALPHABET_ROLLOUT` = off (default) | admin | 10 | 50 | 100 (build vaqtida). Bucket: FNV-1a(user.id) % 100. Rollback: "off" ga qaytarib qayta build/deploy.
- Ismlar himoyasi: dashboard greeting (PastelSections, MagneticLoopCard) `data-no-translit` bilan; DOM sync ularni o'tkazib yuboradi.
- Sirtlar: `data-alphabet-surface="ilm"` — hozir landing (`app/page.tsx`) va talaba dashboard (`(student)/dashboard/page.tsx` main). Boshqa sahifalar o'zgarmaydi.
- Sinxronizatsiya: `src/components/IlmAlphabetSync.tsx` (root layoutda). Faqat Lotin rejimida ishlaydi; Kirill rejimi `ScriptDomSync` orqali o'zgarmagan.
- Tekshirildi: flag yoqilgan — dashboard va landing to'g'ri; flag o'chiq — eski Lotin; Kirill rejimi — yangi harf yo'q.

Qolgan (alohida tasdiq kerak): Phase 4b (boshqa sahifalar va komponentlar matnini manbada konvertatsiya qilish — ma'lumotlar bazasiga tegmasdan), 4c (admin-only -> 10% -> 50% -> 100% bosqichli rollout), ScriptToggle yorlig'i ("Yangi lotin"), 4d (eski funksiyalarni o'chirish). Ma'lum xavf: `mishap`-kabi noma'lum inglizcha so'zlar ro'yxatga qo'shilmaguncha konvertatsiya bo'ladi.

- Final review: ScriptToggle yorlig'i "Yangi lotin" (rollout yoqilganda). Ism himoyasi dashboardda tekshirildi. 4b, 4c (rollout yoqish), 4d bajarilmagan.
