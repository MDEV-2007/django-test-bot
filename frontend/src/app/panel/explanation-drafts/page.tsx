'use client';

import { useEffect, useState } from 'react';
import { RefreshCw, Sparkles } from 'lucide-react';
import { toast } from 'sonner';
import { apiFetch } from '@/lib/api-client';
import PanelShell from '@/components/panel/PanelShell';
import PageHeader from '@/components/panel/PageHeader';
import { Button } from '@/components/ui/button';

type Item = { question_id: number; body: string; options: string[]; correct: string; draft: string };
type Data = { pending: number; remaining: number; items: Item[] };

function DraftCard({ item, onDone, onSkip }: { item: Item; onDone: () => void; onSkip: () => void }) {
  const [text, setText] = useState(item.draft);
  const [busy, setBusy] = useState(false);

  const review = async (action: 'approve' | 'reject') => {
    setBusy(true);
    try {
      await apiFetch(`/api/panel/explanation-drafts/${item.question_id}/`, {
        method: 'POST',
        body: JSON.stringify(action === 'approve' ? { action, text } : { action }),
      });
      toast.success(action === 'approve' ? "Izoh tasdiqlandi — o'quvchilarga ko'rinadi" : 'Rad etildi');
      onDone();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Xatolik');
    } finally {
      setBusy(false);
    }
  };

  return (
    <article className="rounded-2xl border border-[#1e2330] bg-[#11141c]/95 p-5">
      <div className="text-sm text-slate-200 [&_p]:m-0" dangerouslySetInnerHTML={{ __html: item.body }} />
      <ul className="mt-2 space-y-0.5 text-xs text-slate-400">
        {item.options.map((o) => (
          <li key={o} className={o === item.correct ? 'font-semibold text-emerald-300' : ''}>
            {o === item.correct ? '✓ ' : '• '}{o}
          </li>
        ))}
      </ul>
      <label className="mt-3 block text-xs font-semibold text-slate-400" htmlFor={`draft-${item.question_id}`}>
        AI qoralamasi (tahrirlash mumkin) · savol #{item.question_id}
      </label>
      <textarea
        id={`draft-${item.question_id}`}
        value={text}
        onChange={(e) => setText(e.target.value)}
        rows={3}
        className="mt-1 w-full rounded-lg border border-[#1e2330] bg-[#0b0d12] px-3 py-2 text-sm text-slate-200"
      />
      <div className="mt-3 flex gap-2">
        <Button size="sm" disabled={busy || !text.trim()} onClick={() => review('approve')}>Tasdiqlash</Button>
        <Button size="sm" variant="outline" disabled={busy} onClick={() => review('reject')}>Rad etish</Button>
        <Button size="sm" variant="ghost" disabled={busy} onClick={onSkip}>Bilmayman</Button>
      </div>
    </article>
  );
}

export default function ExplanationDraftsPage() {
  const [data, setData] = useState<Data | null>(null);
  const [generating, setGenerating] = useState(false);
  // "Bilmayman": shu sahifada yashiriladi, serverda hech narsa o'zgarmaydi (keyin ekspert ko'radi).
  const [skipped, setSkipped] = useState<number[]>([]);

  const load = () => {
    apiFetch<Data>('/api/panel/explanation-drafts/')
      .then(setData)
      .catch((e) => toast.error(e instanceof Error ? e.message : "Yuklab bo'lmadi"));
  };

  useEffect(load, []);

  const generate = async () => {
    setGenerating(true);
    try {
      await apiFetch('/api/panel/explanation-drafts/generate/', { method: 'POST', body: JSON.stringify({ limit: 10 }) });
      toast.success("10 ta qoralama yozilmoqda — bir daqiqadan keyin «Yangilash»ni bosing.");
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Xatolik');
    } finally {
      setGenerating(false);
    }
  };

  return (
    <PanelShell>
      <div className="space-y-6">
        <PageHeader
          title="AI izoh qoralamalari"
          description="Izohsiz savollarga AI yozgan qoralamalar. O'quvchiga faqat siz tasdiqlagandan keyin ko'rinadi; noto'g'ri bo'lsa tuzating yoki rad eting."
          actions={
            <div className="flex gap-2">
              <Button size="sm" onClick={generate} disabled={generating}>
                <Sparkles className="mr-1.5 size-4" /> 10 ta qoralama yaratish
              </Button>
              <Button variant="outline" size="sm" onClick={load}>
                <RefreshCw className="mr-1.5 size-4" /> Yangilash
              </Button>
            </div>
          }
        />
        <p className="rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-sm text-amber-200">
          Faqat shu fanni yaxshi biladigan odam tasdiqlasin: tasdiqlangan ma&apos;lumot o&apos;quvchilarga boradi.
          Ishonchingiz komil bo&apos;lmasa, <b>Bilmayman</b> tugmasini bosing — hech narsa o&apos;zgarmaydi.
        </p>
        {data && (
          <p className="text-sm text-slate-400">
            Tekshiruvda: <span className="text-slate-200">{data.pending}</span> · Izohsiz qolgan:{' '}
            <span className="text-slate-200">{data.remaining}</span>
          </p>
        )}
        {data === null ? (
          <p className="text-sm text-slate-400">Yuklanmoqda…</p>
        ) : data.items.filter((i) => !skipped.includes(i.question_id)).length === 0 ? (
          <p className="text-sm text-slate-400">Tekshiradigan qoralama yo&apos;q.</p>
        ) : (
          data.items
            .filter((i) => !skipped.includes(i.question_id))
            .map((item) => (
              <DraftCard key={item.question_id} item={item} onDone={load}
                onSkip={() => setSkipped((s) => [...s, item.question_id])} />
            ))
        )}
      </div>
    </PanelShell>
  );
}
