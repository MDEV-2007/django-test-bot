'use client';

import { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'next/navigation';
import { toast } from 'sonner';
import { apiFetch } from '@/lib/api-client';
import PageHeader from '@/components/panel/PageHeader';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';

/* Super Admin: monetizatsiya amallari (bizness.md 13.2). Har bir amal backend servisi orqali
   audit logga yoziladi; bu sahifa hech qanday summani o'zi hisoblamaydi — faqat API'dan. */

type Tab = 'deposits' | 'fraud' | 'partners' | 'events';

type Deposit = { id: number; center: { id: number; name: string }; amount: string; status: string; screenshot: string | null; created_at: string; admin_note: string };
type Program = { id: number; center: string; code: string; status: string; commission_percent: string; signups: number; paying_students: number };
type Commission = { id: number; center: string; payment_id: number; base_amount: string; percent: string; amount: string; status: string; created_at: string };
type EventRow = {
  id: number; test_id: number; title: string; event_type: string; status: string; scheduled_at: string | null;
  organizer: { id: number; name: string } | null; share_percent: string; share_approved: boolean;
  sponsor: { id: number; name: string } | null; sponsorship_amount: string;
  settlement: { status: string; organizer_amount: string; platform_amount: string } | null;
};
type Report = Record<string, string | number | null> & {
  refunds: { id: number; registration_id: string; amount: string; status: string }[];
  expenses: { id: number; kind: string; amount: string; note: string }[];
};
type Option = { id: number; name: string };

type Action = {
  title: string; description?: string; field?: { key: string; label: string; required?: boolean; type?: string };
  extra?: { key: string; label: string; type?: string; options?: { value: string; label: string }[] };
  run: (values: Record<string, string>) => Promise<unknown>;
};

const som = (v: string | number | null | undefined) =>
  v === null || v === undefined || v === '' ? 'N/A' : `${Number(v).toLocaleString('uz-UZ', { maximumFractionDigits: 2 })} so'm`;
const fmt = (iso: string | null) => (iso ? new Date(iso).toLocaleString('uz-UZ', { dateStyle: 'short', timeStyle: 'short' }) : '—');
const post = (url: string, body: Record<string, unknown> = {}) => apiFetch(url, { method: 'POST', body: JSON.stringify(body) });

const EVENT_TYPES = [
  { value: 'standard', label: 'Standard' }, { value: 'republic', label: 'Respublika' }, { value: 'special', label: 'Special' },
  { value: 'sponsored', label: 'Sponsored' }, { value: 'invite_only', label: 'Invite-only' },
];
const EXPENSE_KINDS = [
  { value: 'payment_fee', label: "To'lov komissiyasi" }, { value: 'marketing', label: 'Marketing' }, { value: 'support', label: 'Support' },
  { value: 'content', label: 'Test tayyorlash' }, { value: 'tax', label: 'Soliq' }, { value: 'other', label: 'Boshqa' },
];

function Section({ title, children, actions }: { title: string; children: React.ReactNode; actions?: React.ReactNode }) {
  return (
    <section className="mb-6 rounded-2xl border border-white/10 bg-white/[0.03]">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 p-4">
        <h2 className="text-[15px] font-semibold">{title}</h2>
        {actions}
      </div>
      {children}
    </section>
  );
}

const Empty = ({ text }: { text: string }) => <p className="p-4 text-sm text-slate-400">{text}</p>;

type FormField = { key: string; label: string; type?: string; options?: { value: string; label: string }[]; required?: boolean };

function InlineForm({ fields, submitLabel, onSubmit }: {
  fields: FormField[]; submitLabel: string; onSubmit: (v: Record<string, string>) => Promise<unknown>;
}) {
  const [v, setV] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const ready = fields.every((f) => !f.required || (v[f.key] || '').trim());
  return (
    <form className="flex flex-wrap items-end gap-2 p-4" onSubmit={async (e) => {
      e.preventDefault();
      setBusy(true);
      try { await onSubmit(v); setV({}); toast.success('Saqlandi'); }
      catch (err) { toast.error(err instanceof Error ? err.message : 'Saqlanmadi'); }
      finally { setBusy(false); }
    }}>
      {fields.map((f) => (
        <label key={f.key} className="space-y-1 text-xs">
          <span className="text-slate-400">{f.label}{f.required ? ' *' : ''}</span>
          {f.options ? (
            <select className="block w-36 rounded-md border border-white/10 bg-transparent p-2 text-sm" value={v[f.key] ?? ''}
              onChange={(e) => setV((x) => ({ ...x, [f.key]: e.target.value }))}>
              <option value="">—</option>
              {f.options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
            </select>
          ) : (
            <input className="block w-40 rounded-md border border-white/10 bg-transparent p-2 text-sm" type={f.type || 'text'}
              value={v[f.key] ?? ''} onChange={(e) => setV((x) => ({ ...x, [f.key]: e.target.value }))} />
          )}
        </label>
      ))}
      <Button size="sm" type="submit" disabled={busy || !ready}>{busy ? '…' : submitLabel}</Button>
    </form>
  );
}

export default function PanelMonetizationPage() {
  const [tab, setTab] = useState<Tab>('deposits');
  // Menyudagi `?tab=` havolalari to'g'ri tabni ochadi — sahifa ochiq turganda ham.
  const tabParam = useSearchParams().get('tab');
  useEffect(() => {
    if (tabParam === 'deposits' || tabParam === 'fraud' || tabParam === 'partners' || tabParam === 'events') setTab(tabParam);
  }, [tabParam]);
  const [action, setAction] = useState<Action | null>(null);
  const [values, setValues] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [reloadKey, setReloadKey] = useState(0);

  const open = (a: Action) => { setValues({}); setAction(a); };
  const confirm = async () => {
    if (!action) return;
    if (action.field?.required && !(values[action.field.key] || '').trim()) {
      toast.error(`${action.field.label} majburiy`);
      return;
    }
    setBusy(true);
    try {
      await action.run(values);
      toast.success('Bajarildi');
      setAction(null);
      setReloadKey((k) => k + 1);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Bajarilmadi');
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <PageHeader title="Monetizatsiya" description="Reklama depozitlari, hamkor komissiyalari va Mock tadbirlar moliyasi." />
      <div className="mb-6 flex flex-wrap gap-1">
        {([['deposits', 'Ads depozitlar'], ['fraud', "Ads fraud & e'tirozlar"], ['partners', 'Hamkorlar'], ['events', 'Mock tadbirlar']] as [Tab, string][]).map(([k, l]) => (
          <button key={k} onClick={() => setTab(k)}
            className={`rounded-md px-3 py-1.5 text-sm font-medium ${tab === k ? 'bg-emerald-500/20 text-emerald-300' : 'text-slate-400 hover:bg-white/5'}`}>
            {l}
          </button>
        ))}
      </div>

      {tab === 'deposits' && <DepositsTab open={open} reloadKey={reloadKey} />}
      {tab === 'fraud' && <FraudTab open={open} reloadKey={reloadKey} />}
      {tab === 'partners' && <PartnersTab open={open} reloadKey={reloadKey} />}
      {tab === 'events' && <EventsTab open={open} reloadKey={reloadKey} />}

      <Dialog open={!!action} onOpenChange={(o) => !o && setAction(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{action?.title}</DialogTitle>
            {action?.description && <DialogDescription>{action.description}</DialogDescription>}
          </DialogHeader>
          {action?.extra && (
            <label className="block space-y-1 text-sm">
              <span className="text-slate-400">{action.extra.label}</span>
              {action.extra.options ? (
                <select className="w-full rounded-md border border-white/10 bg-transparent p-2"
                  value={values[action.extra.key] ?? ''} onChange={(e) => setValues((v) => ({ ...v, [action.extra!.key]: e.target.value }))}>
                  <option value="">—</option>
                  {action.extra.options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                </select>
              ) : (
                <input className="w-full rounded-md border border-white/10 bg-transparent p-2" type={action.extra.type || 'text'}
                  value={values[action.extra.key] ?? ''} onChange={(e) => setValues((v) => ({ ...v, [action.extra!.key]: e.target.value }))} />
              )}
            </label>
          )}
          {action?.field && (
            <label className="block space-y-1 text-sm">
              <span className="text-slate-400">{action.field.label}{action.field.required ? ' *' : ''}</span>
              <input className="w-full rounded-md border border-white/10 bg-transparent p-2" type={action.field.type || 'text'}
                value={values[action.field.key] ?? ''} onChange={(e) => setValues((v) => ({ ...v, [action.field!.key]: e.target.value }))} />
            </label>
          )}
          <DialogFooter>
            <Button variant="outline" onClick={() => setAction(null)}>Bekor</Button>
            <Button onClick={confirm} disabled={busy}>{busy ? '…' : 'Tasdiqlash'}</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}

type TabProps = { open: (a: Action) => void; reloadKey: number };

function useLoad<T>(url: string, reloadKey: number) {
  const [data, setData] = useState<T | null>(null);
  const load = useCallback(() => {
    apiFetch<T>(url).then(setData).catch((e) => toast.error(e instanceof Error ? e.message : 'Yuklanmadi'));
  }, [url]);
  useEffect(() => { load(); }, [load, reloadKey]);
  return data;
}

type Pricing = { id: number; billing_model: string; price: string; min_campaign_budget: string; region: string; note: string; is_active: boolean; valid_from: string; campaigns: number };

function PricingSection({ open, reloadKey }: TabProps) {
  const [k, setK] = useState(0);
  const data = useLoad<{ pricing: Pricing[] }>('/api/v1/ads-admin/pricing/', reloadKey + k);
  return (
    <Section title="Reklama narxlari (versiyalar)">
      <p className="px-4 pt-3 text-xs text-slate-400">
        Yangi narx — yangi versiya; eskisi tahrirlanmaydi. Yuborilgan kampaniyalar o&apos;z narxida qoladi.
        Pullik billing ishlashi uchun Funksiyalar sahifasida ads_cpm/cpc/cpl bayrog&apos;ini ham yoqing.
      </p>
      <InlineForm submitLabel="Narx qo'shish" fields={[
        { key: 'billing_model', label: 'Model', required: true, options: [{ value: 'cpm', label: 'CPM (1000 ko\'rsatish)' }, { value: 'cpc', label: 'CPC (bosish)' }, { value: 'cpl', label: 'CPL (lid)' }] },
        { key: 'price', label: "Narx (so'm)", type: 'number', required: true },
        { key: 'min_campaign_budget', label: "Minimal budjet (so'm)", type: 'number' },
        { key: 'region', label: "Hudud (bo'sh = hammasi)" },
        { key: 'note', label: 'Izoh' },
      ]} onSubmit={async (v) => { await post('/api/v1/ads-admin/pricing/', v); setK((x) => x + 1); }} />
      {!data ? <Empty text="Yuklanmoqda…" /> : data.pricing.length === 0 ? <Empty text="Narx kiritilmagan." /> : (
        <div className="divide-y divide-white/10">
          {data.pricing.map((p) => (
            <div key={p.id} className="flex flex-wrap items-center gap-3 p-4 text-sm">
              <div className="min-w-0 flex-1">
                <span className="font-semibold">{p.billing_model.toUpperCase()} — {som(p.price)}</span>
                <span className="text-slate-400"> · min {som(p.min_campaign_budget)} · {p.region || 'barcha hududlar'} · {fmt(p.valid_from)} · {p.campaigns} kampaniya{p.note && ` · ${p.note}`}</span>
              </div>
              {p.is_active ? (
                <Button size="sm" variant="outline" onClick={() => open({
                  title: 'Narxni o\'chirish', description: "Yangi kampaniyalar bu narxni ololmaydi; mavjudlari o'z narxida qoladi.",
                  run: () => post(`/api/v1/ads-admin/pricing/${p.id}/deactivate/`),
                })}>O&apos;chirish</Button>
              ) : <Badge variant="outline">o&apos;chiq</Badge>}
            </div>
          ))}
        </div>
      )}
    </Section>
  );
}

function DepositsTab({ open, reloadKey }: TabProps) {
  const [status, setStatus] = useState('pending');
  const data = useLoad<{ deposits: Deposit[] }>(`/api/v1/ads-admin/deposits/?status=${status}`, reloadKey);
  return (
    <>
    <PricingSection open={open} reloadKey={reloadKey} />
    <Section title="Reklama hamyonini to'ldirish so'rovlari" actions={
      <div className="flex gap-1">
        {['pending', 'approved', 'rejected'].map((s) => (
          <button key={s} onClick={() => setStatus(s)}
            className={`rounded-md px-2.5 py-1 text-xs ${status === s ? 'bg-emerald-500/20 text-emerald-300' : 'text-slate-400'}`}>{s}</button>
        ))}
      </div>
    }>
      {!data ? <Empty text="Yuklanmoqda…" /> : data.deposits.length === 0 ? <Empty text="So'rov yo'q." /> : (
        <div className="divide-y divide-white/10">
          {data.deposits.map((d) => (
            <div key={d.id} className="flex flex-wrap items-center gap-4 p-4 text-sm">
              <div className="min-w-0 flex-1">
                <div className="font-semibold">{d.center.name} — {som(d.amount)}</div>
                <div className="text-slate-400">#{d.id} · {fmt(d.created_at)} {d.admin_note && `· ${d.admin_note}`}</div>
              </div>
              {d.screenshot && <a className="text-emerald-300 underline" href={d.screenshot} target="_blank" rel="noreferrer noopener">Chek</a>}
              {d.status === 'pending' && (
                <div className="flex gap-2">
                  <Button size="sm" onClick={() => open({
                    title: `${som(d.amount)} ni tasdiqlash`, description: 'Kartaga pul tushganini tekshirganingizdan keyin tasdiqlang. Balans darhol oshadi.',
                    field: { key: 'note', label: 'Izoh' }, run: (v) => post(`/api/v1/ads-admin/deposits/${d.id}/approve/`, { note: v.note || '' }),
                  })}>Tasdiqlash</Button>
                  <Button size="sm" variant="destructive" onClick={() => open({
                    title: 'Rad etish', field: { key: 'note', label: 'Sabab (advertiserga ko\'rinadi)', required: true },
                    run: (v) => post(`/api/v1/ads-admin/deposits/${d.id}/reject/`, { note: v.note }),
                  })}>Rad etish</Button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </Section>
    </>
  );
}

type FraudRow = {
  campaign_id: number; title: string; impressions: number; clicks: number; ctr: number | null;
  invalid_clicks: number; invalid_click_share: number | null; refunds: number; flags: string[];
};
type Dispute = { id: number; center: string; campaign: string; lead_id: number; lead_status: string; reason: string; status: string; admin_note: string; created_at: string };
const FLAG_LABEL: Record<string, string> = { high_ctr: 'CTR juda yuqori', clicks_without_impression: "Ko'rsatilmagan bosishlar" };

function FraudTab({ open, reloadKey }: TabProps) {
  const [days, setDays] = useState(7);
  const fraud = useLoad<{ window_days: number; thresholds: { ctr: number; invalid_click_share: number }; campaigns: FraudRow[]; open_disputes: number }>(
    `/api/v1/ads-admin/fraud/?days=${days}`, reloadKey);
  const [status, setStatus] = useState('open');
  const disputes = useLoad<{ disputes: Dispute[] }>(`/api/v1/ads-admin/disputes/?status=${status}`, reloadKey);
  return (
    <>
      <Section title="Lid e'tirozlari" actions={
        <div className="flex gap-1">
          {['open', 'accepted', 'rejected'].map((s) => (
            <button key={s} onClick={() => setStatus(s)}
              className={`rounded-md px-2.5 py-1 text-xs ${status === s ? 'bg-emerald-500/20 text-emerald-300' : 'text-slate-400'}`}>{s}</button>
          ))}
        </div>
      }>
        {!disputes ? <Empty text="Yuklanmoqda…" /> : disputes.disputes.length === 0 ? <Empty text="E'tiroz yo'q." /> : (
          <div className="divide-y divide-white/10">
            {disputes.disputes.map((d) => (
              <div key={d.id} className="flex flex-wrap items-center gap-4 p-4 text-sm">
                <div className="min-w-0 flex-1">
                  <div className="font-semibold">{d.center} · {d.campaign} · lid #{d.lead_id}</div>
                  <div className="text-slate-300">{d.reason}</div>
                  <div className="text-slate-500">{fmt(d.created_at)}{d.admin_note && ` · ${d.admin_note}`}</div>
                </div>
                {d.status === 'open' && (
                  <div className="flex gap-2">
                    <Button size="sm" onClick={() => open({
                      title: "E'tirozni qabul qilish", description: "Lid uchun yechilgan pul advertiser hamyoniga qaytariladi, lid INVALID bo'ladi.",
                      field: { key: 'note', label: 'Izoh' },
                      run: (v) => post(`/api/v1/ads-admin/disputes/${d.id}/accept/`, { note: v.note || '' }),
                    })}>Qabul (pulni qaytarish)</Button>
                    <Button size="sm" variant="destructive" onClick={() => open({
                      title: 'Rad etish', field: { key: 'note', label: "Sabab (advertiserga ko'rinadi)", required: true },
                      run: (v) => post(`/api/v1/ads-admin/disputes/${d.id}/reject/`, { note: v.note }),
                    })}>Rad etish</Button>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </Section>
      <Section title="Shubhali kampaniyalar" actions={
        <div className="flex gap-1">
          {[7, 30].map((n) => (
            <button key={n} onClick={() => setDays(n)}
              className={`rounded-md px-2.5 py-1 text-xs ${days === n ? 'bg-emerald-500/20 text-emerald-300' : 'text-slate-400'}`}>{n} kun</button>
          ))}
        </div>
      }>
        {!fraud ? <Empty text="Yuklanmoqda…" /> : fraud.campaigns.length === 0 ? <Empty text="Bu davrda reklama hodisasi yo'q." /> : (
          <div className="overflow-x-auto p-4">
            <p className="mb-3 text-xs text-slate-400">
              Belgi: CTR &gt; {fraud.thresholds.ctr}% yoki ko&apos;rsatilmagan reklamaga bosishlar &gt; {fraud.thresholds.invalid_click_share}%.
              Ko&apos;rsatilmagan bosishlar va markaz egasining o&apos;z trafigi uchun pul yechilmaydi.
            </p>
            <table className="w-full text-sm">
              <thead className="text-left text-slate-400">
                <tr><th className="py-2">Kampaniya</th><th>Ko&apos;rsatish</th><th>Bosish</th><th>CTR</th><th>Ko&apos;rsatilmagan bosish</th><th>Refund</th><th>Signal</th></tr>
              </thead>
              <tbody>
                {fraud.campaigns.map((r) => (
                  <tr key={r.campaign_id} className="border-t border-white/10">
                    <td className="py-2">{r.title || `#${r.campaign_id}`}</td>
                    <td>{r.impressions}</td><td>{r.clicks}</td><td>{r.ctr ?? 'N/A'}{r.ctr !== null ? '%' : ''}</td>
                    <td>{r.invalid_clicks}{r.invalid_click_share !== null ? ` (${r.invalid_click_share}%)` : ''}</td>
                    <td>{r.refunds}</td>
                    <td>{r.flags.length ? r.flags.map((f) => <Badge key={f} variant="destructive" className="mr-1">{FLAG_LABEL[f] || f}</Badge>) : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Section>
    </>
  );
}

function PartnersTab({ open, reloadKey }: TabProps) {
  const programs = useLoad<{ programs: Program[] }>('/api/v1/partners/admin/programs/', reloadKey);
  const [status, setStatus] = useState('pending');
  const commissions = useLoad<{ commissions: Commission[] }>(`/api/v1/partners/admin/commissions/?status=${status}`, reloadKey);
  return (
    <>
      <Section title="Hamkorlik dasturlari">
        {!programs ? <Empty text="Yuklanmoqda…" /> : programs.programs.length === 0 ? <Empty text="Ariza yo'q." /> : (
          <div className="divide-y divide-white/10">
            {programs.programs.map((p) => (
              <div key={p.id} className="flex flex-wrap items-center gap-4 p-4 text-sm">
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2 font-semibold">{p.center} <Badge variant="outline">{p.status}</Badge></div>
                  <div className="text-slate-400">{p.code} · komissiya {p.commission_percent}% · {p.signups} ro&apos;yxat · {p.paying_students} to&apos;lovchi</div>
                </div>
                <Button size="sm" onClick={() => open({
                  title: `${p.center}: komissiyani tasdiqlash`, description: "Foiz o'quvchiga ro'yxatdan o'tishda ochiq ko'rsatiladi.",
                  field: { key: 'percent', label: 'Komissiya % (0–50)', required: true, type: 'number' },
                  run: (v) => post(`/api/v1/partners/admin/programs/${p.id}/approve/`, { commission_percent: v.percent }),
                })}>{p.status === 'approved' ? "Foizni o'zgartirish" : 'Tasdiqlash'}</Button>
                {p.status === 'approved' && (
                  <Button size="sm" variant="destructive" onClick={() => open({
                    title: `${p.center}: to'xtatish`, run: () => post(`/api/v1/partners/admin/programs/${p.id}/suspend/`),
                  })}>To&apos;xtatish</Button>
                )}
              </div>
            ))}
          </div>
        )}
      </Section>
      <Section title="Komissiyalar" actions={
        <div className="flex gap-1">
          {['pending', 'approved', 'paid', 'void'].map((s) => (
            <button key={s} onClick={() => setStatus(s)}
              className={`rounded-md px-2.5 py-1 text-xs ${status === s ? 'bg-emerald-500/20 text-emerald-300' : 'text-slate-400'}`}>{s}</button>
          ))}
        </div>
      }>
        {!commissions ? <Empty text="Yuklanmoqda…" /> : commissions.commissions.length === 0 ? <Empty text="Yozuv yo'q." /> : (
          <div className="divide-y divide-white/10">
            {commissions.commissions.map((c) => (
              <div key={c.id} className="flex flex-wrap items-center gap-4 p-4 text-sm">
                <div className="min-w-0 flex-1">
                  <div className="font-semibold">{c.center} — {som(c.amount)}</div>
                  <div className="text-slate-400">To&apos;lov #{c.payment_id}: {som(c.base_amount)} × {c.percent}% · {fmt(c.created_at)}</div>
                </div>
                {c.status === 'pending' && <Button size="sm" onClick={() => open({
                  title: 'Komissiyani tasdiqlash', run: () => post(`/api/v1/partners/admin/commissions/${c.id}/approve/`),
                })}>Tasdiqlash</Button>}
                {c.status === 'approved' && <Button size="sm" onClick={() => open({
                  title: "To'langan deb belgilash", field: { key: 'reference', label: "To'lov hujjati raqami", required: true },
                  run: (v) => post(`/api/v1/partners/admin/commissions/${c.id}/paid/`, { reference: v.reference }),
                })}>To&apos;landi</Button>}
                {(c.status === 'pending' || c.status === 'approved') && <Button size="sm" variant="destructive" onClick={() => open({
                  title: 'Bekor qilish', field: { key: 'note', label: 'Sabab', required: true },
                  run: (v) => post(`/api/v1/partners/admin/commissions/${c.id}/void/`, { note: v.note }),
                })}>Bekor</Button>}
              </div>
            ))}
          </div>
        )}
      </Section>
    </>
  );
}

const REPORT_ROWS: [string, string, boolean][] = [
  ['registrations', "Ro'yxatdan o'tganlar", false], ['participants', 'Qatnashganlar', false],
  ['paid_participants', "To'lov qilganlar", false], ['credit_participants', 'Kredit bilan', false],
  ['free_or_invite_participants', 'Bepul / invite', false], ['sponsorship_received', 'Homiylik tushumi', true],
  ['gross_revenue', 'Yalpi tushum', true], ['payment_fees', "To'lov komissiyasi", true],
  ['refunds_paid', 'Refund (qaytarilgan)', true], ['refunds_pending', 'Refund (kutilmoqda)', true],
  ['prize_costs', 'Sovrinlar', true], ['organizer_commission', 'Tashkilotchi ulushi', true],
  ['other_expenses', 'Boshqa xarajatlar', true], ['net_result', 'Sof natija', true],
  ['cost_per_participant', 'Qatnashchi boshiga xarajat', true], ['repeat_participants', 'Takroriy qatnashchilar', false],
  ['new_users', 'Yangi foydalanuvchilar', false], ['premium_conversions_14d', 'Premiumga o\'tdi (14 kun)', false],
];

function EventsTab({ open, reloadKey }: TabProps) {
  const events = useLoad<{ events: EventRow[] }>('/api/mock-events/', reloadKey);
  const [orgKey, setOrgKey] = useState(0);
  const organizers = useLoad<{ organizers: (Option & { status: string })[] }>('/api/mock-events/organizers/', reloadKey + orgKey);
  const centers = useLoad<{ advertisers: Option[] }>('/api/panel/advertisers/?status=approved', reloadKey);
  const [selected, setSelected] = useState<number | null>(null);
  const [report, setReport] = useState<Report | null>(null);

  useEffect(() => {
    if (!selected) return;
    setReport(null);
    apiFetch<Report>(`/api/mock-events/${selected}/report/`).then(setReport)
      .catch((e) => toast.error(e instanceof Error ? e.message : 'Yuklanmadi'));
  }, [selected, reloadKey]);

  const ev = events?.events.find((e) => e.id === selected) || null;
  const orgOptions = (organizers?.organizers || []).filter((o) => o.status === 'approved').map((o) => ({ value: String(o.id), label: o.name }));
  const centerOptions = (centers?.advertisers || []).map((c) => ({ value: String(c.id), label: c.name }));

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)]">
      <div className="lg:col-span-2">
        <Section title="Tashkilotchilar">
          <p className="px-4 pt-3 text-xs text-slate-400">
            {(organizers?.organizers || []).map((o) => o.name).join(', ') || "Hali tashkilotchi yo'q."}
          </p>
          <InlineForm submitLabel="Tashkilotchi qo'shish" fields={[
            { key: 'name', label: 'Nomi', required: true },
            { key: 'owner_username', label: 'Egasi (login)', required: true },
            { key: 'default_share_percent', label: 'Ulush %', type: 'number' },
            { key: 'contract_ref', label: 'Shartnoma №' },
          ]} onSubmit={async (v) => { await post('/api/mock-events/organizers/', v); setOrgKey((x) => x + 1); }} />
        </Section>
      </div>
      <Section title="Jonli Mock tadbirlar">
        {!events ? <Empty text="Yuklanmoqda…" /> : events.events.length === 0 ? <Empty text="Jonli mock yo'q." /> : (
          <div className="divide-y divide-white/10">
            {events.events.map((e) => (
              <button key={e.id} onClick={() => setSelected(e.id)}
                className={`block w-full p-4 text-left text-sm hover:bg-white/5 ${selected === e.id ? 'bg-white/5' : ''}`}>
                <div className="flex items-center gap-2 font-semibold">{e.title}
                  <Badge variant="outline">{e.event_type}</Badge>
                  {e.status === 'cancelled' && <Badge variant="destructive">bekor</Badge>}
                </div>
                <div className="text-slate-400">{fmt(e.scheduled_at)} · {e.organizer?.name || 'tashkilotchisiz'}{e.sponsor ? ` · homiy: ${e.sponsor.name}` : ''}</div>
              </button>
            ))}
          </div>
        )}
      </Section>

      {ev && (
        <Section title={ev.title}>
          <div className="flex flex-wrap gap-2 border-b border-white/10 p-4">
            <Button size="sm" variant="outline" onClick={() => open({
              title: 'Tadbir turi', extra: { key: 'event_type', label: 'Turi', options: EVENT_TYPES },
              run: (v) => post(`/api/mock-events/test/${ev.test_id}/`, { event_type: v.event_type }),
            })}>Turi</Button>
            <Button size="sm" variant="outline" onClick={() => open({
              title: 'Tashkilotchi', description: "Tashkilotchi o'zgarsa, ulush tasdig'i bekor bo'ladi. Bo'sh — tashkilotchisiz.",
              extra: { key: 'organizer_id', label: 'Tashkilotchi', options: orgOptions },
              run: (v) => post(`/api/mock-events/test/${ev.test_id}/`, { organizer_id: v.organizer_id ? Number(v.organizer_id) : null }),
            })}>Tashkilotchi</Button>
            <Button size="sm" variant="outline" onClick={() => open({
              title: 'Homiy', extra: { key: 'sponsor_id', label: 'Homiy markaz', options: centerOptions },
              field: { key: 'amount', label: "Homiylik summasi (so'm)", type: 'number' },
              run: (v) => post(`/api/mock-events/test/${ev.test_id}/`, {
                sponsor_id: v.sponsor_id ? Number(v.sponsor_id) : null, ...(v.amount ? { sponsorship_amount: v.amount } : {}),
              }),
            })}>Homiy</Button>
            {ev.sponsor && Number(ev.sponsorship_amount) > 0 && <Button size="sm" variant="outline" onClick={() => open({
              title: 'Homiylik puli tushdi', field: { key: 'reference', label: "To'lov hujjati raqami", required: true },
              run: (v) => post(`/api/mock-events/${ev.id}/sponsorship/received/`, { reference: v.reference }),
            })}>Homiylik tushdi</Button>}
            {ev.organizer && <Button size="sm" variant="outline" onClick={() => open({
              title: 'Tashkilotchi ulushini tasdiqlash', description: `Joriy: ${ev.share_percent}%`,
              field: { key: 'percent', label: "Foiz (bo'sh = joriy)", type: 'number' },
              run: (v) => post(`/api/mock-events/${ev.id}/share/approve/`, v.percent ? { percent: v.percent } : {}),
            })}>Ulush {ev.share_approved ? '✓' : 'tasdiqlash'}</Button>}
            <Button size="sm" variant="outline" onClick={() => open({
              title: "Xarajat qo'shish", extra: { key: 'kind', label: 'Turi', options: EXPENSE_KINDS },
              field: { key: 'amount', label: "Summa (so'm)", required: true, type: 'number' },
              run: (v) => post(`/api/mock-events/${ev.id}/expenses/`, { kind: v.kind, amount: v.amount }),
            })}>Xarajat</Button>
            {ev.organizer && ['build', 'approve'].map((a) => (
              <Button key={a} size="sm" variant="outline" onClick={() => open({
                title: a === 'build' ? 'Hisob-kitobni hisoblash' : 'Hisob-kitobni tasdiqlash',
                run: () => post(`/api/mock-events/${ev.id}/settlement/${a}/`),
              })}>{a === 'build' ? 'Hisob-kitob' : 'Hisobni tasdiqlash'}</Button>
            ))}
            {ev.settlement?.status === 'approved' && <Button size="sm" onClick={() => open({
              title: "Tashkilotchiga to'landi", description: som(ev.settlement?.organizer_amount),
              field: { key: 'reference', label: "To'lov hujjati raqami", required: true },
              run: (v) => post(`/api/mock-events/${ev.id}/settlement/paid/`, { reference: v.reference }),
            })}>To&apos;landi</Button>}
            {ev.status !== 'cancelled' && <Button size="sm" variant="destructive" onClick={() => open({
              title: 'Tadbirni bekor qilish', description: "Pullik ishtirokchilarga refund qarzi yoziladi, kreditlar avtomatik qaytadi. Qaytarib bo'lmaydi.",
              field: { key: 'reason', label: 'Sabab', required: true },
              run: (v) => post(`/api/mock-events/${ev.id}/cancel/`, { reason: v.reason }),
            })}>Bekor qilish</Button>}
          </div>

          {!report ? <Empty text="Hisobot yuklanmoqda…" /> : (
            <div className="space-y-4 p-4 text-sm">
              <dl className="grid grid-cols-2 gap-x-6 gap-y-1.5">
                {REPORT_ROWS.map(([k, label, money]) => (
                  <div key={k} className="contents">
                    <dt className="text-slate-400">{label}</dt>
                    <dd className="text-right font-medium">{money ? som(report[k] as string | null) : (report[k] ?? 'N/A')}</dd>
                  </div>
                ))}
              </dl>
              {ev.settlement && (
                <p className="text-slate-400">Hisob-kitob: {ev.settlement.status} · tashkilotchiga {som(ev.settlement.organizer_amount)} · platformaga {som(ev.settlement.platform_amount)}</p>
              )}
              {report.refunds.length > 0 && (
                <div>
                  <h3 className="mb-2 font-semibold">Refundlar</h3>
                  {report.refunds.map((r) => (
                    <div key={r.id} className="flex items-center justify-between py-1">
                      <span>{r.registration_id} — {som(r.amount)} · {r.status}</span>
                      {r.status === 'pending' && <Button size="sm" variant="outline" onClick={() => open({
                        title: 'Pul qaytarildi', description: `${r.registration_id}: ${som(r.amount)}`,
                        run: () => post(`/api/mock-events/refunds/${r.id}/paid/`),
                      })}>Qaytarildi</Button>}
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </Section>
      )}
    </div>
  );
}
