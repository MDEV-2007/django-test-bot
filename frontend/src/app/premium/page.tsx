'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import {
  Crown, CheckCircle2, ArrowRight, Lock, Receipt,
  ShieldCheck, Zap, Sparkles, HelpCircle,
  Award, Users, XCircle
} from 'lucide-react';
import { toast } from 'sonner';
import { apiFetch } from '@/lib/api-client';
import { trackEvent } from '@/lib/analytics';
import { useAuthStore } from '@/lib/auth-store';
import AppShell from '@/components/AppShell';
import { Skeleton } from '@/components/ui/skeleton';
import { cn } from '@/lib/utils';
import Ildizbek from '@/components/ildizbek/Ildizbek';

type Plan = {
  id: number;
  plan_type: string;
  name: string;
  description: string;
  price: string;
  duration_days: number;
  features: string[];
  monthly_mock_credits?: number;
};

type MockCredits = {
  available: number;
  period_total: number;
  period_used: number;
  period_ends_at: string | null;
};

type PlansData = {
  plans: Plan[];
  is_premium: boolean;
  has_active_premium_lessons: boolean;
  premium_mock_test_unlocked: boolean;
  premium_expires_at: string | null;
  students_total?: number;
  pro_unlocks_all_mocks?: boolean;
  mock_credits?: MockCredits;
};

type CardStyle = { discountPercent: string; ribbon: string; isSuper: boolean; perMonthText?: string };

/* Kartochka matni faqat backend narxlaridan hisoblanadi — "eski narx" yoki taxminiy chegirma yo'q
   (bizness.md 21.1: frontendda soxta moliyaviy qiymat yo'q). Uzoq muddatli PRO chegirmasi
   oylik PRO narxiga nisbatan haqiqiy hisob. */
function cardStyle(p: Plan, plans: Plan[]): CardStyle {
  const fmt = (n: number) => Math.round(n).toLocaleString('uz-UZ');
  if (p.plan_type === 'mock_test' || p.duration_days === 0) {
    return { discountPercent: '', ribbon: '1 TA IMTIHON UCHUN', isSuper: false };
  }
  if (p.plan_type === 'pro_max') {
    const credits = p.monthly_mock_credits || 0;
    return {
      discountPercent: '', ribbon: 'MOCK IMTIHONLAR BILAN', isSuper: true,
      perMonthText: credits ? `${credits} ta Mock · har biri ≈ ${fmt(Number(p.price) / credits)} so'm` : undefined,
    };
  }
  const months = Math.max(1, Math.round(p.duration_days / 30));
  const perMonth = Number(p.price) / months;
  const monthly = plans.find((x) => x.plan_type === 'lessons' && x.duration_days === 30);
  const save = monthly && months > 1 ? Math.floor((1 - perMonth / Number(monthly.price)) * 100) : 0;
  return {
    discountPercent: save > 0 ? `-${save}%` : '',
    ribbon: months > 1 ? (months >= 12 ? 'YILLIK' : `${Math.round(months)} OYLIK`) : 'OYLIK',
    isSuper: false,
    perMonthText: months > 1 ? `Oyiga ${fmt(perMonth)} so'm${save > 0 ? ` • oylikka nisbatan ${save}% arzon` : ''}` : undefined,
  };
}

export default function PremiumPage() {
  const router = useRouter();
  const { access, authReady } = useAuthStore();
  const [data, setData] = useState<PlansData | null>(null);
  const [selectedPlanId, setSelectedPlanId] = useState<number | null>(null);

  // Voronka: tariflar sahifasi ochildi (faqat kirgan foydalanuvchi uchun, bir marta).
  useEffect(() => {
    if (access) trackEvent('premium_view');
  }, [access]);

  useEffect(() => {
    if (authReady && !access) {
      router.replace('/register?next=%2Fpremium');
      return;
    }
    if (!access) return;
    apiFetch<PlansData>('/api/premium/plans/')
      .then((d) => {
        setData(d);
        const recommended = d.plans.find((p) => p.duration_days === 180);
        setSelectedPlanId((prev) => prev ?? recommended?.id ?? d.plans[0]?.id ?? null);
      })
      .catch((e) => toast.error(e instanceof Error ? e.message : 'Yuklashda xatolik yuz berdi'));
  }, [authReady, access, router]);

  function isPlanActive(plan: Plan) {
    if (!data) return false;
    if (plan.plan_type === 'lessons') return data.has_active_premium_lessons;
    if (plan.plan_type === 'mock_test') return data.premium_mock_test_unlocked;
    if (plan.plan_type === 'pro_max') return (data.mock_credits?.period_total ?? 0) > 0;
    return false;
  }

  const planCount = data?.plans.length ?? 0;
  const singlePlan = data?.plans.find((x) => x.plan_type === 'mock_test');
  const proMaxPlan = data?.plans.find((x) => x.plan_type === 'pro_max');
  const monthlyPro = data?.plans.find((x) => x.plan_type === 'lessons' && x.duration_days === 30);
  const planGridCols =
    planCount <= 1
      ? 'max-w-md mx-auto'
      : planCount === 2
      ? 'sm:grid-cols-2 max-w-3xl mx-auto'
      : planCount === 3
      ? 'sm:grid-cols-2 lg:grid-cols-3'
      : 'sm:grid-cols-2 min-[1792px]:grid-cols-4';

  return (
    <div className="theme-pastel min-h-screen w-full">
      <AppShell />
      <main className="page-shell flex-1 p-4 pb-20 sm:p-6">
        <div className="mx-auto max-w-6xl space-y-6">
          {/* 2. Hero */}
          <section className="grid gap-4 min-[1792px]:grid-cols-[1.35fr_1fr]">
            <div className="ps-card relative overflow-hidden !rounded-hero p-6 sm:p-9">
              <span aria-hidden className="pointer-events-none absolute -right-16 -top-16 size-52 rounded-full bg-[var(--ps-orange)] opacity-20" />
              {/* Ildizbek: PRO bilan "uddalaysan" */}
              <Ildizbek
                mood="proud"
                size={170}
                className="pointer-events-none absolute -bottom-2 right-6 hidden md:block min-[1792px]:hidden"
              />
              <span className="ps-chip relative">
                <Crown className="size-3.5 text-[var(--ps-orange)]" />
                IlmIldizi One PRO
              </span>
              <h1 className="ps-display relative mt-5 text-[40px] sm:text-[56px]">
                Maksimal ball uchun{' '}
                <span className="relative inline-block text-[var(--ps-purple)]">
                  to&apos;liq
                  <svg aria-hidden viewBox="0 0 300 24" preserveAspectRatio="none" className="absolute -bottom-2 left-0 h-3 w-full text-[var(--ps-orange)]">
                    <path className="ps-draw" d="M4 16 C 60 4, 120 22, 180 10 S 270 8, 296 14" fill="none" stroke="currentColor" strokeWidth="7" strokeLinecap="round" pathLength={1} />
                  </svg>
                </span>{' '}
                ekotizim<span className="text-[var(--ps-coral)]">.</span>
              </h1>
              <p className="relative mt-5 max-w-lg text-[14.5px] md:pr-40 min-[1792px]:pr-0 leading-relaxed text-[var(--text-secondary)]">
                PRO — kengaytirilgan AI Mentor, cheksiz Stress zali va AI esse tekshiruvi.{proMaxPlan ? ` ${proMaxPlan.name.split(' — ')[0]} — shularga qo'shimcha har oy ${proMaxPlan.monthly_mock_credits || 0} ta standart Mock imtihon.` : ' Mock imtihonlar alohida sotib olinadi.'}
              </p>
              <div className="relative mt-6 flex flex-wrap items-center gap-3">
                <a href="#tariflar" className="ps-btn ps-btn-ink">
                  Tarifni tanlash
                  <span className="ps-btn-arrow"><ArrowRight className="size-4" /></span>
                </a>
                <Link href="/premium/payments" className="ps-btn ps-btn-ghost">
                  <Receipt className="size-4" /> To&apos;lovlar tarixi
                </Link>
              </div>
            </div>

            {/* Ishonch plitkalari */}
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4 min-[1792px]:grid-cols-2">
              {[
                { icon: ShieldCheck, title: 'Rasmiy formatga yaqin', sub: 'Milliy Sertifikat va BMB tuzilishida', tone: 'bg-[var(--ps-green)] text-white' },
                { icon: Users, title: data?.students_total ? `${data.students_total.toLocaleString('uz-UZ')}+ o'quvchi` : "O'quvchilar", sub: "Platformada ro'yxatdan o'tgan", tone: 'bg-[var(--ps-orange)] text-[var(--ps-ink-solid)]' },
                { icon: Zap, title: 'Chek orqali faollashuv', sub: "Moderator tekshirgach darhol", tone: 'bg-[var(--ps-blue)] text-[var(--ps-ink-solid)]' },
                { icon: Award, title: 'Rasch bo\'yicha ball', sub: 'Taxminiy natija, rasmiy emas', tone: 'bg-[var(--ps-purple)] text-white' },
              ].map((item) => {
                const Icon = item.icon;
                return (
                  <div key={item.title} className={cn('relative flex flex-col justify-between overflow-hidden rounded-card p-5 transition-transform hover:-translate-y-1', item.tone)}>
                    <span aria-hidden className="absolute -right-6 -top-6 size-20 rounded-full bg-white/20" />
                    <span className="relative inline-flex size-10 items-center justify-center rounded-full bg-black/15">
                      <Icon className="size-5" />
                    </span>
                    <div className="relative mt-6">
                      <p className="text-[15px] font-bold leading-tight">{item.title}</p>
                      <p className="mt-1 text-[12px] font-semibold opacity-75">{item.sub}</p>
                    </div>
                  </div>
                );
              })}
            </div>
          </section>

          {/* 3. Faol obuna holati */}
          {data && (data.has_active_premium_lessons || data.premium_mock_test_unlocked || (data.mock_credits?.period_total ?? 0) > 0) && (
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              {[
                {
                  label: 'IlmIldizi PRO obuna',
                  on: data.has_active_premium_lessons,
                  note: data.has_active_premium_lessons
                    ? `Faol${data.premium_expires_at ? ` — ${new Date(data.premium_expires_at).toLocaleDateString('uz-UZ')} gacha` : ''}`
                    : 'Faol emas',
                },
                (data.mock_credits?.period_total ?? 0) > 0
                  ? {
                      // Faqat backend qaytargan haqiqiy balans ko'rsatiladi.
                      label: 'PRO MAX Mock kreditlari',
                      on: (data.mock_credits?.available ?? 0) > 0,
                      note: `${data.mock_credits?.available ?? 0} / ${data.mock_credits?.period_total ?? 0} qoldi${
                        data.mock_credits?.period_ends_at
                          ? ` — ${new Date(data.mock_credits.period_ends_at).toLocaleDateString('uz-UZ')} gacha`
                          : ''
                      }`,
                    }
                  : {
                      label: 'Mock imtihon ruxsati',
                      on: data.premium_mock_test_unlocked || !!data.pro_unlocks_all_mocks,
                      note: data.premium_mock_test_unlocked || data.pro_unlocks_all_mocks ? 'Ochilgan' : 'Qulflangan',
                    },
              ].map((s) => (
                <div
                  key={s.label}
                  className={cn(
                    'flex items-center gap-4 rounded-card p-4',
                    s.on ? 'bg-[var(--ps-green)] text-white' : 'bg-[var(--ps-paper)] text-[var(--text-primary)]'
                  )}
                >
                  <span className={cn('inline-flex size-11 shrink-0 items-center justify-center rounded-full', s.on ? 'bg-white/25' : 'bg-[var(--ps-neutral)] text-[var(--text-muted)]')}>
                    {s.on ? <CheckCircle2 className="size-5" /> : <Lock className="size-5" />}
                  </span>
                  <div>
                    <h4 className="text-[14.5px] font-bold">{s.label}</h4>
                    <p className={cn('text-[12.5px] font-semibold', s.on ? 'text-white/85' : 'text-[var(--text-muted)]')}>{s.note}</p>
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* 4. Tariflar */}
          <section id="tariflar" className="scroll-mt-24 space-y-5">
            <div className="flex flex-wrap items-end justify-between gap-3 px-1">
              <div>
                <p className="ps-eyebrow text-[var(--text-muted)]">Tariflar</p>
                <h2 className="ps-display mt-2 text-[30px] sm:text-[40px]">
                  O&apos;zingizga mos <span className="text-[var(--ps-orange)]">tarif</span>
                </h2>
              </div>
              <span className="ps-chip">
                <ShieldCheck className="size-3.5 text-[var(--ps-green)]" /> Kartaga o&apos;tkazma · chek orqali tasdiqlanadi
              </span>
            </div>

            {!data && (
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 min-[1792px]:grid-cols-4">
                {[0, 1, 2, 3].map((i) => (
                  <Skeleton key={i} className="h-[440px] w-full rounded-hero" />
                ))}
              </div>
            )}

            <div className={cn('grid grid-cols-1 items-stretch gap-4', planGridCols)}>
              {data?.plans.map((p) => {
                const isSelected = selectedPlanId === p.id;
                const active = isPlanActive(p);
                const mConfig = cardStyle(p, data.plans);
                const isSingleTestPlan = p.plan_type === 'mock_test' || p.duration_days === 0;
                const dark = mConfig.isSuper;

                return (
                  <div
                    key={p.id}
                    onClick={() => setSelectedPlanId(p.id)}
                    className={cn(
                      'relative flex cursor-pointer flex-col justify-between overflow-hidden rounded-hero p-6 transition-all duration-300 hover:-translate-y-1',
                      dark
                        ? 'bg-[var(--ps-ink-solid)] text-[var(--ps-on-ink)] shadow-[0_30px_60px_-30px_rgba(8,8,8,0.8)] lg:-translate-y-2 dark:bg-[var(--ps-on-ink)] dark:text-[var(--ps-ink-solid)]'
                        : 'bg-[var(--ps-paper)] text-[var(--text-primary)] shadow-[var(--ds-panel-shadow)]',
                      isSelected && 'ring-[3px] ring-[var(--ps-purple)] ring-offset-4 ring-offset-transparent'
                    )}
                  >
                    {dark && <span aria-hidden className="absolute -right-12 -top-12 size-40 rounded-full bg-[var(--ps-purple)] opacity-50" />}
                    {!dark && <span aria-hidden className="absolute -right-10 -top-10 size-32 rounded-full bg-[var(--ps-orange)] opacity-15" />}

                    <div className="relative space-y-4">
                      {/* Yorliqlar */}
                      <div className="flex items-center justify-between gap-2">
                        <span
                          className={cn(
                            'rounded-full px-3 py-1 text-[11px] font-black uppercase tracking-wider',
                            dark ? 'bg-[var(--ps-orange)] text-[var(--ps-ink-solid)]' : isSingleTestPlan ? 'bg-[var(--ps-neutral)] text-[var(--text-muted)]' : 'bg-[var(--ps-lilac)] text-[var(--ps-ink-solid)]'
                          )}
                        >
                          {mConfig.ribbon}
                        </span>
                        {mConfig.discountPercent && (
                          <span className="rounded-full bg-[var(--ps-green)] px-2.5 py-1 font-mono text-[12px] font-bold text-white">
                            {mConfig.discountPercent}
                          </span>
                        )}
                      </div>

                      <div>
                        <h3 className="ps-display text-[24px]">{p.name}</h3>
                        <p className={cn('mt-1.5 text-[13px] leading-relaxed', dark ? 'opacity-70' : 'text-[var(--text-muted)]')}>{p.description}</p>
                      </div>

                      {/* Narx */}
                      <div>
                        <div className="flex items-baseline gap-1.5">
                          <span className="ps-num text-[40px] leading-none">{Number(p.price).toLocaleString()}</span>
                          <span className={cn('text-[12.5px] font-semibold', dark ? 'opacity-65' : 'text-[var(--text-muted)]')}>
                            so&apos;m{p.duration_days > 0 ? ` / ${p.duration_days} kun` : ' (1 ta test)'}
                          </span>
                        </div>
                        {mConfig.perMonthText && (
                          <p className={cn('mt-2 inline-block rounded-full px-3 py-1 text-[12px] font-bold', dark ? 'bg-white/10 text-[var(--ps-orange)] dark:bg-black/10' : 'bg-[var(--ps-neutral)] text-[var(--ps-purple)]')}>
                            {mConfig.perMonthText}
                          </p>
                        )}
                      </div>

                      {isSingleTestPlan && (
                        <p className="rounded-tile bg-[var(--ps-orange)] p-3 text-[12px] font-semibold leading-snug text-[var(--ps-ink-solid)]">
                          <strong>Eslatma:</strong> bu tarif faqat siz tanlagan 1 ta mock imtihonni ochadi.
                        </p>
                      )}

                      <div className={cn('h-px w-full', dark ? 'bg-white/10 dark:bg-black/10' : 'bg-[var(--border-card)]')} />

                      {/* Imkoniyatlar */}
                      <ul className="space-y-2.5 text-[13px]">
                        {p.features.map((f, i) => {
                          const isNegative = f.toLowerCase().includes('kirmaydi') || f.toLowerCase().includes('emas');
                          return (
                            <li key={i} className="flex items-start gap-2.5">
                              <span
                                className={cn(
                                  'mt-px inline-flex size-5 shrink-0 items-center justify-center rounded-full',
                                  isNegative ? (dark ? 'bg-white/10 dark:bg-black/10' : 'bg-[var(--ps-neutral)]') : 'bg-[var(--ps-green)] text-white'
                                )}
                              >
                                {isNegative ? <XCircle className="size-3 opacity-50" /> : <CheckCircle2 className="size-3" />}
                              </span>
                              <span className={cn('leading-snug', isNegative ? 'line-through opacity-45' : 'font-semibold')}>{f}</span>
                            </li>
                          );
                        })}
                      </ul>
                    </div>

                    {/* Tugma */}
                    <div className="relative mt-6 pt-2">
                      {active ? (
                        <button disabled className="flex h-12 w-full items-center justify-center gap-1.5 rounded-full bg-[var(--ps-green)] text-[13.5px] font-bold text-white">
                          <CheckCircle2 className="size-4" /> Sizda faol
                        </button>
                      ) : isSingleTestPlan ? (
                        <div className="space-y-2">
                          <Link href="/tests" className="ps-btn ps-btn-ghost w-full">
                            Test tanlab ochish <ArrowRight className="size-4" />
                          </Link>
                          <p className="text-center text-[12px] text-[var(--text-muted)]">
                            Yoki{' '}
                            <Link href={`/premium/checkout/${p.id}`} className="font-bold text-[var(--ps-purple)] hover:underline">
                              to&apos;g&apos;ridan-to&apos;g&apos;ri to&apos;lash
                            </Link>
                          </p>
                        </div>
                      ) : (
                        <Link
                          href={`/premium/checkout/${p.id}`}
                          className={cn('ps-btn w-full', dark ? 'bg-[var(--ps-orange)] text-[var(--ps-ink-solid)]' : isSelected ? 'ps-btn-ink' : 'ps-btn-ghost')}
                        >
                          Obunani boshlash
                          <span className="ps-btn-arrow"><ArrowRight className="size-4" /></span>
                        </Link>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </section>

          {/* 5. Taqqoslash — faqat backend narxlaridan */}
          {singlePlan && (proMaxPlan || monthlyPro) && (
          <section className="ps-card relative overflow-hidden !rounded-hero p-6 sm:p-9">
            <span aria-hidden className="pointer-events-none absolute -left-16 -top-16 size-48 rounded-full bg-[var(--ps-purple)] opacity-10" />
            <div className="relative mx-auto max-w-2xl text-center">
              <span className="ps-chip"><Sparkles className="size-3.5 text-[var(--ps-purple)]" /> Taqqoslash</span>
              <h2 className="ps-display mt-4 text-[28px] sm:text-[38px]">Qaysi tarif sizga mos?</h2>
              <p className="mt-2 text-[13.5px] text-[var(--text-muted)]">Narxlar to&apos;g&apos;ridan-to&apos;g&apos;ri tariflar ro&apos;yxatidan olinadi</p>
            </div>
            <div className="relative mx-auto mt-8 grid max-w-4xl grid-cols-1 gap-4 md:grid-cols-2 md:items-end">
              <div className="relative overflow-hidden rounded-card bg-[var(--ps-neutral)] p-6">
                <p className="text-[11.5px] font-black uppercase tracking-wider text-[var(--text-muted)]">Alohida 1 ta test</p>
                <p className="ps-num mt-2 text-[30px] leading-none">{Number(singlePlan.price).toLocaleString('uz-UZ')}</p>
                <p className="mt-1 text-[12px] font-semibold text-[var(--text-muted)]">so&apos;m · har bir imtihon uchun</p>
                <ul className="mt-4 space-y-2 border-t border-[var(--border-card)] pt-4 text-[12.5px] text-[var(--text-secondary)]">
                  <li>• Faqat tanlangan 1 ta test ochiladi</li>
                  <li>• Kamdan-kam imtihon topshiradiganlar uchun</li>
                  <li>• AI Mentor imtiyozlari kirmaydi</li>
                </ul>
              </div>
              {proMaxPlan ? (
                <div className="relative overflow-hidden rounded-card bg-[var(--ps-purple)] p-6 text-white md:-translate-y-3">
                  <p className="relative text-[11.5px] font-black uppercase tracking-wider text-white/75">{proMaxPlan.name}</p>
                  <p className="ps-num relative mt-2 text-[30px] leading-none">{Number(proMaxPlan.price).toLocaleString('uz-UZ')}</p>
                  <p className="relative mt-1 text-[12px] font-semibold text-white/80">
                    so&apos;m / {proMaxPlan.duration_days} kun
                    {proMaxPlan.monthly_mock_credits
                      ? ` · har bir Mock ≈ ${Math.round(Number(proMaxPlan.price) / proMaxPlan.monthly_mock_credits).toLocaleString('uz-UZ')} so'm`
                      : ''}
                  </p>
                  <ul className="relative mt-4 space-y-2 border-t border-white/20 pt-4 text-[12.5px] font-semibold">
                    {proMaxPlan.features.slice(0, 4).map((t) => (
                      <li key={t} className="flex items-center gap-2">
                        <span className="inline-flex size-5 shrink-0 items-center justify-center rounded-full bg-white/25"><CheckCircle2 className="size-3" /></span>
                        {t}
                      </li>
                    ))}
                  </ul>
                </div>
              ) : monthlyPro && (
                <div className="relative overflow-hidden rounded-card bg-[var(--ps-purple)] p-6 text-white md:-translate-y-3">
                  <p className="relative text-[11.5px] font-black uppercase tracking-wider text-white/75">{monthlyPro.name}</p>
                  <p className="ps-num relative mt-2 text-[30px] leading-none">{Number(monthlyPro.price).toLocaleString('uz-UZ')}</p>
                  <p className="relative mt-1 text-[12px] font-semibold text-white/80">so&apos;m / {monthlyPro.duration_days} kun · mock testlar kirmaydi</p>
                  <ul className="relative mt-4 space-y-2 border-t border-white/20 pt-4 text-[12.5px] font-semibold">
                    {monthlyPro.features.slice(0, 4).map((t) => (
                      <li key={t} className="flex items-center gap-2">
                        <span className="inline-flex size-5 shrink-0 items-center justify-center rounded-full bg-white/25"><CheckCircle2 className="size-3" /></span>
                        {t}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          </section>
          )}

          {/* 6. FAQ */}
          <section className="grid gap-4 lg:grid-cols-[1fr_1.6fr] xl:grid-cols-1 2xl:grid-cols-[1fr_1.6fr]">
            <div className="relative overflow-hidden rounded-hero bg-[var(--ps-orange)] p-6 text-[var(--ps-ink-solid)] sm:p-8">
              <span aria-hidden className="absolute -bottom-10 -right-10 size-40 rounded-full bg-white/25" />
              <span className="relative inline-flex size-12 items-center justify-center rounded-full bg-[var(--ps-ink-solid)] text-[var(--ps-orange)]">
                <HelpCircle className="size-6" />
              </span>
              <h3 className="ps-display relative mt-5 text-[30px] sm:text-[36px]">Ko&apos;p beriladigan savollar</h3>
              <p className="relative mt-2 text-[13.5px] font-semibold opacity-75">To&apos;lov va obunalar bo&apos;yicha ma&apos;lumot</p>
            </div>

            <div className="ps-card space-y-2.5 !rounded-hero p-4 sm:p-5">
              {[
                {
                  q: "To'lov qilgandan keyin obuna qachon faollashadi?",
                  a: "To'lov chekini (skrinshot) yuklaganingizdan so'ng moderatorlarimiz uni tekshiradi va tasdiqlangan zahoti hisobingiz faollashadi. Holatni «To'lovlar tarixi» bo'limida ko'rasiz.",
                },
                {
                  q: "Bir martalik test bilan PRO obunaning farqi nimada?",
                  a: "Bir martalik to'lov faqat siz tanlagan 1 ta mock imtihonni ochadi. PRO obuna mock testlarni ochmaydi — u kengaytirilgan AI Mentor, cheksiz Stress zali va AI esse tekshiruvini beradi."
                    + (proMaxPlan ? ` PRO MAX esa PRO imkoniyatlari bilan birga har oy ${proMaxPlan.monthly_mock_credits || 0} ta standart Mock imtihonni beradi (ishlatilmagan kredit keyingi oyga o'tmaydi).` : ''),
                },
                {
                  q: "Qanday usulda to'lov qilish mumkin?",
                  a: "Click, Payme, Uzum Bank yoki istalgan bank ilovasi (Uzcard / Humo) orqali ko'rsatilgan kartaga o'tkazib, chek skrinshotini yuklashingiz kifoya.",
                },
              ].map((faq, i) => (
                <div key={i} className="flex gap-3.5 rounded-card bg-[var(--ps-neutral)] p-4 sm:p-5">
                  <span className="inline-flex size-8 shrink-0 items-center justify-center rounded-full bg-[var(--ps-purple)] font-mono text-[13px] font-black text-white">
                    {i + 1}
                  </span>
                  <div>
                    <p className="text-[14.5px] font-bold text-[var(--text-primary)]">{faq.q}</p>
                    <p className="mt-1.5 text-[13px] leading-relaxed text-[var(--text-secondary)]">{faq.a}</p>
                  </div>
                </div>
              ))}
            </div>
          </section>
        </div>
      </main>
    </div>
  );
}
