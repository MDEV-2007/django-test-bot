'use client';

import React from 'react';
import { useRouter } from 'next/navigation';
import { ArrowLeft, Coins, Zap, Check, X, type LucideIcon } from 'lucide-react';
import { cn } from '@/lib/utils';

/* ─────────────────────────────────────────────────────────────
   Mini o'yinlar uchun umumiy Pastel Studio qismlari
   (/games/map, /games/character, /games/timeline).
   ───────────────────────────────────────────────────────────── */

type Tone = 'purple' | 'orange' | 'blue' | 'green' | 'coral';

const TONE: Record<Tone, { bg: string; on: string; soft: string }> = {
  purple: { bg: 'bg-[var(--ps-purple)]', on: 'text-white', soft: 'text-[var(--ps-purple)]' },
  orange: { bg: 'bg-[var(--ps-orange)]', on: 'text-[var(--ps-ink-solid)]', soft: 'text-[var(--ps-orange)]' },
  blue: { bg: 'bg-[var(--ps-blue)]', on: 'text-[var(--ps-ink-solid)]', soft: 'text-[var(--ps-blue)]' },
  green: { bg: 'bg-[var(--ps-green)]', on: 'text-white', soft: 'text-[var(--ps-green)]' },
  coral: { bg: 'bg-[var(--ps-coral)]', on: 'text-white', soft: 'text-[var(--ps-coral)]' },
};

export function GameHero({
  tone,
  icon: Icon,
  eyebrow,
  title,
  accent,
  description,
  xp,
  coins,
}: {
  tone: Tone;
  icon: LucideIcon;
  eyebrow: string;
  title: string;
  accent: string;
  description: string;
  xp: number;
  coins: number;
}) {
  const router = useRouter();
  const tint = { purple: 'bg-lilac', orange: 'bg-butter', blue: 'bg-lilac', green: 'bg-mint', coral: 'bg-peach' }[tone];
  return (
    <section className="space-y-4">
      <div className="flex items-center justify-between gap-3">
        <button type="button" onClick={() => router.back()} aria-label="Orqaga" className="flex size-12 cursor-pointer items-center justify-center rounded-full bg-[var(--surface-card)]">
          <ArrowLeft className="size-5" />
        </button>
        <span className="rounded-full bg-butter px-3 py-1.5 text-xs font-bold">
          +{xp} XP · {coins} tanga <span className="font-medium">/ to&apos;g&apos;ri javob</span>
        </span>
      </div>
      <div className={cn('rounded-[32px] p-5 sm:p-6', tint)}>
        <span className="flex items-center gap-1.5 rounded-full bg-ink px-3 py-1 text-[11px] font-bold uppercase text-white">
          <Icon className="size-3.5" /> {eyebrow}
        </span>
        <h1 className="ps-display mt-3 text-[2rem]">{title} {accent}</h1>
        <p className="mt-2 max-w-xl text-sm leading-relaxed text-[var(--text-secondary)]">{description}</p>
      </div>
    </section>
  );
}

export function SubjectChips({
  subjects,
  value,
  onChange,
}: {
  subjects: { slug: string; name: string }[];
  value: string | null;
  onChange: (slug: string) => void;
}) {
  if (subjects.length === 0) return null;
  return (
    <div className="no-scrollbar -mx-1 flex items-center gap-2 overflow-x-auto px-1 pb-1">
      {subjects.map((s) => {
        const active = value === s.slug;
        return (
          <button
            key={s.slug}
            type="button"
            onClick={() => onChange(s.slug)}
            className={cn(
              'shrink-0 cursor-pointer rounded-full px-4 py-2 text-[13px] font-bold transition-all',
              active
                ? 'bg-[var(--ps-ink-solid)] text-[var(--ps-on-ink)] dark:bg-[var(--ps-on-ink)] dark:text-[var(--ps-ink-solid)]'
                : 'bg-[var(--ps-paper)] text-[var(--text-secondary)] shadow-sm hover:-translate-y-0.5',
            )}
          >
            {s.name}
          </button>
        );
      })}
    </div>
  );
}

export function GameEmpty({ icon: Icon, text }: { icon: LucideIcon; text: string }) {
  return (
    <div className="ps-card flex flex-col items-center gap-3 !rounded-hero px-6 py-14 text-center">
      <span className="inline-flex size-14 items-center justify-center rounded-full bg-[var(--ps-neutral)] text-[var(--text-muted)]">
        <Icon className="size-6" />
      </span>
      <p className="text-[14px] font-semibold text-[var(--text-muted)]">{text}</p>
    </div>
  );
}

export function GameSkeleton() {
  return <div className="h-80 w-full animate-pulse rounded-hero bg-[var(--ps-paper)]/70" />;
}

/** Natija banneri: to'g'ri — yashil, xato — qizil. Mukofot 0 bo'lsa (kunlik limit) shuni aytadi. */
export function ResultBanner({
  correct,
  title,
  xp,
  coins,
  children,
}: {
  correct: boolean;
  title: string;
  xp?: number;
  coins?: number;
  children?: React.ReactNode;
}) {
  return (
    <div className={cn('relative overflow-hidden rounded-card p-5 text-white', correct ? 'bg-[var(--ps-green)]' : 'bg-[var(--ps-coral)]')}>
      <span aria-hidden className="absolute -right-8 -top-10 size-32 rounded-full bg-white/15" />
      <div className="relative flex items-start gap-3">
        <span className="inline-flex size-11 shrink-0 items-center justify-center rounded-full bg-[var(--ps-on-ink)]">
          {correct ? <Check className="size-5 stroke-[3] text-[var(--ps-green)]" /> : <X className="size-5 stroke-[3] text-[var(--ps-coral)]" />}
        </span>
        <div className="min-w-0 flex-1">
          <p className="font-[family-name:var(--font-grotesk)] text-[19px] font-bold leading-tight">{title}</p>
          {correct && (
            <p className="mt-1 text-[13px] font-semibold text-white/85">
              {xp ? <>+{xp} XP · +{coins ?? 0} tanga qo&apos;shildi</> : "Bugungi mukofot limiti tugagan — mashq davom etaveradi"}
            </p>
          )}
          {children && <div className="mt-2 text-[13.5px] text-white/90">{children}</div>}
        </div>
      </div>
    </div>
  );
}

export const LETTERS = ['A', 'B', 'C', 'D', 'E', 'F'];
