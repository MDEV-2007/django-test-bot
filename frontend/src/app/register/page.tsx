'use client';

import { Suspense, useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter, useSearchParams } from 'next/navigation';
import { Gift, AlertCircle, Sparkles, TrendingUp, Users, ArrowRight, Loader2 } from 'lucide-react';
import { register, ApiError, apiFetch } from '@/lib/api-client';
import SocialLogin from '@/components/SocialLogin';
import AuthShell from '@/components/auth/AuthShell';
import type { Profile } from '@/lib/auth-store';

const POINTS = [
  { icon: Sparkles, text: 'Bepul diagnostika — birinchi testdanoq A+/A/B darajangiz aniqlanadi' },
  { icon: TrendingUp, text: "Har kuni o'sishingiz shaxsiy Bilim Ildizi daraxtida aks etadi" },
  { icon: Users, text: "Abituriyentlar bilan Jonli Mock imtihonlar va 1v1 Arena" },
];

export default function RegisterPage() {
  return (
    <Suspense fallback={null}>
      <RegisterPageInner />
    </Suspense>
  );
}

function RegisterPageInner() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const refCode = searchParams.get('ref') || '';
  const nextParam = searchParams.get('next');
  const targetNext = nextParam && nextParam.startsWith('/') ? nextParam : null;

  const [firstName, setFirstName] = useState('');
  const [lastName, setLastName] = useState('');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  // Markaz hamkorlik kodi (P-...): kim taklif qilgani va komissiya ochiq aytiladi.
  const isPartnerCode = refCode.toUpperCase().startsWith('P-');
  const [partner, setPartner] = useState<{ center_name: string; disclosure: string } | null>(null);
  useEffect(() => {
    if (!isPartnerCode) return;
    apiFetch<{ center_name: string; disclosure: string }>(`/api/v1/partners/resolve/${encodeURIComponent(refCode)}/`)
      .then(setPartner)
      .catch(() => setPartner(null));
  }, [isPartnerCode, refCode]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const user = await register({ username, first_name: firstName, last_name: lastName, password, ref: refCode });
      router.push(targetNext || (user.has_seen_onboarding ? '/dashboard' : '/onboarding'));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ro'yxatdan o'tishda xatolik.");
    } finally {
      setLoading(false);
    }
  }

  function handleSocialSuccess(user: Profile) {
    router.push(targetNext || (user.has_seen_onboarding ? '/dashboard' : '/onboarding'));
  }

  return (
    <AuthShell
      title="Yangi IlmIldizi ID"
      description="30 soniyada bepul hisob oching va birinchi testni boshlang"
      points={POINTS}
      footer={
        <>
          Hisobingiz bormi?{' '}
          <Link
            href={targetNext ? `/login?next=${encodeURIComponent(targetNext)}` : '/login'}
            className="font-bold text-[var(--ps-purple)] underline-offset-4 hover:underline"
          >
            Hisobga kirish →
          </Link>
        </>
      }
    >
      <div className="space-y-3.5">
        {partner && (
          <div className="flex items-start gap-2.5 rounded-tile bg-[var(--surface-card)] p-3.5 text-[13px] leading-snug text-[var(--text-primary)]">
            <Users className="mt-0.5 size-4 shrink-0" />
            <span><strong>Hamkor havolasi:</strong> {partner.disclosure}</span>
          </div>
        )}
        {refCode && !isPartnerCode && (
          <div className="flex items-start gap-2.5 rounded-tile bg-[var(--ps-orange)] p-3.5 text-[13px] leading-snug text-[var(--ps-ink-solid)]">
            <Gift className="mt-0.5 size-4 shrink-0" />
            <span>
              <strong>Taklif bonusi:</strong> birinchi testingizni tugatganingizda sizga va do&apos;stingizga{' '}
              <strong>bonus tanga</strong> beriladi.
            </span>
          </div>
        )}

        {error && (
          <div className="flex items-center gap-2.5 rounded-tile bg-[var(--ps-coral)] p-3.5 text-[13px] font-semibold text-white">
            <AlertCircle className="size-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <SocialLogin refCode={refCode} onSuccess={handleSocialSuccess} />

        <div className="flex items-center gap-3 text-[12px] text-[var(--text-muted)]">
          <span className="h-px flex-1 bg-[var(--border-card)]" />
          yoki ma&apos;lumotlar bilan
          <span className="h-px flex-1 bg-[var(--border-card)]" />
        </div>

        <form onSubmit={handleSubmit} className="space-y-3">
          {/* iOS Settings Inset Grouped Form */}
          <div className="grid gap-2.5 sm:grid-cols-2">
            <label htmlFor="first_name" className="block space-y-1.5">
              <span className="block text-[13px] font-bold">Ism</span>
              <input
                id="first_name"
                value={firstName}
                onChange={(e) => setFirstName(e.target.value)}
                placeholder="Azizbek"
                autoComplete="given-name"
                required
                className="h-12 w-full rounded-2xl border border-transparent bg-[var(--surface-card)] px-4 text-[15px] font-medium text-foreground placeholder:text-[var(--text-faint)] focus:border-[#6A55D6] focus:outline-none lg:bg-soft"
              />
            </label>

            <label htmlFor="last_name" className="block space-y-1.5">
              <span className="block text-[13px] font-bold">Familiya</span>
              <input
                id="last_name"
                value={lastName}
                onChange={(e) => setLastName(e.target.value)}
                placeholder="Qodirov"
                autoComplete="family-name"
                required
                className="h-12 w-full rounded-2xl border border-transparent bg-[var(--surface-card)] px-4 text-[15px] font-medium text-foreground placeholder:text-[var(--text-faint)] focus:border-[#6A55D6] focus:outline-none lg:bg-soft"
              />
            </label>

            <label htmlFor="username" className="block space-y-1.5 sm:col-span-2">
              <span className="block text-[13px] font-bold">Login</span>
              <input
                id="username"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="azizbek_dtm"
                autoComplete="username"
                required
                className="h-12 w-full rounded-2xl border border-transparent bg-[var(--surface-card)] px-4 text-[15px] font-medium text-foreground placeholder:text-[var(--text-faint)] focus:border-[#6A55D6] focus:outline-none lg:bg-soft"
              />
            </label>

            <label htmlFor="password" className="block space-y-1.5 sm:col-span-2">
              <span className="block text-[13px] font-bold">Parol</span>
              <input
                id="password"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Kamida 8 belgi"
                autoComplete="new-password"
                required
                className="h-12 w-full rounded-2xl border border-transparent bg-[var(--surface-card)] px-4 text-[15px] font-medium text-foreground placeholder:text-[var(--text-faint)] focus:border-[#6A55D6] focus:outline-none lg:bg-soft"
              />
            </label>
          </div>

          <button
            type="submit"
            disabled={loading}
            className="ps-btn ps-btn-ink h-13 w-full !min-h-13 justify-center !text-[15px] disabled:opacity-50"
          >
            {loading ? <Loader2 className="size-4 animate-spin" /> : null}
            <span>{loading ? 'Yaratilmoqda...' : "Bepul ro'yxatdan o'tish"}</span>
            {!loading && <ArrowRight className="size-4" />}
          </button>
        </form>
      </div>
    </AuthShell>
  );
}
