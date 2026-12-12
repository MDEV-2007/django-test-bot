'use client';

import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';

export type RecentTest = { id: number; test__title: string | null; score: number | null; completed_at: string };

/** Oxirgi 10 ta tugatilgan test balli — ustunli grafik (eskidan yangiga). */
export default function ScoreTrendCard({ recent }: { recent?: RecentTest[] }) {
  const points = [...(recent || [])]
    .filter((r) => r.score != null)
    .reverse()
    .map((r, i) => ({
      n: i + 1,
      score: Math.round(r.score as number),
      title: r.test__title || 'Test',
      date: new Date(r.completed_at).toLocaleDateString('uz-UZ', { day: 'numeric', month: 'short' }),
    }));

  return (
    <div data-tour="home-trend" className="h-full rounded-[28px] bg-card p-5">
      <p className="text-[11px] font-bold uppercase tracking-wider text-muted-foreground">Natijalar dinamikasi</p>
      <h2 className="text-lg font-bold">{points.length > 0 ? `Oxirgi ${points.length} ta test` : "Oxirgi testlar"}</h2>

      {points.length === 0 ? (
        <p className="mt-6 rounded-3xl border-2 border-dashed border-[var(--border-strong)] px-5 py-8 text-center text-sm text-[var(--text-muted)]">
          Test yechganingizdan keyin natijalaringiz grafigi shu yerda paydo bo&apos;ladi.
        </p>
      ) : (
        <div className="mt-4 h-40 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={points} margin={{ top: 8, right: 0, bottom: 0, left: 0 }}>
              <XAxis dataKey="n" tickLine={false} axisLine={false} tick={{ fontSize: 11, fill: 'var(--text-muted)' }} />
              <YAxis hide domain={[0, 100]} />
              <Tooltip
                cursor={{ fill: 'var(--surface-hover)' }}
                formatter={(v) => [`${v}%`, 'Ball']}
                labelFormatter={(_, p) => (p?.[0] ? `${p[0].payload.title} · ${p[0].payload.date}` : '')}
                contentStyle={{ borderRadius: 12, border: '1px solid var(--border-card)', background: 'var(--surface-card)', fontSize: 12 }}
              />
              <Bar dataKey="score" fill="#B8ABF7" radius={8} maxBarSize={22} minPointSize={6} isAnimationActive={false} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
}
