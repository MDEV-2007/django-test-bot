'use client';

import Link from 'next/link';
import { ArrowUpRight, Timer } from 'lucide-react';
import { useApiQuery } from '@/lib/api-cache';
import { uzDate } from '@/lib/tutor';

type ExamOverview = {
  exam_target: string;
  exam_date: string | null;
  days_left: number | null;
  subjects: {
    subject: { id: number; name: string };
    measured_topics: number;
    weak_topics: { title: string; mastery: number }[];
    steps: { kind: string; title: string; href: string; reason: string }[];
  }[];
  plan: { id: number; title: string; period_end: string; progress: { completed: number; total: number } } | null;
  note: string;
};

/** Imtihonga tayyorgarlik: faqat haqiqiy ma'lumot (Twin, reja). Ball bashorati ataylab yo'q. */
export default function ExamPrepCard() {
  const { data } = useApiQuery<ExamOverview>('/api/tutor/exam/');
  if (!data || data.subjects.length === 0) return null;

  return (
    <section aria-label="Imtihonga tayyorgarlik" className="mt-6 w-full rounded-2xl bg-black/[0.03] p-4 text-left ring-1 ring-black/[0.05] dark:bg-white/[0.04] dark:ring-white/10">
      <p className="flex items-center gap-1.5 text-[13px] font-semibold">
        <Timer className="size-4 text-[var(--ps-green-deep)]" aria-hidden /> Imtihonga tayyorgarlik
        {data.days_left !== null && data.exam_date && (
          <span className="ml-auto text-[12px] font-normal text-[var(--text-secondary)]">
            {uzDate(data.exam_date, false)} · {data.days_left} kun qoldi
          </span>
        )}
      </p>
      {data.plan && (
        <p className="mt-1 text-[12px] text-[var(--text-secondary)]">
          {data.plan.title}: {data.plan.progress.completed}/{data.plan.progress.total} vazifa
        </p>
      )}
      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        {data.subjects.map((s) => (
          <div key={s.subject.id}>
            <p className="text-[12.5px] font-semibold">{s.subject.name}</p>
            <ul className="mt-1 space-y-1">
              {s.steps.slice(0, 3).map((st) => (
                <li key={st.href + st.title}>
                  <Link href={st.href} className="group flex items-start gap-1 text-[12.5px] hover:text-[var(--ps-green-deep)]">
                    <ArrowUpRight className="mt-0.5 size-3.5 shrink-0" aria-hidden />
                    <span>
                      {st.title}
                      <span className="block text-[11px] text-[var(--text-muted)]">{st.reason}</span>
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
      <p className="mt-3 text-[11px] text-[var(--text-muted)]">{data.note}</p>
    </section>
  );
}
