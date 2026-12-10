'use client';

import { useEffect } from 'react';
import Link from 'next/link';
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
  ChevronRight,
} from 'lucide-react';
import { useAuthStore } from '@/lib/auth-store';
import { useApiQuery } from '@/lib/api-cache';
import ModernAppLayout from '@/components/layout/ModernAppLayout';
import { PageHeader, Panel, PanelLabel, formatMinutes } from '@/components/design/kit';
import StudentSpiderRadar, { type SkillRadar } from '@/components/student/StudentSpiderRadar';
import DailyResultsCard from '@/components/dashboard/DailyResultsCard';
import KnowledgeMapCard, { type KnowledgeMap } from '@/components/dashboard/KnowledgeMapCard';
import { AnswerBalanceCard, StrongWeakCards, SubjectsGrowthCard } from '@/components/progress/ProgressBlocks';
import { HomeTabs } from '@/components/feed/CommunityTabs';
import LearningAnalytics from '@/components/progress/LearningAnalytics';
import GuidedTour, { startTour, type TourStep } from '@/components/tour/GuidedTour';

const PROGRESS_TOUR: TourStep[] = [
  { target: 'progress-header', title: "Statistika — sizning o'sishingiz", body: "Bu sahifada barcha natijalaringiz, kuchli va zaif tomonlaringiz bir joyda. Test yechgan sari u to'lib boradi." },
  { target: 'progress-daily', title: 'Kunlik natijalar', body: "Oxirgi 14 kun: ustunlar — har kuni nechta test yechganingiz, chiziq — to'g'ri topgan savollaringiz foizi. Chiziq yuqoriga ketsa, o'sayapsiz." },
  { target: 'progress-stats', title: "Asosiy ko'rsatkichlar", body: "Aniqlik (to'g'ri javoblar ulushi), testlar soni, umumiy vaqt, seriya, o'rtacha ball va tayyorlik bahosi." },
  { target: 'progress-monthly', title: 'Oylik progress', body: "So'nggi 6 oy: har oyda nechta test yechdingiz va o'rtacha balingiz qancha bo'ldi." },
  { target: 'progress-subjects', title: "Fanlar va ko'nikmalar", body: "Har bir fan bo'yicha o'zlashtirish foizi va yechilgan savollar, pastda ko'nikmalar radari. Qaysi fan zaif ekanini shu yerdan bilasiz." },
  { target: 'progress-weak', title: 'Zaif va kuchli mavzular', body: "Yashil — yaxshi bilganlaringiz, qizil — takrorlash kerak bo'lganlar. «Qasos» ni bosib, zaif mavzuni darhol mashq qiling." },
  { target: 'progress-recent', title: "So'nggi testlar", body: "Oxirgi testlaringiz natijasi: nechta to'g'ri, xato va o'tkazilgan savol bo'lgani." },
];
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
  daily: { date: string; count: number; avg: number; accuracy?: number | null }[];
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

function MonthlyCard({ monthly }: { monthly: AnalyticsDashboard['monthly'] }) {
  const maxTests = Math.max(...monthly.map((m) => m.tests), 1);
  const total = monthly.reduce((n, m) => n + m.tests, 0);
  const best = monthly.reduce((b, m) => (m.tests > b.tests ? m : b), monthly[0] || { label: '', tests: 0, avg: 0, cum_xp: 0 });
  return (
    <section className="ps-card relative overflow-hidden !rounded-hero p-6 sm:p-8">
      <span aria-hidden className="pointer-events-none absolute -right-16 -top-16 size-48 rounded-full bg-[var(--ps-orange)] opacity-15" />
      <div className="relative flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="ps-eyebrow text-[var(--text-muted)]">Oylik progress</p>
          <h3 className="ps-display mt-2 text-[28px] sm:text-[36px]">
            So&apos;nggi <span className="text-[var(--ps-orange)]">6 oy</span>
          </h3>
        </div>
        <div className="text-right">
          <p className="ps-num text-[40px] leading-none sm:text-[48px]">{total}</p>
          <p className="text-[11px] font-semibold text-[var(--text-muted)]">ta test</p>
        </div>
      </div>

      <div className="relative mt-6 flex h-48 items-end gap-2 sm:gap-4">
        {monthly.map((m) => {
          const h = m.tests ? Math.max(10, (m.tests / maxTests) * 100) : 4;
          const top = m.tests > 0 && m === best;
          return (
            <div key={m.label} className="flex h-full flex-1 flex-col items-center justify-end gap-2" title={`${m.label}: ${m.tests} test, o'rtacha ${m.avg}%`}>
              <span className="text-[11px] font-bold tabular-nums text-[var(--text-secondary)]">{m.tests > 0 ? `${m.avg}%` : ''}</span>
              <div
                className={cn('relative w-full max-w-16 rounded-2xl transition-[height] duration-700', top ? 'bg-[var(--ps-orange)]' : m.tests ? 'bg-[var(--ps-green)]' : 'bg-[var(--ds-track)]')}
                style={{ height: `${h}%` }}
              >
                {m.tests > 0 && (
                  <span className={cn('absolute inset-x-0 top-1.5 text-center text-[12px] font-black', top ? 'text-[var(--ps-ink-solid)]' : 'text-white')}>{m.tests}</span>
                )}
              </div>
              <span className="text-[11px] font-semibold text-[var(--text-muted)]">{m.label}</span>
            </div>
          );
        })}
      </div>
      <p className="relative mt-4 text-[12px] text-[var(--text-muted)]">Ustun — oydagi testlar soni, tepasida — o&apos;rtacha ball.</p>
    </section>
  );
}

function RecentCard({ recent }: { recent: AnalyticsDashboard['recent'] }) {
  return (
    <section className="ps-card relative overflow-hidden !rounded-hero p-6 sm:p-8">
      <span aria-hidden className="pointer-events-none absolute -right-16 -top-16 size-48 rounded-full bg-[var(--ps-purple)] opacity-10" />
      <div className="relative flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="ps-eyebrow text-[var(--text-muted)]">Tarix</p>
          <h3 className="ps-display mt-2 text-[28px] sm:text-[36px]">
            So&apos;nggi <span className="text-[var(--ps-purple)]">testlar</span>
          </h3>
        </div>
        <Link href="/tests/history" className="ps-chip">Hammasi</Link>
      </div>
      <div className="relative mt-5 space-y-2">
        {recent.map((r) => {
          const score = Math.round(r.score ?? 0);
          const tone = score >= 80 ? 'bg-[var(--ps-green)] text-white' : score >= 50 ? 'bg-[var(--ps-orange)] text-[var(--ps-ink-solid)]' : 'bg-[var(--ps-coral)] text-white';
          return (
            <Link
              key={r.id}
              href={`/tests/${r.id}/feedback`}
              className="group flex items-center gap-3 rounded-2xl bg-[var(--ps-neutral)] p-3 transition-transform hover:-translate-y-0.5"
            >
              <span className={cn('ps-num inline-flex size-12 shrink-0 items-center justify-center rounded-full text-[15px]', tone)}>{score}%</span>
              <span className="min-w-0 flex-1">
                <span className="block truncate text-[14px] font-bold">{r.test__title || 'Test'}</span>
                <span className="mt-1 flex flex-wrap gap-x-3 gap-y-0.5 text-[11.5px] font-semibold">
                  <span className="text-[var(--ps-green)]">{r.correct_answers} to&apos;g&apos;ri</span>
                  <span className="text-[var(--ps-coral)]">{r.wrong_answers} xato</span>
                  <span className="text-[var(--text-muted)]">{r.skipped_answers} o&apos;tkazilgan</span>
                </span>
              </span>
              <span className="hidden shrink-0 text-[11px] text-[var(--text-muted)] sm:block">
                {new Date(r.completed_at).toLocaleDateString('uz-UZ', { day: '2-digit', month: '2-digit' })}
              </span>
              <ChevronRight className="size-4 shrink-0 text-[var(--text-muted)] transition-transform group-hover:translate-x-0.5" />
            </Link>
          );
        })}
      </div>
    </section>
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
  const { data: knowledge } = useApiQuery<{ enabled: boolean } & Partial<KnowledgeMap>>(access ? '/api/dashboard/knowledge/' : null);
  const { data: historyData } = useApiQuery<{ history: ScoreHistoryItem[] }>(access ? '/api/analytics/score-history/' : null);

  useEffect(() => {
    if (authReady && !access) router.push('/login');
  }, [authReady, access, router]);

  if (!data) return <ProgressSkeleton />;

  const hasData = data.total_tests > 0;
  const topics = data.mastery?.topics || [];

  return (
    <ModernAppLayout variant="pastel">
      <GuidedTour id="progress" steps={PROGRESS_TOUR} />
      <div className="mx-auto w-full max-w-[1180px] space-y-6 px-4 py-4 sm:px-6 sm:py-6 xl:max-w-none xl:px-0">
        <HomeTabs active="progress" className="w-full sm:w-auto" />
        <div data-tour="progress-header" className="flex flex-wrap items-start justify-between gap-3">
        <PageHeader
          icon={BarChart3}
          eyebrow="STATISTIKA"
          title="O'quv progressi"
          subtitle="Barcha natijalar, kuchli va zaif tomonlaringiz bir joyda"
        />
        <button type="button" onClick={() => startTour('progress')} className="ps-chip cursor-pointer">
          ? Qo&apos;llanma
        </button>
        </div>

        <DailyResultsCard daily={data.daily || []} />

        {/* Ildizbek tahlili: `learning_analytics` flagi o'chiq bo'lsa hech narsa chizmaydi */}
        <LearningAnalytics />

        {!hasData ? (
          // Bo'sh holat xabari DailyResultsCard ichida ("Test yechish" tugmasi bilan).
          null
        ) : (
          <>
            {/* Overview stats */}
            <div data-tour="progress-stats" className="grid grid-cols-2 gap-3 sm:grid-cols-4 sm:gap-4">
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

            {/* Monthly progress */}
            <div data-tour="progress-monthly">
              <MonthlyCard monthly={data.monthly} />
            </div>

            <div data-tour="progress-subjects" className="space-y-4">
              <SubjectsGrowthCard data={data} />
              {data.skill_radar?.has_data && (
                <Panel>
                  <PanelLabel icon={Brain}>KO&apos;NIKMA RADARI</PanelLabel>
                  <StudentSpiderRadar radar={data.skill_radar} />
                </Panel>
              )}
            </div>

            {/* Topic mastery chips */}
            {knowledge?.enabled && knowledge.items ? (
              <KnowledgeMapCard map={knowledge as KnowledgeMap} />
            ) : topics.length > 0 && (
              <Panel>
                <PanelLabel icon={Target}>MAVZULAR BO&apos;YICHA O&apos;ZLASHTIRISH</PanelLabel>
                <div className="flex flex-wrap gap-2">
                  {topics.map((t) => (
                    <TopicChip key={t.id} title={t.title} mastery={t.mastery} />
                  ))}
                </div>
              </Panel>
            )}

            <div data-tour="progress-weak">
              <StrongWeakCards data={data} />
            </div>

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

            {data.total_tests > 0 && <AnswerBalanceCard data={data} />}

            {/* Recent tests */}
            {data.recent.length > 0 && (
              <div data-tour="progress-recent">
                <RecentCard recent={data.recent} />
              </div>
            )}
          </>
        )}
      </div>
    </ModernAppLayout>
  );
}
