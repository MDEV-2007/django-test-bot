'use client';

import { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import { usePathname, useRouter, useSearchParams } from 'next/navigation';
import { Area, AreaChart, CartesianGrid, XAxis, YAxis } from 'recharts';
import { ArrowDownRight, ArrowRight, ArrowUpRight, Minus, RefreshCw } from 'lucide-react';
import { apiFetch } from '@/lib/api-client';
import PageHeader from '@/components/panel/PageHeader';
import { ErrorState } from '@/components/panel/States';
import { ageHours, ageLabel, slaTone, useInbox } from '@/components/panel/inbox-store';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';
import { ChartContainer, ChartTooltip, ChartTooltipContent, type ChartConfig } from '@/components/ui/chart';
import { cn } from '@/lib/utils';

type Period = {
  active_learners: number; new_students: number; completed_attempts: number;
  activated: number; revenue: number; payers: number;
};
type Overview = {
  days: number;
  generated_at: string;
  current: Period;
  previous: Period;
  series: { dates: string[]; active_learners: number[]; new_students: number[]; completed_attempts: number[] };
  activation_funnel: {
    window_days: number;
    steps: { key: string; label: string; users: number }[];
    day2_return: { eligible: number; returned: number };
  };
};

const RANGES = [7, 30, 90] as const;
const num = new Intl.NumberFormat('uz-UZ');
const som = (v: number) => `${num.format(v)} so'm`;

const chartConfig = {
  active_learners: { label: "Faol o'quvchilar", color: '#34d399' },
  completed_attempts: { label: 'Yakunlangan testlar', color: '#60a5fa' },
} satisfies ChartConfig;

/** Change against the previous period. Small bases get the absolute change only:
 *  1 -> 2 is "+1", never "+100%". */
function Delta({ cur, prev, money = false }: { cur: number; prev: number; money?: boolean }) {
  const diff = cur - prev;
  if (diff === 0) {
    return <span className="inline-flex items-center gap-0.5 text-xs text-muted-foreground"><Minus className="size-3" /> o&apos;zgarishsiz</span>;
  }
  const up = diff > 0;
  const abs = money ? som(Math.abs(diff)) : num.format(Math.abs(diff));
  // Money: one payment moves the % wildly, so absolute only.
  const pct = !money && prev >= 20 ? ` (${up ? '+' : '−'}${Math.round(Math.abs(diff) / prev * 100)}%)` : '';
  return (
    <span className={cn('inline-flex items-center gap-0.5 text-xs font-medium tabular-nums',
      up ? 'text-[var(--success-text)]' : 'text-[var(--danger-text)]')}>
      {up ? <ArrowUpRight className="size-3.5" /> : <ArrowDownRight className="size-3.5" />}
      {up ? '+' : '−'}{abs}{pct}
    </span>
  );
}

function Sparkline({ values }: { values: number[] }) {
  if (values.length < 2) return null;
  const max = Math.max(...values, 1);
  const pts = values.map((v, i) => `${(i / (values.length - 1)) * 100},${28 - (v / max) * 26}`).join(' ');
  return (
    <svg viewBox="0 0 100 30" preserveAspectRatio="none" className="h-8 w-full text-emerald-400/80" aria-hidden>
      <polyline points={pts} fill="none" stroke="currentColor" strokeWidth="1.5" vectorEffect="non-scaling-stroke" />
    </svg>
  );
}

function Kpi({ label, value, unit, sub, cur, prev, money, series }: {
  label: string; value: string; unit?: string; sub?: string; cur: number; prev: number; money?: boolean; series?: number[];
}) {
  return (
    <div className="flex flex-col gap-1 rounded-xl border border-border bg-card p-4">
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className="text-2xl font-semibold tabular-nums tracking-tight">
        {value}{unit && <span className="ml-1 text-sm font-normal text-muted-foreground">{unit}</span>}
      </p>
      <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5">
        <Delta cur={cur} prev={prev} money={money} />
        <span className="text-[11px] text-muted-foreground">oldingi davrga nisbatan</span>
      </div>
      {sub && <p className="text-[11px] text-muted-foreground">{sub}</p>}
      {series && <div className="mt-auto pt-2"><Sparkline values={series} /></div>}
    </div>
  );
}

export default function PanelHomePage() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const days = RANGES.includes(Number(searchParams.get('days')) as 7) ? Number(searchParams.get('days')) : 7;
  const [data, setData] = useState<Overview | null>(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const inbox = useInbox((s) => s.data);

  const load = useCallback(() => {
    setLoading(true);
    setError('');
    apiFetch<Overview>(`/api/panel/overview/?days=${days}`)
      .then(setData)
      .catch((e) => setError(e instanceof Error ? e.message : ''))
      .finally(() => setLoading(false));
  }, [days]);

  useEffect(() => { load(); }, [load]);

  const c = data?.current;
  const p = data?.previous;
  const chartData = data ? data.series.dates.map((d, i) => ({
    date: d.slice(5),
    active_learners: data.series.active_learners[i],
    completed_attempts: data.series.completed_attempts[i],
  })) : [];
  const waiting = (inbox?.items ?? []).filter((q) => q.count > 0)
    .sort((a, b) => (ageHours(b.oldest) ?? -1) - (ageHours(a.oldest) ?? -1));
  const funnel = data?.activation_funnel;
  const signups = funnel?.steps[0]?.users ?? 0;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Bosh sahifa"
        description="Platforma holati: tanlangan davr oldingi shunday davr bilan solishtiriladi. Faqat o'quvchilar hisoblanadi."
        actions={
          <>
            <div className="flex rounded-lg border border-border p-0.5" role="group" aria-label="Davr">
              {RANGES.map((r) => (
                <button key={r} type="button" aria-pressed={days === r}
                  onClick={() => router.replace(r === 7 ? pathname : `${pathname}?days=${r}`, { scroll: false })}
                  className={cn('rounded-md px-3 py-1 text-xs font-medium transition-colors',
                    days === r ? 'bg-muted text-foreground' : 'text-muted-foreground hover:text-foreground')}>
                  {r} kun
                </button>
              ))}
            </div>
            <Button variant="outline" size="sm" onClick={load} disabled={loading} className="gap-1.5">
              <RefreshCw className={cn('size-3.5', loading && 'animate-spin')} /> Yangilash
            </Button>
          </>
        }
      />

      {error && !data && <div className="rounded-xl border border-border bg-card"><ErrorState message={error} onRetry={load} /></div>}

      {!data && !error && (
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-3 xl:grid-cols-6">
          {Array.from({ length: 6 }, (_, i) => <Skeleton key={i} className="h-36" />)}
        </div>
      )}

      {c && p && data && (
        <div className={cn('space-y-6 transition-opacity', loading && 'opacity-60')}>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-3 xl:grid-cols-6">
            <Kpi label="Faol o'quvchilar" value={num.format(c.active_learners)} cur={c.active_learners}
              prev={p.active_learners} series={data.series.active_learners} sub="Davrda kamida 1 kun faol" />
            <Kpi label="Yangi o'quvchilar" value={num.format(c.new_students)} cur={c.new_students}
              prev={p.new_students} series={data.series.new_students} />
            <Kpi label="Faollashdi" value={`${c.activated} / ${c.new_students}`} cur={c.activated} prev={p.activated}
              sub="Yangi o'quvchilardan kamida 1 test yakunlagani" />
            <Kpi label="Yakunlangan testlar" value={num.format(c.completed_attempts)} cur={c.completed_attempts}
              prev={p.completed_attempts} series={data.series.completed_attempts} />
            <Kpi label="Tushum" value={num.format(c.revenue)} unit="so'm" cur={c.revenue} prev={p.revenue} money
              sub="Tasdiqlangan to'lovlar, tasdiq sanasi bo'yicha" />
            <Kpi label="To'lovchilar" value={num.format(c.payers)} cur={c.payers} prev={p.payers} />
          </div>

          <div className="grid gap-4 lg:grid-cols-3">
            <section className="rounded-xl border border-border bg-card p-4 lg:col-span-2">
              <h2 className="text-sm font-semibold">Kunlik faollik</h2>
              <p className="mb-3 text-xs text-muted-foreground">So&apos;nggi {days} kun</p>
              <ChartContainer config={chartConfig} className="h-60 w-full">
                <AreaChart data={chartData} margin={{ left: -20, right: 8, top: 8, bottom: 0 }}>
                  <CartesianGrid vertical={false} stroke="var(--border)" />
                  <XAxis dataKey="date" tickLine={false} axisLine={false} fontSize={11} minTickGap={24} />
                  <YAxis tickLine={false} axisLine={false} fontSize={11} allowDecimals={false} />
                  <ChartTooltip content={<ChartTooltipContent />} />
                  <Area dataKey="active_learners" type="monotone" stroke="var(--color-active_learners)"
                    fill="var(--color-active_learners)" fillOpacity={0.15} strokeWidth={2} />
                  <Area dataKey="completed_attempts" type="monotone" stroke="var(--color-completed_attempts)"
                    fill="var(--color-completed_attempts)" fillOpacity={0.1} strokeWidth={2} />
                </AreaChart>
              </ChartContainer>
            </section>

            <section className="flex flex-col rounded-xl border border-border bg-card p-4">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-sm font-semibold">Sizni kutmoqda</h2>
                <Link href="/panel/inbox" className="text-xs text-muted-foreground hover:text-foreground">Inbox →</Link>
              </div>
              {!inbox && <Skeleton className="h-32" />}
              {inbox && waiting.length === 0 && <p className="text-sm text-muted-foreground">Kutayotgan ish yo&apos;q.</p>}
              <ul className="space-y-1">
                {waiting.slice(0, 6).map((q) => {
                  const h = ageHours(q.oldest);
                  return (
                    <li key={q.key}>
                      <Link href={q.href} className="flex items-center gap-3 rounded-md px-2 py-1.5 text-sm hover:bg-muted/60">
                        <span className="min-w-7 rounded bg-muted px-1.5 text-center text-xs font-semibold tabular-nums">{q.count}</span>
                        <span className="flex-1 truncate">{q.label}</span>
                        {h !== null && <span className={cn('text-[11px] tabular-nums', slaTone(h))}>{ageLabel(h)}</span>}
                      </Link>
                    </li>
                  );
                })}
              </ul>
            </section>
          </div>

          {funnel && (
            <section className="rounded-xl border border-border bg-card p-4">
              <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
                <div>
                  <h2 className="text-sm font-semibold">Faollashish voronkasi</h2>
                  <p className="text-xs text-muted-foreground">So&apos;nggi {funnel.window_days} kunda ro&apos;yxatdan o&apos;tgan o&apos;quvchilar</p>
                </div>
                <Link href="/panel/growth" className="inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground">
                  O&apos;sish analitikasi <ArrowRight className="size-3" />
                </Link>
              </div>
              <div className="space-y-2">
                {funnel.steps.map((s) => {
                  const share = signups ? s.users / signups : 0;
                  return (
                    <div key={s.key} className="grid grid-cols-[minmax(0,11rem)_1fr_auto] items-center gap-3 text-sm">
                      <span className="truncate text-muted-foreground">{s.label}</span>
                      <div className="h-2 overflow-hidden rounded-full bg-muted">
                        <div className="h-full rounded-full bg-emerald-500/70" style={{ width: `${share * 100}%` }} />
                      </div>
                      <span className="w-24 text-right tabular-nums">
                        {s.users}{signups > 0 && s.key !== 'signup' && <span className="text-muted-foreground"> / {signups}</span>}
                      </span>
                    </div>
                  );
                })}
                <p className="pt-1 text-xs text-muted-foreground">
                  Ertasi kuni qaytdi: {funnel.day2_return.returned} / {funnel.day2_return.eligible}
                </p>
              </div>
            </section>
          )}

          <p className="text-[11px] text-muted-foreground">
            Barcha vaqt bo&apos;yicha jami ko&apos;rsatkichlar, mock natijalari va yetakchilar:{' '}
            <Link href="/panel/insights" className="underline underline-offset-2 hover:text-foreground">Platforma tahlili</Link>.
          </p>
        </div>
      )}
    </div>
  );
}
