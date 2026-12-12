'use client';

import { useEffect, useState } from 'react';
import { useParams } from 'next/navigation';
import Link from 'next/link';
import { CheckCircle2, XCircle, Clock, ChevronLeft, Check } from 'lucide-react';
import { apiFetch } from '@/lib/api-client';
import { useAuthStore } from '@/lib/auth-store';
import AppShell from '@/components/AppShell';
import { Skeleton } from '@/components/ui/skeleton';

type Payment = {
  id: number; plan_name: string; amount: string; status: 'pending' | 'approved' | 'rejected';
  created_at: string; reviewed_at: string | null; admin_note: string | null;
};

const POLL_MS = 4000;

export default function PaymentStatusPage() {
  const { id } = useParams<{ id: string }>();
  const { access } = useAuthStore();
  const [payment, setPayment] = useState<Payment | null>(null);

  useEffect(() => {
    if (!access) return;
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout>;

    const load = async () => {
      const data = await apiFetch<Payment>(`/api/premium/payments/${id}/`);
      if (cancelled) return;
      setPayment(data);
      if (data.status === 'pending') timer = setTimeout(load, POLL_MS);
    };
    load();

    return () => { cancelled = true; clearTimeout(timer); };
  }, [access, id]);

  if (!payment) {
    return (
      <>
        <AppShell />
        <main className="page-shell-narrow flex-1 space-y-5 p-4 sm:p-6">
          <Skeleton className="h-10 w-40" />
          <Skeleton className="h-72 w-full" />
        </main>
      </>
    );
  }

  const view = {
    approved: { icon: CheckCircle2, tint: 'bg-mint', title: 'Tasdiqlandi!', text: "To'lovingiz tasdiqlandi va premium kirish avtomatik ochildi." },
    rejected: { icon: XCircle, tint: 'bg-peach', title: 'Rad etildi', text: payment.admin_note || "To'lov tasdiqlanmadi. Qo'llab-quvvatlash bilan bog'laning yoki qayta urinib ko'ring." },
    pending: { icon: Clock, tint: 'bg-butter', title: "Ko'rib chiqilmoqda", text: "To'lovingiz admin tomonidan tekshirilmoqda. Tasdiqlangach premium avtomatik ochiladi va sizga bildirishnoma keladi." },
  }[payment.status];
  const Icon = view?.icon ?? Clock;

  return (
    <div className="theme-pastel min-h-screen w-full">
      <AppShell />
      <main className="page-shell-narrow flex-1 space-y-4 p-4 pb-28 sm:p-6">
        <div className="flex items-center gap-3">
          <Link href="/premium" aria-label="Tariflar" className="flex size-12 items-center justify-center rounded-full bg-[var(--surface-card)]">
            <ChevronLeft className="size-5" />
          </Link>
          <p className="flex-1 pr-12 text-center text-[15px] font-bold">To&apos;lov holati</p>
        </div>

        {view && (
          <div className={`rounded-[32px] p-8 text-center ${view.tint}`}>
            <span className={`mx-auto flex size-16 items-center justify-center rounded-full bg-ink text-white ${payment.status === 'pending' ? 'animate-pulse' : ''}`}>
              <Icon className="size-7" />
            </span>
            <h1 className="ps-display mt-4 text-2xl">{view.title}</h1>
            <p className="mx-auto mt-2 max-w-sm text-sm text-[var(--text-secondary)]">{view.text}</p>
          </div>
        )}

        <dl className="ps-card divide-y divide-[var(--border-card)] px-4 text-sm">
          {[
            ['Reja', payment.plan_name],
            ['Summa', `${Number(payment.amount).toLocaleString()} so'm`],
            ['Sana', new Date(payment.created_at).toLocaleString('uz-UZ')],
            ['To\'lov raqami', `#${id}`],
          ].map(([k, v]) => (
            <div key={k} className="flex justify-between gap-3 py-3">
              <dt className="text-[var(--text-muted)]">{k}</dt>
              <dd className="font-bold">{v}</dd>
            </div>
          ))}
        </dl>

        <div className="ps-card p-4">
          <h2 className="text-[15px] font-bold">Holatlar</h2>
          <ol className="mt-3 space-y-3 text-[13px]">
            {[
              ['Chek yuborildi', 'bg-teal-brand text-white'],
              [payment.status === 'rejected' ? 'Moderator rad etdi' : payment.status === 'approved' ? 'Moderator tasdiqladi' : 'Moderator tekshirmoqda',
                payment.status === 'rejected' ? 'bg-coral text-white' : payment.status === 'approved' ? 'bg-teal-brand text-white' : 'bg-gold text-white'],
              [payment.status === 'approved' ? 'Kirish ochildi' : 'Kirish ochiladi', payment.status === 'approved' ? 'bg-teal-brand text-white' : 'bg-soft'],
            ].map(([label, tone]) => (
              <li key={label} className="flex items-center gap-2.5">
                <span className={`flex size-6 items-center justify-center rounded-full ${tone}`}><Check className="size-3 stroke-[3]" /></span>
                {label}
              </li>
            ))}
          </ol>
        </div>

        <Link href="/premium/payments" className="flex h-12 w-full items-center justify-center rounded-full bg-ink text-sm font-bold text-white">
          To&apos;lovlarim ro&apos;yxati
        </Link>
      </main>
    </div>
  );
}
