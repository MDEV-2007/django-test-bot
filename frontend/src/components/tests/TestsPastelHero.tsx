'use client';

/* /tests sahifasining yuqori qismi — dashboard bilan bir xil "Pastel Studio" uslubida.
   Faqat ko'rinish: barcha raqamlar va harakatlar sahifadan (real API va mavjud handlerlar) keladi. */

import { motion } from 'motion/react';
import { ArrowUpRight, type LucideIcon } from 'lucide-react';
import { cn } from '@/lib/utils';
import { startTour } from '@/components/tour/GuidedTour';

const EASE = [0.22, 1, 0.36, 1] as const;

export type PastelMode = {
  key: 'standard' | 'blitz' | 'stress' | 'sprint';
  icon: LucideIcon;
  title: string;
  subtitle: string;
  description: string;
  chips: string[];
  cta: string;
  stats: { value: React.ReactNode; label: string }[];
};

/* Har bir rejim o'z rangida (dizayn 05-ekran). */
const MODE_LOOK: Record<PastelMode['key'], { card: string; dark: boolean }> = {
  standard: { card: 'bg-ink text-white', dark: true },
  blitz: { card: 'bg-butter', dark: false },
  stress: { card: 'bg-peach', dark: false },
  sprint: { card: 'bg-mint', dark: false },
};

export function TestsHero({
  eyebrow,
  testsCount,
  subjectsCount,
  attempts,
  avgScore,
}: {
  eyebrow: string;
  testsCount?: number;
  subjectsCount?: number;
  attempts?: number;
  avgScore?: number;
}) {
  const fmt = (n?: number) => (n == null ? '—' : n.toLocaleString('uz-UZ'));
  const pct = avgScore == null ? 0 : Math.max(0, Math.min(100, Math.round(avgScore)));
  return (
    <section data-tour="tests-hero" className="rounded-[32px] bg-lilac p-5 sm:p-6">
      <div className="flex flex-wrap items-center gap-2">
        <span className="rounded-full bg-ink px-3 py-1.5 text-xs font-semibold text-white">{eyebrow}</span>
        <button type="button" onClick={() => startTour('tests')} className="cursor-pointer rounded-full bg-[var(--surface-card)] px-3 py-1.5 text-xs font-semibold">
          ? Qo&apos;llanma
        </button>
      </div>

      <div className="mt-4 flex items-center justify-between gap-4">
        <div className="min-w-0">
          <h1 className="text-[28px] font-bold sm:text-[32px]">Test rejimini tanlang</h1>
          <p className="mt-2 text-sm text-[var(--text-secondary)]">
            To&apos;liq baholash, tezkor sinov, real zal bosimi yoki kundalik sprint.
          </p>
        </div>
        <div
          className="hidden size-24 shrink-0 place-items-center rounded-full sm:grid"
          style={{ background: `conic-gradient(var(--text-primary) ${pct}%, var(--surface-card) 0)` }}
        >
          <div className="grid size-[76px] place-content-center rounded-full bg-lilac text-center">
            <span className="ps-num text-[22px] leading-none">{avgScore == null ? '—' : `${pct}%`}</span>
            <span className="text-[10px] font-semibold">o&apos;rtacha ball</span>
          </div>
        </div>
      </div>

      <div className="mt-4 grid grid-cols-3 gap-2">
        {[
          { value: fmt(testsCount), label: 'test' },
          { value: fmt(attempts), label: 'urinish' },
          { value: fmt(subjectsCount), label: 'fan' },
        ].map((k) => (
          <div key={k.label} className="rounded-2xl bg-[var(--surface-card)] px-2 py-3 text-center">
            <p className="ps-num text-[22px] leading-none">{k.value}</p>
            <p className="mt-1 text-xs text-[var(--text-muted)]">{k.label}</p>
          </div>
        ))}
      </div>
    </section>
  );
}

export function ModeBento({
  modes,
  activeKey,
  busyKey,
  onAction,
  t,
}: {
  modes: PastelMode[];
  activeKey: string;
  busyKey?: string | null;
  onAction: (key: PastelMode['key']) => void;
  t: (s: string) => string;
}) {
  return (
    <section aria-label="Test rejimlari" className="grid grid-cols-1 gap-4 lg:grid-cols-2">
      {modes.map((m, i) => {
        const look = MODE_LOOK[m.key];
        const active = m.key === activeKey && m.key !== 'sprint';
        const soft = look.dark ? 'bg-white/10' : 'bg-white/60 dark:bg-white/10';
        return (
          <motion.article
            key={m.key}
            data-tour={`mode-${m.key}`}
            className="min-w-0"
            initial={{ opacity: 0, y: 16 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            transition={{ duration: 0.45, ease: EASE, delay: (i % 2) * 0.06 }}
          >
            <div
              role="button"
              tabIndex={0}
              aria-pressed={m.key === 'sprint' ? undefined : active}
              onClick={() => onAction(m.key)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault();
                  onAction(m.key);
                }
              }}
              className={cn(
                'flex h-full cursor-pointer flex-col rounded-[28px] p-5 outline-none transition-transform hover:-translate-y-0.5 focus-visible:ring-4 focus-visible:ring-[var(--ring)]',
                look.card,
                active && 'ring-4 ring-[#8E7CE8]',
              )}
            >
              <div className="flex items-start justify-between gap-3">
                <p className="text-[11px] font-bold uppercase tracking-[0.08em] opacity-70">{t(m.subtitle)}</p>
                <span className="flex items-center gap-2">
                  {active && <span className={cn('rounded-full px-2.5 py-0.5 text-[11px] font-bold', soft)}>Tanlangan</span>}
                  <span className="ps-num text-[24px] leading-none opacity-30">{String(i + 1).padStart(2, '0')}</span>
                </span>
              </div>
              <h2 className="mt-2 text-[22px] font-bold">{t(m.title)}</h2>
              <p className="mt-1 text-[13px] leading-relaxed opacity-75">{m.description}</p>

              <div className="mt-4 grid grid-cols-3 gap-2">
                {m.stats.map((st) => (
                  <div key={st.label} className={cn('rounded-2xl px-3 py-2.5', soft)}>
                    <p className="ps-num truncate text-[20px] leading-tight">{st.value}</p>
                    <p className="truncate text-[11px] opacity-65">{st.label}</p>
                  </div>
                ))}
              </div>

              <div className="mt-3 flex flex-wrap gap-1.5">
                {m.chips.map((c) => (
                  <span key={c} className={cn('rounded-full px-2.5 py-1 text-[11px] font-semibold', soft)}>{c}</span>
                ))}
              </div>

              <div className="mt-auto pt-4">
                <button
                  type="button"
                  disabled={busyKey === m.key}
                  onClick={(e) => {
                    e.stopPropagation();
                    onAction(m.key);
                  }}
                  className={cn(
                    'flex w-full cursor-pointer items-center justify-between rounded-full py-1.5 pl-5 pr-1.5 text-[13px] font-bold disabled:opacity-60',
                    look.dark ? 'bg-white text-ink' : 'bg-ink text-white',
                  )}
                >
                  {t(m.cta)}
                  <span className={cn('grid size-8 place-items-center rounded-full text-ink', look.dark ? 'bg-butter' : 'bg-lilac')}>
                    <ArrowUpRight className="size-4" />
                  </span>
                </button>
              </div>
            </div>
          </motion.article>
        );
      })}
    </section>
  );
}

export function CatalogTitle({ children, right }: { children: React.ReactNode; right?: React.ReactNode }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-4 pt-4">
      <div>
        <p className="ps-eyebrow text-[var(--text-muted)]">Katalog</p>
        <h2 className="ps-display mt-1 text-[22px]">{children}</h2>
      </div>
      {right}
    </div>
  );
}
