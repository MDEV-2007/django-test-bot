'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { ArrowUpRight, Bot, Check, ChevronDown, Circle, Loader2, RotateCcw, Sparkles, TrendingUp } from 'lucide-react';
import Ildizbek from '@/components/ildizbek/Ildizbek';
import { toast } from 'sonner';
import { Skeleton } from '@/components/ui/skeleton';
import { useApiQuery } from '@/lib/api-cache';
import { PRIORITY_LABEL, TODAY_PATH, UZ_WEEKDAYS, acceptPlan, setTaskStatus, uzDate, type PlanTask, type TodayPlan } from '@/lib/tutor';
import { cn } from '@/lib/utils';

function EvidenceBadge({ t }: { t: PlanTask }) {
  if (!t.evidence) return null;
  const improved = t.learning_state === 'improvement_observed';
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-semibold',
        improved ? 'bg-[var(--ps-green)]/15 text-[var(--ps-green)]' : 'bg-[var(--border-strong)]/40 text-[var(--text-muted)]',
      )}
      title="Mashq natijasi bilim modeliga yozildi"
    >
      {improved && <TrendingUp className="size-3" aria-hidden />}
      {t.evidence.correct}/{t.evidence.answers} to&apos;g&apos;ri
      {improved && t.evidence.mastery_after != null && ` · ~${t.evidence.mastery_after}%`}
    </span>
  );
}

/** Yangi natijalar asosida taklif qilingan reja yangilanishi: farqni ko'rsatadi, faqat o'quvchi
 *  "Qabul qilish"ni bossa almashtiriladi. Yopilsa, shu taklif shu brauzerda qayta ko'rinmaydi. */
function PlanUpdateBanner({ update, onDone }: { update: NonNullable<TodayPlan['plan_update']>; onDone: () => void }) {
  const key = `tutor_plan_update_dismissed:${update.plan_id}`;
  const [hidden, setHidden] = useState(() => typeof window !== 'undefined' && localStorage.getItem(key) === '1');
  const [busy, setBusy] = useState(false);
  if (hidden) return null;

  async function accept() {
    setBusy(true);
    try {
      await acceptPlan(update.plan_id, true);
      toast.success('Reja yangilandi');
      onDone();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Saqlab bo'lmadi");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div role="region" aria-label="Rejani yangilash taklifi" className="mb-5 rounded-2xl border border-[var(--ps-green-deep)]/30 bg-[var(--ps-paper)] p-4 text-sm">
      <p className="flex items-center gap-1.5 font-semibold"><TrendingUp className="size-4 text-[var(--ps-green-deep)]" aria-hidden /> Rejani yangilash taklifi</p>
      <p className="mt-1 text-[13px] text-[var(--text-secondary)]">{update.reason}</p>
      {(update.added.length > 0 || update.removed.length > 0) && (
        <ul className="mt-2 space-y-0.5 text-[12.5px]">
          {update.added.map((t) => <li key={`a${t}`}><span className="font-bold text-[var(--ps-green-deep)]">+</span> {t}</li>)}
          {update.removed.map((t) => <li key={`r${t}`} className="text-[var(--text-muted)]"><span className="font-bold">−</span> <s>{t}</s></li>)}
        </ul>
      )}
      <div className="mt-3 flex gap-2">
        <button type="button" disabled={busy} onClick={accept} className="ps-btn-ink flex cursor-pointer items-center gap-1.5 rounded-full px-4 py-1.5 text-[13px] font-semibold disabled:opacity-50">
          {busy && <Loader2 className="size-3.5 animate-spin" />} Qabul qilish
        </button>
        <button type="button" onClick={() => { localStorage.setItem(key, '1'); setHidden(true); }} className="ps-chip cursor-pointer">
          Hozircha yo&apos;q
        </button>
      </div>
    </div>
  );
}

/** Bosh sahifadagi "Bugungi o'quv reja" (Ildiz AI). Faqat feature flag yoqilganda chiziladi. */
export default function DailyPlanCard() {
  const { data, error, loading, refresh } = useApiQuery<TodayPlan>(TODAY_PATH);
  const [tasks, setTasks] = useState<PlanTask[]>([]);
  const [pending, setPending] = useState<number | null>(null);

  useEffect(() => {
    if (data) setTasks(data.tasks);
  }, [data]);

  async function toggle(t: PlanTask) {
    const next = t.status === 'completed' ? 'pending' : 'completed';
    setPending(t.id);
    setTasks((ts) => ts.map((x) => (x.id === t.id ? { ...x, status: next } : x)));
    try {
      const saved = await setTaskStatus(t.id, next);
      setTasks((ts) => ts.map((x) => (x.id === t.id ? saved : x)));
      if (next === 'completed') {
        toast.success('Barakalla! Vazifa bajarildi', {
          description: t.title,
          action: { label: 'Qaytarish', onClick: () => toggle(saved) },
        });
      }
    } catch (e) {
      setTasks((ts) => ts.map((x) => (x.id === t.id ? t : x)));
      toast.error(e instanceof Error ? e.message : 'Saqlab bo\'lmadi');
    } finally {
      setPending(null);
    }
  }

  function start(t: PlanTask) {
    if (t.status === 'pending') setTaskStatus(t.id, 'started').catch(() => {});
  }

  if (loading && !data) {
    return (
      <div className="ps-card ps-card-cream p-6 sm:p-7" aria-busy="true" aria-label="Reja yuklanmoqda">
        <Skeleton className="h-4 w-32 rounded-full" />
        <Skeleton className="mt-3 h-8 w-2/3 rounded-2xl" />
        <Skeleton className="mt-5 h-2 w-full rounded-full" />
        <div className="mt-5 space-y-3">
          {[0, 1, 2].map((i) => <Skeleton key={i} className="h-12 w-full rounded-2xl" />)}
        </div>
      </div>
    );
  }

  if (error && !data) {
    return (
      <div className="ps-card ps-card-cream p-6 sm:p-7" role="alert">
        <p className="ps-eyebrow text-[var(--text-muted)]">Bugungi o&apos;quv reja</p>
        <p className="mt-3 text-sm text-[var(--text-muted)]">Rejani yuklab bo&apos;lmadi.</p>
        <button type="button" onClick={() => refresh()} className="ps-btn ps-btn-light mt-4">Qayta urinish</button>
      </div>
    );
  }

  if (!data) return null;

  const dateLabel = uzDate(data.date);

  if (!data.plan || tasks.length === 0) {
    return (
      <div className="ps-card ps-card-cream p-6 sm:p-7">
        <p className="ps-eyebrow text-[var(--text-muted)]">Bugungi o&apos;quv reja · {dateLabel}</p>
        <h2 className="ps-display mt-2 text-[26px] sm:text-[30px]">Bugungi shaxsiy rejangiz hali yaratilmagan.</h2>
        <p className="mt-2 text-sm text-[var(--text-muted)]">
          Ildizbek test natijalaringiz va bilim xaritangiz asosida vaqtingizga mos reja taklif qiladi. Qabul qilishdan oldin
          ko&apos;rib chiqasiz.
        </p>
        <div className="mt-5 flex flex-wrap gap-2">
          {data.proposed_plan_id ? (
            <Link href="/mentor" className="ps-btn ps-btn-ink">
              <Sparkles className="size-4" aria-hidden /> Taklif tayyor — ko&apos;rib chiqish
            </Link>
          ) : (
            <Link href="/mentor?intent=plan" className="ps-btn ps-btn-ink">
              <Sparkles className="size-4" aria-hidden /> AI orqali reja tuzish
            </Link>
          )}
        </div>
      </div>
    );
  }

  const done = tasks.filter((t) => t.status === 'completed').length;
  const pct = Math.round((done / tasks.length) * 100);
  const minutes = tasks.reduce((s, t) => s + t.duration_minutes, 0);
  const open = tasks.filter((t) => t.status !== 'completed' && t.status !== 'skipped');
  const finished = tasks.filter((t) => t.status === 'completed');
  const next = open[0];
  const allDone = open.length === 0;

  return (
    <div className="ps-card ps-card-cream p-6 sm:p-7">
      {data.plan_update && <PlanUpdateBanner update={data.plan_update} onDone={refresh} />}
      <div className="flex flex-wrap items-center gap-2">
        <p className="ps-eyebrow text-[var(--text-muted)]">Bugungi o&apos;quv reja · {dateLabel}</p>
        {data.plan.generated_by === 'ai' && (
          <span className="inline-flex items-center gap-1 rounded-full bg-[var(--ps-purple)]/12 px-2 py-0.5 text-[11px] font-bold text-[var(--brand-text)]">
            <Ildizbek size={16} animate={false} className="-my-0.5" /> Ildizbek
          </span>
        )}
      </div>
      <h2 className="ps-display mt-2 text-[26px] sm:text-[30px]">{data.plan.title}</h2>
      {data.plan.objective && <p className="mt-1 text-sm text-[var(--text-muted)]">Maqsad: {data.plan.objective}</p>}

      <div className="mt-5 flex items-baseline justify-between gap-3 text-sm">
        <span className="font-semibold">{done}/{tasks.length} vazifa bajarildi</span>
        <span className="text-[var(--text-muted)]">~{minutes} daqiqa</span>
      </div>
      <div
        className="mt-2 h-2.5 overflow-hidden rounded-full bg-[var(--border-strong)]/40"
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={pct}
        aria-label="Reja bajarilishi"
      >
        <div className="h-full rounded-full bg-[var(--ps-purple)] transition-all" style={{ width: `${Math.max(pct, 2)}%` }} />
      </div>

      {allDone ? (
        <div className="mt-5 flex flex-col items-center gap-3 rounded-2xl bg-[var(--ps-paper)]/70 px-4 py-6 text-center sm:flex-row sm:text-left">
          <Ildizbek mood="proud" size={88} className="shrink-0" />
          <div>
            <p className="ps-display text-[22px]">Bugungi reja bajarildi!</p>
            <p className="mt-1 text-sm text-[var(--text-muted)]">
              Ajoyib ish. Ertangi kun uchun yangi reja tuzishingiz yoki Ildizbek bilan natijalarni muhokama qilishingiz mumkin.
            </p>
          </div>
        </div>
      ) : (
      <ol className="mt-5 space-y-2.5" aria-label="Bajarilmagan vazifalar">
        {open.map((t, i) => {
          const isDone = t.status === 'completed';
          return (
            <li key={t.id} className="flex items-center gap-3 rounded-2xl bg-[var(--ps-paper)]/70 px-3 py-2.5">
              <button
                type="button"
                onClick={() => toggle(t)}
                disabled={pending === t.id}
                className={cn(
                  'flex size-7 shrink-0 items-center justify-center rounded-full border-2 transition-colors',
                  isDone ? 'border-[var(--ps-purple)] bg-[var(--ps-purple)] text-white' : 'border-[var(--border-strong)]',
                )}
                aria-label={isDone ? `${t.title}: bajarilmagan deb belgilash` : `${t.title}: bajarildi deb belgilash`}
                aria-pressed={isDone}
              >
                {pending === t.id ? <Loader2 className="size-3.5 animate-spin" /> : isDone ? <Check className="size-4" /> : <Circle className="size-0" />}
              </button>
              <div className="min-w-0 flex-1">
                <p className={cn('truncate text-sm font-semibold', isDone && 'text-[var(--text-muted)] line-through')}>
                  {i + 1}. {t.title}
                </p>
                <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-[var(--text-muted)]">
                  <span>{t.duration_minutes} daq</span>
                  <span>· {PRIORITY_LABEL[t.priority]}</span>
                  {t.subject && <span>· {t.subject.name}</span>}
                  <EvidenceBadge t={t} />
                </p>
              </div>
              {!isDone && (
                <Link
                  href={t.href}
                  onClick={() => start(t)}
                  className="ps-btn-arrow !m-0 shrink-0"
                  aria-label={`${t.title}: ${t.status === 'started' ? 'davom etish' : 'boshlash'}`}
                >
                  <ArrowUpRight className="size-4" />
                </Link>
              )}
            </li>
          );
        })}
      </ol>
      )}

      {finished.length > 0 && (
        <details className="group mt-3">
          <summary className="flex w-fit cursor-pointer list-none items-center gap-1.5 rounded-full px-2 py-1 text-xs font-semibold text-[var(--text-muted)] hover:text-foreground [&::-webkit-details-marker]:hidden">
            <Check className="size-3.5 text-[var(--ps-green-deep)]" aria-hidden />
            Bajarilganlar ({finished.length})
            <ChevronDown className="size-3.5 transition group-open:rotate-180" aria-hidden />
          </summary>
          <ul className="mt-2 space-y-1.5">
            {finished.map((t) => (
              <li key={t.id} className="flex items-center gap-3 rounded-2xl px-3 py-2 text-sm text-[var(--text-muted)]">
                <Check className="size-4 shrink-0 text-[var(--ps-green-deep)]" aria-hidden />
                <span className="min-w-0 flex-1 truncate line-through">{t.title}</span>
                <EvidenceBadge t={t} />
                <button
                  type="button"
                  onClick={() => toggle(t)}
                  disabled={pending === t.id}
                  className="inline-flex shrink-0 cursor-pointer items-center gap-1 rounded-full px-2 py-1 text-xs font-semibold hover:bg-black/5 hover:text-foreground dark:hover:bg-white/10"
                  aria-label={`${t.title}: bajarilmagan deb belgilash`}
                >
                  {pending === t.id ? <Loader2 className="size-3 animate-spin" /> : <RotateCcw className="size-3" aria-hidden />}
                  Qaytarish
                </button>
              </li>
            ))}
          </ul>
        </details>
      )}

      {data.week.length > 1 && (
        <div className="mt-5" aria-label="So'nggi 7 kun">
          <p className="text-xs font-semibold text-[var(--text-muted)]">So&apos;nggi kunlar</p>
          <div className="mt-2 flex items-end gap-1.5">
            {data.week.map((d) => (
              <div key={d.date} className="flex flex-1 flex-col items-center gap-1" title={`${d.completed}/${d.total}`}>
                <div className="flex h-10 w-full items-end overflow-hidden rounded-md bg-[var(--border-strong)]/30">
                  <div className="w-full bg-[var(--ps-purple)]/70" style={{ height: `${d.total ? (d.completed / d.total) * 100 : 0}%` }} />
                </div>
                <span className="text-[11px] text-[var(--text-muted)]">{UZ_WEEKDAYS[new Date(`${d.date}T00:00:00`).getDay()].slice(0, 2)}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      <p className="mt-4 text-xs text-[var(--text-muted)]">
        Belgilash — reja hisobi uchun. Bilim darajangiz faqat test va mashqdagi javoblaringizdan baholanadi.
      </p>

      <div className="mt-4 flex flex-wrap gap-2">
        {next ? (
          <Link href={next.href} onClick={() => start(next)} className="ps-btn ps-btn-ink">
            O&apos;qishni davom ettirish
          </Link>
        ) : (
          <Link href="/mentor?intent=tomorrow" className="ps-btn ps-btn-ink">
            <Sparkles className="size-4" aria-hidden /> Ertangi reja tuzish
          </Link>
        )}
        <Link href="/mentor?intent=discuss" className="ps-btn ps-btn-light">
          <Bot className="size-4" aria-hidden /> Rejani AI bilan muhokama qilish
        </Link>
      </div>
    </div>
  );
}
