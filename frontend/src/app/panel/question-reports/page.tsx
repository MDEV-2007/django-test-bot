'use client';

import { useEffect, useState } from 'react';
import { RefreshCw } from 'lucide-react';
import { toast } from 'sonner';
import { apiFetch } from '@/lib/api-client';
import PanelShell from '@/components/panel/PanelShell';
import PageHeader from '@/components/panel/PageHeader';
import { Button } from '@/components/ui/button';

type Report = { id: number; reason: string; message: string; created_at: string };
type Item = {
  question_id: number;
  body: string;
  source: string;
  verified_at: string | null;
  count: number;
  reports: Report[];
};

const REASON_LABELS: Record<string, string> = {
  wrong_answer: "To'g'ri javob noto'g'ri",
  no_correct: "To'g'ri variant yo'q / bir nechta",
  typo: 'Imlo / matn',
  off_topic: 'Mavzuga mos emas',
  other: 'Boshqa',
};

function ReportCard({ item, onDone }: { item: Item; onDone: () => void }) {
  const [source, setSource] = useState(item.source);
  const [busy, setBusy] = useState(false);

  const resolve = async (status: 'fixed' | 'rejected') => {
    setBusy(true);
    try {
      await apiFetch(`/api/panel/question-reports/${item.question_id}/resolve/`, {
        method: 'POST',
        body: JSON.stringify({ status, source, verify: status === 'fixed' }),
      });
      toast.success(status === 'fixed' ? 'Tuzatildi va tekshirildi deb belgilandi' : 'Rad etildi');
      onDone();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Xatolik');
    } finally {
      setBusy(false);
    }
  };

  return (
    <article className="rounded-2xl border border-[#1e2330] bg-[#11141c]/95 p-5">
      <div className="flex items-start justify-between gap-3">
        <div className="text-sm text-slate-200 [&_p]:m-0" dangerouslySetInnerHTML={{ __html: item.body }} />
        <span className="shrink-0 rounded-full bg-rose-500/15 px-2.5 py-1 text-xs font-semibold text-rose-300">
          {item.count} ta xabar
        </span>
      </div>
      <p className="mt-1 text-xs text-slate-500">
        Savol #{item.question_id}
        {item.verified_at ? ` · tekshirilgan ${item.verified_at.slice(0, 10)}` : ' · tekshirilmagan'}
        {' · '}
        <a className="underline" href={`/admin/tests_app/question/${item.question_id}/change/`} target="_blank" rel="noreferrer">
          tahrirlash
        </a>
      </p>
      <ul className="mt-3 space-y-1.5 text-xs text-slate-300">
        {item.reports.map((r) => (
          <li key={r.id}>
            <span className="font-semibold text-slate-200">{REASON_LABELS[r.reason] || r.reason}</span>
            {r.message ? ` — ${r.message}` : ''}
            <span className="text-slate-500"> · {r.created_at.slice(0, 10)}</span>
          </li>
        ))}
      </ul>
      <div className="mt-4 flex flex-wrap items-center gap-2">
        <input
          value={source}
          onChange={(e) => setSource(e.target.value)}
          placeholder="Manba: darslik, nashr, sahifa"
          aria-label="Manba"
          className="min-w-[240px] flex-1 rounded-lg border border-[#1e2330] bg-[#0b0d12] px-3 py-2 text-sm text-slate-200"
        />
        <Button size="sm" disabled={busy} onClick={() => resolve('fixed')}>Tuzatildi</Button>
        <Button size="sm" variant="outline" disabled={busy} onClick={() => resolve('rejected')}>Rad etish</Button>
      </div>
    </article>
  );
}

export default function QuestionReportsPage() {
  const [items, setItems] = useState<Item[] | null>(null);

  const load = () => {
    apiFetch<{ items: Item[] }>('/api/panel/question-reports/')
      .then((d) => setItems(d.items))
      .catch((e) => toast.error(e instanceof Error ? e.message : 'Yuklab bo\'lmadi'));
  };

  useEffect(load, []);

  return (
    <PanelShell>
      <div className="space-y-6">
        <PageHeader
          title="Savol xatolari"
          description="O'quvchilar xabar qilgan savollar — eng ko'p xabar qilingani birinchi. Avval admin'da savolni tuzating, keyin bu yerda yoping."
          actions={
            <Button variant="outline" size="sm" onClick={load}>
              <RefreshCw className="mr-1.5 size-4" /> Yangilash
            </Button>
          }
        />
        {items === null ? (
          <p className="text-sm text-slate-400">Yuklanmoqda…</p>
        ) : items.length === 0 ? (
          <p className="text-sm text-slate-400">Ochiq xabarlar yo&apos;q.</p>
        ) : (
          items.map((item) => <ReportCard key={item.question_id} item={item} onDone={load} />)
        )}
      </div>
    </PanelShell>
  );
}
