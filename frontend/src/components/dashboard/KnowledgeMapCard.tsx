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

/* Har bir mavzu — xaritadagi "hudud". Rang o'zlashtirish darajasini bildiradi. */
const LEVELS = [
  { key: 'mastered', label: "O'zlashtirilgan", tile: 'bg-[var(--ps-purple)] text-white', dot: 'bg-[var(--ps-purple)]' },
  { key: 'good', label: 'Yaxshi (70%+)', tile: 'bg-[var(--ps-green)] text-white', dot: 'bg-[var(--ps-green)]' },
  { key: 'mid', label: "O'rtacha (40–70%)", tile: 'bg-[var(--ps-orange)] text-[var(--ps-ink-solid)]', dot: 'bg-[var(--ps-orange)]' },
  { key: 'weak', label: 'Zaif (<40%)', tile: 'bg-[var(--ps-coral)] text-white', dot: 'bg-[var(--ps-coral)]' },
  { key: 'est', label: 'Taxminiy', tile: 'border-2 border-dashed border-[var(--border-strong)] bg-[var(--ps-paper)] text-[var(--text-secondary)]', dot: 'border-2 border-dashed border-[var(--text-muted)]' },
] as const;

type Item = KnowledgeMap['items'][number];
const levelOf = (t: Item) =>
  t.is_estimate ? 'est' : t.mastery >= MASTERED_AT ? 'mastered' : t.mastery >= 70 ? 'good' : t.mastery >= 40 ? 'mid' : 'weak';

/** Mavzular bo'yicha bilim xaritasi. Dalil kam bo'lsa foiz aniq ko'rsatilmaydi — "taxminiy". */
export default function KnowledgeMapCard({ map, subjectName }: { map: KnowledgeMap; subjectName?: string | null }) {
  // Aniq baholanganlar avval (kuchlidan zaifga), taxminiylar oxirida.
  const items = [...(map.items || [])].sort(
    (a, b) => Number(a.is_estimate) - Number(b.is_estimate) || b.mastery - a.mastery,
  );
  const counts = Object.fromEntries(LEVELS.map((l) => [l.key, items.filter((t) => levelOf(t) === l.key).length]));

  return (
    <div className="ps-card relative h-full overflow-hidden !rounded-hero p-6 sm:p-7">
      {/* Xarita foni: nuqtali to'r */}
      <div aria-hidden className="ps-dots pointer-events-none absolute inset-0 text-[var(--text-faint)] opacity-[0.12]" />
      <span aria-hidden className="pointer-events-none absolute -right-16 -top-16 size-52 rounded-full bg-[var(--ps-green)] opacity-10" />

      <div className="relative flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="ps-eyebrow text-[var(--text-muted)]">Bilim xaritasi</p>
          <h2 className="ps-display mt-2 text-[28px] sm:text-[34px]">
            Mavzular <span className="text-[var(--ps-green)]">xaritasi</span>
          </h2>
        </div>
        {items.length > 0 && (
          <p className="text-right">
            <span className="ps-num block text-[36px] leading-none">{items.length}</span>
            <span className="text-[11px] font-semibold text-[var(--text-muted)]">ta mavzu</span>
          </p>
        )}
      </div>

      {items.length === 0 ? (
        <p className="relative mt-6 rounded-3xl border-2 border-dashed border-[var(--border-strong)] px-5 py-8 text-center text-sm text-[var(--text-muted)]">
          {subjectName ? `${subjectName} fanidan test` : 'Test'} yechganingizdan keyin har bir mavzu bo&apos;yicha
          bilim darajangiz shu yerda paydo bo&apos;ladi.
        </p>
      ) : (
        <>
          {/* Legenda */}
          <div className="relative mt-4 flex flex-wrap gap-x-4 gap-y-1.5 text-[11.5px] font-semibold text-[var(--text-muted)]">
            {LEVELS.filter((l) => counts[l.key] > 0).map((l) => (
              <span key={l.key} className="inline-flex items-center gap-1.5">
                <span className={cn('size-3 rounded-[4px]', l.dot)} />
                {l.label} · {counts[l.key]}
              </span>
            ))}
          </div>

          {/* Hududlar */}
          <ul className="relative mt-4 grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-2 min-[1792px]:grid-cols-4">
            {items.map((t) => {
              const lv = LEVELS.find((l) => l.key === levelOf(t))!;
              return (
                <li
                  key={t.topic_id}
                  title={t.title}
                  role="img"
                  aria-label={t.is_estimate ? `${t.title}: ma'lumot hali kam, taxminan ${t.mastery}%` : `${t.title}: o'zlashtirish ${t.mastery}%`}
                  className={cn('flex min-h-[88px] flex-col justify-between rounded-2xl p-3 transition-transform hover:-translate-y-0.5', lv.tile)}
                >
                  <span className="line-clamp-2 text-[12.5px] font-bold leading-snug">{t.title}</span>
                  <span className="mt-2 flex items-end justify-between gap-2">
                    {t.is_estimate ? (
                      <span className="text-[11px] font-semibold opacity-80">taxminiy · {t.attempts} javob</span>
                    ) : t.mastery >= MASTERED_AT ? (
                      // A rounded "100%" reads as "knows everything"; it is only a high probability.
                      <span className="text-[11px] font-bold opacity-90">O&apos;zlashtirilgan</span>
                    ) : (
                      <span className="ps-num text-[22px] leading-none">{t.mastery}<span className="text-[0.55em] opacity-70">%</span></span>
                    )}
                  </span>
                </li>
              );
            })}
          </ul>
        </>
      )}

      {items.some((t) => t.is_estimate) && (
        <p className="relative mt-4 text-xs text-[var(--text-muted)]">
          &quot;Taxminiy&quot; — javoblar hali kam, natija aniq emas. Ko&apos;proq yechgan sari baho aniqlashadi.
        </p>
      )}
    </div>
  );
}
