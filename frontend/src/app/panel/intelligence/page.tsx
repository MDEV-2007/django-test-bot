'use client';

import { useEffect, useState } from 'react';
import { RefreshCw } from 'lucide-react';
import { toast } from 'sonner';
import { apiFetch } from '@/lib/api-client';
import PanelShell from '@/components/panel/PanelShell';
import PageHeader from '@/components/panel/PageHeader';
import { Button } from '@/components/ui/button';

type Stats = {
  twin: { learners: number; states: number; estimate_share: number | null; events_7d: Record<string, number> };
  recommendations: { action_type: string; shown: number; accepted: number; skipped: number;
    acceptance: number | null; ci: [number, number] }[];
  learning_gain: { topics: number; mean_delta: number | null };
  revision: { reviews_30d: number; correct_30d: number; by_box: { box_before: number; n: number; correct: number }[] };
  experiments: { key: string; status: string; started_at: string | null;
    arms: { arm: string; learners: number; reviews: number; correct_rate: number | null }[] }[];
  tagging: { subject: string; tagged: number; total: number; auto: number }[];
  models: { name: string; version: string; trained_at: string | null; metrics: Record<string, Record<string, number>> }[];
};

const pct = (v: number | null | undefined) => (v == null ? '—' : `${Math.round(v * 100)}%`);

function Box({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="rounded-2xl border border-[#1e2330] bg-[#11141c]/95 p-5">
      <h2 className="mb-3 text-sm font-semibold text-slate-200">{title}</h2>
      <div className="text-sm text-slate-300">{children}</div>
    </section>
  );
}

function Table({ head, rows }: { head: string[]; rows: (string | number)[][] }) {
  return (
    <table className="w-full text-left text-xs">
      <thead className="text-slate-500">
        <tr>{head.map((h) => <th key={h} className="py-1 pr-3 font-medium">{h}</th>)}</tr>
      </thead>
      <tbody>
        {rows.map((r, i) => (
          <tr key={i} className="border-t border-[#1e2330]">{r.map((c, j) => <td key={j} className="py-1 pr-3">{c}</td>)}</tr>
        ))}
      </tbody>
    </table>
  );
}

export default function IntelligencePanelPage() {
  const [data, setData] = useState<Stats | null>(null);
  const load = () => {
    apiFetch<Stats>('/api/panel/intelligence/stats/')
      .then(setData)
      .catch((e) => toast.error(e instanceof Error ? e.message : "Yuklab bo'lmadi"));
  };
  useEffect(load, []);

  return (
    <PanelShell>
      <div className="space-y-6">
        <PageHeader
          title="Learning Intelligence"
          description="Bilim modeli qamrovi, tavsiyalar, o'sish, takrorlash, tajribalar, mavzu biriktirish va modellar sifati. Raqamlar o'lchov — ta'sir isboti emas."
          actions={<Button variant="outline" size="sm" onClick={load}><RefreshCw className="mr-1.5 size-4" /> Yangilash</Button>}
        />
        {data === null ? (
          <p className="text-sm text-slate-400">Yuklanmoqda…</p>
        ) : (
          <div className="grid gap-4 lg:grid-cols-2">
            <Box title="Twin qamrovi">
              {data.twin.learners} o&apos;quvchi · {data.twin.states} mavzu holati · taxminiy: {pct(data.twin.estimate_share)}
              <p className="mt-1 text-xs text-slate-500">
                So&apos;nggi 7 kun dalillari: {Object.entries(data.twin.events_7d).map(([k, v]) => `${k} ${v}`).join(', ') || '—'}
              </p>
            </Box>
            <Box title="Bilim o'sishi (taxminiy)">
              {data.learning_gain.topics} ta o&apos;quvchi-mavzu (2+ javob) · o&apos;rtacha mastery o&apos;zgarishi:{' '}
              {data.learning_gain.mean_delta == null ? '—' : `${(data.learning_gain.mean_delta * 100).toFixed(1)} pp`}
            </Box>
            <Box title="Tavsiyalar (Next Best Action)">
              <Table head={['Tur', "Ko'rsatildi", 'Qabul', "O'tkazildi", 'Qabul ulushi (95% CI)']}
                rows={data.recommendations.map((r) => [r.action_type, r.shown, r.accepted, r.skipped,
                  `${pct(r.acceptance)} [${pct(r.ci[0])}–${pct(r.ci[1])}]`])} />
            </Box>
            <Box title="Takrorlash (30 kun)">
              {data.revision.reviews_30d} javob · to&apos;g&apos;ri {data.revision.reviews_30d
                ? pct(data.revision.correct_30d / data.revision.reviews_30d) : '—'}
              <Table head={['Quti', 'Javob', "To'g'ri"]}
                rows={data.revision.by_box.map((b) => [b.box_before, b.n, b.correct])} />
            </Box>
            <Box title="Tajribalar">
              {data.experiments.length === 0 ? 'Yo‘q' : data.experiments.map((e) => (
                <div key={e.key} className="mb-2">
                  <p className="font-medium">{e.key} · {e.status}</p>
                  <Table head={['Guruh', "O'quvchi", 'Takrorlash', "To'g'ri"]}
                    rows={e.arms.map((a) => [a.arm, a.learners, a.reviews, pct(a.correct_rate)])} />
                </div>
              ))}
            </Box>
            <Box title="Mavzu biriktirish">
              <Table head={['Fan', 'Mavzuli', 'Jami', 'Avto']}
                rows={data.tagging.map((t) => [t.subject, t.tagged, t.total, t.auto])} />
            </Box>
            <div className="lg:col-span-2">
              <Box title="Modellar sifati (vaqt bo'yicha test qismi)">
                {data.models.map((m) => (
                  <div key={m.name} className="mb-3">
                    <p className="font-medium">{m.name} · {m.version}</p>
                    <Table head={['Model', 'AUC', 'Log-loss', 'Brier', 'ECE']}
                      rows={Object.entries(m.metrics).map(([k, v]) => [k, v.auc ?? '—', v.log_loss ?? '—', v.brier ?? '—', v.ece ?? '—'])} />
                  </div>
                ))}
              </Box>
            </div>
          </div>
        )}
      </div>
    </PanelShell>
  );
}
