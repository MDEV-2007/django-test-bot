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
          'flex h-12 shrink-0 items-center gap-3 rounded-full px-4 text-[15px] transition-colors',
          active ? 'bg-[#DCD5FB] font-bold text-ink' : 'font-semibold text-[#E4E2EE] hover:bg-white/8'
        )}
      >
        <Icon className={cn('size-5 shrink-0', active ? 'text-ink' : 'text-[#B9B7C6]')} strokeWidth={active ? 2.2 : 2} />
        <span className="truncate">{t(item.label)}</span>
      </Link>
    );
  };

  return (
    <aside className="ilm-sidebar fixed bottom-6 left-6 top-6 z-40 hidden w-[16.25rem] select-none flex-col gap-1.5 overflow-y-auto rounded-[36px] bg-ink px-3.5 py-[22px] scrollbar-none dark:ring-1 dark:ring-white/10 lg:flex">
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
        <Link href="/premium" className="flex flex-col gap-2.5 rounded-[26px] bg-[#FCE7A8] p-4 text-ink">
          <Crown className="size-6" strokeWidth={2.2} />
          <span className="text-[15px] font-bold">{t(user?.is_premium ? 'PRO faol' : "PRO'ga o'tish")}</span>
          <span className="text-xs text-[#6B5310]">{t(user?.is_premium ? 'Obuna tafsilotlari' : "Tariflarni ko'rish")}</span>
        </Link>
      </div>
    </aside>
  );
}
