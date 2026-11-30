'use client';

import { cn } from '@/lib/utils';

export type KnowledgeMap = {
  model_version: string;
  low_confidence: number;
  items: {
    topic_id: number;
    title: string;
    /** BKT o'zlashtirish ehtimoli, 0-100. */
    mastery: number;
    /** 0-1: dalil qanchalik yetarli (mastery bilan bir xil narsa emas). */
    confidence: number;
    is_estimate: boolean;
    attempts: number;
    last_practiced_at: string | null;
  }[];
};

const MASTERED_AT = 95;

/** Mavzular bo'yicha bilim xaritasi. Dalil kam bo'lsa foiz aniq ko'rsatilmaydi — "taxminiy". */
export default function KnowledgeMapCard({ map, subjectName }: { map: KnowledgeMap; subjectName?: string | null }) {
  const items = map.items || [];
  return (
    <div className="ps-card ps-card-cream h-full p-6 sm:p-7">
      <p className="ps-eyebrow text-[var(--text-muted)]">Bilim xaritasi</p>
      <h2 className="ps-display mt-2 text-[28px] sm:text-[34px]">Mavzular bo&apos;yicha holat</h2>

      {items.length === 0 ? (
        <p className="mt-6 rounded-3xl border-2 border-dashed border-[var(--border-strong)] px-5 py-8 text-center text-sm text-[var(--text-muted)]">
          {subjectName ? `${subjectName} fanidan test` : 'Test'} yechganingizdan keyin har bir mavzu bo&apos;yicha
          bilim darajangiz shu yerda paydo bo&apos;ladi.
        </p>
      ) : (
        <ul className="mt-5 space-y-3.5">
          {items.map((t) => (
            <li key={t.topic_id}>
              <div className="flex items-baseline justify-between gap-3 text-sm">
                <span className="min-w-0 truncate font-semibold">{t.title}</span>
                {t.is_estimate ? (
                  <span className="shrink-0 rounded-full bg-[var(--ps-orange)]/15 px-2.5 py-0.5 text-xs font-semibold text-[var(--ps-orange)]">
                    taxminiy · {t.attempts} javob
                  </span>
                ) : t.mastery >= MASTERED_AT ? (
                  // A rounded "100%" reads as "knows everything"; it is only a high probability.
                  <span className="shrink-0 rounded-full bg-[var(--ps-purple)]/15 px-2.5 py-0.5 text-xs font-semibold text-[var(--ps-purple)]">
                    O&apos;zlashtirilgan
                  </span>
                ) : (
                  <span className="ps-num shrink-0 text-base">{t.mastery}%</span>
                )}
              </div>
              <div
                className="mt-1.5 h-2 overflow-hidden rounded-full bg-[var(--border-strong)]/40"
                role="img"
                aria-label={
                  t.is_estimate
                    ? `${t.title}: ma'lumot hali kam, taxminan ${t.mastery}%`
                    : `${t.title}: o'zlashtirish ${t.mastery}%`
                }
              >
                <div
                  className={cn('h-full rounded-full', t.is_estimate ? 'bg-[var(--ps-orange)]/40' : 'bg-[var(--ps-purple)]')}
                  style={{ width: `${Math.max(2, Math.min(100, t.mastery))}%` }}
                />
              </div>
            </li>
          ))}
        </ul>
      )}

      {items.some((t) => t.is_estimate) && (
        <p className="mt-5 text-xs text-[var(--text-muted)]">
          &quot;Taxminiy&quot; — javoblar hali kam, natija aniq emas. Ko&apos;proq yechgan sari baho aniqlashadi.
        </p>
      )}
    </div>
  );
}
