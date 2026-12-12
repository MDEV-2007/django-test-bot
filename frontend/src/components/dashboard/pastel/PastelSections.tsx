'use client';

/* Bosh sahifa bo'limlari. Barcha raqamlar sahifadan (real API) keladi —
   bu fayl faqat kompozitsiya va uslub uchun javob beradi. Ranglar: `app/brand.css`. */

import Image from 'next/image';
import Link from 'next/link';
import { motion } from 'motion/react';
import {
  ArrowUpRight,
  Circle,
  CircleCheck,
  Flame,
  Gauge,
  Gift,
  History,
  Target,
  Trophy,
  Brain,
  Zap,
  type LucideIcon,
} from 'lucide-react';
import { cn, formatCompact } from '@/lib/utils';
import Ildizbek from '@/components/ildizbek/Ildizbek';
import { startTour } from '@/components/tour/GuidedTour';

const EASE = [0.22, 1, 0.36, 1] as const;

/** Ko'rinish maydoniga kirganda yumshoq ko'tarilib chiqadi (bir marta). */
export function InView({
  children,
  className,
  delay = 0,
  y = 14,
}: {
  children: React.ReactNode;
  className?: string;
  delay?: number;
  y?: number;
}) {
  return (
    <motion.div
      className={className}
      initial={{ opacity: 0, y }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: '-40px' }}
      transition={{ duration: 0.5, ease: EASE, delay }}
    >
      {children}
    </motion.div>
  );
}

/** Kartaning burchagidagi dumaloq strelka. */
function Go({ className }: { className?: string }) {
  return (
    <span className={cn('flex size-9 shrink-0 items-center justify-center rounded-full bg-ink text-white', className)}>
      <ArrowUpRight className="size-4" />
    </span>
  );
}

function SectionTitle({ title, href, linkLabel }: { title: string; href?: string; linkLabel?: string }) {
  return (
    <div className="mb-3 flex items-baseline justify-between gap-3">
      <h2 className="font-heading text-lg font-bold">{title}</h2>
      {href && <Link href={href} className="text-[13px] font-bold text-indigo-ink">{linkLabel}</Link>}
    </div>
  );
}

const fmt = (n: number) => n.toLocaleString('uz-UZ');

/* ── 1. HERO ─────────────────────────────────────────────────────────── */

export function PastelHero({
  greeting,
  firstName,
  level,
  isPremium,
  heroLine,
  dtmScore,
  answeredToday,
  elo,
}: {
  greeting: string;
  firstName: string;
  level: number;
  isPremium: boolean;
  heroLine: string;
  isNewUser: boolean;
  /** Taxminiy DTM bali; hali hisoblanmagan bo'lsa ko'rsatilmaydi. */
  dtmScore?: number | null;
  /** O'quvchining bugungi javoblari soni; noma'lum bo'lsa ko'rsatilmaydi. */
  answeredToday?: number;
  elo: number;
}) {
  const tiles: { value: string; label: string; href?: string }[] = [
    { value: answeredToday != null ? fmt(answeredToday) : '—', label: 'bugungi savol' },
    { value: fmt(elo), label: 'ELO', href: '/battles' },
    dtmScore != null
      ? { value: `~${dtmScore.toFixed(1)}`, label: 'DTM bali', href: '/leaderboard?tab=otm_simulator' }
      : { value: String(level), label: 'daraja', href: '/profile' },
  ];
  return (
    <section data-tour="home-hero" className="relative isolate overflow-hidden rounded-[32px] bg-lilac p-5 sm:p-6">
      <div aria-hidden className="absolute -right-2 top-2 size-[120px] rounded-full bg-[#CBC1F8] dark:bg-white/10 sm:size-[140px]">
        <Image src="/images/ildizbek/hero.webp" alt="" fill sizes="140px" className="object-contain p-2" />
      </div>
      <div className="relative flex max-w-[220px] flex-wrap gap-1.5 text-[11px] font-bold sm:max-w-[340px]">
        <span className="rounded-full bg-card px-2.5 py-1">{level}-daraja</span>
        {isPremium && <span className="rounded-full bg-ink px-2.5 py-1 text-white">Premium</span>}
        <button type="button" onClick={() => startTour('home')} className="cursor-pointer rounded-full bg-card/60 px-2.5 py-1">
          ? Qo&apos;llanma
        </button>
      </div>
      <h1 className="relative mt-3 max-w-[210px] break-words text-[28px] font-bold sm:max-w-sm sm:text-[34px]">
        {greeting}, <span data-no-translit>{firstName}</span>
      </h1>
      <p className="relative mt-1.5 max-w-[210px] text-[13px] leading-relaxed text-[var(--text-secondary)] sm:max-w-sm">{heroLine}</p>

      <div className="relative mt-4 flex gap-2">
        {tiles.map((t) => {
          const inner = (
            <>
              <span className="font-heading block truncate text-[26px] font-bold leading-tight tabular-nums">{t.value}</span>
              <span className="mt-0.5 block truncate text-xs text-muted-foreground">{t.label}</span>
            </>
          );
          const cls = 'min-w-0 flex-1 rounded-[20px] bg-card px-2 py-3 text-center';
          return t.href ? (
            <Link key={t.label} href={t.href} className={cls}>{inner}</Link>
          ) : (
            <div key={t.label} className={cls}>{inner}</div>
          );
        })}
      </div>
    </section>
  );
}

/* ── 2. Ko'rsatkichlar 2×2 ───────────────────────────────────────────── */

export function StatBento({
  streak,
  freezeCount,
  xp,
  coins,
  accuracy,
  totalTests,
  avgScore,
  rank,
}: {
  compact?: boolean;
  streak: number;
  freezeCount: number;
  xp: number;
  coins: number;
  accuracy?: number;
  totalTests?: number;
  avgScore?: number;
  rank?: number;
}) {
  const card = 'flex min-h-[112px] min-w-0 flex-col justify-between rounded-3xl p-4';
  const num = 'font-heading text-[30px] font-bold leading-none tabular-nums';
  return (
    <section aria-label="Asosiy ko'rsatkichlar" className="grid grid-cols-2 gap-2.5">
      <div className={cn(card, 'bg-butter')}>
        <p className="flex items-center justify-between text-[11px] font-bold uppercase tracking-wide">
          Kunlik seriya <Flame className="size-4 fill-gold text-gold" />
        </p>
        <p className={num}>{streak} <span className="font-sans text-[13px]">kun</span></p>
        <p className="text-xs text-gold-ink">{freezeCount} ta muzlatish</p>
      </div>
      <div className={cn(card, 'bg-ink text-white dark:ring-1 dark:ring-white/10')}>
        <p className="text-[11px] font-bold uppercase tracking-wide text-[#FCE7A8]">Jami XP</p>
        <p className={num} title={fmt(xp)}>{formatCompact(xp)}</p>
        <p className="truncate text-xs text-[#B9B7C6]">{formatCompact(coins)} tanga hamyonda</p>
      </div>
      <Link href="/progress" className={cn(card, 'bg-card')}>
        <p className="text-[11px] font-bold uppercase tracking-wide">Aniqlik</p>
        <p className={num}>{accuracy != null ? `${accuracy}%` : '—'}</p>
        <p className="truncate text-xs text-muted-foreground">
          {totalTests != null ? `${totalTests} test · o'rtacha ${avgScore ?? 0}%` : 'Yuklanmoqda…'}
        </p>
      </Link>
      <Link href="/leaderboard" className={cn(card, 'bg-mint')}>
        <p className="flex items-center justify-between text-[11px] font-bold uppercase tracking-wide">
          Reyting <ArrowUpRight className="size-4" />
        </p>
        <p className={num}>{rank ? `#${fmt(rank)}` : '—'}</p>
        <p className="truncate text-xs text-[var(--text-secondary)]">{rank ? "Respublika o'rni" : 'Test yechib kiring'}</p>
      </Link>
    </section>
  );
}

/* ── 3. Vazifalar ────────────────────────────────────────────────────── */

type Mission = {
  title: string;
  xp_reward: number;
  current_count: number;
  target_count: number;
  is_completed: boolean;
};

const XP_TONES = ['bg-[#DCD5FB]', 'bg-[#FBD5C6]', 'bg-[#CFEFE3]', 'bg-[#FCE7A8]'];

export function MissionsCard({ missions }: { missions: Mission[]; compact?: boolean }) {
  const safe = missions || [];
  const done = safe.filter((m) => m?.is_completed).length;
  return (
    <div data-tour="home-tasks" className="h-full rounded-[28px] bg-ink p-5 text-white dark:ring-1 dark:ring-white/10">
      <div className="flex items-end justify-between gap-3">
        <div>
          <p className="text-[11px] font-bold uppercase tracking-wider text-[#FCE7A8]">Bugungi reja</p>
          <h2 className="text-lg font-bold">Kunlik vazifalar</h2>
        </div>
        <p className="font-heading text-3xl font-bold tabular-nums">
          {done}<span className="text-white/40">/{safe.length}</span>
        </p>
      </div>
      <div className="mt-3 flex gap-1.5" aria-hidden>
        {Array.from({ length: Math.max(safe.length, 1) }).map((_, i) => (
          <span key={i} className={cn('h-1 flex-1 rounded-full', i < done ? 'bg-[#E0A81B]' : 'bg-white/15')} />
        ))}
      </div>
      {safe.length === 0 ? (
        <p className="mt-4 rounded-2xl border border-dashed border-white/20 p-4 text-center text-sm text-white/60">
          Bugungi vazifalar hali tayyorlanmagan.
        </p>
      ) : (
        <ul className="mt-2 divide-y divide-white/10">
          {safe.slice(0, 4).map((m, i) => (
            <li key={m.title} className="flex items-center gap-3 py-3">
              {m.is_completed ? (
                <CircleCheck className="size-5 shrink-0 text-[#35B697]" />
              ) : (
                <Circle className="size-5 shrink-0 text-white/40" />
              )}
              <div className="min-w-0 flex-1">
                <p className={cn('truncate text-[13px] font-bold', m.is_completed && 'text-white/45 line-through')}>{m.title}</p>
                {m.target_count > 1 && (
                  <p className="text-[11px] tabular-nums text-white/50">{m.current_count}/{m.target_count}</p>
                )}
              </div>
              <span className={cn('shrink-0 rounded-full px-2.5 py-1 text-[11px] font-bold text-[#16161D]', XP_TONES[i % XP_TONES.length])}>
                +{m.xp_reward} XP
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

/* ── 4. Kelayotgan testlar ───────────────────────────────────────────── */

const MONTHS_SHORT = ['Yan', 'Fev', 'Mar', 'Apr', 'May', 'Iyn', 'Iyl', 'Avg', 'Sen', 'Okt', 'Noy', 'Dek'];
const DATE_TONES = ['bg-lilac', 'bg-mint', 'bg-peach', 'bg-butter'];

export function UpcomingCard({
  mocks,
}: {
  compact?: boolean;
  mocks: {
    id: number;
    title: string;
    subject?: string;
    subject_name?: string;
    scheduled_at: string | null;
    duration_minutes?: number;
    question_count?: number;
    participants_count?: number;
    is_premium?: boolean;
    price?: number;
    prize_description?: string;
    is_unlocked?: boolean;
    registration_id?: string | null;
    registration_status?: string;
    lifecycle_state?: string;
    is_live?: boolean;
  }[];
}) {
  return (
    <div data-tour="home-upcoming" className="h-full rounded-[28px] bg-butter p-5">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-[11px] font-bold uppercase tracking-wider text-gold-ink">Respublika mock</p>
          <h2 className="text-lg font-bold">Kelayotgan testlar</h2>
        </div>
        <Link href="/tests" aria-label="Barcha testlar"><Go /></Link>
      </div>

      {mocks.length === 0 ? (
        <div className="mt-3 flex items-center gap-3 rounded-[20px] border-2 border-dashed border-[var(--border-strong)] p-3">
          <Ildizbek mood="reading" size={56} />
          <div className="min-w-0">
            <p className="text-sm font-bold">Yaqin kunlarda imtihon yo&apos;q</p>
            <Link href="/tests" className="text-[13px] font-bold text-gold-ink">Mock test tanlash →</Link>
          </div>
        </div>
      ) : (
        <ul className="mt-3 space-y-2">
          {mocks.map((m, i) => {
            const d = m.scheduled_at ? new Date(m.scheduled_at) : null;
            const validDate = d && !isNaN(d.getTime()) ? d : null;
            const subjectLabel = m.subject || m.subject_name || 'Asosiy fan';
            const isLive = m.is_live || m.lifecycle_state === 'LIVE_NOW';
            const status = isLive
              ? { text: 'Jonli', cls: 'bg-coral text-white' }
              : m.registration_status === 'CONFIRMED'
                ? { text: 'Tasdiqlangan', cls: 'bg-mint' }
                : m.registration_status === 'PENDING_PAYMENT'
                  ? { text: "To'lov kutilmoqda", cls: 'bg-butter' }
                  : { text: "Ro'yxatdan o'tish", cls: 'bg-soft' };
            return (
              <li key={m.id}>
                <Link href={`/tests/mock/${m.id}`} className="flex items-center gap-3 rounded-[20px] bg-card p-3">
                  <span className={cn('flex size-12 shrink-0 flex-col items-center justify-center rounded-2xl leading-none', DATE_TONES[i % DATE_TONES.length])}>
                    <span className="font-heading text-lg font-bold">{validDate ? validDate.getDate() : '★'}</span>
                    <span className="mt-0.5 text-[10px] font-bold uppercase">{validDate ? MONTHS_SHORT[validDate.getMonth()] : 'MOCK'}</span>
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-bold">{m.title}</p>
                    <p className="truncate text-xs text-muted-foreground">
                      {[
                        subjectLabel,
                        validDate ? validDate.toLocaleTimeString('uz-UZ', { hour: '2-digit', minute: '2-digit' }) : null,
                        m.price && m.is_premium ? `${Number(m.price).toLocaleString('uz-UZ')} so'm` : 'Bepul',
                      ]
                        .filter(Boolean)
                        .join(' · ')}
                    </p>
                    {(m.registration_id || m.prize_description) && (
                      <p className="mt-0.5 truncate text-[11px] font-semibold text-teal-ink">
                        {m.registration_id ? `Bilet: #${m.registration_id}` : m.prize_description}
                      </p>
                    )}
                  </div>
                  <span className={cn('shrink-0 rounded-full px-2.5 py-1 text-[10px] font-bold', status.cls)}>{status.text}</span>
                </Link>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}

/* ── 5. Keyingi qadam ────────────────────────────────────────────────── */

export type Recommendation = {
  href?: string;
  onClick?: () => void;
  /** Havola yoki tugma bosilganda (tavsiyaga javobni yozish uchun). */
  onSelect?: () => void;
  icon: LucideIcon;
  title: string;
  meta: string;
  tag: string;
};

const REC_TONES = [
  { card: 'bg-peach', icon: 'bg-card/70 text-coral', tag: 'bg-card' },
  { card: 'bg-card', icon: 'bg-lilac text-indigo-ink', tag: 'bg-soft' },
  { card: 'bg-mint', icon: 'bg-card/70 text-teal-ink', tag: 'bg-card' },
];

export function NextSteps({
  items,
  busy,
  lastAttempt,
}: {
  items: Recommendation[];
  busy: boolean;
  lastAttempt: { id: number; test_title: string; score: number | null } | null;
}) {
  return (
    <div>
      <SectionTitle title="Keyingi qadam" />
      <div className="space-y-2.5">
        {items.map((r, i) => (
          <RecCard key={r.title} rec={r} busy={busy} tone={REC_TONES[i % REC_TONES.length]} />
        ))}
        {lastAttempt && (
          <Link href={`/tests/${lastAttempt.id}/feedback`} className="flex items-center gap-2.5 rounded-[20px] bg-card py-2.5 pl-4 pr-2.5 text-[13px]">
            <History className="size-4 shrink-0 text-muted-foreground" />
            <span className="min-w-0 flex-1 truncate text-muted-foreground">
              Oxirgi test: <b className="text-foreground">{lastAttempt.test_title}</b>
              {lastAttempt.score != null && ` · ${Math.round(lastAttempt.score)}%`}
            </span>
            <span className="shrink-0 rounded-full bg-butter px-3 py-1.5 text-xs font-bold">Tahlil</span>
          </Link>
        )}
      </div>
    </div>
  );
}

function RecCard({ rec, busy, tone }: { rec: Recommendation; busy: boolean; tone: (typeof REC_TONES)[number] }) {
  const Icon = rec.icon;
  const inner = (
    <>
      <span className={cn('flex size-14 shrink-0 items-center justify-center rounded-[20px]', tone.icon)}>
        <Icon className="size-6" />
      </span>
      <span className="min-w-0 flex-1 text-left">
        <span className={cn('inline-block rounded-full px-2.5 py-0.5 text-[11px] font-bold', tone.tag)}>{rec.tag}</span>
        <span className="mt-1 block text-[15px] font-bold leading-snug [overflow-wrap:anywhere]" title={rec.title}>{rec.title}</span>
        <span className="mt-0.5 line-clamp-2 block text-xs text-muted-foreground">{rec.meta}</span>
      </span>
      <Go />
    </>
  );
  const cls = cn('flex w-full min-w-0 items-center gap-3 rounded-3xl p-4 transition-transform hover:-translate-y-0.5', tone.card);
  return rec.href ? (
    <Link href={rec.href} onClick={rec.onSelect} className={cls}>{inner}</Link>
  ) : (
    <button type="button" onClick={() => { rec.onSelect?.(); rec.onClick?.(); }} disabled={busy} className={cn(cls, 'cursor-pointer disabled:opacity-60')}>
      {inner}
    </button>
  );
}

/* ── 6. Test turlari ─────────────────────────────────────────────────── */

const TEST_MODES: { href: string; icon: LucideIcon; tone: string; title: string; sub: string }[] = [
  { href: '/tests?mode=standard', icon: Target, tone: 'bg-lilac', title: "To'liq test", sub: 'DTM · Milliy sertifikat' },
  { href: '/tests?mode=blitz', icon: Zap, tone: 'bg-butter', title: 'Tezkor test', sub: '3 daq · bepul' },
  { href: '/tests?mode=stress', icon: Gauge, tone: 'bg-peach', title: 'Imtihon mashqi', sub: 'BMB zali' },
  { href: '/sprint', icon: Brain, tone: 'bg-mint', title: 'Kunlik musobaqa', sub: 'Har kuni 20:30' },
];

export function TestModes() {
  return (
    <div data-tour="home-tests">
      <SectionTitle title="Test turini tanlang" href="/tests" linkLabel="Hammasi" />
      <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
        {TEST_MODES.map((m) => {
          const Icon = m.icon;
          return (
            <Link key={m.href} href={m.href} className={cn('flex min-h-[116px] min-w-0 flex-col justify-between rounded-3xl p-3.5 transition-transform hover:-translate-y-0.5', m.tone)}>
              <Icon className="size-5" strokeWidth={2.2} />
              <span>
                <span className="block text-sm font-bold leading-tight">{m.title}</span>
                <span className="mt-0.5 block text-[11px] text-[var(--text-secondary)]">{m.sub}</span>
              </span>
            </Link>
          );
        })}
      </div>
    </div>
  );
}

/* ── 7. Kunlik sandiq ────────────────────────────────────────────────── */

/** Ixcham lenta: faqat sandiq ochishga tayyor bo'lganda ko'rsatiladi. */
export function ChestReadyBanner({ onOpenChest }: { onOpenChest: () => void }) {
  return (
    <button type="button" onClick={onOpenChest} className="flex w-full cursor-pointer items-center gap-3 rounded-3xl bg-butter p-4 text-left">
      <span className="flex size-12 shrink-0 items-center justify-center rounded-2xl bg-card/70">
        <Gift className="size-5 text-gold-ink" />
      </span>
      <span className="min-w-0 flex-1">
        <span className="block text-[15px] font-bold">Kunlik sandiq tayyor!</span>
        <span className="block truncate text-xs text-gold-ink">Tanga va XP mukofotingizni oling.</span>
      </span>
      <Go />
    </button>
  );
}
