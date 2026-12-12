'use client';

/* /tests katalog sahifalari (Standart · Blits · Stress) uchun "Pastel Studio" bloklari.
   Faqat ko'rinish — matn, raqam va harakatlarning hammasi sahifadan keladi. */

import { motion } from 'motion/react';
import { ArrowUpRight, Loader2 } from 'lucide-react';

type LucideIcon = React.ComponentType<{ className?: string }>;
import { cn } from '@/lib/utils';

const EASE = [0.22, 1, 0.36, 1] as const;

export type PsTone = 'purple' | 'orange' | 'green' | 'coral' | 'blue' | 'ink';

/** Fon + matn rangi; `dark` — ustidagi matn oq bo'lsinmi. */
export const TONE: Record<PsTone, { bg: string; dark: boolean }> = {
  purple: { bg: 'bg-[var(--ps-purple)] text-white', dark: true },
  orange: { bg: 'bg-[var(--ps-orange)] text-[var(--ps-ink-solid)]', dark: false },
  green: { bg: 'bg-[var(--ps-green)] text-white', dark: true },
  coral: { bg: 'bg-[var(--ps-coral)] text-white', dark: true },
  blue: { bg: 'bg-[var(--ps-blue)] text-[var(--ps-ink-solid)]', dark: false },
  ink: { bg: 'bg-[var(--ps-ink-solid)] text-[var(--ps-on-ink)] dark:bg-[var(--ps-on-ink)] dark:text-[var(--ps-ink-solid)]', dark: true },
};

/** Fan plitkalari: to'rtta brend rangi, keyin oq. */
const TILE_TINTS = ['bg-lilac', 'bg-mint', 'bg-butter', 'bg-peach', 'bg-[var(--surface-card)]', 'bg-[var(--surface-card)]'];

/** Fan kartalari uchun aylanma rang ritmi. */
export const TONE_CYCLE: PsTone[] = ['purple', 'orange', 'green', 'coral', 'blue', 'ink'];

export function InViewItem({ children, index = 0, className }: { children: React.ReactNode; index?: number; className?: string }) {
  return (
    <motion.div
      className={className}
      initial={{ opacity: 0, y: 18 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: '-30px' }}
      transition={{ duration: 0.55, ease: EASE, delay: Math.min(index, 6) * 0.05 }}
    >
      {children}
    </motion.div>
  );
}

/* ── Rejim xususiyatlari: 4 ta rangli plitka ─────────────────────────── */

export function FeatureStrip({
  items,
}: {
  items: { icon: LucideIcon; title: string; text: React.ReactNode; tone: PsTone }[];
}) {
  return (
    <div data-tour="tests-features" className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4 xl:grid-cols-2 min-[1792px]:grid-cols-4">
      {items.map((it, i) => {
        const Icon = it.icon;
        const tone = TONE[it.tone];
        return (
          <InViewItem key={it.title} index={i}>
            <div className={cn('relative h-full overflow-hidden rounded-card p-4 sm:p-5', tone.bg)}>
              <div aria-hidden className="absolute -right-6 -top-6 size-20 rounded-full bg-white/15" />
              <span
                className={cn(
                  'relative inline-flex size-10 items-center justify-center rounded-full',
                  tone.dark ? 'bg-white/15' : 'bg-[var(--ps-ink-solid)] text-[var(--ps-orange)]',
                )}
              >
                <Icon className="size-5" />
              </span>
              <p className="ps-display relative mt-3 text-[19px] sm:text-[21px]">{it.title}</p>
              <p className={cn('relative mt-1.5 text-[12px] leading-snug', tone.dark ? 'text-white/75' : 'text-black/65')}>
                {it.text}
              </p>
            </div>
          </InViewItem>
        );
      })}
    </div>
  );
}

/* ── Bo'lim sarlavhasi ───────────────────────────────────────────────── */

export function SectionHead({ eyebrow, title, right }: { eyebrow: string; title: React.ReactNode; right?: React.ReactNode }) {
  return (
    <div data-tour="tests-section" className="flex flex-wrap items-end justify-between gap-3">
      <div className="min-w-0">
        <p className="ps-eyebrow text-[var(--text-muted)]">{eyebrow}</p>
        <h2 className="ps-display mt-2 text-[28px] sm:text-[36px]">{title}</h2>
      </div>
      {right}
    </div>
  );
}

export function CountChip({ children }: { children: React.ReactNode }) {
  return <span className="ps-chip shrink-0 tabular-nums">{children}</span>;
}

/* ── Fan kartasi (Blits / Stress / Standart fanlar to'plami) ─────────── */

export function SubjectCard({
  index,
  title,
  subtitle,
  desc,
  badges = [],
  meta = [],
  cta,
  onClick,
  busy = false,
  disabled = false,
  wholeCardClick = false,
}: {
  index: number;
  tone: PsTone;
  icon: LucideIcon;
  title: string;
  subtitle?: string;
  desc?: string;
  badges?: string[];
  meta?: { label: string; value: React.ReactNode }[];
  cta: string;
  onClick: () => void;
  busy?: boolean;
  disabled?: boolean;
  wholeCardClick?: boolean;
}) {
  const tint = TILE_TINTS[index % TILE_TINTS.length];
  const clickable = wholeCardClick && !disabled;
  return (
    <InViewItem index={index} className="h-full">
      <div
        data-tour={index === 0 ? 'tests-subject' : undefined}
        role={clickable ? 'button' : undefined}
        tabIndex={clickable ? 0 : undefined}
        onClick={clickable ? onClick : undefined}
        onKeyDown={clickable ? (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onClick(); } } : undefined}
        className={cn(
          'flex h-full min-h-40 flex-col rounded-3xl p-4 transition-transform',
          tint,
          clickable && 'cursor-pointer hover:-translate-y-0.5',
        )}
      >
        <div className="flex items-start justify-between gap-2">
          <div className="flex flex-wrap gap-1.5">
            {badges.map((b) => (
              <span key={b} className={cn('rounded-full px-2.5 py-1 text-[11px] font-bold', index % TILE_TINTS.length >= 4 ? 'bg-soft' : 'bg-white/70 dark:bg-white/10')}>
                {b}
              </span>
            ))}
          </div>
          <span className="ps-num text-xl opacity-25">{String(index + 1).padStart(2, '0')}</span>
        </div>

        <div className="mt-auto pt-6">
          <h3 className="ps-display text-xl leading-tight">{title}</h3>
          {subtitle && <p className="mt-1 text-xs text-[var(--text-secondary)]">{subtitle}</p>}
          {desc && <p className="mt-2 line-clamp-2 text-xs leading-relaxed text-[var(--text-secondary)]">{desc}</p>}
        </div>

        {meta.length > 0 && (
          <div className="mt-3 grid grid-cols-2 gap-2">
            {meta.map((m) => (
              <div key={m.label} className="min-w-0 rounded-2xl bg-white/70 px-3 py-2 dark:bg-white/10">
                <p className="truncate text-[13px] font-bold">{m.value}</p>
                <p className="truncate text-[11px] text-[var(--text-secondary)]">{m.label}</p>
              </div>
            ))}
          </div>
        )}

        {!wholeCardClick && (
          <button type="button" disabled={disabled} onClick={onClick} className="ps-btn ps-btn-ink mt-3 w-full justify-between">
            <span className="inline-flex items-center gap-2">
              {busy && <Loader2 className="size-4 animate-spin" />}
              {cta}
            </span>
            <span className="ps-btn-arrow">
              <ArrowUpRight className="size-4" />
            </span>
          </button>
        )}
      </div>
    </InViewItem>
  );
}

/* ── Qora qator-banner (Super blits, Blok zal, Tezkor test) ───────────── */

export function PromoBand({
  icon: Icon,
  eyebrow,
  title,
  text,
  badge,
  cta,
  onClick,
  busy = false,
  disabled = false,
}: {
  tone: PsTone;
  icon: LucideIcon;
  eyebrow: string;
  title: string;
  text: React.ReactNode;
  badge?: string;
  cta: string;
  onClick: () => void;
  busy?: boolean;
  disabled?: boolean;
}) {
  return (
    <InViewItem>
      <button
        type="button"
        disabled={disabled}
        onClick={onClick}
        aria-label={`${title}: ${cta}`}
        className="flex w-full cursor-pointer items-center gap-3.5 rounded-[28px] bg-ink p-4 text-left text-white transition-transform hover:-translate-y-0.5 disabled:opacity-70 sm:p-5"
      >
        <span className="flex size-13 shrink-0 items-center justify-center rounded-2xl bg-butter text-[#17171C]">
          <Icon className="size-6" />
        </span>
        <span className="min-w-0 flex-1">
          <span className="block text-[11px] font-bold uppercase text-gold">
            {eyebrow}{badge ? ` · ${badge}` : ''}
          </span>
          <span className="ps-display block text-lg">{title}</span>
          <span className="block text-xs leading-relaxed text-white/70">{text}</span>
        </span>
        <span className="flex size-10 shrink-0 items-center justify-center rounded-full bg-lilac text-[var(--text-primary)]">
          {busy ? <Loader2 className="size-4 animate-spin" /> : <ArrowUpRight className="size-4" />}
        </span>
      </button>
    </InViewItem>
  );
}
