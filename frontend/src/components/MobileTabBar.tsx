'use client';

import React, { useEffect } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { motion } from 'framer-motion';
import { useFeatureFlags } from '@/lib/features';
import { prefetchApi } from '@/lib/api-cache';
import { tgHaptic } from '@/lib/telegram';
import { cn } from '@/lib/utils';
import { useTransliterate } from '@/lib/transliterate';
import { activeStudentSection, studentSection, type StudentSectionId } from '@/lib/student-nav';

/* Mobil tartib: Sinovlar ikkinchi. Bo'limlarning o'zi (yo'l, ikonka, faollik qoidasi)
   `lib/student-nav` dan keladi — Sidebar bilan bir manba. */
const TAB_ORDER: StudentSectionId[] = ['dashboard', 'tests', 'study', 'feed', 'profile'];

export default function MobileTabBar() {
  const pathname = usePathname();
  const { isEnabled, refresh } = useFeatureFlags();
  const { t } = useTransliterate();

  useEffect(() => {
    refresh();
  }, [refresh]);

  if (pathname.startsWith('/teacher') || pathname.startsWith('/panel')) return null;

  const tabs = TAB_ORDER.map(studentSection).filter((s) => !s.featureKey || isEnabled(s.featureKey));

  // Mobil panelda VIP uchun alohida tab yo'q — /premium Profil tabi ostida ko'rinadi.
  const current = activeStudentSection(pathname);
  const activeId = current === 'premium' ? 'profile' : current;

  return (
    <div className="ilm-mobile-tabbar pointer-events-none fixed inset-x-0 bottom-3 z-40 flex select-none justify-center px-[18px] pb-[env(safe-area-inset-bottom,0px)] lg:hidden">
      <nav
        data-tour="nav-menu"
        aria-label={t('Asosiy menyu')}
        className="pointer-events-auto flex h-[68px] w-full max-w-[420px] items-center justify-between rounded-full bg-ink px-2.5 shadow-[0_18px_40px_-18px_rgba(22,22,29,0.6)] dark:ring-1 dark:ring-white/10"
      >
        {tabs.map((tab) => {
          const active = tab.id === activeId;
          const Icon = tab.icon;
          const label = t(tab.label);

          return (
            <Link
              key={tab.id}
              href={tab.href}
              onClick={() => tgHaptic('select')}
              onTouchStart={() => tab.api && prefetchApi(tab.api)}
              aria-label={label}
              aria-current={active ? 'page' : undefined}
              className={cn(
                'relative flex h-[52px] items-center justify-center gap-2 rounded-full transition-transform active:scale-95',
                active ? 'px-4 text-ink' : 'w-12 text-[#B9B7C6]'
              )}
            >
              {active && (
                <motion.span
                  layoutId="ilm-tab-pill"
                  transition={{ type: 'spring', stiffness: 420, damping: 34 }}
                  aria-hidden
                  className="absolute inset-0 rounded-full bg-[#DCD5FB]"
                />
              )}
              <Icon className="relative size-[22px] shrink-0" strokeWidth={active ? 2.2 : 2} />
              {active && <span className="relative whitespace-nowrap text-sm font-bold">{label}</span>}
            </Link>
          );
        })}
      </nav>
    </div>
  );
}
