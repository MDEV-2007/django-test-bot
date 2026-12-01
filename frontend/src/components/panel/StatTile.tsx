import { cn } from '@/lib/utils';

/* Pastel gradient KPI tile (the coloured category cards of the panel design): white text on a
   soft gradient, a thin sparkline or progress band at the bottom. */
export type StatTone = 'violet' | 'blue' | 'amber' | 'pink' | 'emerald' | 'sky';

const TONES: Record<StatTone, string> = {
  violet: 'from-violet-400 to-purple-500 shadow-violet-500/25',
  blue: 'from-indigo-400 to-blue-500 shadow-indigo-500/25',
  amber: 'from-amber-400 to-orange-400 shadow-amber-500/25',
  pink: 'from-pink-400 to-fuchsia-500 shadow-pink-500/25',
  emerald: 'from-emerald-400 to-teal-500 shadow-emerald-500/25',
  sky: 'from-sky-400 to-cyan-500 shadow-sky-500/25',
};

export function Sparkline({ values, className }: { values: number[]; className?: string }) {
  if (values.length < 2) return null;
  const max = Math.max(...values, 1);
  const pts = values.map((v, i) => `${(i / (values.length - 1)) * 100},${28 - (v / max) * 26}`).join(' ');
  return (
    <svg viewBox="0 0 100 30" preserveAspectRatio="none" className={cn('h-8 w-full', className)} aria-hidden>
      <polyline points={pts} fill="none" stroke="currentColor" strokeWidth="1.75" vectorEffect="non-scaling-stroke" />
    </svg>
  );
}

export default function StatTile({ tone, label, value, unit, children, series, progress }: {
  tone: StatTone;
  label: string;
  value: React.ReactNode;
  unit?: string;
  /** Extra lines under the value (change, note). Rendered in white. */
  children?: React.ReactNode;
  series?: number[];
  /** 0..1, drawn as the band at the bottom when there is no series. */
  progress?: number;
}) {
  return (
    <div className={cn('relative flex flex-col overflow-hidden rounded-2xl bg-gradient-to-br p-4 text-white shadow-lg', TONES[tone])}>
      <p className="text-[13px] font-semibold text-white/90">{label}</p>
      <p className="mt-1 text-2xl font-bold tabular-nums tracking-tight">
        {value}{unit && <span className="ml-1 text-sm font-medium text-white/80">{unit}</span>}
      </p>
      {children && <div className="mt-1 space-y-0.5 text-xs text-white/85">{children}</div>}
      {series
        ? <div className="mt-auto pt-2"><Sparkline values={series} className="text-white/90" /></div>
        : progress !== undefined && (
          <div className="mt-auto pt-3">
            <div className="h-1.5 overflow-hidden rounded-full bg-white/25">
              <div className="h-full rounded-full bg-white/90" style={{ width: `${Math.max(0, Math.min(1, progress)) * 100}%` }} />
            </div>
          </div>
        )}
    </div>
  );
}
