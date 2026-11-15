'use client';

import { useEffect, useState } from 'react';
import { ErrorNote, Metric, PageTitle, Panel, PanelHeader, SkeletonRows } from '@/components/ads/ui';
import { ApiError, apiFetch } from '@/lib/api-client';

type Insights = {
  window_days: number;
  min_group_size: number;
  regional_interest: { region: string; approx_active_students: number }[];
  subject_demand: { subject: string; approx_learners: number }[];
  platform_benchmarks: { avg_ctr: number | null; avg_click_to_lead: number | null; avg_lead_to_enrolled: number | null } | null;
  platform_benchmarks_note: string | null;
  your_engagement: { ctr: number | null; click_to_lead: number | null; lead_to_enrolled: number | null };
};

const pct = (v: number | null | undefined) => (v === null || v === undefined ? 'N/A' : `${v}%`);

function Bars({ rows }: { rows: { label: string; value: number }[] }) {
  const max = Math.max(1, ...rows.map((r) => r.value));
  return (
    <ul className="space-y-2 px-5 py-4 text-[13px]">
      {rows.map((r) => (
        <li key={r.label} className="grid grid-cols-[140px_1fr_70px] items-center gap-3">
          <span className="truncate">{r.label}</span>
          <span className="h-2 rounded-full bg-[var(--surface-hover)]">
            <span className="block h-2 rounded-full bg-[var(--brand)]" style={{ width: `${(r.value / max) * 100}%` }} />
          </span>
          <span className="text-right text-[var(--text-muted)]">~{r.value.toLocaleString('uz-UZ')}</span>
        </li>
      ))}
    </ul>
  );
}

export default function InsightsPage() {
  const [data, setData] = useState<Insights | null>(null);
  const [error, setError] = useState('');
  const [closed, setClosed] = useState(false);
  useEffect(() => {
    apiFetch<Insights>('/api/v1/advertiser/insights/').then(setData).catch((e) => {
      // 403 — bo'lim admin tomonidan hali yoqilmagan (b2b_insights_enabled): xato emas.
      if (e instanceof ApiError && e.status === 403) setClosed(true);
      else setError(e.message);
    });
  }, []);

  return (
    <>
      <PageTitle title="Insights" description="Faqat agregat va yaxlitlangan ko'rsatkichlar. Kichik guruhlar maxfiylik uchun ko'rsatilmaydi." />
      {error && <ErrorNote message={error} />}
      {closed && (
        <Panel>
          <PanelHeader title="Bu bo'lim tez orada ochiladi" />
          <p className="px-5 py-4 text-[14px] text-[var(--text-secondary)]">
            Hududiy qiziqish, fanlarga talab va platforma bo&apos;yicha taqqoslash shu yerda ko&apos;rinadi. Hozircha o&apos;z natijalaringizni Analitika bo&apos;limida ko&apos;ring.
          </p>
        </Panel>
      )}
      {!data ? (!error && !closed && <SkeletonRows rows={4} />) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-3">
            <Metric label="Sizning CTR" value={pct(data.your_engagement.ctr)}
              hint={data.platform_benchmarks ? `Platforma: ${pct(data.platform_benchmarks.avg_ctr)}` : undefined} />
            <Metric label="Bosish → lid" value={pct(data.your_engagement.click_to_lead)}
              hint={data.platform_benchmarks ? `Platforma: ${pct(data.platform_benchmarks.avg_click_to_lead)}` : undefined} />
            <Metric label="Lid → ro'yxat" value={pct(data.your_engagement.lead_to_enrolled)}
              hint={data.platform_benchmarks ? `Platforma: ${pct(data.platform_benchmarks.avg_lead_to_enrolled)}` : undefined} />
          </div>
          {data.platform_benchmarks_note && <p className="text-[13px] text-[var(--text-muted)]">{data.platform_benchmarks_note}</p>}
          <div className="grid gap-6 lg:grid-cols-2">
            <Panel>
              <PanelHeader title="Hududiy qiziqish" description={`Oxirgi ${data.window_days} kunda faol o'quvchilar`} />
              {data.regional_interest.length === 0
                ? <p className="px-5 py-4 text-[13px] text-[var(--text-muted)]">{data.min_group_size} tadan katta guruh hali yo&apos;q.</p>
                : <Bars rows={data.regional_interest.map((r) => ({ label: r.region, value: r.approx_active_students }))} />}
            </Panel>
            <Panel>
              <PanelHeader title="Fanlarga talab" description={`Oxirgi ${data.window_days} kunda test ishlaganlar`} />
              {data.subject_demand.length === 0
                ? <p className="px-5 py-4 text-[13px] text-[var(--text-muted)]">{data.min_group_size} tadan katta guruh hali yo&apos;q.</p>
                : <Bars rows={data.subject_demand.map((r) => ({ label: r.subject, value: r.approx_learners }))} />}
            </Panel>
          </div>
        </div>
      )}
    </>
  );
}
