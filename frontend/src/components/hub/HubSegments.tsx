'use client';

import React from 'react';
import { useRouter, usePathname, useSearchParams } from 'next/navigation';
import { cn } from '@/lib/utils';

export type HubSegment = { id: string; label: string; enabled: boolean };

interface HubSegmentsProps {
  segments: HubSegment[];
  active: string;
  ariaLabel: string;
}

/* Hub sahifalarining segment boshqaruvi. Holat `?section=` parametrida turadi, shuning uchun
   havola bilan to'g'ridan-to'g'ri bo'limni ochish mumkin. Boshqa query parametrlari saqlanadi
   (masalan, ichki sahifadagi `tab=focus`). */
export default function HubSegments({ segments, active, ariaLabel }: HubSegmentsProps) {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();

  const visible = segments.filter((s) => s.enabled);
  if (visible.length === 0) return null;

  const select = (id: string) => {
    const next = new URLSearchParams(params.toString());
    next.set('section', id);
    router.replace(`${pathname}?${next.toString()}`, { scroll: false });
  };

  return (
    <div role="tablist" aria-label={ariaLabel} className="flex gap-2 overflow-x-auto scrollbar-none rounded-full bg-card p-1.5 shadow-2xs">
      {visible.map((s) => {
        const on = s.id === active;
        return (
          <button
            key={s.id}
            type="button"
            role="tab"
            aria-selected={on}
            onClick={() => select(s.id)}
            className={cn(
              'min-h-10 shrink-0 rounded-full px-4 text-sm font-semibold transition-colors cursor-pointer',
              on ? 'bg-primary text-primary-foreground shadow-sm' : 'text-muted-foreground hover:text-foreground'
            )}
          >
            {s.label}
          </button>
        );
      })}
    </div>
  );
}
