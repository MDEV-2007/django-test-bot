'use client';

/**
 * Ildizbek o'quv analitikasi (/api/analytics/learning/ + /recommendations/).
 * Hamma raqam backend'da hisoblanadi; bu yerda faqat ko'rsatiladi. Ma'lumot yetarli
 * bo'lmasa qiymat o'rniga sababi chiqadi — hech qachon 0 yoki taxminiy raqam emas.
 */
import { MASTERY_LABEL, masteryLevel } from '@/lib/mastery';
import Link from 'next/link';
import { useState } from 'react';
import {
  Activity, AlertTriangle, ArrowDownRight, ArrowUpRight, BookOpen, CheckCircle2, Clock, Lightbulb, Lock, Minus,
  PlayCircle, RefreshCw, Sparkles, Target,
} from 'lucide-react';
import { apiFetch } from '@/lib/api-client';
import { useApiQuery } from '@/lib/api-cache';
import { useFeatureFlags } from '@/lib/features';
import { Panel, PanelLabel, Pill } from '@/components/design/kit';
import { Skeleton } from '@/components/ui/skeleton';
import { cn } from '@/lib/utils';

export const LEARNING_ANALYTICS_FLAG = 'learning_analytics';

type Kpi = {
  key: string; label: string; unit?: string; formula?: string; source?: string; window_days?: number;
  n: number; min_n?: number; status: 'ok' | 'insufficient' | 'unavailable'; value: number | null;
  reliability: 'low' | 'medium' | 'high' | null; previous: { value: number; n: number } | null;
  delta: number | null; reason: string;
};
type Insight = {
  key: string; kind: 'correlation' | 'trend' | 'descriptive'; title: string; text: string;
  basis: { method: string; window_days: number; n: number | Record<string, number>; p_value?: number };
};
type Week = { start: string; end: string; answers: number; first_attempts: number; accuracy: number | null; before_signup: boolean };
type Mistakes = {
  window_days: number;
  categories: { status: string; n: number; items: { category: string; label: string; count: number; share: number }[]; reason?: string; note?: string };
  repeated: { count: number; topics: { topic: string; count: number }[] };
  after_mistake: { status: string; n: number; value: number | null; reason: string; note?: string };
  explanation_effect: { status: string; reason: string };
  focus_topics: { topic_id: number; topic: string; subject: string | null; mastery: number; attempts: number }[];
};
type Learning = {
  kpis: Kpi[];
  insights: Insight[];
  note: string;
  series: { weekly: Week[]; weekly_min_n: number; activity: { date: string; answers: number }[] };
  mistakes: Mistakes;
};
type Rec = {
  id: number; action_type: string; type_label: string;
  subject: { id: number; name: string } | null; topic: { id: number; title: string } | null;
  reason: string; duration_min: number; practice_href: string;
  gap: { text: string; mastery: number | null; is_estimate: boolean } | null;
  content: {
    lessons: { lesson_id: number; title: string; href: string; media: { kind: string; title: string; locked: boolean }[] }[];
    content_needed: boolean; upgrade: { name: string; price: string; href: string } | null;
  } | null;
};
type Outcome = { id: number; topic: string; status: 'measured' | 'pending'; answers: number; before: number | null; after: number | null; delta: number | null };
type Recs = { items: Rec[]; outcomes: Outcome[] };

const RELIABILITY: Record<string, string> = { low: 'past', medium: "o'rta", high: 'yuqori' };
const UNIT: Record<string, string> = { '%': '%', pp: ' p.p.', s: ' s' };

function fmt(value: number, unit?: string) {
  return `${Number.isInteger(value) ? value : value.toFixed(1)}${UNIT[unit || ''] ?? ''}`;
}

function shortDate(iso: string) {
  const [, m, d] = iso.split('-');
  return `${d}.${m}`;
}

/* ── KPI ──────────────────────────────────────────────────────────────── */

function Delta({ kpi }: { kpi: Kpi }) {
  if (kpi.delta == null) return null;
  const Icon = kpi.delta > 0 ? ArrowUpRight : kpi.delta < 0 ? ArrowDownRight : Minus;
  // Neytral rang: tezlik kabi ko'rsatkichlarda "o'sish" yaxshi ham, yomon ham bo'lishi mumkin.
  return (
    <span className="inline-flex items-center gap-0.5 text-[11px] font-semibold text-[var(--text-secondary)] tabular-nums">
      <Icon className="size-3" aria-hidden />
      {kpi.delta > 0 ? '+' : ''}{fmt(kpi.delta, kpi.unit === '%' ? 'pp' : kpi.unit)}
      <span className="font-normal text-[var(--text-muted)]">&nbsp;oldingi davrga nisbatan</span>
    </span>
  );
}

function KpiCard({ kpi, compact = false }: { kpi: Kpi; compact?: boolean }) {
  const ok = kpi.status === 'ok' && kpi.value != null;
  return (
    <div className={cn('ds-panel flex flex-col gap-1', compact ? 'p-3.5' : 'min-h-[132px] p-4')}>
      <p className="flex items-center gap-1.5 text-xs font-semibold text-[var(--text-secondary)]">
        <span aria-hidden className={cn('size-2 shrink-0 rounded-full', ok ? 'bg-[var(--brand)]' : 'bg-[var(--ds-track)]')} />
        {kpi.label}
      </p>
      {ok ? (
        <>
          <p className="text-2xl font-extrabold tracking-tight text-foreground tabular-nums">{fmt(kpi.value as number, kpi.unit)}</p>
          <Delta kpi={kpi} />
        </>
      ) : (
        <p className="text-[13px] font-medium leading-snug text-[var(--text-muted)]">
          {kpi.status === 'unavailable' ? "Hozircha o'lchanmaydi" : "Ma'lumot yetarli emas"}
        </p>
      )}
      <details className="mt-auto pt-1 text-[11px] text-[var(--text-muted)]">
        <summary className="cursor-pointer select-none font-medium hover:text-foreground">
          {ok ? `${kpi.n} ta kuzatuv · ishonch ${RELIABILITY[kpi.reliability || 'low']}` : 'Nega?'}
        </summary>
        <div className="mt-1.5 space-y-0.5 leading-snug">
          {!ok && <p>{kpi.reason}</p>}
          {kpi.formula && <p><b>Formula:</b> {kpi.formula}</p>}
          {kpi.source && <p><b>Manba:</b> {kpi.source}</p>}
          {kpi.window_days && <p><b>Davr:</b> so&apos;nggi {kpi.window_days} kun{kpi.min_n ? ` · kamida ${kpi.min_n}` : ''}</p>}
        </div>
      </details>
    </div>
  );
}

/* ── charts (bitta seriya, bitta o'q; jadval ko'rinishi screen reader uchun) ─ */

function WeeklyChart({ weeks, minN }: { weeks: Week[]; minN: number }) {
  const shown = weeks.filter((w) => !w.before_signup);
  if (!shown.some((w) => w.accuracy != null)) {
    return <p className="py-6 text-center text-xs text-[var(--text-muted)]">Hali birorta haftada {minN} tadan ko&apos;p yangi savol yechilmagan — grafik uchun ma&apos;lumot yetarli emas.</p>;
  }
  return (
    <figure>
      <div className="flex h-36 items-end gap-2" aria-hidden>
        {shown.map((w) => (
          <div key={w.start} className="group relative flex h-full flex-1 flex-col items-center justify-end gap-1">
            <span className="pointer-events-none absolute -top-1 z-10 hidden -translate-y-full whitespace-nowrap rounded-lg bg-[var(--ps-ink-solid)] px-2 py-1 text-[11px] text-[var(--ps-on-ink)] shadow group-hover:block">
              {shortDate(w.start)}–{shortDate(w.end)}: {w.accuracy != null ? `${w.accuracy}% (${w.first_attempts} savol)` : `ma'lumot kam (${w.first_attempts} savol)`}
            </span>
            {w.accuracy != null ? (
              <>
                <span className="text-[10px] font-semibold tabular-nums text-[var(--text-secondary)]">{Math.round(w.accuracy)}%</span>
                <div className="w-full max-w-7 rounded-xl bg-mint" style={{ height: `${Math.max(2, w.accuracy)}%` }} />
              </>
            ) : (
              <div className="h-4 w-full max-w-7 rounded-full border border-dashed border-[var(--border-strong)]" />
            )}
            <span className="text-[9px] tabular-nums text-[var(--text-muted)]">{shortDate(w.start)}</span>
          </div>
        ))}
      </div>
      <figcaption className="mt-2 text-[11px] text-[var(--text-muted)]">
        Haftalik birinchi urinish aniqligi. Punktir — o&apos;sha haftada {minN} tadan kam yangi savol.
      </figcaption>
      <table className="sr-only">
        <caption>Haftalik birinchi urinish aniqligi</caption>
        <thead><tr><th>Hafta</th><th>Aniqlik</th><th>Savollar</th></tr></thead>
        <tbody>
          {shown.map((w) => (
            <tr key={w.start}><td>{w.start} – {w.end}</td><td>{w.accuracy ?? "ma'lumot yetarli emas"}</td><td>{w.first_attempts}</td></tr>
          ))}
        </tbody>
      </table>
    </figure>
  );
}

function ActivityStrip({ days }: { days: { date: string; answers: number }[] }) {
  const max = Math.max(1, ...days.map((d) => d.answers));
  const active = days.filter((d) => d.answers > 0).length;
  return (
    <figure>
      <div className="flex h-16 items-end gap-[3px]" aria-hidden>
        {days.map((d) => (
          <div
            key={d.date}
            title={`${shortDate(d.date)}: ${d.answers} ta javob`}
            className={cn('flex-1 rounded-t-sm', d.answers ? 'bg-[#B8ABF7]' : 'bg-[var(--ds-track)]')}
            style={{ height: d.answers ? `${Math.max(12, (d.answers / max) * 100)}%` : '4px' }}
          />
        ))}
      </div>
      <figcaption className="mt-2 flex justify-between text-[11px] text-[var(--text-muted)]">
        <span>{shortDate(days[0]?.date || '')}</span>
        <span>{active} faol kun / {days.length}</span>
        <span>bugun</span>
      </figcaption>
      <table className="sr-only">
        <caption>Kunlik javoblar soni</caption>
        <tbody>{days.map((d) => <tr key={d.date}><td>{d.date}</td><td>{d.answers}</td></tr>)}</tbody>
      </table>
    </figure>
  );
}

/* ── mistakes / insights / recommendations ─────────────────────────────── */

function Insufficient({ children }: { children: React.ReactNode }) {
  return <p className="text-xs text-[var(--text-muted)]">{children}</p>;
}

function MistakesPanel({ m }: { m: Mistakes }) {
  return (
    <Panel>
      <PanelLabel icon={AlertTriangle}>XATOLAR TAHLILI · {m.window_days} KUN</PanelLabel>
      <div className="grid gap-5 @3xl:grid-cols-2">
        <div className="space-y-2.5">
          <p className="text-xs font-semibold text-[var(--text-secondary)]">Ehtimoliy sabablar</p>
          {m.categories.status === 'ok' ? (
            <>
              {m.categories.items.map((c) => (
                <div key={c.category} className="space-y-1">
                  <div className="flex justify-between gap-2 text-[13px]">
                    <span>{c.label}</span>
                    <span className="tabular-nums text-[var(--text-secondary)]">{c.count} · {Math.round(c.share)}%</span>
                  </div>
                  <div className="h-1.5 overflow-hidden rounded-full bg-[var(--ds-track)]">
                    <div className="h-full rounded-full bg-[var(--brand)]" style={{ width: `${c.share}%` }} />
                  </div>
                </div>
              ))}
              <p className="text-[11px] text-[var(--text-muted)]">{m.categories.n} ta xato asosida. {m.categories.note}</p>
            </>
          ) : (
            <Insufficient>Ma&apos;lumot yetarli emas: so&apos;nggi {m.window_days} kunda {m.categories.n} ta xato (kamida 5 kerak).</Insufficient>
          )}
        </div>
        <div className="space-y-3 text-[13px]">
          <div>
            <p className="text-xs font-semibold text-[var(--text-secondary)]">Takroriy xatolar</p>
            <p className="mt-0.5">
              {m.repeated.count ? `${m.repeated.count} ta savolda 2+ marta xato` : "Takroriy xato yo'q"}
              {m.repeated.topics.length > 0 && <span className="text-[var(--text-muted)]"> — {m.repeated.topics.map((t) => t.topic).join(', ')}</span>}
            </p>
          </div>
          <div>
            <p className="text-xs font-semibold text-[var(--text-secondary)]">Xatodan keyingi javob</p>
            {m.after_mistake.status === 'ok' ? (
              <p className="mt-0.5">Shu mavzudagi navbatdagi javobning <b className="tabular-nums">{m.after_mistake.value}%</b> i to&apos;g&apos;ri <span className="text-[var(--text-muted)]">({m.after_mistake.n} holat)</span></p>
            ) : <Insufficient>Ma&apos;lumot yetarli emas ({m.after_mistake.n} holat, kamida 10).</Insufficient>}
          </div>
          <div>
            <p className="text-xs font-semibold text-[var(--text-secondary)]">Tushuntirish samarasi</p>
            <Insufficient>{m.explanation_effect.reason}</Insufficient>
          </div>
          {m.focus_topics.length > 0 && (
            <div>
              <p className="text-xs font-semibold text-[var(--text-secondary)]">E&apos;tibor kerak mavzular</p>
              <ul className="mt-1 space-y-1">
                {m.focus_topics.map((t) => (
                  <li key={t.topic_id} className="flex justify-between gap-2">
                    <span className="truncate">{t.topic}</span>
                    <span className="shrink-0 tabular-nums text-[var(--text-muted)]">{MASTERY_LABEL[masteryLevel(t.mastery)]} · {t.attempts} javob</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </div>
    </Panel>
  );
}

function basisN(n: Insight['basis']['n']) {
  return typeof n === 'number' ? n : Object.values(n).reduce((a, b) => a + b, 0);
}

function InsightsPanel({ insights, note }: { insights: Insight[]; note: string }) {
  return (
    <Panel>
      <PanelLabel icon={Lightbulb}>XULOSALAR</PanelLabel>
      {insights.length === 0 ? (
        <Insufficient>Hozircha statistik jihatdan ishonchli xulosa yo&apos;q. {note}</Insufficient>
      ) : (
        <ul className="space-y-3">
          {insights.map((i) => (
            <li key={i.key} className="rounded-xl bg-[var(--brand-soft)] px-3.5 py-3">
              <div className="flex items-center gap-2">
                <p className="text-[13px] font-semibold">{i.title}</p>
                {i.kind === 'correlation' && <Pill tone="gold">bog&apos;liqlik</Pill>}
              </div>
              <p className="mt-1 text-[13px] leading-relaxed">{i.text}</p>
              <details className="mt-1 text-[11px] text-[var(--text-muted)]">
                <summary className="cursor-pointer select-none">Asosi</summary>
                <p className="mt-1">
                  {i.basis.method} · {basisN(i.basis.n)} ta kuzatuv · {i.basis.window_days} kun
                  {i.basis.p_value != null && ` · p = ${i.basis.p_value}`}
                </p>
              </details>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

function RecCard({ rec }: { rec: Rec }) {
  const accept = () => {
    apiFetch(`/api/dashboard/recommendations/${rec.id}/feedback/`, { method: 'POST', body: JSON.stringify({ outcome: 'accepted' }) }).catch(() => {});
  };
  const c = rec.content;
  return (
    <li className="ds-panel flex flex-col gap-2 p-4">
      <div className="flex flex-wrap items-center gap-1.5">
        <Pill tone="brand">{rec.type_label}</Pill>
        <span className="inline-flex items-center gap-1 text-[11px] text-[var(--text-muted)]"><Clock className="size-3" aria-hidden />~{rec.duration_min} daq</span>
      </div>
      <p className="text-[14px] font-semibold leading-snug">
        {rec.topic ? rec.topic.title : rec.type_label}
        {rec.subject && <span className="font-normal text-[var(--text-muted)]"> · {rec.subject.name}</span>}
      </p>
      <p className="text-[12.5px] text-[var(--text-secondary)]">{rec.reason}</p>
      {rec.gap && <p className="text-[12px] text-[var(--text-muted)]">Bo&apos;shliq: {rec.gap.text}</p>}
      {c && (
        <div className="space-y-1.5 border-t border-[var(--border)] pt-2 text-[12.5px]">
          {c.lessons.map((l) => (
            <Link key={l.lesson_id} href={l.href} className="flex items-center gap-1.5 hover:text-[var(--brand-text)]">
              <BookOpen className="size-3.5 shrink-0 text-[var(--brand)]" aria-hidden />
              <span className="truncate">{l.title}</span>
              {l.media.some((m) => m.locked) && <Lock className="size-3 shrink-0 text-[var(--text-muted)]" aria-label="Video yoki audio premium" />}
            </Link>
          ))}
          {c.content_needed && <p className="text-[var(--text-muted)]">Bu mavzu uchun dars hali tayyorlanmagan — mashqdan boshlang.</p>}
          {c.upgrade && (
            <Link href={c.upgrade.href} className="inline-flex items-center gap-1 text-[12px] font-semibold text-[var(--brand-text)] hover:underline">
              <Lock className="size-3" aria-hidden />
              Video/audio: {c.upgrade.name} — {Number(c.upgrade.price).toLocaleString('ru-RU')} so&apos;m
            </Link>
          )}
        </div>
      )}
      <Link href={rec.practice_href} onClick={accept} className="ps-chip mt-auto inline-flex w-fit cursor-pointer items-center gap-1.5 !bg-[var(--ps-green-deep)] !text-white">
        <PlayCircle className="size-3.5" aria-hidden />
        Boshlash
      </Link>
    </li>
  );
}

function RecommendationsPanel({ recs, chat = false }: { recs: Recs; chat?: boolean }) {
  return (
    <Panel>
      <PanelLabel icon={Target}>TAVSIYA ETILGAN DARS VA MASHQLAR</PanelLabel>
      {recs.items.length === 0 ? (
        <Insufficient>Hozircha tavsiya yo&apos;q — bir nechta test yechsangiz, bilim xaritangiz asosida tavsiyalar paydo bo&apos;ladi.</Insufficient>
      ) : (
        <ul className={cn('grid gap-3', chat ? 'sm:grid-cols-2' : '@3xl:grid-cols-3')}>
          {recs.items.map((r) => <RecCard key={r.id} rec={r} />)}
        </ul>
      )}
      {recs.outcomes.length > 0 && (
        <div className="mt-4 border-t border-[var(--border)] pt-3">
          <p className="mb-1.5 text-xs font-semibold text-[var(--text-secondary)]">Bajarilgan tavsiyalardan keyin</p>
          <ul className="space-y-1 text-[12.5px]">
            {recs.outcomes.map((o) => (
              <li key={o.id} className="flex justify-between gap-2">
                <span className="truncate">{o.topic}</span>
                <span className="shrink-0 tabular-nums text-[var(--text-muted)]">
                  {o.status === 'measured' ? `~${o.before}% → ~${o.after}% (${o.answers} javob)` : 'hali mashq qilinmagan'}
                </span>
              </li>
            ))}
          </ul>
          <p className="mt-1.5 text-[11px] text-[var(--text-muted)]">Bilim modelidagi o&apos;zgarish; buni faqat tavsiya ta&apos;siri deb bo&apos;lmaydi.</p>
        </div>
      )}
    </Panel>
  );
}

/* ── chat (Ildizbek javobi ostidagi kartalar; ma'lumot o'sha API'lardan) ── */

export type AnalyticsCard =
  | { kind: 'progress'; data: Pick<Learning, 'kpis' | 'insights' | 'note' | 'series'> }
  | { kind: 'mistakes'; data: Mistakes }
  | { kind: 'recommend'; data: Recs };

export function ChatAnalyticsCards({ cards }: { cards: AnalyticsCard[] }) {
  return (
    <div className="mt-3 space-y-3 rounded-[22px] bg-gradient-to-br from-[var(--brand-soft)] to-transparent p-2.5 ring-1 ring-[var(--brand)]/15 sm:p-3">
      <p className="ps-eyebrow flex items-center gap-1.5 px-1 text-[var(--text-muted)]">
        <Sparkles className="size-3.5 text-[var(--brand)]" aria-hidden />
        Natijalaringiz asosida · real ma&apos;lumot
      </p>
      {cards.map((c) => {
        if (c.kind === 'mistakes') return <MistakesPanel key={c.kind} m={c.data} />;
        if (c.kind === 'recommend') return <RecommendationsPanel key={c.kind} recs={c.data} chat />;
        const measured = c.data.kpis.filter((k) => k.status !== 'unavailable');
        const ok = measured.filter((k) => k.status === 'ok');
        const hasWeekly = c.data.series.weekly.some((w) => w.accuracy != null);
        if (!ok.length && !hasWeekly && !c.data.insights.length) {
          // Hammasi bo'sh: 5 ta bo'sh karta o'rniga bitta ixcham blok.
          return (
            <div key={c.kind} className="ds-panel flex flex-wrap items-center gap-3 p-4">
              <div className="min-w-0 flex-1">
                <p className="text-[13.5px] font-semibold">Ko&apos;rsatkichlar uchun ma&apos;lumot hali yetarli emas</p>
                <p className="mt-1 flex flex-wrap gap-1.5">
                  {measured.map((k) => <Pill key={k.key} tone="neutral">{k.label}</Pill>)}
                </p>
              </div>
              <Link href="/tests" className="ps-chip inline-flex items-center gap-1.5 !bg-[var(--ps-green-deep)] !text-white">
                <PlayCircle className="size-3.5" aria-hidden /> Test yechish
              </Link>
            </div>
          );
        }
        return (
          <div key={c.kind} className="space-y-3">
            <div className="grid grid-cols-2 gap-2.5 @2xl:grid-cols-3">
              {measured.map((k) => <KpiCard key={k.key} kpi={k} compact />)}
            </div>
            {hasWeekly && (
              <Panel>
                <PanelLabel icon={Target}>HAFTALIK PROGRESS</PanelLabel>
                <WeeklyChart weeks={c.data.series.weekly} minN={c.data.series.weekly_min_n} />
              </Panel>
            )}
            {c.data.insights.length > 0 && <InsightsPanel insights={c.data.insights} note={c.data.note} />}
          </div>
        );
      })}
    </div>
  );
}

/* ── root ─────────────────────────────────────────────────────────────── */

export default function LearningAnalytics() {
  const { isEnabled, loaded } = useFeatureFlags();
  const on = loaded && isEnabled(LEARNING_ANALYTICS_FLAG);
  const learning = useApiQuery<Learning>(on ? '/api/analytics/learning/' : null);
  const recs = useApiQuery<Recs>(on ? '/api/analytics/learning/recommendations/' : null);
  const [retrying, setRetrying] = useState(false);
  if (!on) return null;

  const header = (
    <div className="flex flex-wrap items-end justify-between gap-2">
      <div>
        <p className="ps-eyebrow inline-flex items-center gap-1.5 text-[var(--text-muted)]"><Sparkles className="size-3.5" aria-hidden />ILDIZBEK TAHLILI</p>
        <h2 className="mt-1 text-xl font-extrabold tracking-tight">O&apos;qish jarayoningiz</h2>
        <p className="text-xs text-[var(--text-muted)]">Faqat real natijalaringizdan. Ma&apos;lumot kam bo&apos;lsa, buni ochiq aytamiz.</p>
      </div>
    </div>
  );

  if (learning.loading) {
    return (
      <section className="space-y-4" aria-busy="true">
        {header}
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">{[...Array(4)].map((_, i) => <Skeleton key={i} className="h-32 rounded-xl" />)}</div>
        <Skeleton className="h-48 rounded-xl" />
      </section>
    );
  }
  if (learning.error || !learning.data) {
    return (
      <section className="space-y-3">
        {header}
        <Panel className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm text-[var(--text-secondary)]">Tahlilni yuklab bo&apos;lmadi.</p>
          <button
            type="button"
            disabled={retrying}
            onClick={async () => { setRetrying(true); await learning.refresh(); setRetrying(false); }}
            className="ps-chip inline-flex cursor-pointer items-center gap-1.5"
          >
            <RefreshCw className={cn('size-3.5', retrying && 'animate-spin')} aria-hidden /> Qayta urinish
          </button>
        </Panel>
      </section>
    );
  }

  const d = learning.data;
  const measured = d.kpis.filter((k) => k.status !== 'unavailable');
  const unavailable = d.kpis.filter((k) => k.status === 'unavailable');
  return (
    <section className="@container space-y-4" aria-label="Ildizbek tahlili">
      <div className="space-y-3 rounded-[28px] bg-lilac p-4 sm:p-5">
      {header}
      <div className="grid grid-cols-2 gap-2.5 @3xl:grid-cols-3">
        {measured.map((k) => <KpiCard key={k.key} kpi={k} />)}
      </div>
      {unavailable.length > 0 && (
        <p className="flex items-start gap-1.5 text-[11px] text-[var(--text-muted)]">
          <CheckCircle2 className="mt-px size-3.5 shrink-0" aria-hidden />
          {unavailable.map((k) => k.label).join(' va ')}: {unavailable[0].reason}
        </p>
      )}
      </div>
      <div className="grid gap-4 @3xl:grid-cols-2">
        <Panel>
          <PanelLabel icon={Target}>HAFTALIK PROGRESS</PanelLabel>
          <WeeklyChart weeks={d.series.weekly} minN={d.series.weekly_min_n} />
        </Panel>
        <Panel>
          <PanelLabel icon={Activity}>O&apos;QISH FAOLLIGI · 28 KUN</PanelLabel>
          <ActivityStrip days={d.series.activity} />
        </Panel>
      </div>
      {recs.data && <RecommendationsPanel recs={recs.data} />}
      <div className="grid gap-4 @3xl:grid-cols-2">
        <MistakesPanel m={d.mistakes} />
        <InsightsPanel insights={d.insights} note={d.note} />
      </div>
    </section>
  );
}
