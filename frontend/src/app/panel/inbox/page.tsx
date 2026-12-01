'use client';

import { useEffect } from 'react';
import Link from 'next/link';
import { ChevronRight, CircleCheck, RefreshCw } from 'lucide-react';
import PageHeader from '@/components/panel/PageHeader';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';
import { ageHours, ageLabel, slaTone, useInbox } from '@/components/panel/inbox-store';
import { cn } from '@/lib/utils';

export default function InboxPage() {
  const { data, error, load } = useInbox();

  useEffect(() => { load(); }, [load]);

  // Waiting queues first, oldest first; empty queues stay listed below so nothing looks missing.
  const items = [...(data?.items ?? [])].sort((a, b) =>
    (b.count > 0 ? 1 : 0) - (a.count > 0 ? 1 : 0) || (ageHours(b.oldest) ?? -1) - (ageHours(a.oldest) ?? -1));

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <PageHeader
        title="Inbox"
        description="Sizni kutayotgan ishlar. Sariq: 1 kundan eski, qizil: 3 kundan eski."
        actions={
          <Button variant="outline" size="sm" onClick={() => load()} className="gap-1.5">
            <RefreshCw className="size-3.5" /> Yangilash
          </Button>
        }
      />

      {error && !data && (
        <div className="rounded-xl border border-border bg-card p-6 text-sm">
          <p className="font-medium">Navbatlarni yuklab bo&apos;lmadi.</p>
          <Button variant="outline" size="sm" className="mt-3" onClick={() => load()}>Qayta urinish</Button>
        </div>
      )}

      {!data && !error && (
        <div className="space-y-2">{Array.from({ length: 5 }, (_, i) => <Skeleton key={i} className="h-14 w-full" />)}</div>
      )}

      {data && data.total === 0 && (
        <div className="flex items-center gap-3 rounded-xl border border-border bg-card p-4 text-sm">
          <CircleCheck className="size-5 text-emerald-400" />
          <span>Hamma navbat bo&apos;sh — kutayotgan ish yo&apos;q.</span>
        </div>
      )}

      {data && (
        <ul className="divide-y divide-border overflow-hidden rounded-xl border border-border bg-card">
          {items.map((item) => {
            const hours = ageHours(item.oldest);
            return (
              <li key={item.key}>
                <Link href={item.href}
                  className={cn('flex items-center gap-4 px-4 py-3 transition-colors hover:bg-muted/60',
                    item.count === 0 && 'opacity-60')}>
                  <span className={cn('min-w-10 rounded-md px-2 py-1 text-center text-sm font-semibold tabular-nums',
                    item.count > 0 ? 'bg-muted text-foreground' : 'text-muted-foreground')}>
                    {item.count}
                  </span>
                  <span className="flex-1 truncate text-sm font-medium">{item.label}</span>
                  {item.count > 0 && hours !== null && (
                    <span className={cn('shrink-0 text-xs tabular-nums', slaTone(hours))}>
                      eng eskisi: {ageLabel(hours)}
                    </span>
                  )}
                  <ChevronRight className="size-4 shrink-0 text-muted-foreground" />
                </Link>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
