'use client';

import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { usePathname, useRouter, useSearchParams } from 'next/navigation';
import { Search, ChevronLeft, ChevronRight, Loader2, ArrowUp, ArrowDown, ArrowUpDown } from 'lucide-react';
import { toast } from 'sonner';
import { apiFetch } from '@/lib/api-client';
import { useAuthStore } from '@/lib/auth-store';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Checkbox } from '@/components/ui/checkbox';
import { Skeleton } from '@/components/ui/skeleton';
import { Badge as UiBadge } from '@/components/ui/badge';
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from '@/components/ui/select';
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from '@/components/ui/table';
import { confirmAction } from '@/components/panel/ConfirmDialog';
import { EmptyState, ErrorState } from '@/components/panel/States';
import { cn } from '@/lib/utils';

export type Column<T> = {
  key: string;
  label: string;
  render: (row: T) => React.ReactNode;
  /** Backend field for `?order=` (must be in the endpoint's sortable_fields). */
  sortKey?: string;
};

export type FilterConfig = {
  param: string;
  label: string;
  options: { value: string; label: string }[];
};

export type BulkAction = { value: string; label: string; destructive?: boolean };

type ListResponse<T> = {
  results: T[]; count: number; page: number; num_pages: number;
  has_next: boolean; has_previous: boolean; current_order?: string; [k: string]: unknown;
};

/* Select'da bo'sh string qiymat ishlatib bo'lmaydi (Radix uni "tanlanmagan" deb biladi),
   shuning uchun "hammasi" varianti shu sentinel bilan belgilanadi va so'rovga qo'shilmaydi. */
const ALL = '__all__';

/* Qidiruv, filtrlar, saralash va sahifa raqami URLda turadi: havolani ulashsa yoki
   "Orqaga" bosilsa jadval aynan shu holatda ochiladi. */
export default function DataTable<T extends { id: number }>({
  endpoint, columns, onRowClick, searchable = true, extraQuery = '',
  filters, bulkActions, bulkEndpoint,
}: {
  endpoint: string;
  columns: Column<T>[];
  onRowClick?: (row: T) => void;
  searchable?: boolean;
  extraQuery?: string;
  filters?: FilterConfig[];
  bulkActions?: BulkAction[];
  bulkEndpoint?: string;
}) {
  const { access } = useAuthStore();
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const q = searchParams.get('q') ?? '';
  const page = Number(searchParams.get('page')) || 1;
  const order = searchParams.get('order') ?? '';
  // Pages build `filters` inline (a new array each render), so depend on the param names only.
  const filterParams = (filters ?? []).map((f) => f.param).join(',');
  const filterValues = useMemo(() => Object.fromEntries(
    (filterParams ? filterParams.split(',') : []).map((p) => [p, searchParams.get(p) ?? '']),
  ), [filterParams, searchParams]);

  const [data, setData] = useState<ListResponse<T> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [qInput, setQInput] = useState(q);
  const [selected, setSelected] = useState<Set<number>>(new Set());
  const [bulkAction, setBulkAction] = useState('');
  const [busy, setBusy] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);

  /** Writes params to the URL; any change other than the page itself goes back to page 1. */
  const setParams = useCallback((patch: Record<string, string>) => {
    const sp = new URLSearchParams(searchParams.toString());
    for (const [k, v] of Object.entries(patch)) {
      if (v && v !== ALL) sp.set(k, v); else sp.delete(k);
    }
    if (!('page' in patch)) sp.delete('page');
    if (sp.get('page') === '1') sp.delete('page');
    const qs = sp.toString();
    router.replace(qs ? `${pathname}?${qs}` : pathname, { scroll: false });
  }, [pathname, router, searchParams]);

  // Qidiruvni debounce qilamiz — har bosilgan harf uchun so'rov ketmasin.
  const pushedQ = useRef(q);
  useEffect(() => {
    if (qInput.trim() === q) return;
    const t = setTimeout(() => { pushedQ.current = qInput.trim(); setParams({ q: qInput.trim() }); }, 300);
    return () => clearTimeout(t);
  }, [qInput, q, setParams]);
  // URL o'zimizdan boshqa sababdan o'zgarsa ("Orqaga", havola) — maydonni unga moslaymiz.
  useEffect(() => {
    if (q !== pushedQ.current) { pushedQ.current = q; setQInput(q); }
  }, [q]);

  useEffect(() => {
    if (!access) return;
    setLoading(true);
    setError('');
    const params = new URLSearchParams({
      page: String(page), q,
      ...(order ? { order } : {}),
      ...(extraQuery ? Object.fromEntries(new URLSearchParams(extraQuery)) : {}),
      ...Object.fromEntries(Object.entries(filterValues).filter(([, v]) => v !== '' && v !== ALL)),
    });
    apiFetch<ListResponse<T>>(`${endpoint}?${params.toString()}`)
      .then(setData)
      .catch((e) => setError(e instanceof Error ? e.message : ''))
      .finally(() => setLoading(false));
  }, [access, endpoint, page, q, order, extraQuery, filterValues, refreshKey]);

  function toggleSort(sortKey: string) {
    const current = data?.current_order || order;
    setParams({ order: current === sortKey ? `-${sortKey}` : sortKey });
  }

  const colCount = columns.length + (bulkActions?.length ? 1 : 0);
  const allSelected = useMemo(
    () => !!data && data.results.length > 0 && data.results.every((r) => selected.has(r.id)),
    [data, selected],
  );

  function toggleSelect(id: number) {
    setSelected((s) => {
      const next = new Set(s);
      if (next.has(id)) next.delete(id); else next.add(id);
      return next;
    });
  }

  function toggleSelectAll() {
    if (!data) return;
    setSelected(allSelected ? new Set() : new Set(data.results.map((r) => r.id)));
  }

  async function runBulkAction() {
    if (!bulkAction || selected.size === 0) return;
    const action = bulkActions?.find((a) => a.value === bulkAction);
    const ok = await confirmAction(`${selected.size} ta qator uchun: ${action?.label ?? bulkAction}.`, {
      destructive: action?.destructive, confirmLabel: action?.label,
    });
    if (!ok) return;
    setBusy(true);
    try {
      const res = await apiFetch<{ count?: number }>(bulkEndpoint || endpoint, {
        method: 'POST',
        body: JSON.stringify({ action: bulkAction, selected: Array.from(selected) }),
      });
      toast.success(`Bajarildi: ${res?.count ?? selected.size} ta`);
      setSelected(new Set());
      setBulkAction('');
      setRefreshKey((k) => k + 1);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Bajarilmadi');
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-3">
      {(searchable || filters?.length) && (
        <div className="flex flex-wrap items-center gap-2">
          {searchable && (
            <div className="relative w-full max-w-xs">
              <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
              <Input
                value={qInput}
                onChange={(e) => setQInput(e.target.value)}
                placeholder="Qidirish..."
                className="pl-9"
              />
            </div>
          )}
          {filters?.map((f) => (
            <Select
              key={f.param}
              value={filterValues[f.param] || ALL}
              onValueChange={(v) => setParams({ [f.param]: v })}
            >
              <SelectTrigger className="w-auto min-w-36">
                <SelectValue placeholder={f.label} />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value={ALL}>{f.label}: hammasi</SelectItem>
                {f.options.map((o) => <SelectItem key={o.value} value={o.value}>{o.label}</SelectItem>)}
              </SelectContent>
            </Select>
          ))}
          {data && (
            <span className="ml-auto text-xs text-muted-foreground">
              Jami: <span className="font-medium text-foreground">{data.count}</span>
            </span>
          )}
        </div>
      )}

      {!!bulkActions?.length && selected.size > 0 && (
        <div className="flex flex-wrap items-center gap-2 rounded-lg border border-[var(--accent-border)] bg-primary/10 px-3 py-2">
          <span className="text-sm font-medium text-[var(--accent-text)]">{selected.size} ta tanlandi</span>
          <Select value={bulkAction} onValueChange={setBulkAction}>
            <SelectTrigger size="sm" className="w-auto min-w-40">
              <SelectValue placeholder="Amalni tanlang" />
            </SelectTrigger>
            <SelectContent>
              {bulkActions.map((a) => <SelectItem key={a.value} value={a.value}>{a.label}</SelectItem>)}
            </SelectContent>
          </Select>
          <Button size="sm" onClick={runBulkAction} disabled={!bulkAction || busy}>
            {busy && <Loader2 className="size-3.5 animate-spin" />}
            Bajarish
          </Button>
          <Button size="sm" variant="ghost" onClick={() => setSelected(new Set())}>Bekor qilish</Button>
        </div>
      )}

      <div className={cn('overflow-hidden rounded-xl border bg-card transition-opacity', loading && data && 'opacity-60')}>
        <div className="overflow-x-auto">
          <Table>
            <TableHeader>
              <TableRow className="hover:bg-transparent">
                {!!bulkActions?.length && (
                  <TableHead className="w-10">
                    <Checkbox checked={allSelected} onCheckedChange={toggleSelectAll} aria-label="Hammasini tanlash" />
                  </TableHead>
                )}
                {columns.map((c) => {
                  if (!c.sortKey) return <TableHead key={c.key}>{c.label}</TableHead>;
                  const cur = data?.current_order || order;
                  const dir = cur === c.sortKey ? 'asc' : cur === `-${c.sortKey}` ? 'desc' : null;
                  const Icon = dir === 'asc' ? ArrowUp : dir === 'desc' ? ArrowDown : ArrowUpDown;
                  return (
                    <TableHead key={c.key} aria-sort={dir === 'asc' ? 'ascending' : dir === 'desc' ? 'descending' : 'none'}>
                      <button type="button" onClick={() => toggleSort(c.sortKey!)}
                        className="inline-flex items-center gap-1 hover:text-foreground">
                        {c.label}
                        <Icon className={cn('size-3.5', !dir && 'opacity-40')} />
                      </button>
                    </TableHead>
                  );
                })}
              </TableRow>
            </TableHeader>
            <TableBody>
              {loading && !data && Array.from({ length: 5 }).map((_, i) => (
                <TableRow key={`sk-${i}`}>
                  {Array.from({ length: colCount }).map((__, j) => (
                    <TableCell key={j}><Skeleton className="h-4 w-full max-w-32" /></TableCell>
                  ))}
                </TableRow>
              ))}

              {!error && data?.results.map((row) => (
                <TableRow
                  key={row.id}
                  onClick={() => onRowClick?.(row)}
                  className={cn(onRowClick && 'cursor-pointer')}
                  data-state={selected.has(row.id) ? 'selected' : undefined}
                >
                  {!!bulkActions?.length && (
                    <TableCell onClick={(e) => e.stopPropagation()}>
                      <Checkbox
                        checked={selected.has(row.id)}
                        onCheckedChange={() => toggleSelect(row.id)}
                        aria-label="Qatorni tanlash"
                      />
                    </TableCell>
                  )}
                  {columns.map((c) => <TableCell key={c.key}>{c.render(row)}</TableCell>)}
                </TableRow>
              ))}

              {error && !loading && (
                <TableRow className="hover:bg-transparent">
                  <TableCell colSpan={colCount} className="p-0">
                    <ErrorState message={error} onRetry={() => setRefreshKey((k) => k + 1)} />
                  </TableCell>
                </TableRow>
              )}

              {!error && data && data.results.length === 0 && (
                <TableRow className="hover:bg-transparent">
                  <TableCell colSpan={colCount} className="p-0">
                    {q || Object.values(filterValues).some(Boolean)
                      ? <EmptyState title="Hech narsa topilmadi"
                          hint={q ? `"${q}" bo'yicha natija yo'q. Qidiruv yoki filtrlarni o'zgartiring.` : "Filtrlarni o'zgartirib ko'ring."}
                          action={<Button variant="outline" size="sm" onClick={() => { setQInput(''); setParams(Object.fromEntries([['q', ''], ...(filters ?? []).map((f) => [f.param, ''])])); }}>Tozalash</Button>} />
                      : <EmptyState title="Hozircha ma'lumot yo'q" />}
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </div>
      </div>

      {data && data.num_pages > 1 && (
        <div className="flex items-center justify-between gap-3 text-sm">
          <span className="text-muted-foreground">
            {data.page}-sahifa / {data.num_pages}
          </span>
          <div className="flex gap-2">
            <Button variant="outline" size="sm" disabled={!data.has_previous} onClick={() => setParams({ page: String(page - 1) })}>
              <ChevronLeft className="size-4" /> Oldingi
            </Button>
            <Button variant="outline" size="sm" disabled={!data.has_next} onClick={() => setParams({ page: String(page + 1) })}>
              Keyingi <ChevronRight className="size-4" />
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}

/* Mavjud 13 ta sahifa shu Badge'ni `tone` bilan chaqiradi — API o'zgarmadi, faqat ichi
   shadcn Badge'ga o'tkazildi. */
export function Badge({ text, tone = 'slate' }: { text: string; tone?: string }) {
  const map: Record<string, string> = {
    slate: 'bg-[var(--surface-hover)] text-[var(--text-secondary)] border-transparent',
    green: 'bg-[var(--success-soft)] text-[var(--success-text)] border-[var(--success)]/25',
    blue: 'bg-primary/12 text-[var(--accent-text)] border-[var(--accent-border)]',
    amber: 'bg-[var(--warning-soft)] text-[var(--warning-text)] border-[var(--warning)]/25',
    rose: 'bg-[var(--danger-soft)] text-[var(--danger-text)] border-[var(--danger)]/25',
    gray: 'bg-[var(--surface-hover)] text-[var(--text-faint)] border-transparent',
  };
  return <UiBadge variant="outline" className={map[tone] || map.slate}>{text}</UiBadge>;
}
