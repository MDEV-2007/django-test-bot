'use client';

import Link from 'next/link';
import { ArrowUpRight, Gift } from 'lucide-react';
import Ildizbek from '@/components/ildizbek/Ildizbek';
import { ILDIZBEK_STAGES, getIldizbekState } from '@/lib/ildizbek';
import { cn } from '@/lib/utils';

/* Dashboard kartasi: Ildizbek o'quvchining bugungi holatiga qarab gapiradi va
   seriya bo'yicha o'sish bosqichlarini ko'rsatadi. */
export default function IldizbekCard({
  streak,
  lastActiveDate,
  freezeCount,
  onChestClick,
}: {
  streak: number;
  lastActiveDate?: string | null;
  freezeCount?: number;
  /** Berilsa "Kunlik sandiq" tugmasi chiqadi (sandiq holati modalini ochadi). */
  onChestClick?: () => void;
}) {
  const st = getIldizbekState({ streak, lastActiveDate, freezeCount });
  const alert = st.status === 'urgent' || st.status === 'broken';

  return (
    <section
      aria-label="Ildizbek"
      className={cn(
        'ps-card relative overflow-hidden !rounded-card p-5 sm:p-6',
        alert && 'ring-2 ring-[var(--ps-coral)]/40',
      )}
    >
      <div className="flex flex-col items-center gap-4 sm:flex-row sm:items-center sm:gap-6">
        <Ildizbek mood={st.mood} size={132} className="shrink-0" />

        <div className="min-w-0 flex-1 text-center sm:text-left">
          {/* Gap pufagi */}
          <div className="relative rounded-2xl bg-[var(--ps-green)]/15 px-4 py-3">
            <span
              aria-hidden
              className="absolute -top-2 left-1/2 size-4 -translate-x-1/2 rotate-45 bg-[var(--ps-green)]/15 sm:-left-2 sm:top-1/2 sm:-translate-y-1/2 sm:translate-x-0"
            />
            <p className="text-lg font-black leading-tight text-[var(--text-primary)]">{st.title}</p>
            <p className="mt-1 text-sm leading-relaxed text-[var(--text-secondary)]">{st.message}</p>
          </div>

          <div className="mt-3 flex flex-wrap items-center justify-center gap-2 sm:justify-start">
            {st.cta && (
              <Link href={st.cta.href} className="ps-btn ps-btn-ink !min-h-10 !text-[13px] inline-flex">
                {st.cta.label}
                <span className="ps-btn-arrow !size-[26px] !-mr-2">
                  <ArrowUpRight className="size-3.5" />
                </span>
              </Link>
            )}
            {onChestClick && (
              <button type="button" onClick={onChestClick} className="ps-btn ps-btn-ghost !min-h-10 cursor-pointer !text-[13px]">
                <Gift className="size-4" /> Kunlik sandiq
              </button>
            )}
          </div>
        </div>

        {/* O'sish bosqichlari */}
        <ol className="flex shrink-0 items-end gap-1.5 sm:flex-col sm:items-stretch sm:gap-1" aria-label="O'sish bosqichlari">
          {ILDIZBEK_STAGES.map((s) => {
            const reached = st.effectiveStreak >= s;
            const current = st.stage === s && st.status !== 'broken' && st.status !== 'new';
            return (
              <li
                key={s}
                className={cn(
                  'flex flex-col items-center gap-0.5 rounded-xl px-1.5 py-1 sm:flex-row sm:gap-2',
                  current && 'bg-[var(--ps-green)]/20',
                  !reached && 'opacity-40 grayscale',
                )}
                aria-current={current ? 'step' : undefined}
              >
                <Ildizbek stage={s} size={36} animate={false} />
                <span className="text-[11px] font-bold text-[var(--text-secondary)]">
                  {s === 14 ? '14+' : s} kun
                </span>
              </li>
            );
          })}
        </ol>
      </div>
    </section>
  );
}
