'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { ArrowLeft, ArrowRight, CheckCircle2, Clock, Receipt, Upload, XCircle } from 'lucide-react';
import { toast } from 'sonner';
import { apiFetch } from '@/lib/api-client';
import AuthImage from '@/components/common/AuthImage';
import { useAuthStore } from '@/lib/auth-store';
import AppShell from '@/components/AppShell';
import { Skeleton } from '@/components/ui/skeleton';
import { cn } from '@/lib/utils';

type Payment = {
  id: number; plan_name: string; amount: string; status: string;
  created_at: string; admin_note: string;
  test_title: string | null;
};

const STATUS: Record<string, { label: string; tone: string; icon: typeof Clock }> = {
  awaiting_screenshot: { label: 'Skrinshot kutilmoqda', tone: 'bg-[var(--ps-neutral)] text-[var(--text-secondary)]', icon: Upload },
  pending: { label: "Ko'rib chiqilmoqda", tone: 'bg-butter', icon: Clock },
  approved: { label: 'Tasdiqlandi', tone: 'bg-mint text-teal-ink', icon: CheckCircle2 },
  rejected: { label: 'Rad etildi', tone: 'bg-peach text-coral-ink', icon: XCircle },
};

export default function MyPaymentsPage() {
  const { access } = useAuthStore();
  const [payments, setPayments] = useState<Payment[] | null>(null);

  useEffect(() => {
    if (!access) return;
    apiFetch<{ results: Payment[] }>('/api/premium/my-payments/').then((d) => setPayments(d.results))
      .catch((e) => toast.error(e instanceof Error ? e.message : "Yuklashda xatolik yuz berdi"));
  }, [access]);

  // Xulosa — faqat serverdan kelgan to'lovlardan hisoblanadi
  const approved = payments?.filter((p) => p.status === 'approved') ?? [];
  const waiting = payments?.filter((p) => p.status === 'pending' || p.status === 'awaiting_screenshot').length ?? 0;
  const totalPaid = approved.reduce((sum, p) => sum + Number(p.amount || 0), 0);

  return (
    <div className="theme-pastel min-h-screen w-full">
      <AppShell />
      <main className="page-shell flex-1 p-4 pb-16 sm:p-6">
        <div className="mx-auto max-w-2xl space-y-4">
          <div className="flex items-center justify-between gap-3">
            <Link href="/premium" aria-label="Orqaga" className="flex size-12 items-center justify-center rounded-full bg-[var(--surface-card)]">
              <ArrowLeft className="size-5" />
            </Link>
            <Link href="/premium" className="rounded-full bg-[var(--surface-card)] px-4 py-3 text-[13px] font-bold">Tariflar</Link>
          </div>
          <div>
            <h1 className="ps-display text-[2rem]">To&apos;lovlarim</h1>
            <p className="mt-1 text-sm text-[var(--text-muted)]">Yuborilgan to&apos;lovlaringiz va ularning tasdiqlanish holati.</p>
          </div>
          <div className="grid grid-cols-3 gap-2.5">
            {[
              { value: payments ? totalPaid.toLocaleString() : '—', label: "so'm tasdiqlangan", tint: 'bg-mint' },
              { value: payments ? waiting : '—', label: 'kutilmoqda', tint: 'bg-butter' },
              { value: payments ? payments.filter((p) => p.status === 'rejected').length : '—', label: 'rad etildi', tint: 'bg-peach' },
            ].map((x) => (
              <div key={x.label} className={cn('rounded-3xl p-3 text-center', x.tint)}>
                <p className="ps-num text-xl">{x.value}</p>
                <p className="text-xs text-[var(--text-secondary)]">{x.label}</p>
              </div>
            ))}
          </div>

          <section>
            {!payments && (
              <div className="space-y-2.5">
                {[0, 1, 2].map((i) => <Skeleton key={i} className="h-[88px] w-full rounded-card" />)}
              </div>
            )}

            {payments?.length === 0 && (
              <div className="flex flex-col items-center gap-3 rounded-3xl bg-[var(--surface-card)] p-10 text-center">
                <span className="inline-flex size-16 items-center justify-center rounded-full bg-lilac">
                  <Receipt className="size-7" />
                </span>
                <p className="text-[15px] font-bold">Hali to&apos;lov qilinmagan</p>
                <p className="max-w-xs text-[13px] text-[var(--text-muted)]">Tarif tanlab obunani boshlang — to&apos;lovlaringiz shu yerda ko&apos;rinadi.</p>
                <Link href="/premium" className="ps-btn ps-btn-ink mt-1">
                  Tariflarni ko&apos;rish
                  <span className="ps-btn-arrow"><ArrowRight className="size-4" /></span>
                </Link>
              </div>
            )}

            {payments && payments.length > 0 && (
              <div className="space-y-2.5">
                {payments.map((p) => {
                  const st = STATUS[p.status] ?? { label: p.status, tone: 'bg-[var(--ps-neutral)] text-[var(--text-secondary)]', icon: Clock };
                  const StIcon = st.icon;
                  return (
                    <Link
                      key={p.id}
                      href={`/premium/payment/${p.id}`}
                      className="group flex items-center gap-4 rounded-3xl bg-[var(--surface-card)] p-3 pr-4 transition-transform hover:-translate-y-0.5"
                    >
                      <div className="relative size-16 shrink-0 overflow-hidden rounded-2xl bg-soft">
                        <Receipt className="absolute left-1/2 top-1/2 size-6 -translate-x-1/2 -translate-y-1/2 text-[var(--text-faint)]" />
                        <AuthImage
                          path={`/api/premium/payments/${p.id}/screenshot/`}
                          alt=""
                          className="relative size-full object-cover"
                        />
                      </div>
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-[15px] font-bold">{p.plan_name}</p>
                        {p.test_title && <p className="truncate text-[12.5px] font-semibold text-[var(--ps-purple)]">{p.test_title}</p>}
                        <p className="mt-0.5 text-[12px] font-semibold text-[var(--text-muted)]">
                          #{p.id} · {new Date(p.created_at).toLocaleDateString('uz-UZ')}
                        </p>
                        {p.status === 'rejected' && p.admin_note && (
                          <p className="mt-1 line-clamp-1 text-[12px] font-semibold text-[var(--ps-coral)]">{p.admin_note}</p>
                        )}
                      </div>
                      <div className="flex shrink-0 flex-col items-end gap-1.5">
                        <p className="ps-num text-[20px] leading-none">
                          {Number(p.amount).toLocaleString()}
                          <span className="ml-1 text-[0.55em] opacity-60">so&apos;m</span>
                        </p>
                        <span className={cn('inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[11.5px] font-bold', st.tone)}>
                          <StIcon className="size-3.5" />
                          {st.label}
                        </span>
                      </div>
                      <ArrowRight className="hidden size-4 shrink-0 text-[var(--text-muted)] transition-transform group-hover:translate-x-0.5 sm:block" />
                    </Link>
                  );
                })}
              </div>
            )}
          </section>
        </div>
      </main>
    </div>
  );
}
