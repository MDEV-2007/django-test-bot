'use client';

import { Suspense, useEffect, useState } from 'react';
import Link from 'next/link';
import { useParams, useRouter, useSearchParams } from 'next/navigation';
import { ChevronLeft, Upload, CreditCard, Copy, Check, ShieldCheck } from 'lucide-react';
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

        {/* Apple Wallet Style Bank Card */}
        <div className="relative overflow-hidden rounded-[28px] bg-ink p-6 text-white">
                    <div className="relative flex items-center justify-between">
            <span className="flex items-center gap-2 text-[12px] font-bold uppercase tracking-widest text-white/60">
              <CreditCard className="size-4 text-butter" /> Qabul qiluvchi karta
            </span>
            <span className="rounded-full bg-white/10 px-2.5 py-0.5 text-[12px] font-semibold text-white/80">
              Uzcard / Humo
            </span>
          </div>

          <div className="relative mt-6 flex items-center justify-between gap-3">
            <p className="font-mono text-[20px] sm:text-[24px] font-bold tracking-wider text-white">
              {info.card_number}
            </p>
            <button
              type="button"
              onClick={copyCard}
              className="inline-flex items-center gap-1.5 rounded-full bg-white/15 hover:bg-white/25 px-3.5 py-1.5 text-[12px] font-semibold text-white transition-all active:scale-95 cursor-pointer"
            >
              {copied ? <Check className="size-3.5 text-mint" /> : <Copy className="size-3.5" />}
              <span>{copied ? 'Nusxalandi' : 'Nusxalash'}</span>
            </button>
          </div>

          <p className="relative mt-3 text-[13px] font-medium text-white/70">{info.card_holder}</p>
        </div>

        {error && (
          <div className="rounded-3xl bg-peach p-4 text-[13px] font-semibold text-coral-ink">
            {error}
          </div>
        )}

        {/* Receipt Upload Card */}
        <div className="ps-card space-y-4 p-5">
          <div>
            <h3 className="text-[15px] font-bold text-foreground">To&apos;lov chekini biriktiring</h3>
            <p className="text-[12.5px] text-[var(--text-muted)] mt-0.5">
              Click, Payme yoki bank ilovasidan to&apos;lov skrinshotini yuklang
            </p>
          </div>

          <label
            htmlFor="screenshot"
            className="flex flex-col items-center justify-center gap-2 rounded-xl border-2 border-dashed border-black/[0.1] dark:border-white/[0.12] bg-[var(--surface-card)] p-6 text-center cursor-pointer hover:border-[var(--text-primary)] transition-colors"
          >
            <div className="flex size-11 items-center justify-center rounded-full bg-lilac text-indigo-ink">
              <Upload className="size-5" />
            </div>
            <span className="text-[13.5px] font-semibold text-foreground">
              {file ? file.name : 'Skrinshotni tanlash uchun bosing'}
            </span>
            <span className="text-[11.5px] text-[var(--text-muted)]">PNG, JPG yoki WebP formatda</span>
            <input
              id="screenshot"
              type="file"
              accept="image/*"
              className="hidden"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
            />
          </label>
          <label className="mt-3 block space-y-1.5">
            <span className="text-[13px] font-semibold text-foreground">Chek (tranzaksiya) raqami</span>
            <input
              value={receiptId}
              onChange={(e) => setReceiptId(e.target.value)}
              placeholder="Masalan: 1234567890"
              className="h-11 w-full rounded-xl border border-border bg-card px-3 text-[14px]"
            />
            <span className="block text-[11.5px] text-[var(--text-muted)]">Bank ilovasidagi to&apos;lov chekida ko&apos;rsatilgan raqam. Bir chek faqat bir marta qabul qilinadi.</span>
          </label>
        </div>

        <button
          onClick={submit}
          disabled={submitting || receiptId.trim().length < 4}
          className="flex h-12 w-full items-center justify-center gap-2 rounded-full bg-ink px-6 text-[15px] font-semibold text-white active:scale-[0.98] disabled:opacity-50 transition-all cursor-pointer"
        >
          <Upload className="size-4" />
          <span>{submitting ? 'Yuborilmoqda...' : "To'lov chekini tasdiqlashga yuborish"}</span>
        </button>

        <p className="flex items-center justify-center gap-1.5 text-center text-[12px] text-[var(--text-muted)]">
          <ShieldCheck className="size-4 text-mint" />
          <span>Moderator chekni tekshirgach, obunangiz darhol faollashadi</span>
        </p>
      </main>
    </>
  );
}
