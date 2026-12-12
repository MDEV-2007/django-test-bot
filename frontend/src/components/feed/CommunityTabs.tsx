'use client';

import Link from 'next/link';
import { useFeatureFlags } from '@/lib/features';
import { cn } from '@/lib/utils';

/* Menyudagi bitta bo'lim ichidagi sahifalar orasidagi o'tish.
   Hamjamiyat = Lenta + Reels + Arena + Reyting; Bosh sahifa = Umumiy + Statistika. */

type Tab = { id: string; href: string; label: string; hint: string; featureKey?: string };

const COMMUNITY: Tab[] = [
  { id: 'feed', href: '/feed', label: 'Lenta', hint: 'Postlar va natijalar' },
  { id: 'reels', href: '/reels', label: 'Reels', hint: 'Tezkor savollar', featureKey: 'reels' },
  { id: 'battles', href: '/battles', label: 'Arena', hint: '1v1 duellar', featureKey: 'battles' },
  { id: 'leaderboard', href: '/leaderboard', label: 'Reyting', hint: 'Liderlar ligasi' },
];

const HOME: Tab[] = [
  { id: 'dashboard', href: '/dashboard', label: 'Umumiy', hint: 'Bosh sahifa' },
  { id: 'progress', href: '/progress', label: 'Statistika', hint: 'Batafsil natijalar' },
];

function SectionTabs({ tabs, active, label, className }: { tabs: Tab[]; active: string; label: string; className?: string }) {
  const { isEnabled } = useFeatureFlags();
  const visible = tabs.filter((t) => !t.featureKey || isEnabled(t.featureKey));
  if (visible.length < 2) return null;

  return (
    <nav
      aria-label={label}
      className={cn('flex max-w-full overflow-x-auto no-scrollbar rounded-full bg-card p-1 sm:inline-flex', className)}
    >
      {visible.map((tab) => {
        const isActive = tab.id === active;
        return (
          <Link
            key={tab.id}
            href={tab.href}
            title={tab.hint}
            aria-current={isActive ? 'page' : undefined}
            className={cn(
              'flex h-10 flex-1 shrink-0 items-center justify-center rounded-full px-4 text-[13px] transition-colors sm:min-w-28',
              isActive ? 'bg-foreground font-bold text-background' : 'font-semibold hover:bg-soft',
            )}
          >
            {tab.label}
          </Link>
        );
      })}
    </nav>
  );
}

export default function CommunityTabs({ active, className }: { active: 'feed' | 'reels' | 'battles' | 'leaderboard'; className?: string }) {
  return <SectionTabs tabs={COMMUNITY} active={active} label="Hamjamiyat bo'limlari" className={className} />;
}

export function HomeTabs({ active, className }: { active: 'dashboard' | 'progress'; className?: string }) {
  return <SectionTabs tabs={HOME} active={active} label="Bosh sahifa bo'limlari" className={className} />;
}
