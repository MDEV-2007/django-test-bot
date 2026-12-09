'use client';

import { useEffect } from 'react';
import { useRouter } from 'next/navigation';
import {
  BarChart3,
  BookOpen,
  Brain,
  CheckCircle2,
  Clock,
  Flame,
  GraduationCap,
  Target,
  TrendingUp,
  Trophy,
  Zap,
  AlertTriangle,
} from 'lucide-react';
import { useAuthStore } from '@/lib/auth-store';
import { useApiQuery } from '@/lib/api-cache';
import { PageHeader, Panel, PanelLabel, formatMinutes } from '@/components/design/kit';
import StudentSpiderRadar, { type SkillRadar } from '@/components/student/StudentSpiderRadar';
import { Skeleton } from '@/components/ui/skeleton';
import { cn } from '@/lib/utils';

type AnalyticsDashboard = {
  accuracy: number;
  accuracy_breakdown: { correct: number; wrong: number; skipped: number };
  total_tests: number;
  avg_score: number;
  readiness_estimate: number;
  time_minutes: number;
  xp: number;
  coins: number;
  streak: number;
  level: number;
  daily: { date: string; count: number; avg: number }[];
  monthly: { label: string; tests: number; avg: number; cum_xp: number }[];
  subject_dist: { name: string; value: number; color: string }[];
  cefr?: {
    skills: { skill: string; label: string; mastery: number; answered: number }[];
    writing: { reviewed_count: number; avg_score: number | null; level: string };
    has_data: boolean;
  };
  skill_radar?: SkillRadar;
  mastery: {
    subjects: { id?: number; name: string; mastery: number; color: string; answered?: number }[];
    topics: { id: number; title: string; mastery: number; answered: number }[];
    radar: { labels: string[]; values: number[] };
    weak: string[];
    strong: string[];
  };
  recent: {
    id: number;
    test__title: string | null;
    score: number | null;
    correct_answers: number;
    wrong_answers: number;
    skipped_answers: number;
    completed_at: string;
  }[];
};

type PredictionData = {
  ready: boolean;
  predicted_percent?: number;
  predicted_dtm?: number;
  confidence?: number;
  sample_size?: number;
  reason?: string;
};

type ScoreHistoryItem = {
  predicted_percent: number;
  predicted_dtm: number;
  confidence: number;
  sample_size: number;
  calculated_at: string;
};

function ProgressSkeleton() {
  return (
    <div className="mx-auto max-w-[1180px] space-y-6 p-4 sm:p-8 lg:pl-72">
      <Skeleton className="h-8 w-48 rounded-lg" />
      <Skeleton className="h-5 w-72 rounded-lg" />
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        {[...Array(4)].map((_, i) => (
          <Skeleton key={i} className="h-24 rounded-xl" />
        ))}
      </div>
      <Skeleton className="h-64 rounded-xl" />
      <Skeleton className="h-48 rounded-xl" />
    </div>
  );
}

function StatTile({
  icon: Icon,
  value,
  label,
  tone = 'brand',
}: {
  icon: React.ElementType;
  value: React.ReactNode;
  label: string;
  tone?: 'brand' | 'gold' | 'sky' | 'rose';
}) {
  const tones = {
    brand: 'from-emerald-500/15 to-emerald-600/5 text-emerald-700',
    gold: 'from-amber-400/15 to-amber-500/5 text-amber-700',
    sky: 'from-sky-400/15 to-sky-500/5 text-sky-700',
    rose: 'from-rose-400/15 to-rose-500/5 text-rose-700',
  };
  return (
    <div className={cn('ds-panel flex flex-col gap-1.5 p-4')}>
      <div className={cn('flex size-9 items-center justify-center rounded-xl bg-gradient-to-br', tones[tone])}>
        <Icon className="size-[18px]" strokeWidth={2.2} />
      </div>
      <p className="mt-1 text-xl font-extrabold tracking-tight text-foreground tabular-nums">{value}</p>
      <p className="text-xs text-muted-foreground">{label}</p>
    </div>
  );
}

function MiniBar({ value, max, color }: { value: number; max: number; color: string }) {
  const pct = max > 0 ? Math.min(100, (value / max) * 100) : 0;
  return (
    <div className="h-2 w-full overflow-hidden rounded-full bg-muted/50">
      <div className="h-full rounded-full transition-all duration-500" style={{ width: `${pct}%`, backgroundColor: color }} />
    </div>
  );
}

function EmptyState({ message }: { message: string }) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 py-10 text-center">
      <AlertTriangle className="size-8 text-muted-foreground/40" />
      <p className="text-sm text-muted-foreground">{message}</p>
    </div>
  );
}

function DailyChart({ daily }: { daily: AnalyticsDashboard['daily'] }) {
  const max = Math.max(...daily.map((d) => d.count), 1);
  return (
    <div className="flex items-end gap-1.5 h-28">
      {daily.map((d, i) => {
        const h = Math.max(4, (d.count / max) * 100);
        return (
          <div key={i} className="group relative flex flex-1 flex-col items-center gap-1">
            <div
              className="w-full rounded-t-md bg-[var(--brand)] opacity-80 transition-opacity group-hover:opacity-100"
              style={{ height: `${h}%` }}
              title={`${d.date}: ${d.count} test, o'rtacha ${d.avg}%`}
            />
            <span className="text-[9px] tabular-nums text-muted-foreground">{d.date.slice(0, 2)}</span>
          </div>
        );
      })}
    </div>
  );
}

function MonthlyChart({ monthly }: { monthly: AnalyticsDashboard['monthly'] }) {
  const maxTests = Math.max(...monthly.map((m) => m.tests), 1);
  return (
    <div className="flex items-end gap-3 h-32">
      {monthly.map((m, i) => {
        const h = Math.max(8, (m.tests / maxTests) * 100);
        return (
          <div key={i} className="flex flex-1 flex-col items-center gap-1.5">
            <div className="w-full flex flex-col items-center justify-end" style={{ height: '100%' }}>
              <span className="text-[10px] font-semibold tabular-nums text-foreground">{m.avg}%</span>
              <div
                className="w-full rounded-t-lg bg-gradient-to-t from-[var(--brand)] to-[var(--brand)]/60 mt-1"
                style={{ height: `${h}%` }}
                title={`${m.label}: ${m.tests} test, o'rtacha ${m.avg}%`}
              />
            </div>
            <span className="text-[10px] font-medium text-muted-foreground">{m.label}</span>
          </div>
        );
      })}
    </div>
  );
}

function SubjectBar({ name, mastery, color, answered }: { name: string; mastery: number; color: string; answered?: number }) {
  return (
    <div className="space-y-1.5">
      <div className="flex items-center justify-between gap-2">
        <span className="text-sm font-medium text-foreground truncate">{name}</span>
        <span className="text-xs font-semibold tabular-nums text-muted-foreground">{mastery}%</span>
      </div>
      <MiniBar value={mastery} max={100} color={color} />
      {answered != null && <p className="text-[10px] text-muted-foreground">{answered} ta javob</p>}
    </div>
  );
}

function TopicChip({ title, mastery }: { title: string; mastery: number }) {
  const tone = mastery >= 80 ? 'text-emerald-700 bg-emerald-50 border-emerald-200' : mastery >= 50 ? 'text-amber-700 bg-amber-50 border-amber-200' : 'text-rose-700 bg-rose-50 border-rose-200';
  return (
    <span className={cn('inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium', tone)}>
      {title}
      <span className="tabular-nums font-semibold">{mastery}%</span>
    </span>
  );
}

export default function ProgressPage() {
  const router = useRouter();
  const { access, authReady } = useAuthStore();

  const { data, error } = useApiQuery<AnalyticsDashboard>(access ? '/api/analytics/' : null);
  const { data: prediction } = useApiQuery<PredictionData>(access ? '/api/analytics/predicted-score/' : null);
  const { data: historyData } = useApiQuery<{ history: ScoreHistoryItem[] }>(access ? '/api/analytics/score-history/' : null);

  useEffect(() => {
    if (authReady && !access) router.push('/login');
  }, [authReady, access, router]);

  if (!data) return <ProgressSkeleton />;

  const hasData = data.total_tests > 0;
  const subjects = data.mastery?.subjects || [];
  const topics = data.mastery?.topics || [];
  const weak = data.mastery?.weak || [];
  const strong = data.mastery?.strong || [];

  return (
    <main className="page-shell flex-1 min-w-0 space-y-5 p-3.5 py-4 pb-32 sm:space-y-6 sm:p-6 sm:pb-28 md:pb-12 lg:p-8">
      <div className="mx-auto w-full max-w-[1180px] space-y-6 px-4 py-4 sm:px-6 sm:py-6">
        <PageHeader
          icon={BarChart3}
          eyebrow="STATISTIKA"
          title="O'quv progressi"
          subtitle="Barcha natijalar, kuchli va zaif tomonlaringiz bir joyda"
        />

        {!hasData ? (
          <Panel>
            <EmptyState message="Hali birorta test yechilmagan. Birinchi testingizni yeching — natijalar shu yerda paydo bo'ladi." />
          </Panel>
        ) : (
          <>
            {/* Overview stats */}
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 sm:gap-4">
              <StatTile icon={Target} value={`${data.accuracy}%`} label="Aniqlik" tone="brand" />
              <StatTile icon={CheckCircle2} value={data.total_tests} label="Testlar soni" tone="sky" />
              <StatTile icon={Clock} value={formatMinutes(data.time_minutes)} label="Umumiy vaqt" tone="gold" />
              <StatTile icon={Flame} value={`${data.streak} kun`} label="Seriya" tone="rose" />
            </div>

            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 sm:gap-4">
              <StatTile icon={TrendingUp} value={`${data.avg_score}%`} label="O'rtacha ball" tone="brand" />
              <StatTile icon={Zap} value={data.xp} label="Tajriba (XP)" tone="gold" />
              <StatTile icon={GraduationCap} value={data.level} label="Daraja" tone="sky" />
              <StatTile
                icon={Trophy}
                value={`${data.readiness_estimate}%`}
                label="Tayyorlik bahosi"
                tone={data.readiness_estimate >= 70 ? 'brand' : data.readiness_estimate >= 40 ? 'gold' : 'rose'}
              />
            </div>

            {/* DTM prediction */}
            {prediction?.ready && (
              <Panel>
                <PanelLabel icon={GraduationCap}>DTM BASHORATI</PanelLabel>
                <div className="flex flex-wrap items-center gap-6">
                  <div>
                    <p className="text-3xl font-extrabold tracking-tight text-foreground tabular-nums">
                      {prediction.predicted_dtm} <span className="text-base font-semibold text-muted-foreground">/ 189</span>
                    </p>
                    <p className="text-xs text-muted-foreground mt-1">
                      {prediction.predicted_percent}% · Ishonch: {prediction.confidence}%
                    </p>
                  </div>
                  {prediction.confidence != null && prediction.confidence < 60 && (
                    <p className="text-xs text-amber-600 flex items-center gap-1.5">
                      <AlertTriangle className="size-3.5" />
                      Yetarli ma&apos;lumot yig&apos;ilmagan — ko&apos;proq test yeching
                    </p>
                  )}
                </div>
                {historyData?.history && historyData.history.length > 2 && (
                  <div className="mt-4 flex items-end gap-1 h-16">
                    {historyData.history.map((h, i) => {
                      const pct = Math.max(10, h.predicted_percent);
                      return (
                        <div
                          key={i}
                          className="flex-1 rounded-t-sm bg-[var(--brand)]/60"
                          style={{ height: `${pct}%` }}
                          title={`${h.predicted_dtm} ball · ${new Date(h.calculated_at).toLocaleDateString('uz')}`}
                        />
                      );
                    })}
                  </div>
                )}
              </Panel>
            )}

            {/* Daily activity */}
            <Panel>
              <PanelLabel icon={BarChart3}>KUNLIK FAOLLIK (14 KUN)</PanelLabel>
              <DailyChart daily={data.daily} />
            </Panel>

            {/* Monthly progress */}
            <Panel>
              <PanelLabel icon={TrendingUp}>OYLIK PROGRESS (6 OY)</PanelLabel>
              <MonthlyChart monthly={data.monthly} />
            </Panel>

            {/* Subject mastery + radar side-by-side on desktop */}
            <div className="grid gap-4 lg:grid-cols-12">
              <div className="lg:col-span-7">
                <Panel className="h-full">
                  <PanelLabel icon={BookOpen}>FANLAR BO&apos;YICHA O&apos;ZLASHTIRISH</PanelLabel>
                  {subjects.length === 0 ? (
                    <EmptyState message="Hali fan bo'yicha ma'lumot yo'q" />
                  ) : (
                    <div className="space-y-4">
                      {subjects.map((s) => (
                        <SubjectBar key={s.name} name={s.name} mastery={s.mastery} color={s.color} answered={s.answered} />
                      ))}
                    </div>
                  )}
                </Panel>
              </div>
              <div className="lg:col-span-5">
                <Panel className="h-full">
                  <PanelLabel icon={Brain}>KO&apos;NIKMA RADARI</PanelLabel>
                  {data.skill_radar?.has_data ? (
                    <StudentSpiderRadar radar={data.skill_radar} />
                  ) : (
                    <EmptyState message="Radar uchun yetarli ma'lumot yo'q" />
                  )}
                </Panel>
              </div>
            </div>

            {/* Topic mastery chips */}
            {topics.length > 0 && (
              <Panel>
                <PanelLabel icon={Target}>MAVZULAR BO&apos;YICHA O&apos;ZLASHTIRISH</PanelLabel>
                <div className="flex flex-wrap gap-2">
                  {topics.map((t) => (
                    <TopicChip key={t.id} title={t.title} mastery={t.mastery} />
                  ))}
                </div>
              </Panel>
            )}

            {/* Weak / Strong */}
            {(weak.length > 0 || strong.length > 0) && (
              <div className="grid gap-4 sm:grid-cols-2">
                {weak.length > 0 && (
                  <Panel>
                    <PanelLabel icon={AlertTriangle}>ZAIF MAVZULAR</PanelLabel>
                    <ul className="space-y-1.5">
                      {weak.map((w) => (
                        <li key={w} className="flex items-center gap-2 text-sm text-rose-700">
                          <span className="size-1.5 rounded-full bg-rose-400" />
                          {w}
                        </li>
                      ))}
                    </ul>
                  </Panel>
                )}
                {strong.length > 0 && (
                  <Panel>
                    <PanelLabel icon={CheckCircle2}>KUCHLI MAVZULAR</PanelLabel>
                    <ul className="space-y-1.5">
                      {strong.map((s) => (
                        <li key={s} className="flex items-center gap-2 text-sm text-emerald-700">
                          <span className="size-1.5 rounded-full bg-emerald-400" />
                          {s}
                        </li>
                      ))}
                    </ul>
                  </Panel>
                )}
              </div>
            )}

            {/* CEFR skills */}
            {data.cefr?.has_data && (
              <Panel>
                <PanelLabel icon={GraduationCap}>CEFR KO&apos;NIKMALARI</PanelLabel>
                <div className="grid gap-4 sm:grid-cols-3">
                  {data.cefr.skills.map((s) => (
                    <div key={s.skill} className="space-y-1.5">
                      <div className="flex justify-between text-sm">
                        <span className="font-medium">{s.label}</span>
                        <span className="tabular-nums font-semibold text-muted-foreground">{s.mastery}%</span>
                      </div>
                      <MiniBar value={s.mastery} max={100} color="var(--brand)" />
                      <p className="text-[10px] text-muted-foreground">{s.answered} ta javob</p>
                    </div>
                  ))}
                  {data.cefr.writing.reviewed_count > 0 && (
                    <div className="space-y-1">
                      <span className="text-sm font-medium">Writing</span>
                      <p className="text-lg font-bold tabular-nums">
                        {data.cefr.writing.avg_score ?? '—'}<span className="text-xs text-muted-foreground"> / 5</span>
                      </p>
                      {data.cefr.writing.level && (
                        <p className="text-xs text-muted-foreground">Daraja: {data.cefr.writing.level}</p>
                      )}
                    </div>
                  )}
                </div>
              </Panel>
            )}

            {/* Accuracy breakdown */}
            <Panel>
              <PanelLabel icon={Target}>ANIQLIK TAFSILOTLARI</PanelLabel>
              <div className="grid grid-cols-3 gap-4 text-center">
                <div>
                  <p className="text-2xl font-extrabold text-emerald-600 tabular-nums">{data.accuracy_breakdown.correct}</p>
                  <p className="text-xs text-muted-foreground">To&apos;g&apos;ri</p>
                </div>
                <div>
                  <p className="text-2xl font-extrabold text-rose-600 tabular-nums">{data.accuracy_breakdown.wrong}</p>
                  <p className="text-xs text-muted-foreground">Noto&apos;g&apos;ri</p>
                </div>
                <div>
                  <p className="text-2xl font-extrabold text-muted-foreground tabular-nums">{data.accuracy_breakdown.skipped}</p>
                  <p className="text-xs text-muted-foreground">O&apos;tkazilgan</p>
                </div>
              </div>
            </Panel>

            {/* Recent tests */}
            {data.recent.length > 0 && (
              <Panel>
                <PanelLabel icon={Clock}>SO&apos;NGGI TESTLAR</PanelLabel>
                <div className="space-y-2">
                  {data.recent.map((r) => (
                    <div key={r.id} className="flex items-center justify-between gap-3 rounded-lg bg-[var(--ds-subtle)] px-3 py-2.5">
                      <div className="min-w-0 flex-1">
                        <p className="text-sm font-medium text-foreground truncate">{r.test__title || 'Test'}</p>
                        <p className="text-[10px] text-muted-foreground">
                          {r.correct_answers} to&apos;g&apos;ri · {r.wrong_answers} xato · {r.skipped_answers} o&apos;tkazilgan
                        </p>
                      </div>
                      <span className={cn(
                        'text-sm font-bold tabular-nums',
                        (r.score ?? 0) >= 80 ? 'text-emerald-600' : (r.score ?? 0) >= 50 ? 'text-amber-600' : 'text-rose-600',
                      )}>
                        {r.score ?? 0}%
                      </span>
                    </div>
                  ))}
                </div>
              </Panel>
            )}
          </>
        )}
      </div>
    </main>
  );
}
