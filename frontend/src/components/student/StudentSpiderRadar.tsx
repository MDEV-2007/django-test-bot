'use client';

import React from 'react';
import { cn } from '@/lib/utils';

export type RadarAxisKey = 'subject_mastery' | 'logic' | 'speed' | 'accuracy' | 'writing' | 'consistency';

/** Server (`/api/analytics/` -> `skill_radar`) bergan o'q: qiymat bo'lmasa — ma'lumot yo'q. */
export type RadarAxis = {
  value: number | null;
  is_proxy: boolean;
  basis: string;
};

export type SkillRadar = {
  axes: Record<RadarAxisKey, RadarAxis>;
  overall: number | null;
  answered: number;
  has_data: boolean;
};

interface StudentSpiderRadarProps {
  /** undefined — yuklanmoqda; null — yuklab bo'lmadi. Soxta zaxira qiymatlar yo'q. */
  radar?: SkillRadar | null;
  className?: string;
}

const AXES: { key: RadarAxisKey; label: string }[] = [
  { key: 'subject_mastery', label: 'Fan bilimi' },
  { key: 'logic', label: 'Mantiq (ELO)' },
  { key: 'speed', label: 'Tezlik' },
  { key: 'accuracy', label: 'Aniqlik' },
  { key: 'writing', label: 'Esse (Writing)' },
  { key: 'consistency', label: 'Barqarorlik' },
];

function axisValue(radar: SkillRadar | null | undefined, key: RadarAxisKey): number | null {
  const v = radar?.axes?.[key]?.value;
  return typeof v === 'number' && !isNaN(v) ? v : null;
}

export default function StudentSpiderRadar({ radar, className }: StudentSpiderRadarProps) {
  // "Eng kuchli / zaif tomon" faqat test natijasi bo'lganda (bitta streak o'qidan xulosa yo'q).
  const measured = radar?.has_data
    ? AXES.map((a) => ({ ...a, value: axisValue(radar, a.key) })).filter(
        (a): a is typeof a & { value: number } => a.value !== null,
      )
    : [];
  const strongest = measured.length ? measured.reduce((a, b) => (b.value > a.value ? b : a)) : null;
  const weakest = measured.length > 1 ? measured.reduce((a, b) => (b.value < a.value ? b : a)) : null;
  const overall = radar?.overall ?? null;
  const hasProxy = AXES.some((a) => radar?.axes?.[a.key]?.is_proxy && axisValue(radar, a.key) !== null);

  return (
    <section className={cn('rounded-[28px] bg-ink p-4 text-white sm:p-5', className)}>
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-[11px] font-bold tracking-[0.08em] text-butter dark:text-[#FCE7A8]">KO&apos;NIKMA RADARI</p>
          <h3 className="mt-0.5 text-base font-bold">
            {radar === undefined
              ? 'Yuklanmoqda...'
              : radar === null
              ? "Ma'lumotni yuklab bo'lmadi"
              : radar.has_data
              ? `${radar.answered} ta javob asosida`
              : 'Hali yakunlangan test yo\'q'}
          </h3>
        </div>
        <p className="text-[#FCE7A8]">
          <span className="ps-num text-[32px] leading-none">{overall ?? '—'}</span> <span className="text-xs font-bold">OVR</span>
        </p>
      </div>

      <ul className="mt-3 space-y-2 rounded-2xl bg-[var(--surface-card)] p-3.5 text-[var(--text-primary)]">
        {AXES.map((axis) => {
          const val = axisValue(radar, axis.key);
          const isProxy = !!radar?.axes?.[axis.key]?.is_proxy;
          return (
            <li key={axis.key} title={radar?.axes?.[axis.key]?.basis || axis.label} className="flex items-center gap-3 text-[13px]">
              <span className="w-28 shrink-0 font-medium">{axis.label}</span>
              <span aria-hidden className="h-2 flex-1 overflow-hidden rounded-full bg-[var(--ds-track)]">
                <span className="block h-full rounded-full bg-[#6A55D6]" style={{ width: `${Math.max(0, Math.min(100, val ?? 0))}%` }} />
              </span>
              <span className="w-11 shrink-0 text-right font-bold tabular-nums">{val === null ? '—' : `${isProxy ? '≈' : ''}${val}%`}</span>
            </li>
          );
        })}
      </ul>

      <p className="mt-3 text-xs text-white/70">
        {strongest ? (
          <>
            Eng kuchli: {strongest.label} ({strongest.value}%)
            {weakest && weakest.key !== strongest.key && ` · O'sish kerak: ${weakest.label} (${weakest.value}%)`}
          </>
        ) : (
          'Test yeching — radar haqiqiy natijalaringiz asosida to\'ladi.'
        )}
        {hasProxy && ' ≈ — taxminiy, "—" — ma\'lumot yo\'q.'}
      </p>
    </section>
  );
}
