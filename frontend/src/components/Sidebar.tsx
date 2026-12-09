'use client';

import React, { useEffect } from 'react';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { motion, AnimatePresence } from 'framer-motion';
import { Crown, LogOut, X, GraduationCap, ShieldCheck, ChevronRight } from 'lucide-react';
import { useAuthStore } from '@/lib/auth-store';
import { useFeatureFlags } from '@/lib/features';
import { prefetchApi } from '@/lib/api-cache';
import Ildizbek from '@/components/ildizbek/Ildizbek';
import { STUDENT_SECTIONS, activeStudentSection, studentSection } from '@/lib/student-nav';
import CosmeticAvatar from '@/components/student/CosmeticAvatar';
import VerifiedBadge from '@/components/ui/verified-badge';
import { BrandMark } from '@/components/BrandMark';
import { cn } from '@/lib/utils';
import PremiumIcon from '@/components/ui/premium-icon';
import { useTransliterate } from '@/lib/transliterate';
import ScriptToggle from '@/components/ScriptToggle';
import ProfileRail from '@/components/ProfileRail';

interface SidebarProps {
  mobileOpen?: boolean;
  onMobileClose?: () => void;
  user?: any;
  onLogout?: () => void;
}

// VIP obuna ro'yxatda emas — pastda, profil kartasi ustida alohida karta bo'lib turadi.
const SIDEBAR_TIPS = [
  "Kuniga 20 daqiqa — imtihongacha katta farq.",
  "Xato qilgan savollaringizni Takrorlash bo'limida qayta yeching.",
  "Tezkor test 3 daqiqa: darajangizni hozir tekshiring.",
  "Seriyani uzmang: har kuni bitta test ham yetarli.",
  "Zaif mavzuni topish uchun Statistika sahifasiga qarang.",
];
// Maslahat kuniga bir marta almashadi.
const dayIndex = Math.floor(Date.now() / 86_400_000);

const NAV_ITEMS = STUDENT_SECTIONS.filter((s) => s.id !== 'premium');
const VIP = studentSection('premium');

export default function Sidebar({
  mobileOpen = false,
  onMobileClose,
  user: propUser,
  onLogout: propLogout,
}: SidebarProps) {
  const pathname = usePathname();
  const router = useRouter();
  const { user: storeUser, logout } = useAuthStore();
  const user = propUser || storeUser;
  const handleLogout = propLogout || logout;
  const { isEnabled, refresh } = useFeatureFlags();
  const { t } = useTransliterate();

  useEffect(() => {
    refresh();
  }, [refresh]);

  const isTeacher = pathname.startsWith('/teacher');
  const isAdmin = pathname.startsWith('/panel');

  if (isTeacher || isAdmin) return null;

  const activeId = activeStudentSection(pathname);
  const visibleItems = NAV_ITEMS.filter((it) => !it.featureKey || isEnabled(it.featureKey));

  // VIP obuna — profil kartasi bilan bir xil o'lchamdagi karta; pastda, profil kartasi ustida turadi.
  const vipCard = (
    <Link
      href={VIP.href}
      onClick={onMobileClose}
      data-active={activeId === 'premium' ? 'true' : undefined}
      className="ps-sb-vip ios-spring group relative block overflow-hidden rounded-xl border border-[#FF9500]/30 bg-[#FF9500]/10 p-3.5"
    >
      <span aria-hidden className="ps-sb-vip-ring" />
      <span className="relative flex items-center gap-3">
        <span className="ps-sb-vip-icon flex size-11 shrink-0 items-center justify-center rounded-full bg-[#FF9500] text-white">
          <Crown className="size-5" />
        </span>
        <span className="min-w-0 flex-1">
          <span className="ps-sb-vip-title block truncate text-sm font-bold text-foreground">{t(VIP.label)}</span>
          <span className="ps-sb-vip-sub mt-1 inline-flex max-w-full whitespace-nowrap rounded-full bg-[#FF9500]/15 px-2 py-0.5 text-[11px] font-semibold text-[#C93400]">
            {t('Premium tarif')}
          </span>
        </span>
      </span>
      <span className="ps-sb-vip-cta relative mt-3.5 flex h-8 items-center justify-between rounded-full bg-[#FF9500] pl-3.5 pr-1 text-[12px] font-bold text-white">
        {t("Obunani ko'rish")}
        <span className="ps-sb-vip-go flex size-6 items-center justify-center rounded-full bg-white/25 transition-transform group-hover:translate-x-0.5">
          <ChevronRight className="size-3.5" />
        </span>
      </span>
    </Link>
  );

  const sidebarContent = (
    <div className="ps-sb-inner relative flex h-full flex-col overflow-y-auto scrollbar-none px-3.5 py-5 select-none bg-card/85 ios-glass text-card-foreground">
      {/* 1. iPadOS BRAND HEADER */}
      <div className="space-y-5">
        <div className="flex items-center justify-between gap-2 px-1.5">
          <Link href="/dashboard" onClick={onMobileClose} className="ps-sb-brand group flex min-w-0 flex-1 items-center gap-3">
            <span className="relative shrink-0">
              <span className="ps-sb-logo relative flex size-11 items-center justify-center overflow-hidden rounded-tile border border-border bg-background shadow-2xs transition-transform group-hover:scale-105">
                <BrandMark size={44} rounded="rounded-tile" />
              </span>
              <span className="ps-sb-pro absolute -bottom-1.5 -right-2 rounded-full bg-primary px-1.5 py-0.5 text-[9px] font-bold leading-none text-white uppercase">
                PRO
              </span>
            </span>
            <span className="flex min-w-0 flex-col">
              {/* Brend nomi alifbo almashganda ham o'zgarmaydi */}
              <span data-no-translit className="ps-sb-name truncate text-[15px] font-bold leading-tight tracking-[-0.02em] text-foreground">
                Ilm<span className="text-primary">Ildizi</span>
              </span>
              <span className="ps-sb-sub mt-0.5 truncate text-[12px] font-medium text-muted-foreground">
                {t("Intellektual Ta'lim")}
              </span>
            </span>
          </Link>

          {onMobileClose && (
            <button
              type="button"
              onClick={onMobileClose}
              className="lg:hidden ios-spring flex size-8 shrink-0 items-center justify-center rounded-full bg-muted text-muted-foreground hover:text-foreground cursor-pointer"
              aria-label="Yopish"
            >
              <X className="size-4" />
            </button>
          )}
        </div>

        {/* Rol panellari tezkor havolasi */}
        {(user?.is_teacher || user?.is_superadmin) && (
          <div className="space-y-1.5 px-1">
            {user.is_teacher && (
              <Link
                href="/teacher"
                onClick={onMobileClose}
                className="ps-sb-panel ios-spring flex items-center justify-between rounded-lg border border-primary/20 bg-primary/8 px-3 py-2 text-xs font-semibold text-primary hover:bg-primary/14"
              >
                <span className="flex items-center gap-2 truncate">
                  <PremiumIcon icon={GraduationCap} tone="sky" size="2xs" solid />
                  <span className="truncate">O&apos;qituvchi paneli</span>
                </span>
                <ChevronRight className="size-3.5 opacity-70" />
              </Link>
            )}
            {user.is_superadmin && (
              <Link
                href="/panel"
                onClick={onMobileClose}
                className="ios-spring flex items-center justify-between rounded-lg border border-destructive/20 bg-destructive/8 px-3 py-2 text-xs font-semibold text-destructive hover:bg-destructive/14"
              >
                <span className="flex items-center gap-2 truncate">
                  <PremiumIcon icon={ShieldCheck} tone="rose" size="2xs" solid />
                  <span className="truncate">Super Admin paneli</span>
                </span>
                <ChevronRight className="size-3.5 opacity-70" />
              </Link>
            )}
          </div>
        )}

      </div>

      {/* 2. Navigatsiya — desktopda logo va profil kartasi orasida, o'rtada */}
      <nav data-tour="nav-menu" className="ps-sb-nav mt-5 space-y-1.5 lg:mt-16">
        <span className="ps-sb-group px-3 text-[12px] font-bold uppercase tracking-wider text-muted-foreground">
          {t('Asosiy')}
        </span>
        <div className="space-y-0.5">
          {visibleItems.map((item) => {
            const active = item.id === activeId;
            return (
              <Link
                key={item.id}
                href={item.href}
                onClick={onMobileClose}
                onMouseEnter={() => item.api && prefetchApi(item.api)}
                onTouchStart={() => item.api && prefetchApi(item.api)}
                data-active={active ? 'true' : undefined}
                aria-current={active ? 'page' : undefined}
                className={cn(
                  'ilm-nav-item ios-spring group relative flex min-h-[50px] items-center justify-between rounded-xl px-2.5 py-1.5 text-[13px] transition-all',
                  // Desktopda (xl+) profil o'ng ustunda — alohida sahifa kerak emas
                  item.id === 'profile' && 'xl:hidden',
                  active
                    ? 'bg-primary text-white font-semibold shadow-[0_4px_14px_rgba(45,106,79,0.30)]'
                    : 'text-foreground/85 hover:bg-muted/70 hover:text-foreground font-medium'
                )}
              >
                <div className="flex items-center gap-2.5 min-w-0">
                  <PremiumIcon icon={item.icon} tone={item.tone} size="md" solid className="!rounded-full" />
                  <span className="truncate tracking-[-0.01em]">{t(item.label)}</span>
                </div>

                {item.badge && (
                  <span
                    className={cn(
                      'rounded-full px-2 py-0.5 text-[11px] font-bold tracking-tight shrink-0 select-none',
                      active ? 'bg-white/20 text-white' : 'bg-muted text-muted-foreground'
                    )}
                  >
                    {item.badge}
                  </span>
                )}
              </Link>
            );
          })}
        </div>
      </nav>

      {/* 3. APPLE ID / ICLOUD STYLE USER PROFILE FOOTER */}
      {/* Menyu va VIP orasidagi bo'sh joy: Ildizbekning kunlik maslahati (faqat desktop) */}
      <div className="mt-auto hidden flex-col items-center px-2 pt-6 text-center lg:flex">
        <Ildizbek mood="reading" size={120} />
        <p className="mt-2 rounded-2xl bg-[var(--ps-neutral,var(--muted))] px-3.5 py-2.5 text-[12.5px] font-semibold leading-snug text-muted-foreground">
          {t(SIDEBAR_TIPS[dayIndex % SIDEBAR_TIPS.length])}
        </p>
      </div>

      <div className="mt-4 space-y-2.5 border-t border-border pt-3 max-lg:mt-auto">
      {onMobileClose && (
        <div className="lg:hidden flex items-center justify-between px-2">
          <span className="text-[12px] font-semibold text-muted-foreground">{t('Yozuv')}</span>
          <ScriptToggle />
        </div>
      )}
      <div className="!mb-[10px]">{vipCard}</div>
      {user && (() => {
        const pct = Math.min(100, Math.round(((user.xp || 0) % 1000) / 10));
        const openProfile = () => {
          onMobileClose?.();
          router.push('/profile');
        };
        return (
          <div className="ps-sb-user relative overflow-hidden xl:hidden rounded-xl border border-border bg-background/60 p-3.5 shadow-2xs">
            <span aria-hidden className="ps-sb-user-ring" />
            <div className="relative flex items-center gap-3">
              <button type="button" onClick={openProfile} className="ps-sb-avatar relative shrink-0 cursor-pointer rounded-full" aria-label="Profil">
                <CosmeticAvatar
                  className="size-11 border border-border shadow-2xs"
                  src={user.avatar_url}
                  name={user.first_name || user.username}
                  cosmetics={user.cosmetics}
                  fallbackClassName="text-xs font-bold text-primary"
                />
                {user.is_premium && (
                  <span className="absolute -top-1 -right-1 flex size-[18px] items-center justify-center rounded-full bg-[#C93400] text-[10px] font-bold text-white shadow-2xs">
                    ★
                  </span>
                )}
              </button>

              <button type="button" onClick={openProfile} className="min-w-0 flex-1 cursor-pointer text-left">
                <span className="flex items-center gap-1 pr-7">
                  <span data-no-translit className="ps-sb-uname truncate text-sm font-bold text-foreground">
                    {user.first_name || user.username}
                  </span>
                  <VerifiedBadge role={user.role} isSuperadmin={user.is_superadmin} isTeacher={user.is_teacher} size="xs" />
                </span>
                <span className="mt-1 flex items-center gap-1.5 whitespace-nowrap text-[11px] font-semibold text-muted-foreground">
                  <span className="ps-sb-lvl rounded-full bg-primary/12 px-2 py-0.5 text-primary">{user.level || 1}-daraja</span>
                  <span className="tabular-nums">{(user.xp || 0).toLocaleString('uz-UZ')} XP</span>
                </span>
              </button>

              <button
                type="button"
                onClick={() => {
                  handleLogout();
                  router.push('/login');
                }}
                className="ps-sb-logout ios-spring absolute -right-1 -top-1 flex size-7 shrink-0 items-center justify-center rounded-full bg-muted text-muted-foreground hover:text-destructive hover:bg-destructive/12 transition cursor-pointer"
                title="Tizimdan chiqish"
                aria-label="Tizimdan chiqish"
              >
                <LogOut className="size-3.5" />
              </button>
            </div>

            <div className="relative mt-3.5">
              <div className="flex items-baseline justify-between text-[11px] font-semibold text-muted-foreground">
                <span>{(user.level || 1) + 1}-darajagacha</span>
                <span className="ps-sb-pct font-bold tabular-nums text-primary">{pct}%</span>
              </div>
              <div className="ps-sb-track mt-1.5 h-2 w-full overflow-hidden rounded-full bg-muted">
                <div
                  className="ps-sb-fill h-full rounded-full bg-primary transition-all duration-500"
                  style={{ width: `${Math.max(5, pct)}%` }}
                />
              </div>
            </div>
          </div>
        );
      })()}
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop Fixed iPadOS Sidebar */}
      <aside className="ps-shell ilm-sidebar fixed left-0 top-0 z-40 hidden h-screen w-72 select-none flex-col border-r border-border bg-card/85 ios-glass text-card-foreground lg:flex">
        {sidebarContent}
      </aside>

      {/* Desktop o'ng profil ustuni (xl+) */}
      <ProfileRail />

      {/* Mobile Drawer with Spring Physics */}
      <AnimatePresence>
        {mobileOpen && (
          <>
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={onMobileClose}
              className="fixed inset-0 z-[70] bg-black/40 backdrop-blur-sm lg:hidden"
            />
            <motion.div
              initial={{ x: '-100%' }}
              animate={{ x: 0 }}
              exit={{ x: '-100%' }}
              transition={{ type: 'spring', damping: 28, stiffness: 260 }}
              className="ps-shell ps-drawer fixed inset-y-0 left-0 z-[80] w-72 max-w-[85vw] border-r border-border bg-card shadow-2xl lg:hidden"
            >
              {sidebarContent}
            </motion.div>
          </>
        )}
      </AnimatePresence>
    </>
  );
}
