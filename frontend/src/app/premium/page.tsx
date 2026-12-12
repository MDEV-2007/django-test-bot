'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import {
  Crown, CheckCircle2, Check, ArrowRight, Lock, Receipt,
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
      .then(setData)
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
          <section className="space-y-3">
            <div className="relative overflow-hidden rounded-[32px] bg-ink p-6 text-white sm:p-8">
              <span aria-hidden className="pointer-events-none absolute -right-10 -top-10 size-36 rounded-full bg-butter" />
              {/* Ildizbek: PRO bilan "uddalaysan" */}
              <Ildizbek
                mood="proud"
                size={170}
                className="pointer-events-none absolute -bottom-2 right-6 hidden md:block"
              />
              <span className="relative inline-flex items-center gap-1.5 rounded-full bg-butter px-3 py-1 text-xs font-bold text-[var(--text-primary)]">
                <Crown className="size-3.5" />
                IlmIldizi One PRO
              </span>
              <h1 className="ps-display relative mt-4 max-w-md text-[2rem] text-white">
                Maksimal ball uchun to&apos;liq ekotizim
              </h1>
              <p className="relative mt-3 max-w-lg text-sm leading-relaxed text-white/70 md:pr-40">
                PRO — kengaytirilgan AI Mentor, cheksiz Stress zali va AI esse tekshiruvi.{proMaxPlan ? ` ${proMaxPlan.name.split(' — ')[0]} — shularga qo'shimcha har oy ${proMaxPlan.monthly_mock_credits || 0} ta standart Mock imtihon.` : ' Mock imtihonlar alohida sotib olinadi.'}
              </p>
              <div className="relative mt-6 flex flex-wrap items-center gap-3">
                <a href="#tariflar" className="flex items-center gap-2 rounded-full bg-lilac px-5 py-3 text-[13px] font-bold text-[var(--text-primary)]">
                  Tarifni tanlash <ArrowRight className="size-4" />
                </a>
                <Link href="/premium/payments" className="flex items-center gap-2 rounded-full bg-white/10 px-5 py-3 text-[13px] font-bold text-white">
                  <Receipt className="size-4" /> To&apos;lovlar tarixi
                </Link>
              </div>
            </div>

            {/* Ishonch plitkalari */}
            <div className="grid grid-cols-2 gap-2.5 lg:grid-cols-4">
              {[
                { title: 'Rasmiy formatga yaqin', sub: 'Milliy Sertifikat va BMB tuzilishida' },
                { title: data?.students_total ? `${data.students_total.toLocaleString('uz-UZ')}+ o'quvchi` : "O'quvchilar", sub: "Platformada ro'yxatdan o'tgan" },
                { title: 'Chek orqali faollashuv', sub: 'Moderator tekshirgach darhol' },
                { title: "Rasch bo'yicha ball", sub: 'Taxminiy natija, rasmiy emas' },
              ].map((item) => (
                <div key={item.title} className="ps-card p-3.5">
                  <p className="text-[13px] font-bold leading-tight">{item.title}</p>
                  <p className="mt-1 text-[11px] text-[var(--text-muted)]">{item.sub}</p>
                </div>
              ))}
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
          <section id="tariflar" className="scroll-mt-24 space-y-3">
            <h2 className="ps-display px-1 text-2xl">Tarifni tanlang</h2>
            {!data && (
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-32 w-full rounded-3xl" />)}
              </div>
            )}
            <div className={cn('grid grid-cols-1 items-stretch gap-3', planGridCols)}>
              {data?.plans.map((p, i) => {
                const active = isPlanActive(p);
                const style = cardStyle(p, data.plans);
                const single = p.plan_type === 'mock_test' || p.duration_days === 0;
                const badge = active ? 'Sizda faol' : style.discountPercent;
                const body = (
                  <>
                    <span className="flex items-center justify-between gap-2">
                      <span className="text-sm font-bold">{p.name}</span>
                      {badge && (
                        <span className={cn('shrink-0 rounded-full px-2.5 py-1 text-xs font-bold', active ? 'bg-[var(--surface-card)] text-teal-ink' : 'bg-ink text-white')}>{badge}</span>
                      )}
                    </span>
                    <span className="flex items-baseline gap-1">
                      <span className="ps-num text-[30px] leading-none">{Number(p.price).toLocaleString()}</span>
                      <span className="text-xs">so&apos;m / {single ? '1 test' : `${p.duration_days} kun`}</span>
                    </span>
                    <span className="text-xs leading-relaxed opacity-80">{style.perMonthText || p.description}</span>
                  </>
                );
                const cls = cn('flex flex-col gap-2 rounded-3xl p-4 text-left', ['bg-lilac', 'bg-mint', 'bg-butter', 'bg-peach'][i % 4]);
                if (active) return <div key={p.id} className={cls}>{body}</div>;
                return (
                  <Link key={p.id} href={single ? '/tests' : `/premium/checkout/${p.id}`} className={cn(cls, 'transition-transform hover:-translate-y-0.5')}>
                    {body}
                  </Link>
                );
              })}
            </div>
          </section>

          {/* 5. Imkoniyatlar — backend ro'yxatidan */}
          {[monthlyPro, proMaxPlan].map((plan) => plan && plan.features.length > 0 && (
            <section key={plan.id} className="rounded-[28px] bg-[var(--surface-card)] p-5">
              <h2 className="text-base font-bold">{plan.name} tarifiga nimalar kiradi</h2>
              <ul className="mt-3 space-y-2.5 text-[13px] leading-relaxed">
                {plan.features.map((f) => {
                  const no = f.toLowerCase().includes('kirmaydi') || f.toLowerCase().includes('emas');
                  return (
                    <li key={f} className="flex gap-2.5">
                      <span className={cn('flex size-5 shrink-0 items-center justify-center rounded-full', no ? 'bg-soft' : 'bg-ink text-white')}>
                        {no ? <XCircle className="size-3" /> : <Check className="size-3 stroke-[3]" />}
                      </span>
                      <span className={no ? 'opacity-60' : ''}>{f}</span>
                    </li>
                  );
                })}
              </ul>
            </section>
          ))}

          {/* 6. Taqqoslash — narxlar backenddan */}
          {singlePlan && monthlyPro && (
            <section className="rounded-[28px] bg-[var(--surface-card)] p-5">
              <h2 className="text-base font-bold">Taqqoslash</h2>
              <table className="mt-2 w-full text-center text-xs">
                <thead>
                  <tr className="font-bold">
                    <th />
                    <th className="py-3">1 ta test</th>
                    <th className="py-3">PRO oylik</th>
                  </tr>
                </thead>
                <tbody>
                  {[
                    ['Narx', Number(singlePlan.price).toLocaleString('uz-UZ'), Number(monthlyPro.price).toLocaleString('uz-UZ')],
                    ['Mock testlar', '1 ta', 'kirmaydi'],
                    ['AI Mentor', '—', 'kengaytirilgan'],
                    ['Stress zali', '—', 'cheksiz'],
                    ['Esse tekshiruvi', '—', 'bor'],
                  ].map(([label, one, pro]) => (
                    <tr key={label} className="border-t border-[var(--border-card)]">
                      <th scope="row" className="py-3 text-left font-medium">{label}</th>
                      <td>{one}</td>
                      <td>{pro}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          )}

          {/* 7. FAQ */}
          <section className="rounded-[28px] bg-[var(--surface-card)] px-5 py-2">
            {[
              {
                q: 'Obuna qachon faollashadi?',
                a: "Chek skrinshotini yuklaganingizdan so'ng moderator tekshiradi va tasdiqlangan zahoti hisobingiz faollashadi. Holatni «To'lovlar tarixi» bo'limida ko'rasiz.",
              },
              {
                q: 'Bir martalik test va PRO farqi?',
                a: "Bir martalik to'lov faqat siz tanlagan 1 ta mock imtihonni ochadi. PRO obuna mock testlarni ochmaydi — u kengaytirilgan AI Mentor, cheksiz Stress zali va AI esse tekshiruvini beradi."
                  + (proMaxPlan ? ` PRO MAX esa PRO imkoniyatlari bilan birga har oy ${proMaxPlan.monthly_mock_credits || 0} ta standart Mock imtihonni beradi (ishlatilmagan kredit keyingi oyga o'tmaydi).` : ''),
              },
              {
                q: "Qanday to'layman?",
                a: "Click, Payme, Uzum Bank yoki istalgan bank ilovasi (Uzcard / Humo) orqali ko'rsatilgan kartaga o'tkazib, chek skrinshotini yuklaysiz.",
              },
            ].map((faq, i) => (
              <details key={faq.q} open={i === 0} className="group border-b border-[var(--border-card)] py-3 last:border-0">
                <summary className="flex cursor-pointer list-none items-center justify-between gap-3 text-sm font-bold">
                  {faq.q}
                  <span aria-hidden className="text-xl leading-none group-open:hidden">+</span>
                  <span aria-hidden className="hidden text-xl leading-none group-open:inline">&minus;</span>
                </summary>
                <p className="mt-2 text-[13px] leading-relaxed text-[var(--text-secondary)]">{faq.a}</p>
              </details>
            ))}
          </section>
        </div>
      </main>
    </div>
  );
}
