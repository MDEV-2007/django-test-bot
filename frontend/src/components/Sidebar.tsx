'use client';

import React, { useEffect } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { BarChart3, ChevronRight, Crown, Gift, GraduationCap, ShieldCheck, type LucideIcon } from 'lucide-react';
import { useAuthStore } from '@/lib/auth-store';
import { useFeatureFlags } from '@/lib/features';
import { prefetchApi } from '@/lib/api-cache';
import { STUDENT_SECTIONS, activeStudentSection } from '@/lib/student-nav';
import { BrandLockup } from '@/components/BrandMark';
import { cn } from '@/lib/utils';
import { useTransliterate } from '@/lib/transliterate';

type NavItem = { id: string; href: string; label: string; icon: LucideIcon; api?: string };

const MAIN = STUDENT_SECTIONS.filter((s) => s.id !== 'premium');
// Alohida havolalar: o'z bo'limi ichida, lekin desktopda to'g'ridan-to'g'ri ochiladi.
const EXTRA: NavItem[] = [
  { id: 'progress', href: '/progress', label: 'Statistika', icon: BarChart3 },
  { id: 'shop', href: '/shop', label: "Do'kon", icon: Gift },
  { id: 'premium', href: '/premium', label: 'Premium', icon: Crown },
];

/** Desktop (lg+) suzuvchi to'q menyu. Mobilda uning o'rnini MobileTabBar bosadi. */
export default function Sidebar({ user: propUser }: { user?: any }) {
  const pathname = usePathname();
  const storeUser = useAuthStore((s) => s.user);
  const user = propUser || storeUser;
  const { isEnabled, refresh } = useFeatureFlags();
  const { t } = useTransliterate();

  useEffect(() => {
    refresh();
  }, [refresh]);

  if (pathname.startsWith('/teacher') || pathname.startsWith('/panel')) return null;

  const extra = EXTRA.find((e) => pathname === e.href || pathname.startsWith(`${e.href}/`));
  const activeId = extra?.id ?? activeStudentSection(pathname);

  const link = (item: NavItem) => {
    const active = item.id === activeId;
    const Icon = item.icon;
    return (
      <Link
        key={item.id}
        href={item.href}
        onMouseEnter={() => item.api && prefetchApi(item.api)}
        aria-current={active ? 'page' : undefined}
        className={cn(
          'group flex h-12 shrink-0 items-center gap-3 rounded-full pl-2 pr-4 text-[15px] transition-all',
          active
            ? 'bg-[linear-gradient(135deg,#F3F0FF,#D3C9FA)] font-bold text-[#16161D] shadow-[0_14px_28px_-14px_rgba(184,171,247,0.95),inset_0_1px_0_rgba(255,255,255,0.9)]'
            : 'font-semibold text-[#E4E2EE] hover:bg-white/8'
        )}
      >
        <span
          className={cn(
            'flex size-9 shrink-0 items-center justify-center rounded-full transition-colors',
            active ? 'bg-[#16161D] text-[#F7D36B]' : 'bg-white/[0.06] text-[#C9C7D6] ring-1 ring-inset ring-white/10 group-hover:bg-white/12 group-hover:text-white'
          )}
        >
          <Icon className="size-[18px]" strokeWidth={active ? 2.2 : 2} />
        </span>
        <span className="truncate">{t(item.label)}</span>
      </Link>
    );
  };

  return (
    <aside className="ilm-sidebar fixed bottom-6 left-6 top-6 z-40 hidden w-[16.25rem] select-none flex-col gap-1.5 overflow-y-auto rounded-[36px] bg-[radial-gradient(120%_40%_at_0%_0%,rgba(106,85,214,0.45),transparent_70%),radial-gradient(90%_30%_at_100%_100%,rgba(247,211,107,0.16),transparent_70%),linear-gradient(180deg,#201E2C_0%,#15151C_55%,#121218_100%)] px-3.5 py-[22px] shadow-[0_30px_60px_-30px_rgba(22,22,29,0.75),inset_0_1px_0_rgba(255,255,255,0.12)] ring-1 ring-inset ring-white/[0.07] scrollbar-none lg:flex">
      <Link href="/dashboard" className="mb-3 flex shrink-0 px-2">
        <BrandLockup size={44} onDark />
      </Link>

      <nav data-tour="nav-menu" aria-label={t('Asosiy menyu')} className="flex flex-col gap-1">
        {MAIN.filter((s) => !s.featureKey || isEnabled(s.featureKey)).map(link)}
      </nav>
      <span aria-hidden className="mx-2.5 my-2 h-px shrink-0 bg-white/10" />
      <nav aria-label={t("Qo'shimcha menyu")} className="flex flex-col gap-1">{EXTRA.map(link)}</nav>

      <div className="mt-auto flex shrink-0 flex-col gap-2 pt-4">
        {user?.is_teacher && (
          <Link href="/teacher" className="flex items-center gap-2 rounded-full bg-white/8 px-4 py-2.5 text-xs font-bold text-white hover:bg-white/12">
            <GraduationCap className="size-4" /> <span className="flex-1 truncate">O&apos;qituvchi paneli</span> <ChevronRight className="size-3.5" />
          </Link>
        )}
        {user?.is_superadmin && (
          <Link href="/panel" className="flex items-center gap-2 rounded-full bg-white/8 px-4 py-2.5 text-xs font-bold text-[#FBD5C6] hover:bg-white/12">
            <ShieldCheck className="size-4" /> <span className="flex-1 truncate">Super Admin paneli</span> <ChevronRight className="size-3.5" />
          </Link>
        )}
        <Link href="/premium" className="group relative flex flex-col gap-3 overflow-hidden rounded-[26px] bg-[linear-gradient(145deg,#FFF4CC_0%,#F7D36B_42%,#D69A1E_100%)] p-4 text-[#16161D] shadow-[0_16px_34px_-16px_rgba(224,168,27,0.75),inset_0_1px_0_rgba(255,255,255,0.75)] transition-transform hover:-translate-y-0.5">
          {/* Ustidan o'tadigan yaltirash */}
          <span aria-hidden className="pointer-events-none absolute inset-y-0 -left-1/2 w-1/3 -skew-x-12 bg-white/45 blur-md transition-transform duration-700 group-hover:translate-x-[520%] motion-reduce:hidden" />
          <span className="relative flex items-center justify-between [@media(max-height:820px)]:hidden">
            <span className="inline-flex size-11 items-center justify-center rounded-2xl bg-[#16161D] text-[#F7D36B] shadow-[0_8px_16px_-8px_rgba(22,22,29,0.7)]">
              <Crown className="size-5" strokeWidth={2.2} />
            </span>
            <span className="rounded-full bg-white/60 px-2.5 py-1 text-[10px] font-black tracking-[0.14em]">PRO</span>
          </span>
          <span className="relative flex flex-col gap-1">
            <span className="text-[16px] font-extrabold leading-tight">{t(user?.is_premium ? 'PRO faol' : "PRO'ga o'tish")}</span>
            <span className="text-[11.5px] font-semibold leading-snug text-[#4A390B] [@media(max-height:820px)]:hidden">{t('AI Mentor, Stress zali va AI esse tekshiruvi')}</span>
          </span>
          <span className="relative flex items-center justify-between rounded-full bg-[#16161D] py-1.5 pl-4 pr-1.5 text-[12.5px] font-bold text-white">
            {t(user?.is_premium ? 'Obuna tafsilotlari' : "Tariflarni ko'rish")}
            <span className="inline-flex size-7 items-center justify-center rounded-full bg-[#F7D36B] text-[#16161D] transition-transform group-hover:translate-x-0.5">
              <ChevronRight className="size-4" />
            </span>
          </span>
        </Link>
      </div>
    </aside>
  );
}
