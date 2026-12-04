'use client';

import { useEffect, useState } from 'react';
import { RefreshCw } from 'lucide-react';
import { toast } from 'sonner';
import { apiFetch } from '@/lib/api-client';
import PageHeader from '@/components/panel/PageHeader';
import { Button } from '@/components/ui/button';

type Stats = {
  twin: {
    learners: number; states: number; estimate_share: number | null;
    events_7d: Record<string, number>; events_prev_7d: Record<string, number>;
    stale_learners_30d: number;
    monitor: { last_check: string | null; auc: number | null; log_loss: number | null; ece: number | null; n: number | null } | null;
  };
  recommendations: { action_type: string; shown: number; accepted: number; skipped: number;
    acceptance: number | null; ci: [number, number] }[];
  learning_gain: { topics: number; mean_delta: number | null };
  revision: { reviews_30d: number; correct_30d: number; by_box: { box_before: number; n: number; correct: number }[] };
  experiments: { key: string; status: string; started_at: string | null;
    arms: { arm: string; learners: number; reviews: number; correct_rate: number | null;
      significance?: { z: number; p: number; h: number; needed_per_arm: number | null; powered: boolean } }[] }[];
  tagging: { subject: string; tagged: number; total: number; auto: number }[];
  models: { name: string; version: string; trained_at: string | null; metrics: Record<string, Record<string, number>> }[];
  item_quality: {
    trained_at: string | null; items_analyzed: number; responses: number;
    misfit_count: number; misfit_items: { item_id: number; outfit: number }[];
    low_discrimination_count: number; low_discrimination_items: { item_id: number; p_value: number; n: number; issue: string }[];
    difficulty_range: { min: number; max: number; mean: number } | null;
  } | null;
  calibration: { last_calibrated: string | null; age_days: number | null; stale: boolean; version: string } | null;
  item_exposure: { total_7d: number; unique_items_7d: number };
  rec_effectiveness: { action_type: string; accepted_with_outcome: number; mean_delta: number | null; positive_rate: number | null }[];
  risk_model: {
    trained_at: string | null; auc: number | null; avg_cv_auc: number | null;
    n: number | null; positives: number | null;
  } | null;
  segments: {
    trained_at: string | null; k: number | null; silhouette: number | null;
    segments: { segment_id: number; label: string; size: number; centroid_features: Record<string, number> }[];
  } | null;
  evidence_gates: Record<string, { ready: boolean; [key: string]: unknown }>;
};

const pct = (v: number | null | undefined) => (v == null ? '—' : `${Math.round(v * 100)}%`);

// Uzbek strings with apostrophe (U+2019) extracted to avoid Turbopack JSX parser issues
const UZ = {
  yoq: 'Yo’q',
  oqvchi: 'O’quvchi',
  togri: 'To’g’ri',
  korsatildi: 'Ko’rsatildi',
  otkazildi: 'O’tkazildi',
  ortacha: 'O’rtacha mastery delta',
};

function Box({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="rounded-xl border border-border bg-card p-5">
      <h2 className="mb-3 text-sm font-semibold text-foreground">{title}</h2>
      <div className="text-sm text-foreground/85">{children}</div>
    </section>
  );
}

function formatSig(a: Stats['experiments'][number]['arms'][number]): string {
  if (!a.significance) return '—';
  const s = a.significance;
  const power = s.powered ? '✓ powered' : 'need ' + s.needed_per_arm + '/arm';
  return 'p=' + s.p + ' h=' + s.h + ' ' + power;
}

function ExperimentCard({ e }: { e: Stats['experiments'][number] }) {
  return (
    <div className="mb-2">
      <p className="font-medium">{e.key} &middot; {e.status}</p>
      <Table
        head={["Guruh", UZ.oqvchi, "Takrorlash", UZ.togri, "Statistika"]}
        rows={e.arms.map((a) => [a.arm, a.learners, a.reviews, pct(a.correct_rate), formatSig(a)])}
      />
    </div>
  );
}

function Table({ head, rows }: { head: string[]; rows: (string | number)[][] }) {
  return (
    <table className="w-full text-left text-xs">
      <thead className="text-muted-foreground/75">
        <tr>{head.map((h) => <th key={h} className="py-1 pr-3 font-medium">{h}</th>)}</tr>
      </thead>
      <tbody>
        {rows.map((r, i) => (
          <tr key={i} className="border-t border-border">{r.map((c, j) => <td key={j} className="py-1 pr-3">{c}</td>)}</tr>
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
      .catch((e) => toast.error(e instanceof Error ? e.message : "Yuklab bolmadi"));
  };
  useEffect(load, []);

  return (
    <>
      <div className="space-y-6">
        <PageHeader
          title="Learning Intelligence"
          description="Bilim modeli qamrovi, tavsiyalar, o&apos;sish, takrorlash, tajribalar, mavzu biriktirish va modellar sifati. Raqamlar o&apos;lchov — ta&apos;sir isboti emas."
          actions={<Button variant="outline" size="sm" onClick={load}><RefreshCw className="mr-1.5 size-4" /> Yangilash</Button>}
        />
        {data === null ? (
          <p className="text-sm text-muted-foreground">Yuklanmoqda…</p>
        ) : (
          <div className="grid gap-4 lg:grid-cols-2">
            <Box title="Twin qamrovi va salomatligi">
              {data.twin.learners} o&apos;quvchi · {data.twin.states} mavzu holati · taxminiy: {pct(data.twin.estimate_share)}
              {data.twin.stale_learners_30d > 0 && (
                <p className="mt-1 text-amber-600 text-xs">⚠ {data.twin.stale_learners_30d} o&apos;quvchi 30+ kun faoliyatsiz</p>
              )}
              <p className="mt-1 text-xs text-muted-foreground/75">
                7 kun dalillari: {Object.entries(data.twin.events_7d).map(([k, v]) => `${k} ${v}`).join(', ') || '—'}
              </p>
              {Object.keys(data.twin.events_prev_7d).length > 0 && (
                <p className="text-xs text-muted-foreground/75">
                  Oldingi 7 kun: {Object.entries(data.twin.events_prev_7d).map(([k, v]) => `${k} ${v}`).join(', ')}
                  {' '}({(() => {
                    const curr = Object.values(data.twin.events_7d).reduce((a, b) => a + b, 0);
                    const prev = Object.values(data.twin.events_prev_7d).reduce((a, b) => a + b, 0);
                    if (!prev) return 'yangi';
                    const change = Math.round((curr / prev - 1) * 100);
                    return change >= 0 ? `+${change}%` : `${change}%`;
                  })()})
                </p>
              )}
              {data.twin.monitor && (
                <div className="mt-2 rounded-lg bg-muted/50 p-2 text-xs">
                  <span className="font-medium">Monitor:</span>{' '}
                  AUC {data.twin.monitor.auc ?? '—'} · Log-loss {data.twin.monitor.log_loss ?? '—'} · ECE {data.twin.monitor.ece ?? '—'}
                  <span className="text-muted-foreground/75"> · {data.twin.monitor.n} event · {data.twin.monitor.last_check
                    ? new Date(data.twin.monitor.last_check).toLocaleDateString('uz') : '—'}</span>
                </div>
              )}
            </Box>
            <Box title="Bilim o&apos;sishi (taxminiy)">
              {data.learning_gain.topics} ta o&apos;quvchi-mavzu (2+ javob) · o&apos;rtacha mastery o&apos;zgarishi:{' '}
              {data.learning_gain.mean_delta == null ? '—' : `${(data.learning_gain.mean_delta * 100).toFixed(1)} pp`}
            </Box>
            <Box title="Tavsiyalar (Next Best Action)">
              <Table head={["Tur", UZ.korsatildi, "Qabul", UZ.otkazildi, "Qabul ulushi (95% CI)"]}
                rows={data.recommendations.map((r) => [r.action_type, r.shown, r.accepted, r.skipped,
                  `${pct(r.acceptance)} [${pct(r.ci[0])}–${pct(r.ci[1])}]`])} />
            </Box>
            <Box title="Takrorlash (30 kun)">
              {data.revision.reviews_30d} javob · to&apos;g&apos;ri {data.revision.reviews_30d
                ? pct(data.revision.correct_30d / data.revision.reviews_30d) : '—'}
              <Table head={["Quti", "Javob", UZ.togri]}
                rows={data.revision.by_box.map((b) => [b.box_before, b.n, b.correct])} />
            </Box>
            <Box title="Tajribalar">
              {data.experiments.length === 0
                ? UZ.yoq
                : data.experiments.map((e) => <ExperimentCard key={e.key} e={e} />)}
            </Box>
            <Box title="Mavzu biriktirish">
              <Table head={['Fan', 'Mavzuli', 'Jami', 'Avto']}
                rows={data.tagging.map((t) => [t.subject, t.tagged, t.total, t.auto])} />
            </Box>
            {data.calibration && (
              <Box title="Kalibrlash holati">
                <div className="flex items-center gap-2">
                  <span className={`inline-block size-2.5 rounded-full ${data.calibration.stale ? 'bg-amber-500' : 'bg-emerald-500'}`} />
                  <span>{data.calibration.stale ? 'Eskirgan' : 'Yangi'}</span>
                  <span className="text-muted-foreground/75">· versiya {data.calibration.version}</span>
                </div>
                <p className="mt-1 text-xs text-muted-foreground/75">
                  Oxirgi kalibrlash: {data.calibration.last_calibrated
                    ? new Date(data.calibration.last_calibrated).toLocaleDateString('uz')
                    : '—'}
                  {data.calibration.age_days != null && ` (${data.calibration.age_days} kun oldin)`}
                </p>
              </Box>
            )}
            {data.item_quality && (
              <Box title={`Savol sifati (${data.item_quality.items_analyzed} savol)`}>
                <div className="flex gap-4">
                  <div>
                    <span className="text-lg font-semibold">{data.item_quality.misfit_count}</span>
                    <span className="ml-1 text-muted-foreground/75">misfit (outfit &gt; 1.3)</span>
                  </div>
                  <div>
                    <span className="text-lg font-semibold">{data.item_quality.low_discrimination_count}</span>
                    <span className="ml-1 text-muted-foreground/75">past diskriminatsiya</span>
                  </div>
                </div>
                {data.item_quality.difficulty_range && (
                  <p className="mt-1 text-xs text-muted-foreground/75">
                    Qiyinlik diapazoni: {data.item_quality.difficulty_range.min} … {data.item_quality.difficulty_range.max}
                    {' '}(o&apos;rtacha {data.item_quality.difficulty_range.mean})
                  </p>
                )}
                {data.item_quality.misfit_items.length > 0 && (
                  <Table head={['Savol ID', 'Outfit']}
                    rows={data.item_quality.misfit_items.map((m) => [m.item_id, m.outfit])} />
                )}
                {data.item_quality.low_discrimination_items.length > 0 && (
                  <div className="mt-2">
                    <Table head={['Savol ID', 'p-value', 'n', 'Muammo']}
                      rows={data.item_quality.low_discrimination_items.map((d) => [d.item_id, d.p_value, d.n, d.issue === 'too_easy' ? 'Juda oson' : 'Juda qiyin'])} />
                  </div>
                )}
              </Box>
            )}
            {data.rec_effectiveness.length > 0 && (
              <Box title="Tavsiya samaradorligi">
                <Table head={["Tur", "Qabul + natija", UZ.ortacha, "Ijobiy ulush"]}
                  rows={data.rec_effectiveness.map((r) => [
                    r.action_type, r.accepted_with_outcome,
                    r.mean_delta != null ? `${(r.mean_delta * 100).toFixed(1)} pp` : '—',
                    pct(r.positive_rate),
                  ])} />
              </Box>
            )}
            <Box title="Savol ekspozitsiyasi (7 kun)">
              <div className="flex gap-4">
                <div>
                  <span className="text-lg font-semibold">{data.item_exposure.total_7d}</span>
                  <span className="ml-1 text-muted-foreground/75">jami ko&apos;rsatildi</span>
                </div>
                <div>
                  <span className="text-lg font-semibold">{data.item_exposure.unique_items_7d}</span>
                  <span className="ml-1 text-muted-foreground/75">noyob savol</span>
                </div>
              </div>
            </Box>
            {data.risk_model && (
              <Box title="Dropout risk modeli (Phase 4)">
                <div className="flex gap-4">
                  <div>
                    <span className="text-lg font-semibold">{data.risk_model.auc ?? '—'}</span>
                    <span className="ml-1 text-muted-foreground/75">AUC</span>
                  </div>
                  <div>
                    <span className="text-lg font-semibold">{data.risk_model.avg_cv_auc ?? '—'}</span>
                    <span className="ml-1 text-muted-foreground/75">CV AUC</span>
                  </div>
                  <div>
                    <span className="text-lg font-semibold">{data.risk_model.n ?? '—'}</span>
                    <span className="ml-1 text-muted-foreground/75">namuna</span>
                  </div>
                </div>
                <p className="mt-1 text-xs text-muted-foreground/75">
                  {data.risk_model.positives ?? 0} ta disengaged · O&apos;qitilgan:{' '}
                  {data.risk_model.trained_at ? new Date(data.risk_model.trained_at).toLocaleDateString('uz') : '—'}
                </p>
              </Box>
            )}
            {data.segments && (
              <Box title={`O’quvchi segmentlari (k=${data.segments.k})`}>
                <p className="mb-2 text-xs text-muted-foreground/75">
                  Silhouette: {data.segments.silhouette} · O&apos;qitilgan:{' '}
                  {data.segments.trained_at ? new Date(data.segments.trained_at).toLocaleDateString('uz') : '—'}
                </p>
                <Table head={['Segment', 'Hajm', 'Faollik (30k)', 'Mastery', 'Gap']}
                  rows={data.segments.segments.map((s) => [
                    s.label, s.size,
                    s.centroid_features.days_active_30?.toFixed(1) ?? '—',
                    s.centroid_features.mastery_avg?.toFixed(3) ?? '—',
                    s.centroid_features.gap_days?.toFixed(1) ?? '—',
                  ])} />
              </Box>
            )}
            {data.evidence_gates && (
              <Box title="Ilg’or modellar (Phase 5 evidence gates)">
                {Object.entries(data.evidence_gates).map(([name, gate]) => (
                  <div key={name} className="mb-2 flex items-center gap-2">
                    <span className={`inline-block size-2.5 rounded-full ${gate.ready ? 'bg-emerald-500' : 'bg-amber-500'}`} />
                    <span className="font-medium uppercase">{name}</span>
                    <span className="text-muted-foreground/75">
                      {gate.ready ? 'tayyor' : 'tayyor emas'}
                      {name === 'dkt' && ` · ${(gate as Record<string, unknown>).observations ?? 0} / ${(gate as Record<string, unknown>).threshold ?? '100K'} kuzatuv`}
                      {name === '3pl' && ` · ${(gate as Record<string, unknown>).items_with_500_responses ?? 0} savol (500+ javob)`}
                      {name === 'cdm' && ` · Q-matritsa: ${(gate as Record<string, unknown>).has_qmatrix ? 'bor' : UZ.yoq}`}
                    </span>
                  </div>
                ))}
              </Box>
            )}
            <div className="lg:col-span-2">
              <Box title="Modellar sifati (vaqt bo’yicha test qismi)">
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
    </>
  );
}
