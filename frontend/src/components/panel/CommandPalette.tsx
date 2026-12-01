'use client';

import { useEffect, useMemo, useRef, useState } from 'react';
import { useRouter } from 'next/navigation';
import { CornerDownLeft, Loader2, Search } from 'lucide-react';
import { apiFetch } from '@/lib/api-client';
import { Dialog, DialogContent, DialogTitle } from '@/components/ui/dialog';
import { cn } from '@/lib/utils';

export type PaletteLink = { href: string; label: string; group: string; icon?: React.ComponentType<{ className?: string }> };
type Hit = { href: string; title: string; subtitle?: string; group: string; icon?: PaletteLink['icon'] };
type SearchGroup = { key: string; label: string; items: { id: number; title: string; subtitle: string; href: string }[] };

const QUICK: PaletteLink[] = [
  { href: '/panel/inbox', label: 'Kutayotgan ishlarni ochish', group: 'Tez amallar' },
  { href: '/panel/payments?status=pending', label: "Tasdiqlanmagan to'lovlar", group: 'Tez amallar' },
  { href: '/panel/broadcast', label: 'Xabar yuborish (broadcast)', group: 'Tez amallar' },
  { href: '/panel/lessons/new', label: 'Yangi dars', group: 'Tez amallar' },
  { href: '/panel/games/new', label: "Yangi o'yin", group: 'Tez amallar' },
  { href: '/panel/shop/new', label: "Do'konga mahsulot qo'shish", group: 'Tez amallar' },
];

/** Ctrl+K / Cmd+K: jump to any panel page or quick action, or search users, tests, payments,
 *  lessons and subjects (a number also matches IDs). Arrow keys move, Enter opens, Esc closes. */
export function CommandPalette({ pages, open, onOpenChange }: {
  pages: PaletteLink[]; open: boolean; onOpenChange: (open: boolean) => void;
}) {
  const router = useRouter();
  const [q, setQ] = useState('');
  const [remote, setRemote] = useState<SearchGroup[]>([]);
  const [loading, setLoading] = useState(false);
  const [active, setActive] = useState(0);
  const listRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) { setQ(''); setRemote([]); setActive(0); }
  }, [open]);

  useEffect(() => {
    const term = q.trim();
    if (term.length < 2) { setRemote([]); setLoading(false); return; }
    setLoading(true);
    let stale = false;
    const t = setTimeout(() => {
      apiFetch<{ groups: SearchGroup[] }>(`/api/panel/search/?q=${encodeURIComponent(term)}`)
        .then((r) => { if (!stale) setRemote(r.groups); })
        .catch(() => { if (!stale) setRemote([]); })
        .finally(() => { if (!stale) setLoading(false); });
    }, 250);
    return () => { stale = true; clearTimeout(t); };
  }, [q]);

  const hits: Hit[] = useMemo(() => {
    const term = q.trim().toLowerCase();
    const local = [...pages, ...QUICK]
      .filter((l) => !term || l.label.toLowerCase().includes(term) || l.group.toLowerCase().includes(term))
      .slice(0, term ? 8 : 20)
      .map((l) => ({ href: l.href, title: l.label, group: l.group === 'Tez amallar' ? l.group : 'Sahifalar', subtitle: l.group === 'Tez amallar' ? undefined : l.group, icon: l.icon }));
    const found = remote.flatMap((g) => g.items.map((i) => ({ href: i.href, title: i.title, subtitle: i.subtitle, group: g.label })));
    return [...found, ...local];
  }, [pages, q, remote]);

  useEffect(() => { setActive(0); }, [hits.length, q]);
  useEffect(() => {
    listRef.current?.querySelector(`[data-index="${active}"]`)?.scrollIntoView({ block: 'nearest' });
  }, [active]);

  const go = (hit: Hit | undefined) => {
    if (!hit) return;
    onOpenChange(false);
    router.push(hit.href);
  };

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'ArrowDown') { e.preventDefault(); setActive((a) => Math.min(a + 1, hits.length - 1)); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)); }
    else if (e.key === 'Enter') { e.preventDefault(); go(hits[active]); }
  };

  let lastGroup = '';
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="top-[15%] translate-y-0 gap-0 overflow-hidden p-0 sm:max-w-xl" showCloseButton={false}>
        <DialogTitle className="sr-only">Qidirish va o&apos;tish</DialogTitle>
        <div className="flex items-center gap-2 border-b border-border px-3">
          <Search className="size-4 shrink-0 text-muted-foreground" />
          <input
            autoFocus
            value={q}
            onChange={(e) => setQ(e.target.value)}
            onKeyDown={onKeyDown}
            placeholder="Sahifa, foydalanuvchi, test, to'lov ID…"
            className="h-12 w-full bg-transparent text-sm outline-none placeholder:text-muted-foreground"
            role="combobox"
            aria-expanded
            aria-controls="panel-palette-list"
            aria-activedescendant={hits[active] ? `palette-item-${active}` : undefined}
          />
          {loading && <Loader2 className="size-4 shrink-0 animate-spin text-muted-foreground" />}
        </div>
        <div ref={listRef} id="panel-palette-list" role="listbox" className="max-h-[60vh] overflow-y-auto p-1.5">
          {hits.length === 0 && !loading && (
            <p className="px-3 py-8 text-center text-sm text-muted-foreground">Hech narsa topilmadi.</p>
          )}
          {hits.map((hit, i) => {
            const header = hit.group !== lastGroup ? hit.group : null;
            lastGroup = hit.group;
            const Icon = hit.icon;
            return (
              <div key={`${hit.group}-${hit.href}-${i}`}>
                {header && <p className="px-2.5 pb-1 pt-2 text-[11px] font-medium uppercase tracking-wide text-muted-foreground">{header}</p>}
                <button
                  type="button"
                  id={`palette-item-${i}`}
                  data-index={i}
                  role="option"
                  aria-selected={i === active}
                  onMouseMove={() => setActive(i)}
                  onClick={() => go(hit)}
                  className={cn('flex w-full items-center gap-3 rounded-md px-2.5 py-2 text-left text-sm',
                    i === active ? 'bg-muted text-foreground' : 'text-foreground/85')}
                >
                  {Icon && <Icon className="size-4 shrink-0 text-muted-foreground" />}
                  <span className="min-w-0 flex-1">
                    <span className="block truncate">{hit.title}</span>
                    {hit.subtitle && <span className="block truncate text-xs text-muted-foreground">{hit.subtitle}</span>}
                  </span>
                  {i === active && <CornerDownLeft className="size-3.5 shrink-0 text-muted-foreground" />}
                </button>
              </div>
            );
          })}
        </div>
        <div className="flex items-center gap-3 border-t border-border px-3 py-2 text-[11px] text-muted-foreground">
          <span>↑↓ tanlash</span><span>Enter ochish</span><span>Esc yopish</span>
        </div>
      </DialogContent>
    </Dialog>
  );
}
