/* IlmIldizi yozuv standarti (taqdim qatlami).

   Bu RASMIY o'zbek lotin alifbosi EMAS — IlmIldizi mahsuloti uchun tanlangan maxsus standart.
   Manba matn (kod, API va ma'lumotlar bazasi) o'zgarmaydi: konvertatsiya faqat ko'rsatishda
   bajariladi. Bu fayl React'ga bog'liq emas; DOM yordamchilari faqat chaqirilganda DOM'ga tegadi.

   Eski lotin  -> IlmIldizi:  sh -> ş,  ch -> ç,  o' -> ö,  g' -> ğ,  qolgan tutuq belgisi -> ʼ
   Konvertatsiya idempotent: natijani qayta o'girish uni o'zgartirmaydi.
*/

/* ───────────────────────── Rollout ───────────────────────── */

/* Bosqichlar: off -> admin -> 10 -> 50 -> 100. Default: off.
   Build vaqtida `NEXT_PUBLIC_ILM_ALPHABET_ROLLOUT` orqali boshqariladi.
   Rollback: o'zgaruvchini "off" ga qaytarib qayta build/deploy qilish. */
export type IlmRollout = 'off' | 'admin' | '10' | '50' | '100';
const STAGES: readonly IlmRollout[] = ['off', 'admin', '10', '50', '100'];

export function parseRollout(raw: string | undefined): IlmRollout {
  const v = (raw ?? '').trim().toLowerCase();
  return (STAGES as readonly string[]).includes(v) ? (v as IlmRollout) : 'off';
}

/** Barqaror bucket (0-99): bir foydalanuvchi har doim bir xil guruhda qoladi (FNV-1a). */
export function userBucket(userId: number | string): number {
  const str = String(userId);
  let h = 0x811c9dc5;
  for (let i = 0; i < str.length; i++) {
    h ^= str.charCodeAt(i);
    h = Math.imul(h, 0x01000193) >>> 0;
  }
  return h % 100;
}

/** Bosqichlar ichma-ich: 10% guruhidagi foydalanuvchi 50% va 100% da ham qoladi. Admin har doim ko'radi. */
export function isAlphabetEnabled(
  rollout: IlmRollout,
  user: { id: number | string; isAdmin: boolean } | null | undefined,
): boolean {
  if (rollout === 'off') return false;
  if (rollout === '100') return true;
  if (!user) return false;
  if (user.isAdmin) return true;
  if (rollout === 'admin') return false;
  return userBucket(user.id) < Number(rollout);
}

export const ILM_ALPHABET_ROLLOUT: IlmRollout = parseRollout(process.env.NEXT_PUBLIC_ILM_ALPHABET_ROLLOUT);

/** Yangi yozuv faqat talaba va ommaviy sahifalarda; admin, o'qituvchi va reklama kabinetiga tegilmaydi. */
const EXCLUDED_PATHS = ['/panel', '/teacher', '/ads-manager', '/design-system'];
export function isIlmPath(pathname: string | null | undefined): boolean {
  const p = pathname || '/';
  return !EXCLUDED_PATHS.some((x) => p === x || p.startsWith(`${x}/`));
}

/* ───────────────────────── Konvertatsiya ───────────────────────── */

/* Inglizcha/texnik so'zlar: ichida sh/ch/o'/g' bo'lsa ham o'zgarmaydi (kichik harfda solishtiriladi).
   5+ harfli ildiz so'z ichida qidiriladi (Flashcardlar), qisqalari faqat to'liq so'zga mos keladi
   (aks holda "chat" ildizi o'zbekcha so'zlarni ham tutib qolardi). */
const PROTECTED_ROOTS = [
  // texnik
  'dashboard', 'flashcard', 'check', 'chat', 'chart', 'cache', 'fetch', 'push', 'shell', 'shift',
  'chrome', 'touch', 'bash', 'hash', 'python', 'github', 'javascript', 'typescript', 'html', 'json',
  'tech', 'techn', 'refresh', 'splash', 'crash', 'flash', 'publish', 'english', 'fresh', 'finish', 'mishap',
  // tez-tez uchraydigan inglizcha so'zlar
  'school', 'challenge', 'change', 'chance', 'choice', 'chapter', 'teacher', 'reach', 'search',
  'speech', 'coach', 'match', 'each', 'much', 'such', 'rich', 'french', 'march', 'lunch',
  'share', 'show', 'shop', 'short', 'should', 'she', 'cash', 'rush', 'brush', 'shoes', 'shirt',
  'sharp', 'shape', 'chain', 'cheap', 'cheat', 'chess', 'chill', 'chip', 'chief', 'child',
  'chicken', 'cherry', 'chocolate', 'machine', 'kitchen', 'research', 'approach', 'achieve',
  'leadership', 'friendship', 'workshop', 'benchmark',
];
const LONG_ROOTS = PROTECTED_ROOTS.filter((r) => r.length >= 5);
const SHORT_ROOTS = new Set(PROTECTED_ROOTS.filter((r) => r.length < 5));

const APOS = "'ʻʼ’‘`";
// Ajratib olinadigan tokenlar: URL, e-pochta, @username, /api/yo'l/ (kamida ikki /), brend nomi, qisqartma (DTM, CEFR, XP).
// Qisqartmada SH/CH bo'lsa (SHAHAR) — bu o'zbekcha katta harfli so'z, konvertatsiya qilinadi.
const PROTECTED_SPANS =
  /(https?:\/\/\S+|www\.\S+|[\w.+-]+@[\w-]+\.[\w.]+|@[\w.]+|(?<![\w/])\/[\w\-.]+\/[\w\-./?=&%#]*|\bIlm\s?Ildizi\b|(?<![A-Za-z'ʻʼ’‘`])(?![A-Z]*(?:SH|CH))[A-Z]{2,6}(?![A-Za-z'ʻʼ’‘`]))/g;
// So'z: lotin harflari, ichida tutuq belgisi bo'lishi mumkin. ş/ç/ö/ğ bu sinfda yo'q — idempotentlik shundan.
const WORD = new RegExp(`[A-Za-z]+(?:[${APOS}][A-Za-z]+)*`, 'g');
const APOSTROPHE_AFTER_O_G = new RegExp(`([OoGg])[${APOS}]`, 'g');
const APOSTROPHE_BETWEEN = new RegExp(`([A-Za-z])[${APOS}]([A-Za-z])`, 'g');

function isAllUpper(word: string): boolean {
  return word === word.toUpperCase() && word !== word.toLowerCase();
}

/** CamelCase yoki aralash (IlmIldizi, iPhone, ChatGPT) — texnik nom hisoblanadi. */
function isMixedCase(word: string): boolean {
  return /[a-z][A-Z]/.test(word);
}

/** O'zbek lotinida yo'q harf birikmalari: w, ch'siz c (class, cefr), sch, ck — inglizcha/xorijiy so'z. */
function looksForeign(lower: string): boolean {
  return /w|c(?!h)|sch|ck|th\b|^th/.test(lower);
}

export type ConvertOptions = {
  /** Qo'shimcha himoyalangan so'zlar (kichik harfda): masalan, joriy foydalanuvchi ismi. */
  keep?: ReadonlySet<string>;
};

function convertWord(word: string, keep?: ReadonlySet<string>): string {
  if (word.length < 2 || isMixedCase(word)) return word;
  const lower = word.toLowerCase();
  if (keep?.has(lower)) return word;
  if (SHORT_ROOTS.has(lower) || LONG_ROOTS.some((root) => lower.includes(root))) return word;
  if (looksForeign(lower)) return word;

  const upper = isAllUpper(word);
  const caseOf = (m: string, up: string, low: string) => (upper || m[0] === m[0].toUpperCase() ? up : low);
  return word
    .replace(APOSTROPHE_AFTER_O_G, (_m, letter: string) => {
      const isUp = letter === letter.toUpperCase();
      if (letter.toLowerCase() === 'o') return isUp ? 'Ö' : 'ö';
      return isUp ? 'Ğ' : 'ğ';
    })
    .replace(/sh/gi, (m) => caseOf(m, 'Ş', 'ş'))
    .replace(/ch/gi, (m) => caseOf(m, 'Ç', 'ç'))
    .replace(APOSTROPHE_BETWEEN, '$1ʼ$2');
}

function convertSegment(segment: string, keep?: ReadonlySet<string>): string {
  return segment.replace(WORD, (word) => convertWord(word, keep));
}

/** Matnni IlmIldizi yozuviga o'giradi. Himoyalangan qismlar (URL, @user, qisqartma, inglizcha so'z) saqlanadi. */
export function ilmAlphabetConvert(text: string, opts: ConvertOptions = {}): string {
  if (!text || !/[A-Za-z]/.test(text)) return text;
  let out = '';
  let last = 0;
  for (const span of text.matchAll(PROTECTED_SPANS)) {
    const i = span.index ?? 0;
    out += convertSegment(text.slice(last, i), opts.keep) + span[0];
    last = i + span[0].length;
  }
  return out + convertSegment(text.slice(last), opts.keep);
}

/** Foydalanuvchi ismi/familiyasi/username'idagi so'zlar — DOM'da qayerda chiqsa ham o'zgarmasin. */
export function namesToKeep(...parts: (string | null | undefined)[]): Set<string> {
  const set = new Set<string>();
  for (const p of parts) for (const w of (p ?? '').toLowerCase().match(/[a-z]+(?:['ʻʼ’‘`][a-z]+)*/g) ?? []) set.add(w);
  return set;
}

/* ───────────────────────── DOM qatlami ─────────────────────────
   IlmAlphabetSync shu funksiyalarni ishlatadi. ScriptDomSync (Kirill) bilan bir xil yondashuv:
   har bir matn tuguni uchun asl qiymat saqlanadi, o'zimiz qo'ygan qiymat qayta o'girilmaydi,
   rejim o'chsa asl matn tiklanadi. */

const SKIP_TAGS = new Set(['SCRIPT', 'STYLE', 'NOSCRIPT', 'CODE', 'PRE', 'KBD', 'SAMP', 'TEXTAREA', 'INPUT', 'SELECT', 'OPTION', 'SVG', 'MATH']);
export const ILM_ATTRS = ['placeholder', 'title', 'aria-label'] as const;

type Rec = { orig: string; out: string };
type ElLike = {
  tagName: string;
  parentElement: ElLike | null;
  hasAttribute(name: string): boolean;
  getAttribute(name: string): string | null;
  setAttribute(name: string, value: string): void;
  isContentEditable?: boolean;
};
type TextLike = { nodeValue: string | null; parentElement: ElLike | null };

/** data-no-translit, translate="no", kod/forma elementlari va contenteditable ichidagi matn o'girilmaydi. */
export function isExcluded(el: ElLike | null): boolean {
  for (let e = el; e; e = e.parentElement) {
    if (SKIP_TAGS.has(e.tagName.toUpperCase())) return true;
    if (e.hasAttribute('data-no-translit') || e.getAttribute('translate') === 'no') return true;
    if (e.isContentEditable) return true;
  }
  return false;
}

export function createIlmDomSession(keep?: ReadonlySet<string>) {
  const textRecs = new Map<TextLike, Rec>();
  const attrRecs = new Map<ElLike, Map<string, Rec>>();
  const opts = { keep };

  function text(node: TextLike) {
    if (isExcluded(node.parentElement)) return;
    const current = node.nodeValue ?? '';
    const rec = textRecs.get(node);
    if (rec && current === rec.out) return; // o'zimiz qo'ygan qiymat — qayta ishlanmaydi
    const out = ilmAlphabetConvert(current, opts);
    if (out === current) {
      textRecs.delete(node);
      return;
    }
    textRecs.set(node, { orig: current, out });
    node.nodeValue = out;
  }

  function attr(el: ElLike, name: string) {
    if (!el.hasAttribute(name) || isExcluded(el.parentElement) || el.hasAttribute('data-no-translit')) return;
    const current = el.getAttribute(name) ?? '';
    const recs = attrRecs.get(el);
    const rec = recs?.get(name);
    if (rec && current === rec.out) return;
    const out = ilmAlphabetConvert(current, opts);
    if (out === current) return;
    (recs ?? attrRecs.set(el, new Map()).get(el)!).set(name, { orig: current, out });
    el.setAttribute(name, out);
  }

  function walk(root: Node) {
    if (root.nodeType === Node.TEXT_NODE) return text(root as unknown as TextLike);
    if (root.nodeType !== Node.ELEMENT_NODE) return;
    const el = root as Element;
    if (isExcluded(el as unknown as ElLike)) return;
    const sel = ILM_ATTRS.map((a) => `[${a}]`).join(',');
    for (const t of [el, ...el.querySelectorAll(sel)]) for (const a of ILM_ATTRS) attr(t as unknown as ElLike, a);
    const tw = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    const nodes: Text[] = [];
    for (let n = tw.nextNode(); n; n = tw.nextNode()) nodes.push(n as Text);
    nodes.forEach((n) => text(n as unknown as TextLike));
  }

  /** Faqat hali bizning qiymatimiz turgan joylar tiklanadi (React yangilagan bo'lsa — tegilmaydi). */
  function restore() {
    textRecs.forEach((rec, node) => {
      if (node.nodeValue === rec.out) node.nodeValue = rec.orig;
    });
    textRecs.clear();
    attrRecs.forEach((recs, el) =>
      recs.forEach((rec, name) => {
        if (el.getAttribute(name) === rec.out) el.setAttribute(name, rec.orig);
      }),
    );
    attrRecs.clear();
  }

  return { text, attr, walk, restore, size: () => textRecs.size };
}
