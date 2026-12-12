'use client';

import { useCallback, useEffect, useState } from 'react';
import { toast } from 'sonner';
import { apiFetch } from '@/lib/api-client';
import AppShell from '@/components/AppShell';
import { Button } from '@/components/ui/button';
import SafeHtml from '@/components/SafeHtml';

type Base = { question_id: number; subject: string; body: string; options: string[]; correct: string };
type TopicItem = Base & { id: number; subject_id: number; suggested_topic_id: number };
type ExplItem = Base & { draft: string };
type Queue = {
  topic_items: TopicItem[];
  explanation_items: ExplItem[];
  topics: Record<string, { id: number; title: string }[]>;
  pending: { topics: number; explanations: number };
};

function QuestionView({ item }: { item: Base }) {
  return (
    <>
      <p className="text-xs text-[var(--text-muted)]">{item.subject} · savol #{item.question_id}</p>
      <SafeHtml className="mt-1 text-sm [&_p]:m-0" html={item.body} />
      {item.options.length > 0 && (
        <ul className="mt-2 space-y-0.5 text-xs">
          {item.options.map((o) => (
            <li key={o} className={o === item.correct ? 'font-semibold text-[var(--ps-green)]' : 'text-[var(--text-muted)]'}>
              {o === item.correct ? '✓ ' : '• '}{o}
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

export default function ReviewPage() {
  const [data, setData] = useState<Queue | null>(null);
  const [denied, setDenied] = useState(false);
  const [hidden, setHidden] = useState<string[]>([]);
  const [choice, setChoice] = useState<Record<number, number>>({});
  const [texts, setTexts] = useState<Record<number, string>>({});

  const load = useCallback(() => {
    apiFetch<Queue>('/api/review/')
      .then((d) => { setData(d); setDenied(false); })
      .catch(() => setDenied(true));
  }, []);
  useEffect(load, [load]);

  const send = async (path: string, body: object, key: string) => {
    try {
      await apiFetch(path, { method: 'POST', body: JSON.stringify(body) });
      setHidden((h) => [...h, key]);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Xatolik');
    }
  };
  const skip = (key: string) => setHidden((h) => [...h, key]);

  return (
    <div className="theme-pastel min-h-screen w-full">
      <AppShell />
      <main className="page-shell flex-1 space-y-5 p-4 pb-12 sm:p-6">
        <h1 className="ps-display text-[28px]">Tekshirish navbati</h1>
        <p className="rounded-xl bg-[var(--ps-orange)]/15 p-3 text-sm">
          Faqat ishonchingiz komil bo&apos;lsa tasdiqlang — tasdiqlangan ma&apos;lumot o&apos;quvchilarga boradi.
          Bilmasangiz <b>Bilmayman</b>ni bosing.
        </p>
        {denied && <p className="text-sm">Sizga tekshirish huquqi berilmagan.</p>}
        {data && (
          <>
            <p className="text-sm text-[var(--text-muted)]">
              Mavzu takliflari: {data.pending.topics} · AI izohlari: {data.pending.explanations}
            </p>
            {data.topic_items.filter((i) => !hidden.includes(`t${i.id}`)).map((item) => (
              <article key={`t${item.id}`} className="ps-card p-4">
                <QuestionView item={item} />
                <label className="mt-3 block text-xs font-semibold" htmlFor={`topic-${item.id}`}>Mavzu</label>
                <select id={`topic-${item.id}`} className="mt-1 w-full rounded-lg border p-2 text-sm"
                  value={choice[item.id] ?? item.suggested_topic_id}
                  onChange={(e) => setChoice((c) => ({ ...c, [item.id]: Number(e.target.value) }))}>
                  {(data.topics[item.subject_id] || []).map((t) => <option key={t.id} value={t.id}>{t.title}</option>)}
                </select>
                <div className="mt-3 flex gap-2">
                  <Button size="sm" onClick={() => send(`/api/review/topic/${item.id}/`,
                    { action: 'accept', topic_id: choice[item.id] ?? item.suggested_topic_id }, `t${item.id}`)}>Tasdiqlash</Button>
                  <Button size="sm" variant="outline" onClick={() => send(`/api/review/topic/${item.id}/`, { action: 'reject' }, `t${item.id}`)}>Rad etish</Button>
                  <Button size="sm" variant="ghost" onClick={() => skip(`t${item.id}`)}>Bilmayman</Button>
                </div>
              </article>
            ))}
            {data.explanation_items.filter((i) => !hidden.includes(`e${i.question_id}`)).map((item) => (
              <article key={`e${item.question_id}`} className="ps-card p-4">
                <QuestionView item={item} />
                <label className="mt-3 block text-xs font-semibold" htmlFor={`expl-${item.question_id}`}>AI izohi (tahrirlash mumkin)</label>
                <textarea id={`expl-${item.question_id}`} rows={3} className="mt-1 w-full rounded-lg border p-2 text-sm"
                  value={texts[item.question_id] ?? item.draft}
                  onChange={(e) => setTexts((t) => ({ ...t, [item.question_id]: e.target.value }))} />
                <div className="mt-3 flex gap-2">
                  <Button size="sm" onClick={() => send(`/api/review/explanation/${item.question_id}/`,
                    { action: 'approve', text: texts[item.question_id] ?? item.draft }, `e${item.question_id}`)}>Tasdiqlash</Button>
                  <Button size="sm" variant="outline" onClick={() => send(`/api/review/explanation/${item.question_id}/`, { action: 'reject' }, `e${item.question_id}`)}>Rad etish</Button>
                  <Button size="sm" variant="ghost" onClick={() => skip(`e${item.question_id}`)}>Bilmayman</Button>
                </div>
              </article>
            ))}
            <Button variant="outline" size="sm" onClick={() => { setHidden([]); load(); }}>Yangilash</Button>
          </>
        )}
      </main>
    </div>
  );
}
