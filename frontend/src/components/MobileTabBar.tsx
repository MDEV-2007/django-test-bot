'use client';

import React, { useEffect } from 'react';
import Link from 'next/link';
import { usePathname, useSearchParams } from 'next/navigation';
import { motion } from 'framer-motion';
import { useFeatureFlags } from '@/lib/features';
import { prefetchApi } from '@/lib/api-cache';
import { tgHaptic } from '@/lib/telegram';
import { cn } from '@/lib/utils';
import { useTheme } from '@/hooks/useTheme';
import { useTransliterate } from '@/lib/transliterate';
import { activeStudentSection, studentSection, type StudentSectionId } from '@/lib/student-nav';
import PremiumIcon, { type PremiumIconTone } from '@/components/ui/premium-icon';

/* Mobil 4 ta tab. Har tab bir yoki bir necha `lib/student-nav` bo'limini birlashtiradi
   (Sidebar bilan bir manba). Tab ko'rinadi, agar uning bo'limlaridan kamida bittasi yoqilgan bo'lsa. */
type MobileTab = {
  key: string;
  label: string;
  sections: StudentSectionId[];
  /** Tab ikonkasi va yo'nalishi shu bo'limdan olinadi. */
  primary: StudentSectionId;
};

const MOBILE_TABS: MobileTab[] = [
  { key: 'home', label: 'Bosh sahifa', sections: ['dashboard', 'progress'], primary: 'dashboard' },
  { key: 'learn', label: "O'rganish", sections: ['learn', 'tests', 'revision'], primary: 'learn' },
  { key: 'community', label: 'Hamjamiyat', sections: ['community', 'battles', 'leaderboard'], primary: 'community' },
  { key: 'profile', label: 'Profil', sections: ['profile', 'shop', 'premium'], primary: 'profile' },
];

/* Faol tab chizig'i va halosi uchun ikonka toniga mos rang. */
const TONE_HEX: Partial<Record<PremiumIconTone, string>> = {
  sky: '#0B8A78',
  amber: '#F2B632',
  purple: '#2B5F9E',
  rose: '#E2664A',
  gold: '#F2B632',
};
/* Qorong'i panelda (#0F2A2C) to'q rang o'qilmaydi — yorug'roq variant. */
const TONE_HEX_DARK: Partial<Record<PremiumIconTone, string>> = {
  sky: '#5EEAD4',
  amber: '#FCD34D',
  purple: '#93C5FD',
  rose: '#FDA4AF',
  gold: '#FCD34D',
};
const FALLBACK_HEX = '#0B8A78';
const FALLBACK_HEX_DARK = '#5EEAD4';

interface MobileTabBarProps {
  theme?: 'dark' | 'light';
}

export default function MobileTabBar({ theme: propTheme }: MobileTabBarProps) {
  const pathname = usePathname();
  const search = useSearchParams().toString();
  const { isDark: systemIsDark } = useTheme();
  const isDark = propTheme !== undefined ? propTheme === 'dark' : systemIsDark;
  const { isEnabled, refresh } = useFeatureFlags();
  const { t } = useTransliterate();

  useEffect(() => {
    refresh();
  }, [refresh]);

  if (pathname.startsWith('/teacher') || pathname.startsWith('/panel')) return null;

  const tabs = MOBILE_TABS.flatMap((tab) => {
    const enabled = tab.sections.filter((id) => {
      const key = studentSection(id).featureKey;
      return !key || isEnabled(key);
    });
    if (enabled.length === 0) return [];
    const section = studentSection(tab.primary);
    return [{ ...tab, icon: section.icon, tone: section.tone, api: studentSection(enabled[0]).api }];
  });

  const current = activeStudentSection(pathname, search);
  const activeKey = MOBILE_TABS.find((tab) => current !== null && tab.sections.includes(current))?.key;

  return (
    <div className="ilm-mobile-tabbar pointer-events-none fixed inset-x-0 bottom-2.5 z-40 flex select-none justify-center px-2.5 pb-[env(safe-area-inset-bottom,0px)] sm:px-5 lg:hidden">
      <nav
        aria-label="Mobil navigatsiya"
        className={cn(
          'ilm-mobile-tabbar pointer-events-auto flex w-full max-w-[400px] items-center justify-between gap-1 rounded-full p-1.5 backdrop-blur-xl',
          isDark
            ? 'border border-white/[0.08] bg-[#0F2A2C]/92 shadow-[0_18px_44px_-14px_rgba(0,0,0,0.75)]'
            : 'border border-black/[0.05] bg-[var(--ps-on-ink)]/92 shadow-[0_18px_40px_-18px_rgba(12,59,58,0.55)]'
        )}
      >
        {tabs.map((tab) => {
          const active = tab.key === activeKey;
          const hex = isDark
            ? TONE_HEX_DARK[tab.tone] || FALLBACK_HEX_DARK
            : TONE_HEX[tab.tone] || FALLBACK_HEX;
          const label = t(tab.label);
          const href = studentSection(tab.primary).href;

          return (
            <Link
              key={tab.key}
              href={href}
              onClick={() => tgHaptic('select')}
              onTouchStart={() => tab.api && prefetchApi(tab.api)}
              aria-label={label}
              title={label}
              aria-current={active ? 'page' : undefined}
              className="group relative flex h-16 min-w-0 flex-1 flex-col items-center justify-center gap-1 rounded-full transition-transform active:scale-90"
            >
              <span
                className={cn(
                  'relative z-10 flex transition-all duration-300',
                  active ? 'scale-105' : 'opacity-75 saturate-[0.8] group-hover:opacity-100 group-hover:saturate-100'
                )}
              >
                {/* Faol ikonka atrofidagi halo — ikonka bilan bir konteynerda, aniq markazda turadi */}
                {active && (
                  <motion.span
                    layoutId="ps-mobile-tab-halo"
                    transition={{ type: 'spring', stiffness: 420, damping: 32 }}
                    aria-hidden
                    className="pointer-events-none absolute -inset-[5px] rounded-[15px]"
                    style={{
                      backgroundColor: `${hex}${isDark ? '33' : '22'}`,
                      boxShadow: `inset 0 0 0 1.5px ${hex}66, 0 8px 18px -8px ${hex}aa`,
                    }}
                  />
                )}
                <PremiumIcon icon={tab.icon} tone={tab.tone} size="md" solid />
              </span>
              <span
                className="relative z-10 max-w-full truncate text-[10px] font-semibold leading-none"
                style={{ color: active ? hex : undefined }}
              >
                {label}
              </span>
            </Link>
          );
        })}
      </nav>
    </div>
  );
}
