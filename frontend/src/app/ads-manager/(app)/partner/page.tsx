'use client';

import { useCallback, useEffect, useState } from 'react';
import { ErrorNote, Metric, PageTitle, Panel, PanelHeader, SkeletonRows } from '@/components/ads/ui';
import { Button } from '@/components/ui/button';
import { apiFetch } from '@/lib/api-client';

type Program = {
  code: string; status: string; commission_percent: string; attribution_days: number; disclosure: string;
  signups: number; paying_students: number; link: string;
  commissions: Record<string, { count: number; amount: string }>;
};

const STATUS: Record<string, string> = { pending: 'Tasdiq kutilmoqda', approved: 'Faol', suspended: "To'xtatilgan" };
const som = (v?: string) => (v ? `${Number(v).toLocaleString('uz-UZ', { maximumFractionDigits: 2 })} so'm` : "0 so'm");

export default function PartnerPage() {
  const [data, setData] = useState<{ program: Program | null; enabled: boolean } | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState(false);

  const load = useCallback(() => {
    apiFetch<{ program: Program | null; enabled: boolean }>('/api/v1/partners/me/').then(setData).catch((e) => setError(e.message));
  }, []);
  useEffect(load, [load]);

  async function apply() {
    setBusy(true);
    setError('');
    try {
      await apiFetch('/api/v1/partners/me/', { method: 'POST', body: '{}' });
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Xatolik');
    } finally {
      setBusy(false);
    }
  }

  const p = data?.program;
  return (
    <>
      <PageTitle title="Hamkorlik" description="O'quvchilarni IlmIldizi'ga taklif qiling va ularning pullik xaridlaridan komissiya oling." />
      {error && <ErrorNote message={error} />}
      {!data ? <SkeletonRows rows={3} /> : !p ? (
        <Panel>
          <PanelHeader title="Hamkorlik dasturiga qo'shilish" />
          <div className="space-y-3 px-5 py-4 text-[14px] text-[var(--text-secondary)]">
            <p>Siz maxsus havola olasiz. Shu havola orqali ro&apos;yxatdan o&apos;tgan o&apos;quvchilarning pullik xaridlaridan admin tasdiqlagan foizda komissiya hisoblanadi.</p>
            <p>Komissiya borligi o&apos;quvchiga ro&apos;yxatdan o&apos;tish sahifasida ochiq aytiladi — o&apos;quvchi uchun narx o&apos;zgarmaydi.</p>
            {data.enabled ? (
              <Button onClick={apply} disabled={busy}>{busy ? 'Yuborilmoqda…' : 'Ariza yuborish'}</Button>
            ) : (
              <p className="text-[var(--text-muted)]">Hamkorlik dasturi hozircha yopiq.</p>
            )}
          </div>
        </Panel>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-4">
            <Metric label="Holat" value={STATUS[p.status] || p.status} />
            <Metric label="Komissiya" value={`${Number(p.commission_percent)}%`} hint={`${p.attribution_days} kun davomida`} />
            <Metric label="Ro'yxatdan o'tganlar" value={String(p.signups)} />
            <Metric label="To'lov qilganlar" value={String(p.paying_students)} />
          </div>
          <Panel>
            <PanelHeader title="Sizning havolangiz" description={p.status === 'approved' ? undefined : 'Havola admin tasdiqlagandan keyin ishlaydi.'} />
            <div className="space-y-3 px-5 py-4 text-[14px]">
              <div className="flex flex-wrap items-center gap-2">
                <code className="rounded bg-[var(--surface-hover)] px-2 py-1">{p.link}</code>
                <Button size="sm" variant="outline" onClick={() => {
                  navigator.clipboard.writeText(p.link).then(() => { setCopied(true); setTimeout(() => setCopied(false), 1500); });
                }}>{copied ? 'Nusxalandi' : 'Nusxa olish'}</Button>
              </div>
              <p className="text-[var(--text-muted)]">O&apos;quvchi ko&apos;radigan matn: {p.disclosure}</p>
            </div>
          </Panel>
          <Panel>
            <PanelHeader title="Komissiyalar" />
            <div className="grid gap-4 px-5 py-4 sm:grid-cols-3">
              <Metric label="Hisoblangan" value={som(p.commissions.pending?.amount)} hint={`${p.commissions.pending?.count || 0} ta`} />
              <Metric label="Tasdiqlangan" value={som(p.commissions.approved?.amount)} hint={`${p.commissions.approved?.count || 0} ta`} />
              <Metric label="To'langan" value={som(p.commissions.paid?.amount)} hint={`${p.commissions.paid?.count || 0} ta`} />
            </div>
          </Panel>
        </div>
      )}
    </>
  );
}
