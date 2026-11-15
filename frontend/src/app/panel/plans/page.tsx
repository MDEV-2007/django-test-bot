'use client';

import { useCallback, useEffect, useState } from 'react';
import { toast } from 'sonner';
import { apiFetch } from '@/lib/api-client';
import PanelShell from '@/components/panel/PanelShell';
import PageHeader from '@/components/panel/PageHeader';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';

/* Super Admin: tariflar (bizness.md 13.2). Tarif turi va muddati o'zgarmaydi — ular
   katalogning kaliti. Narx o'zgarishi faqat yangi to'lovlarga ta'sir qiladi. */

type Plan = {
  id: number; plan_type: string; plan_type_display: string; name: string; description: string;
  price: string; duration_days: number; features_list: string; monthly_mock_credits: number;
  is_active: boolean; order: number; on_sale: boolean; approved_payments: number;
};

const inputCls = 'w-full rounded-md border border-white/10 bg-transparent p-2 text-sm';

function PlanCard({ plan, onSaved }: { plan: Plan; onSaved: () => void }) {
  const [form, setForm] = useState(plan);
  const [busy, setBusy] = useState(false);
  useEffect(() => setForm(plan), [plan]);
  const dirty = JSON.stringify(form) !== JSON.stringify(plan);
  const set = <K extends keyof Plan>(k: K, v: Plan[K]) => setForm((f) => ({ ...f, [k]: v }));

  async function save() {
    setBusy(true);
    try {
      await apiFetch(`/api/premium/admin/plans/${plan.id}/`, {
        method: 'PATCH',
        body: JSON.stringify({
          name: form.name, description: form.description, price: form.price, features_list: form.features_list,
          is_active: form.is_active, order: form.order,
          ...(plan.plan_type === 'pro_max' ? { monthly_mock_credits: form.monthly_mock_credits } : {}),
        }),
      });
      toast.success('Saqlandi');
      onSaved();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Saqlanmadi');
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="space-y-3 rounded-2xl border border-white/10 bg-white/[0.03] p-4">
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="text-[15px] font-semibold">{plan.name}</h2>
        <Badge variant="outline">{plan.plan_type_display}</Badge>
        <Badge variant="outline">{plan.duration_days ? `${plan.duration_days} kun` : 'bir martalik'}</Badge>
        {plan.on_sale ? <Badge>Sotuvda</Badge> : <Badge variant="destructive">Sotuvda emas</Badge>}
        <span className="text-xs text-slate-400">{plan.approved_payments} ta tasdiqlangan to&apos;lov</span>
      </div>
      {!plan.on_sale && plan.is_active && (
        <p className="text-xs text-amber-300">Tarif faol, lekin tegishli funksiya bayrog&apos;i o&apos;chiq (Funksiyalar sahifasi).</p>
      )}
      <div className="grid gap-3 md:grid-cols-4">
        <label className="space-y-1 text-sm md:col-span-2">
          <span className="text-slate-400">Nomi</span>
          <input className={inputCls} value={form.name} onChange={(e) => set('name', e.target.value)} />
        </label>
        <label className="space-y-1 text-sm">
          <span className="text-slate-400">Narx (so&apos;m)</span>
          <input className={inputCls} type="number" min={0} value={form.price} onChange={(e) => set('price', e.target.value)} />
        </label>
        <label className="space-y-1 text-sm">
          <span className="text-slate-400">Tartib</span>
          <input className={inputCls} type="number" min={0} value={form.order} onChange={(e) => set('order', Number(e.target.value))} />
        </label>
        <label className="space-y-1 text-sm md:col-span-4">
          <span className="text-slate-400">Tavsif</span>
          <input className={inputCls} value={form.description} onChange={(e) => set('description', e.target.value)} />
        </label>
        <label className="space-y-1 text-sm md:col-span-3">
          <span className="text-slate-400">Xususiyatlar (har qatorda bittasi — faqat haqiqatan ishlaydiganlari)</span>
          <textarea className={inputCls + ' min-h-28'} value={form.features_list} onChange={(e) => set('features_list', e.target.value)} />
        </label>
        <div className="space-y-3 text-sm">
          {plan.plan_type === 'pro_max' && (
            <label className="block space-y-1">
              <span className="text-slate-400">Oylik Mock kreditlari</span>
              <input className={inputCls} type="number" min={1} max={100} value={form.monthly_mock_credits}
                onChange={(e) => set('monthly_mock_credits', Number(e.target.value))} />
            </label>
          )}
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={form.is_active} onChange={(e) => set('is_active', e.target.checked)} />
            Faol (o&apos;chirilsa sotuvdan olinadi, faol obunalar saqlanadi)
          </label>
        </div>
      </div>
      <div className="flex gap-2">
        <Button size="sm" onClick={save} disabled={!dirty || busy}>{busy ? '…' : 'Saqlash'}</Button>
        {dirty && <Button size="sm" variant="outline" onClick={() => setForm(plan)}>Bekor</Button>}
      </div>
    </section>
  );
}

export default function PanelPlansPage() {
  const [plans, setPlans] = useState<Plan[] | null>(null);
  const load = useCallback(() => {
    apiFetch<{ plans: Plan[] }>('/api/premium/admin/plans/').then((r) => setPlans(r.plans))
      .catch((e) => toast.error(e instanceof Error ? e.message : 'Yuklanmadi'));
  }, []);
  useEffect(() => { load(); }, [load]);

  return (
    <PanelShell>
      <PageHeader title="Tariflar" description="Narx, nom va xususiyatlar. O'zgarish faqat yangi to'lovlarga ta'sir qiladi va audit jurnaliga yoziladi." />
      {!plans ? <p className="text-sm text-slate-400">Yuklanmoqda…</p> : (
        <div className="space-y-4">{plans.map((p) => <PlanCard key={p.id} plan={p} onSaved={load} />)}</div>
      )}
    </PanelShell>
  );
}
