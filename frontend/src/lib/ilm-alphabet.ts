/* IlmIldizi yozuv standarti (taqdim qatlami).

   Bu RASMIY o'zbek lotin alifbosi EMAS — IlmIldizi mahsuloti uchun tanlangan maxsus standart.
   Manba matn (kod va ma'lumotlar bazasi) o'zgarmaydi: konvertatsiya faqat ko'rsatishda
   (presentation layer) bajariladi. Pure funksiyalar, React va DOM'ga bog'liq emas.

   Eski lotin  -> IlmIldizi:  sh -> ş,  ch -> ç,  o' -> ö,  g' -> ğ,  tutuq belgisi -> ʼ
*/

/* Rollout bosqichlari: off -> admin -> 10 -> 50 -> 100. Default: off.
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

export function isAlphabetEnabled(
  rollout: IlmRollout,
  user: { id: number | string; isAdmin: boolean } | null | undefined,
): boolean {
  if (rollout === 'off') return false;
  if (rollout === '100') return true;
  if (!user) return false;
  if (rollout === 'admin') return user.isAdmin;
  return userBucket(user.id) < Number(rollout);
}

export const ILM_ALPHABET_ROLLOUT: IlmRollout = parseRollout(process.env.NEXT_PUBLIC_ILM_ALPHABET_ROLLOUT);

/** Inglizcha/texnik so'zlar: ichida sh/ch/o'/g' bo'lsa ham o'zgarmaydi. Kichik harfda solishtiriladi. */
const PROTECTED_ROOTS = [
  'dashboard', 'flashcard', 'check', 'chat', 'chart', 'cache', 'fetch', 'push',
  'shell', 'shift', 'shop', 'chrome', 'mouse', 'touch', 'cash', 'bash', 'mishap',
  'python', 'react', 'github', 'javascript', 'typescript', 'api', 'json', 'html',
];

// Ajratib olinadigan tokenlar: URL, e-pochta, @username, qisqartmalar, brend nomi.
const PROTECTED_SPANS = /(https?:\/\/\S+|www\.\S+|[\w.+-]+@[\w-]+\.[\w.]+|@[\w.]+|\bIlm\s?Ildizi\b|\b[A-Z]{2,6}\b)/g;

// So'z: harflar, ichida tutuq belgisi bo'lishi mumkin.
const WORD = /[A-Za-z]+(?:['ʻʼ’‘`][A-Za-z]+)*/g;
const APOSTROPHE_AFTER_O_G = /([OoGg])['ʻʼ’‘`]/g;
const APOSTROPHE_BETWEEN = /([A-Za-z])['ʻʼ’‘`]([A-Za-z])/g;

function isAllUpper(word: string): boolean {
  return word === word.toUpperCase() && word !== word.toLowerCase();
}

/** CamelCase yoki aralash (Ilm Ildizi, iPhone) — texnik nom hisoblanadi. */
function isMixedCase(word: string): boolean {
  return /[a-z][A-Z]/.test(word) || /^[A-Z][a-z]+[A-Z]/.test(word);
}

function convertWord(word: string): string {
  if (word.length < 2) return word;
  if (isMixedCase(word)) return word;
  // Qisqartma (XP, DTM): faqat bosh harflar, 2–6 belgi, tutuq belgisi yo'q
  if (isAllUpper(word) && word.length <= 6 && !/['ʻʼ’‘`]/.test(word)) return word;
  const lower = word.toLowerCase();
  // Qisqa ildizlar (api, chat, shop) faqat to'liq so'zga mos keladi, aks holda "Kapital" kabi so'zlarni ham tutib qolardi.
  if (PROTECTED_ROOTS.some((root) => (root.length >= 5 ? lower.includes(root) : lower === root))) return word;

  const upper = isAllUpper(word);
  let out = word.replace(APOSTROPHE_AFTER_O_G, (_m, letter: string) => {
    const isUpper = letter === letter.toUpperCase();
    if (letter.toLowerCase() === 'o') return isUpper ? 'Ö' : 'ö';
    return isUpper ? 'Ğ' : 'ğ';
  });
  out = out.replace(/sh/gi, (m) => {
    if (upper) return 'Ş';
    return m[0] === m[0].toUpperCase() ? 'Ş' : 'ş';
  });
  out = out.replace(/ch/gi, (m) => {
    if (upper) return 'Ç';
    return m[0] === m[0].toUpperCase() ? 'Ç' : 'ç';
  });
  // Qolgan so'z ichidagi tutuq belgisi
  out = out.replace(APOSTROPHE_BETWEEN, '$1ʼ$2');
  return out;
}

/** Matnni IlmIldizi yozuviga o'giradi. Himoyalangan qismlar (URL, @user, qisqartma, inglizcha so'z) saqlanadi. */
export function ilmAlphabetConvert(text: string): string {
  if (!text || !/[A-Za-z]/.test(text)) return text;

  // 1) Himoyalangan oraliqlarni ajratamiz; qolgan qismlardagi so'zlarni o'giramiz.
  let out = '';
  let last = 0;
  for (const span of text.matchAll(PROTECTED_SPANS)) {
    const i = span.index ?? 0;
    out += convertSegment(text.slice(last, i)) + span[0];
    last = i + span[0].length;
  }
  return out + convertSegment(text.slice(last));
}

function convertSegment(segment: string): string {
  return segment.replace(WORD, (word) => convertWord(word));
}
