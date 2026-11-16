'use client';

import Link from 'next/link';
import { Newspaper, Zap, type LucideIcon } from 'lucide-react';
import { useFeatureFlags } from '@/lib/features';
import { cn } from '@/lib/utils';

/* Hamjamiyat bo'limining ikki ko'rinishi orasidagi o'tish. Lenta va Reels bitta
   navigatsiya tabi ostida turadi, lekin ilgari biridan ikkinchisiga o'tadigan havola
   yo'q edi — Reels'ga faqat qidiruv orqali kirish mumkin edi. */

type CommunityView = 'feed' | 'reels';

const VIEWS: { id: CommunityView; href: string; label: string; hint: string; icon: LucideIcon }[] = [
  { id: 'feed', href: '/feed', label: 'Lenta', hint: 'Postlar va natijalar', icon: Newspaper },
  { id: 'reels', href: '/reels', label: 'Reels', hint: 'Tezkor savollar', icon: Zap },
];

export default function CommunityTabs({ active, className }: { active: CommunityView; className?: string }) {
  const { isEnabled } = useFeatureFlags();
  // Reels o'chirilgan bo'lsa tanlov qolmaydi — bitta tabli almashtirgich ko'rsatilmaydi.
  if (!isEnabled('reels')) return null;

  return (
    <nav
      aria-label="Hamjamiyat ko'rinishi"
      className={cn('inline-flex rounded-full bg-[var(--surface-hover,rgba(118,118,128,0.12))] p-1', className)}
    >
      {VIEWS.map((view) => {
        const isActive = view.id === active;
        const Icon = view.icon;
        return (
          <Link
            key={view.id}
            href={view.href}
            title={view.hint}
            aria-current={isActive ? 'page' : undefined}
            className={cn(
              'flex min-h-9 flex-1 items-center justify-center gap-1.5 rounded-full px-4 text-[13px] font-bold transition-colors',
              isActive
                ? 'bg-foreground text-background shadow-sm'
                : 'text-muted-foreground hover:text-foreground',
            )}
          >
            <Icon className="size-4" />
            {view.label}
          </Link>
        );
      })}
    </nav>
  );
}
