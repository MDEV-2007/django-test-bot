'use client';

import { useCallback, useEffect, useState } from 'react';
import { RefreshCw, Sparkles, Network } from 'lucide-react';
import { toast } from 'sonner';
import { apiFetch } from '@/lib/api-client';
import PanelShell from '@/components/panel/PanelShell';
import PageHeader from '@/components/panel/PageHeader';
import { Button } from '@/components/ui/button';

type SubjectRow = { id: number; name: string; topics: number; untagged: number; pending: number };
type Topic = { id: number; title: string };
type Item = {
  id: number;
  question_id: number;
  body: string;
  options: string[];
  correct: string;
  sets: string[];
  suggested_topic_id: number;
};
type Data = {
  subjects: SubjectRow[];
  subject: { id: number; name: string; remaining: number } | null;
  topics: Topic[];
  items: Item[];
};

function SuggestionCard({ item, topics, onDone, onSkip }: { item: Item; topics: Topic[]; onDone: () => void; onSkip: () => void }) {
  const [topicId, setTopicId] = useState(item.suggested_topic_id);
  const [busy, setBusy] = useState(false);

  const review = async (action: 'accept' | 'reject') => {
    setBusy(true);
    try {
      await apiFetch(`/api/panel/topic-suggestions/${item.id}/`, {
        method: 'POST',
        body: JSON.stringify(action === 'accept' ? { action, topic_id: topicId } : { action }),
      });
      onDone();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Xatolik');
    } finally {
      setBusy(false);
    }
  };

  const changed = topicId !== item.suggested_topic_id;
  return (
    <article className="rounded-2xl border border-[#1e2330] bg-[#11141c]/95 p-5">
      {item.sets.length > 0 && <p className="mb-2 text-xs text-slate-500">{item.sets.join(' · ')}</p>}
      <div className="text-sm text-slate-200 [&_p]:m-0" dangerouslySetInnerHTML={{ __html: item.body }} />
      {item.options.length > 0 && (
        <ul className="mt-2 space-y-0.5 text-xs text-slate-400">
          {item.options.map((o) => (
            <li key={o} className={o === item.correct ? 'font-semibold text-emerald-300' : ''}>
              {o === item.correct ? '✓ ' : '• '}{o}
            </li>
          ))}
        </ul>
      )}
      <label className="mt-3 block text-xs font-semibold text-slate-400" htmlFor={`topic-${item.id}`}>
        {changed ? "Mavzu (AI taklifi o'zgartirildi)" : 'AI taklif qilgan mavzu'} · savol #{item.question_id}
      </label>
      <select
        id={`topic-${item.id}`}
        value={topicId}
        onChange={(e) => setTopicId(Number(e.target.value))}
        className="mt-1 w-full rounded-lg border border-[#1e2330] bg-[#0b0d12] px-3 py-2 text-sm text-slate-200"
      >
        {topics.map((t) => (
          <option key={t.id} value={t.id}>{t.title}</option>
        ))}
      </select>
      <div className="mt-3 flex gap-2">
        <Button size="sm" disabled={busy} onClick={() => review('accept')}>Tasdiqlash</Button>
        <Button size="sm" variant="outline" disabled={busy} onClick={() => review('reject')}>Rad etish</Button>
        <Button size="sm" variant="ghost" disabled={busy} onClick={onSkip}>Bilmayman</Button>
      </div>
    </article>
  );
}

export default function TopicTaggingPage() {
  const [subjectId, setSubjectId] = useState<number | null>(null);
  const [data, setData] = useState<Data | null>(null);
  const [busy, setBusy] = useState(false);
  // "Bilmayman": shu sahifada yashiriladi, serverda hech narsa o'zgarmaydi (keyin ekspert ko'radi).
  const [skipped, setSkipped] = useState<number[]>([]);

  const load = useCallback(() => {
    const q = subjectId ? `?subject_id=${subjectId}` : '';
    apiFetch<Data>(`/api/panel/topic-suggestions/${q}`)
      .then(setData)
      .catch((e) => toast.error(e instanceof Error ? e.message : "Yuklab bo'lmadi"));
  }, [subjectId]);

  useEffect(load, [load]);

  const post = async (path: string, body: object, ok: string) => {
    setBusy(true);
    try {
      await apiFetch(path, { method: 'POST', body: JSON.stringify(body) });
      toast.success(ok);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Xatolik');
    } finally {
      setBusy(false);
    }
  };

  return (
    <PanelShell>
      <div className="space-y-6">
        <PageHeader
          title="Mavzu biriktirish"
          description="AI mavzusiz savollarga fanning tasdiqlangan mavzular ro'yxatidan mavzu taklif qiladi. Savol mavzusi faqat siz tasdiqlagandan keyin o'zgaradi; kerak bo'lsa boshqa mavzuni tanlang yoki rad eting."
          actions={
            <div className="flex flex-wrap gap-2">
              {data?.subject && (
                <Button
                  size="sm"
                  disabled={busy || data.topics.length === 0}
                  onClick={() => post('/api/panel/topic-suggestions/generate/', { subject_id: data.subject!.id, limit: 25 },
                    "25 ta savolga taklif yozilmoqda (AI limiti tufayli ~6 daqiqa) — keyin «Yangilash»ni bosing.")}
                >
                  <Sparkles className="mr-1.5 size-4" /> 25 ta taklif yaratish
                </Button>
              )}
              <Button
                variant="outline"
                size="sm"
                disabled={busy}
                onClick={() => post('/api/panel/intelligence/rebuild/', {},
                  "Bilim holati fonda qayta hisoblanmoqda (bir necha daqiqa).")}
              >
                <Network className="mr-1.5 size-4" /> Bilim holatini qayta hisoblash
              </Button>
              <Button variant="outline" size="sm" onClick={load}>
                <RefreshCw className="mr-1.5 size-4" /> Yangilash
              </Button>
            </div>
          }
        />

        {data === null ? (
          <p className="text-sm text-slate-400">Yuklanmoqda…</p>
        ) : (
          <>
            <p className="rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-sm text-amber-200">
              Faqat shu fanni yaxshi biladigan odam tasdiqlasin: tasdiqlangan ma&apos;lumot o&apos;quvchilarga boradi.
              Ishonchingiz komil bo&apos;lmasa, <b>Bilmayman</b> tugmasini bosing — hech narsa o&apos;zgarmaydi.
            </p>
            <div className="flex flex-wrap gap-2">
              {data.subjects.map((s) => (
                <button
                  key={s.id}
                  type="button"
                  onClick={() => setSubjectId(s.id)}
                  className={`rounded-full border px-3 py-1.5 text-xs ${
                    data.subject?.id === s.id ? 'border-indigo-400 text-indigo-200' : 'border-[#1e2330] text-slate-300'
                  }`}
                >
                  {s.name} · {s.untagged} mavzusiz · {s.topics} mavzu{s.pending ? ` · ${s.pending} tekshiruvda` : ''}
                </button>
              ))}
            </div>

            {!data.subject ? (
              <p className="text-sm text-slate-400">Fanni tanlang.</p>
            ) : data.topics.length === 0 ? (
              <p className="text-sm text-slate-400">
                {data.subject.name} fanida mavzular yo&apos;q. Avval tasdiqlangan mavzular ro&apos;yxatini qo&apos;shing
                (<code>intel_seed_topics</code>).
              </p>
            ) : (
              <>
                <p className="text-sm text-slate-400">
                  Taklif kutayotgan savollar: <span className="text-slate-200">{data.subject.remaining}</span>
                </p>
                {data.items.filter((i) => !skipped.includes(i.id)).length === 0 ? (
                  <p className="text-sm text-slate-400">Tekshiradigan taklif yo&apos;q.</p>
                ) : (
                  data.items
                    .filter((i) => !skipped.includes(i.id))
                    .map((item) => (
                      <SuggestionCard key={item.id} item={item} topics={data.topics} onDone={load}
                        onSkip={() => setSkipped((s) => [...s, item.id])} />
                    ))
                )}
              </>
            )}
          </>
        )}
      </div>
    </PanelShell>
  );
}
