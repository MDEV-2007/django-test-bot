'use client';

import Link from 'next/link';
import { Bar, CartesianGrid, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';

export type DailyPoint = { date: string; count: number; avg: number; accuracy?: number | null };

/** Kunlik yechilgan testlar (ustun) va topilgan savollar foizi (chiziq) — oxirgi 14 kun. */
export default function DailyResultsCard({ daily }: { daily: DailyPoint[] }) {
  const data = daily.map((d) => ({ ...d, accuracy: d.accuracy ?? null }));
  const totalTests = daily.reduce((s, d) => s + d.count, 0);
  const days = daily.filter((d) => d.accuracy != null);
  const avgAcc = days.length ? Math.round(days.reduce((s, d) => s + (d.accuracy as number), 0) / days.length) : null;
  const today = daily[daily.length - 1];

  return (
    <section data-tour="progress-daily" className="ps-card relative overflow-hidden !rounded-hero p-5 sm:p-7">
      <span aria-hidden className="pointer-events-none absolute -right-16 -top-16 size-52 rounded-full bg-[var(--ps-purple)] opacity-10" />
      <div className="relative flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="ps-eyebrow text-[var(--text-muted)]">Kunlik natijalar</p>
          <h2 className="ps-display mt-2 text-[28px] sm:text-[34px]">Oxirgi 14 kun</h2>
        </div>
      </div>

      <div className="relative mt-4 grid grid-cols-3 gap-2 sm:max-w-md">
        {[
          { label: 'Bugun', value: `${today?.count ?? 0} ta` },
          { label: '14 kunda', value: `${totalTests} ta` },
          { label: 'Aniqlik', value: avgAcc != null ? `${avgAcc}%` : '—' },
        ].map((k) => (
          <div key={k.label} className="rounded-2xl bg-[var(--ps-neutral)] px-3 py-2.5">
            <p className="text-[11px] font-semibold text-[var(--text-muted)]">{k.label}</p>
            <p className="ps-num mt-0.5 text-[20px] leading-none">{k.value}</p>
          </div>
        ))}
      </div>

      {totalTests === 0 ? (
        <div className="relative mt-4 flex flex-col items-center gap-3 rounded-2xl border border-dashed border-[var(--border-strong)] px-4 py-8 text-center">
          <p className="text-[13px] text-[var(--text-muted)]">Test yechganingizdan keyin kunlik natijalaringiz shu yerda grafik bo&apos;lib chiziladi.</p>
          <Link href="/tests" className="ps-btn ps-btn-ink !min-h-10">Test yechish</Link>
        </div>
      ) : (
      <>

      <div className="relative mt-5 flex items-center gap-4 text-[12px] font-semibold text-[var(--text-muted)]">
        <span className="inline-flex items-center gap-1.5"><span className="h-0.5 w-4 rounded bg-[var(--ps-purple)]" /> Topilgan savollar, %</span>
        <span className="inline-flex items-center gap-1.5"><span className="size-2.5 rounded-sm bg-[var(--ps-orange)]" /> Yechilgan testlar</span>
      </div>

      <div className="relative mt-3 h-56 w-full sm:h-64">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={data} margin={{ top: 8, right: 4, bottom: 0, left: -18 }}>
            <CartesianGrid vertical={false} stroke="var(--border-strong)" strokeOpacity={0.4} />
            <XAxis dataKey="date" tickLine={false} axisLine={false} tick={{ fontSize: 11, fill: 'var(--text-muted)' }} interval="preserveStartEnd" />
            <YAxis yAxisId="acc" domain={[0, 100]} ticks={[0, 25, 50, 75, 100]} tickLine={false} axisLine={false} tick={{ fontSize: 11, fill: 'var(--text-muted)' }} unit="%" />
            <YAxis yAxisId="cnt" orientation="right" allowDecimals={false} hide />
            <Tooltip
              cursor={{ stroke: 'var(--border-strong)' }}
              contentStyle={{ borderRadius: 12, border: '1px solid var(--border-card)', fontSize: 12 }}
              formatter={(v, name) => (name === 'accuracy' ? [v == null ? '—' : `${v}%`, 'Topilgan savollar'] : [v, 'Yechilgan testlar'])}
            />
            <Bar yAxisId="cnt" dataKey="count" name="count" fill="var(--ps-orange)" fillOpacity={0.85} radius={[6, 6, 0, 0]} maxBarSize={22} />
            <Line
              yAxisId="acc"
              type="monotone"
              dataKey="accuracy"
              name="accuracy"
              stroke="var(--ps-purple)"
              strokeWidth={3}
              connectNulls
              dot={{ r: 4, fill: 'var(--ps-purple)', strokeWidth: 0 }}
              activeDot={{ r: 6 }}
            />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
      </>
      )}
    </section>
  );
}
