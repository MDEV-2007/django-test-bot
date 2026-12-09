'use client';

import { useState } from 'react';
import Link from 'next/link';
import { CalendarCheck, Check, Clock, Loader2, RefreshCw } from 'lucide-react';
import { toast } from 'sonner';
import { ApiError } from '@/lib/api-client';
import { PRIORITY_LABEL, acceptPlan, generatePlan, uzDate, type Plan } from '@/lib/tutor';
import { cn } from '@/lib/utils';

const TYPE_LABEL: Record<Plan['plan_type'], string> = { daily: 'Kunlik reja', weekly: 'Haftalik reja', exam: 'Imtihon rejasi' };

/** Chatda taklif qilingan reja: ko'rib chiqish, qabul qilish yoki qayta tuzish. */
export default function PlanProposalCard({ plan: initial }: { plan: Plan }) {
  const [plan, setPlan] = useState(initial);
  const [busy, setBusy] = useState<'accept' | 'regen' | null>(null);
  const [needsReplace, setNeedsReplace] = useState(false);

  async function accept(replace = false) {
    setBusy('accept');
    try {
      setPlan(await acceptPlan(plan.id, replace));
      setNeedsReplace(false);
      toast.success('Reja qabul qilindi — u bosh sahifada ko\'rinadi');
    } catch (e) {
      if (e instanceof ApiError && e.status === 409) setNeedsReplace(true);
      else toast.error(e instanceof Error ? e.message : 'Xatolik');
    } finally {
      setBusy(null);
    }
  }

  async function regenerate() {
    setBusy('regen');
    try {
      setPlan(await generatePlan(plan.plan_type));
      setNeedsReplace(false);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Xatolik');
    } finally {
      setBusy(null);
    }
  }

  const byDay = plan.tasks.reduce<Record<string, Plan['tasks']>>((acc, t) => {
    (acc[t.scheduled_date] ||= []).push(t);
    return acc;
  }, {});
  const days = Object.keys(byDay).sort();
  const multiDay = days.length > 1;

  return (
    <div className="mt-3 rounded-2xl bg-[var(--ps-paper)] p-3.5 text-foreground ring-1 ring-black/[0.06] dark:ring-white/10">
      <div className="flex items-start gap-2.5">
        <CalendarCheck className="mt-0.5 size-4 shrink-0 text-[var(--ps-purple)]" aria-hidden />
        <div className="min-w-0 flex-1">
          <p className="text-[12px] font-semibold uppercase tracking-wide text-muted-foreground">
            {TYPE_LABEL[plan.plan_type]}
            {plan.exam_target && ` · ${plan.exam_target}`} · {plan.generated_by === 'ai' ? 'AI tuzgan' : 'Tizim tuzgan'}
          </p>
          <p className="font-bold">{plan.title}</p>
          {plan.objective && <p className="mt-0.5 text-xs text-muted-foreground">{plan.objective}</p>}
        </div>
        <span className="flex shrink-0 items-center gap-1 text-xs text-muted-foreground">
          <Clock className="size-3.5" aria-hidden />
          {plan.estimated_minutes} daq
        </span>
      </div>

      <ol className="mt-3 space-y-2">
        {days.slice(0, 8).map((d) => (
          <li key={d}>
            {multiDay && <p className="mb-1 text-[12px] font-semibold text-muted-foreground">{uzDate(d)}</p>}
            <ul className="space-y-1.5">
              {byDay[d].map((t) => (
                <li key={t.id} className="flex items-start gap-2 text-xs sm:text-sm">
                  <span
                    className={cn(
                      'mt-1 size-2 shrink-0 rounded-full',
                      t.priority === 'high' ? 'bg-[#FF9500]' : t.priority === 'medium' ? 'bg-[#007AFF]' : 'bg-muted-foreground/40',
                    )}
                    aria-label={PRIORITY_LABEL[t.priority]}
                  />
                  <span className="min-w-0 flex-1">
                    <span className="font-medium">{t.title}</span>
                    <span className="text-muted-foreground"> · {t.duration_minutes} daq</span>
                    {t.reason && <span className="block text-[12px] text-muted-foreground">{t.reason}</span>}
                  </span>
                  {t.status === 'completed' && <Check className="size-4 shrink-0 text-[var(--ps-green-deep)]" aria-label="Bajarilgan" />}
                </li>
              ))}
            </ul>
          </li>
        ))}
      </ol>
      {days.length > 8 && <p className="mt-2 text-xs text-muted-foreground">+ yana {days.length - 8} kun (nazorat testlari)</p>}

      {plan.status === 'proposed' ? (
        <div className="mt-3 space-y-2">
          {needsReplace && (
            <p className="rounded-lg bg-[#FF9500]/10 p-2 text-xs">
              Bu davr uchun qabul qilingan reja bor. Almashtirsangiz, bajarilgan vazifalar saqlanadi.
            </p>
          )}
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => accept(needsReplace)}
              disabled={busy !== null}
              className="inline-flex items-center gap-1.5 ps-btn-ink rounded-full px-4 py-2 text-xs font-semibold disabled:opacity-50"
            >
              {busy === 'accept' ? <Loader2 className="size-3.5 animate-spin" /> : <Check className="size-3.5" />}
              {needsReplace ? 'Almashtirish' : 'Qabul qilish'}
            </button>
            <button
              type="button"
              onClick={regenerate}
              disabled={busy !== null}
              className="inline-flex items-center gap-1.5 rounded-full border border-border px-4 py-2 text-xs font-semibold disabled:opacity-50"
            >
              {busy === 'regen' ? <Loader2 className="size-3.5 animate-spin" /> : <RefreshCw className="size-3.5" />}
              Qayta tuzish
            </button>
          </div>
        </div>
      ) : (
        <p className="mt-3 text-xs font-semibold text-muted-foreground">
          {plan.status === 'active' ? (
            <>
              Qabul qilingan. <Link href="/dashboard" className="font-bold text-foreground underline underline-offset-2 hover:underline">Bosh sahifada ochish</Link>
            </>
          ) : (
            'Bu taklif eskirgan.'
          )}
        </p>
      )}
    </div>
  );
}
