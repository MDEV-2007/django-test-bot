'use client';

import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';

export type RecentTest = { id: number; test__title: string | null; score: number | null; completed_at: string };

/** Oxirgi 10 ta tugatilgan test balli — chiziqli grafik (eskidan yangiga). */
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
    <div data-tour="home-trend" className="ps-card ps-card-cream h-full p-6 sm:p-7">
      <p className="ps-eyebrow text-[var(--text-muted)]">Natijalar dinamikasi</p>
      <h2 className="ps-display mt-2 text-[28px] sm:text-[34px]">{points.length > 0 ? `Oxirgi ${points.length} ta test` : "Oxirgi testlar"}</h2>

      {points.length === 0 ? (
        <p className="mt-6 rounded-3xl border-2 border-dashed border-[var(--border-strong)] px-5 py-8 text-center text-sm text-[var(--text-muted)]">
          Test yechganingizdan keyin natijalaringiz grafigi shu yerda paydo bo&apos;ladi.
        </p>
      ) : (
        <div className="mt-5 h-56 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={points} margin={{ top: 8, right: 12, bottom: 0, left: -20 }}>
              <CartesianGrid vertical={false} stroke="var(--border-strong)" strokeOpacity={0.4} />
              <XAxis dataKey="n" tickLine={false} axisLine={false} tick={{ fontSize: 11, fill: 'var(--text-muted)' }} />
              <YAxis domain={[0, 100]} ticks={[0, 25, 50, 75, 100]} tickLine={false} axisLine={false} tick={{ fontSize: 11, fill: 'var(--text-muted)' }} unit="%" />
              <Tooltip
                cursor={{ stroke: 'var(--border-strong)' }}
                formatter={(v) => [`${v}%`, 'Ball']}
                labelFormatter={(_, p) => (p?.[0] ? `${p[0].payload.title} · ${p[0].payload.date}` : '')}
                contentStyle={{ borderRadius: 12, border: '1px solid var(--border-card)', fontSize: 12 }}
              />
              <Line
                type="monotone"
                dataKey="score"
                stroke="var(--ps-purple)"
                strokeWidth={3}
                dot={{ r: 4, fill: 'var(--ps-purple)', strokeWidth: 0 }}
                activeDot={{ r: 6 }}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
}
