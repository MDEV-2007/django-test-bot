'use client';

import { Suspense, useEffect, useState } from 'react';
import Link from 'next/link';
import { useParams, useRouter, useSearchParams } from 'next/navigation';
import { ChevronLeft, Copy, Check, Image as ImageIcon, ArrowRight } from 'lucide-react';
import { toast } from 'sonner';
import { apiFetch, apiUpload } from '@/lib/api-client';
import { trackEvent } from '@/lib/analytics';
import { useAuthStore } from '@/lib/auth-store';
import AppShell from '@/components/AppShell';
import { Skeleton } from '@/components/ui/skeleton';

type CheckoutInfo = {
  plan: { id: number; name: string; price: string };
  test: { id: number; title: string } | null;
  card_number: string;
  card_holder: string;
};

// Faqat ko'rsatma matni uchun: to'lov qaysi ilovadan bo'lmasin, chek bir xil tekshiriladi.
const METHODS = ['Click', 'Payme', 'Uzum Bank', 'Bank ilovasi'];

function Step({ n, title, active, children }: { n: number; title: string; active?: boolean; children: React.ReactNode }) {
  return (
    <li className="flex gap-3">
      <span className={`flex size-8 shrink-0 items-center justify-center rounded-full text-[13px] font-bold ${active ? 'bg-ink text-white' : 'bg-soft'}`}>{n}</span>
      <span className="min-w-0 flex-1">
        <span className="block text-sm font-bold">{title}</span>
        <span className="block text-xs text-[var(--text-muted)]">{children}</span>
      </span>
    </li>
  );
}

export default function CheckoutPage() {
  return (
    <Suspense fallback={null}>
      <CheckoutPageInner />
    </Suspense>
  );
}

function CheckoutPageInner() {
  const { planId } = useParams<{ planId: string }>();
  const testId = useSearchParams().get('test') || '';
  const router = useRouter();
  const { access, authReady } = useAuthStore();
  const [info, setInfo] = useState<CheckoutInfo | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [receiptId, setReceiptId] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [copied, setCopied] = useState(false);
  const [method, setMethod] = useState(METHODS[0]);

  // Voronka: to'lov sahifasi ochildi.
  useEffect(() => {
    if (access) trackEvent('checkout_view', { plan_id: planId, feature: testId ? 'mock' : undefined });
  }, [access, planId, testId]);

  useEffect(() => {
    if (authReady && !access) {
      const currentUrl = `/premium/checkout/${planId}${testId ? `?test=${testId}` : ''}`;
      router.replace(`/register?next=${encodeURIComponent(currentUrl)}`);
      return;
    }
    if (!access) return;
    const q = testId ? `?test=${testId}` : '';
    apiFetch<CheckoutInfo>(`/api/premium/checkout/${planId}/${q}`)
      .then(setInfo)
      .catch((e) => toast.error(e instanceof Error ? e.message : 'Yuklashda xatolik yuz berdi'));
  }, [authReady, access, planId, testId, router]);

  async function submit() {
    if (!file) {
      setError('Iltimos, to\'lov cheki skrinshotini tanlang.');
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const form = new FormData();
      form.append('screenshot', file);
      form.append('receipt_id', receiptId);
      if (testId) form.append('test', testId);
      const res = await apiUpload<{ payment_id: number }>(`/api/premium/checkout/${planId}/`, form);
      router.push(`/premium/payment/${res.payment_id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Xatolik');
    } finally {
      setSubmitting(false);
    }
  }

  function copyCard() {
    if (!info) return;
    navigator.clipboard.writeText(info.card_number.replace(/\s+/g, ''));
    setCopied(true);
    toast.success('Karta raqami nusxalandi');
    setTimeout(() => setCopied(false), 2000);
  }

  if (!info) {
    return (
      <>
        <AppShell />
        <main className="page-shell-narrow flex-1 space-y-5 p-4 sm:p-6">
          <Skeleton className="h-36 w-full rounded-2xl" />
          <Skeleton className="h-44 w-full rounded-2xl" />
          <Skeleton className="h-36 w-full rounded-2xl" />
        </main>
      </>
    );
  }

  return (
    <>
      <AppShell />
      <main className="theme-pastel page-shell-narrow flex-1 space-y-6 bg-[var(--bg-page)] p-4 pb-16 sm:p-6">
        <div className="flex items-center gap-3">
          <Link href="/premium" aria-label="Tariflarga qaytish" className="flex size-12 items-center justify-center rounded-full bg-[var(--surface-card)]">
            <ChevronLeft className="size-5" />
          </Link>
          <p className="flex-1 pr-12 text-center text-[15px] font-bold">To&apos;lov</p>
        </div>

        <div className="rounded-[28px] bg-mint p-5">
          <h1 className="text-[13px] font-bold text-[var(--text-secondary)]">{info.plan.name}</h1>
          <p className="ps-num text-4xl">
            {Number(info.plan.price).toLocaleString()} <span className="text-base">so&apos;m</span>
          </p>
          {info.test && (
            <p className="mt-1 text-xs text-[var(--text-secondary)]">
              Ochiladigan imtihon: <strong>{info.test.title}</strong>
            </p>
          )}
        </div>

        <h2 className="text-[15px] font-bold">To&apos;lov usuli</h2>
        <div className="!mt-3 flex gap-2 overflow-x-auto no-scrollbar">
          {METHODS.map((m) => (
            <button
              key={m}
              type="button"
              aria-pressed={method === m}
              onClick={() => setMethod(m)}
              className={`shrink-0 cursor-pointer rounded-full px-4 py-2 text-[13px] font-bold ${method === m ? 'bg-ink text-white' : 'bg-[var(--surface-card)]'}`}
            >
              {m}
            </button>
          ))}
        </div>

        <ol className="space-y-4 rounded-[28px] bg-[var(--surface-card)] p-4">
          <Step n={1} title="Kartaga o'tkazing" active>
            <span className="block">{method} orqali shu kartaga (Uzcard / Humo):</span>
            <span className="mt-1.5 flex flex-wrap items-center gap-2">
              <span className="font-mono text-[17px] font-bold tracking-wide text-[var(--text-primary)]">{info.card_number}</span>
              <button type="button" onClick={copyCard} className="inline-flex cursor-pointer items-center gap-1 rounded-full bg-soft px-3 py-1.5 text-xs font-bold text-[var(--text-primary)]">
                {copied ? <Check className="size-3.5" /> : <Copy className="size-3.5" />}
                {copied ? 'Nusxalandi' : 'Nusxalash'}
              </button>
            </span>
            <span className="mt-1 block">{info.card_holder}</span>
          </Step>
          <Step n={2} title="Chek skrinshotini yuklang">Summa va sana ko&apos;rinib tursin</Step>
          <Step n={3} title="Moderator tasdiqlaydi">Shundan so&apos;ng darhol faollashadi</Step>
        </ol>

        {error && (
          <div className="rounded-3xl bg-peach p-4 text-[13px] font-semibold text-coral-ink">
            {error}
          </div>
        )}

        <label
          htmlFor="screenshot"
          className="flex cursor-pointer flex-col items-center gap-2 rounded-[28px] border-2 border-dashed border-lilac bg-[var(--surface-card)] p-6 text-center"
        >
          <span className="flex size-12 items-center justify-center rounded-full bg-soft text-indigo-ink">
            <ImageIcon className="size-5" />
          </span>
          <span className="max-w-full truncate text-sm font-bold">{file ? file.name : 'Chek skrinshotini yuklash'}</span>
          <span className="text-xs text-[var(--text-muted)]">PNG, JPG yoki WebP</span>
          <input
            id="screenshot"
            type="file"
            accept="image/*"
            className="sr-only"
            onChange={(e) => setFile(e.target.files?.[0] || null)}
          />
        </label>
        <label className="block space-y-1.5 rounded-[28px] bg-[var(--surface-card)] p-4">
          <span className="text-[13px] font-bold">Chek (tranzaksiya) raqami</span>
          <input
            value={receiptId}
            onChange={(e) => setReceiptId(e.target.value)}
            placeholder="Masalan: 1234567890"
            className="h-11 w-full rounded-full border border-border bg-card px-4 text-[14px]"
          />
          <span className="block text-[11.5px] text-[var(--text-muted)]">Bank ilovasidagi chekda ko&apos;rsatilgan raqam. Bir chek faqat bir marta qabul qilinadi.</span>
        </label>

        <button
          onClick={submit}
          disabled={submitting || receiptId.trim().length < 4}
          className="flex w-full cursor-pointer items-center justify-between rounded-full bg-ink py-1.5 pl-6 pr-1.5 text-[15px] font-bold text-white disabled:cursor-default disabled:opacity-50"
        >
          <span>{submitting ? 'Yuborilmoqda...' : 'Tasdiqlashga yuborish'}</span>
          <span className="flex size-11 items-center justify-center rounded-full bg-[#DCD5FB] text-[#17161D]"><ArrowRight className="size-4" /></span>
        </button>
      </main>
    </>
  );
}
