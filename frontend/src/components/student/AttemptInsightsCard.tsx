'use client';

import Link from 'next/link';

export type AttemptInsights = {
  model_version: string;
  topics: {
    topic_id: number;
    title: string;
    correct: number;
    total: number;
    mastery_before?: number;
    mastery_after?: number;
  }[];
  twin_updated: boolean;
  next_action: { action_type: string; reason: string; topic: string | null };
};

const ACTION_HREF: Record<string, string> = {
  revision: '/tests/revision',
  new_topic: '/study',
};

/** Test result by topic, how the learner's knowledge estimate moved, and the next step. */
export default function AttemptInsightsCard({ data }: { data: AttemptInsights }) {
  if (!data.topics.length) return null;
  const next = data.next_action;
  return (
    <section className="ps-card p-5 sm:p-6">
      <p className="ps-eyebrow text-[var(--text-muted)]">Mavzular kesimida</p>
      <h2 className="ps-display mt-1 text-[22px] sm:text-[26px]">Bilim holati qanday o&apos;zgardi</h2>
      <ul className="mt-4 space-y-3">
        {data.topics.map((t) => {
          const pct = Math.round((t.correct / t.total) * 100);
          const delta = t.mastery_before != null && t.mastery_after != null ? t.mastery_after - t.mastery_before : null;
          return (
            <li key={t.topic_id} className="text-sm">
              <div className="flex items-baseline justify-between gap-3">
                <span className="min-w-0 truncate font-semibold">{t.title}</span>
                <span className="shrink-0 text-xs text-[var(--text-muted)]">
                  {t.correct}/{t.total} to&apos;g&apos;ri
                  {delta != null && (
                    <b className={delta >= 0 ? 'ml-2 text-[var(--ps-green)]' : 'ml-2 text-[var(--ps-coral)]'}>
                      {delta >= 0 ? '+' : ''}{delta}%
                    </b>
                  )}
                </span>
              </div>
              <div className="mt-1 h-2 overflow-hidden rounded-full bg-[var(--border-strong)]/40" role="img"
                aria-label={`${t.title}: ${t.correct} / ${t.total} to'g'ri`}>
                <div className={pct >= 60 ? 'h-full rounded-full bg-[var(--ps-green)]' : 'h-full rounded-full bg-[var(--ps-coral)]'}
                  style={{ width: `${Math.max(3, pct)}%` }} />
              </div>
            </li>
          );
        })}
      </ul>
      {!data.twin_updated && (
        <p className="mt-3 text-xs text-[var(--text-muted)]">Bilim holati hozir yangilanmoqda — sahifani birozdan keyin yangilang.</p>
      )}
      <div className="mt-5 rounded-2xl bg-[var(--ps-paper)] p-4 text-sm">
        <p className="font-semibold">Keyingi qadam{next.topic ? `: ${next.topic}` : ''}</p>
        <p className="mt-1 text-[var(--text-secondary)]">{next.reason}</p>
        <Link href={ACTION_HREF[next.action_type] ?? '/dashboard'} className="mt-2 inline-block text-xs font-bold underline">
          Boshlash
        </Link>
      </div>
    </section>
  );
}
