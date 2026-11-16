/* Ildizbek — IlmIldizi maskoti. Bu fayl faqat mantiq: o'quvchining streak holatidan
   maskotning kayfiyati, o'sish bosqichi va gapini hisoblaydi. Ko'rinish
   `components/ildizbek/Ildizbek.tsx` da.

   Muhim: backend `Profile.streak` ni faqat o'quvchi faol bo'lganda qayta hisoblaydi
   (`accounts/models.py: update_streak`). 5 kun kirmagan o'quvchida `streak` hali eski
   raqam. Shuning uchun holat `last_active_date` dan hisoblanadi, `streak` dan emas.
   Kunlar backend bilan bir xil — Asia/Tashkent. */

export type IldizbekMood =
  | 'happy'      // Juda yaxshi!
  | 'reading'    // O'qiyapman!
  | 'missing'    // Dars qilmayapsan...
  | 'proud'      // Sen uddalaysan!
  | 'resting'    // Biroz dam ol...
  | 'surprised'  // Hayronman!
  | 'wilted'     // So'liydi...
  | 'comeback'   // Kel, yana o'qishni boshlaylik!
  | 'hero';      // Asosiy poza: kitob bilan, bosh barmoq yuqorida (tanishtirish)

export type IldizbekStage = 1 | 3 | 7 | 14;

export const ILDIZBEK_STAGES: IldizbekStage[] = [1, 3, 7, 14];

export type IldizbekStatus =
  | 'new'        // hali hech qachon faol bo'lmagan
  | 'done'       // bugun o'qigan
  | 'pending'    // kecha o'qigan, bugun hali yo'q
  | 'urgent'     // pending + kech soat
  | 'frozen'     // uzilish bor, lekin muzlatishlar qoplaydi
  | 'broken';    // uzilish bor, seriya yo'qolgan

export type IldizbekState = {
  status: IldizbekStatus;
  mood: IldizbekMood;
  stage: IldizbekStage;
  /** Hozir amalda bo'lgan seriya (uzilgan bo'lsa 0). */
  effectiveStreak: number;
  title: string;
  message: string;
  cta: { href: string; label: string } | null;
};

const TZ = 'Asia/Tashkent';
/** Shu soatdan keyin bugun o'qimagan o'quvchiga "shoshil" deyiladi. */
const URGENT_HOUR = 20;

/** Toshkent vaqti bo'yicha bugungi sana, `YYYY-MM-DD`. */
export function tashkentDate(now: Date = new Date()): string {
  return new Intl.DateTimeFormat('en-CA', { timeZone: TZ, year: 'numeric', month: '2-digit', day: '2-digit' }).format(now);
}

function tashkentHour(now: Date): number {
  return Number(new Intl.DateTimeFormat('en-GB', { timeZone: TZ, hour: '2-digit', hourCycle: 'h23' }).format(now));
}

/** Ikki `YYYY-MM-DD` sana orasidagi kunlar (b - a). Noto'g'ri sana bo'lsa null. */
function dayDiff(a: string, b: string): number | null {
  const pa = Date.parse(`${a}T00:00:00Z`);
  const pb = Date.parse(`${b}T00:00:00Z`);
  if (Number.isNaN(pa) || Number.isNaN(pb)) return null;
  return Math.round((pb - pa) / 86_400_000);
}

export function stageForStreak(streak: number): IldizbekStage {
  if (streak >= 14) return 14;
  if (streak >= 7) return 7;
  if (streak >= 3) return 3;
  return 1;
}

export function getIldizbekState({
  streak,
  lastActiveDate,
  freezeCount = 0,
  now = new Date(),
}: {
  streak: number;
  lastActiveDate?: string | null;
  freezeCount?: number;
  now?: Date;
}): IldizbekState {
  const today = tashkentDate(now);
  const gap = lastActiveDate ? dayDiff(lastActiveDate, today) : null;
  const s = Math.max(0, streak || 0);

  if (gap === null) {
    return {
      status: 'new',
      mood: 'happy',
      stage: 1,
      effectiveStreak: 0,
      title: 'Salom! Men Ildizbekman',
      message: "Birinchi testni yech — men sen bilan birga o'saman. Har kuni o'qisang, barglarim ko'payadi.",
      cta: { href: '/onboarding?mode=blitz', label: 'Birinchi test' },
    };
  }

  if (gap <= 0) {
    const proud = s >= 7;
    return {
      status: 'done',
      mood: proud ? 'proud' : 'happy',
      stage: stageForStreak(s),
      effectiveStreak: s,
      title: proud ? 'Sen uddalaysan!' : 'Juda yaxshi!',
      message: proud
        ? `${s} kundan beri to'xtamayapsan. Men gullab ketdim!`
        : `Bugungi mashq bajarildi. ${s} kunlik seriya — ertaga ham kel, yana bir barg chiqaraman.`,
      cta: null,
    };
  }

  if (gap === 1) {
    const urgent = tashkentHour(now) >= URGENT_HOUR;
    return {
      status: urgent ? 'urgent' : 'pending',
      mood: urgent ? 'surprised' : 'missing',
      stage: stageForStreak(s),
      effectiveStreak: s,
      title: urgent ? 'Kun tugayapti!' : 'Dars qilmayapsan...',
      message: urgent
        ? `${s} kunlik seriyang bugun yarim tunda o'chadi. Bitta test yetarli.`
        : `Bugun hali o'qimading. ${s} kunlik seriyani saqlash uchun bitta test yech.`,
      cta: { href: '/tests', label: 'Bitta test yechish' },
    };
  }

  // gap >= 2: orada `missed` kun o'tkazib yuborilgan. Backend keyingi faollikda shuncha
  // muzlatishni sarflaydi, faqat hammasini qoplay olsa (shop/services.py: consume_freezes).
  const missed = gap - 1;
  if (s > 0 && freezeCount >= missed) {
    return {
      status: 'frozen',
      mood: 'resting',
      stage: stageForStreak(s),
      effectiveStreak: s,
      title: 'Biroz dam olding...',
      message: `Muzlatishlar ${s} kunlik seriyangni ushlab turibdi. Bugun qaytsang, seriya davom etadi.`,
      cta: { href: '/tests', label: 'Qaytib kelish' },
    };
  }

  return {
    status: 'broken',
    mood: 'wilted',
    stage: 1,
    effectiveStreak: 0,
    title: "So'lib qoldim...",
    message: `${gap} kundan beri kelmading. Hech gap yo'q — kel, yana o'qishni boshlaylik!`,
    cta: { href: '/tests', label: 'Qaytadan boshlash' },
  };
}

/** Test natijasiga (0–100 %) qarab reaksiya. */
export function getResultReaction(scorePct: number): { mood: IldizbekMood; title: string; message: string } {
  const pct = Math.max(0, Math.min(100, Math.round(scorePct || 0)));
  if (pct >= 80) {
    return { mood: 'proud', title: 'Sen uddalaysan!', message: `${pct}% — zo'r natija. Shu tempda davom et!` };
  }
  if (pct >= 50) {
    return { mood: 'happy', title: 'Juda yaxshi!', message: `${pct}%. Xatolar ustida ishlasang, keyingi safar yana yuqori bo'ladi.` };
  }
  return {
    mood: 'comeback',
    title: "Hech gap yo'q!",
    message: `${pct}%. Xato qilgan savollaring keyin yana chiqadi — shunday qilib o'rganamiz.`,
  };
}
