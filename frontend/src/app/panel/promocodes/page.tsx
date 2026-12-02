'use client';

import { useEffect, useState } from 'react';
import { TicketPercent, Plus, Trash2, Power, Check, Copy, TrendingUp, Users, Calendar, Sparkles } from 'lucide-react';
import { toast } from 'sonner';
import { apiFetch } from '@/lib/api-client';
import PageHeader from '@/components/panel/PageHeader';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import {
  Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle,
} from '@/components/ui/dialog';
import { confirmAction } from '@/components/panel/ConfirmDialog';

type PromoCode = {
  id: number;
  code: string;
  description: string;
  discount_type: 'percent' | 'fixed';
  discount_value: number;
  plan_id: number | null;
  plan_name: string;
  max_uses: number;
  current_uses: number;
  valid_from: string | null;
  valid_until: string | null;
  is_active: boolean;
  is_valid: boolean;
  total_revenue: number;
  created_at: string | null;
};

type PlanOption = { id: number; name: string; price: number };

export default function PromocodesPage() {
  const [promos, setPromos] = useState<PromoCode[]>([]);
  const [plans, setPlans] = useState<PlanOption[]>([]);
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);
  const [creating, setCreating] = useState(false);

  // Form state
  const [code, setCode] = useState('');
  const [description, setDescription] = useState('');
  const [discountType, setDiscountType] = useState<'percent' | 'fixed'>('percent');
  const [discountValue, setDiscountValue] = useState('20');
  const [planId, setPlanId] = useState<string>('');
  const [maxUses, setMaxUses] = useState('100');
  const [validUntil, setValidUntil] = useState('');

  function loadPromos() {
    setLoading(true);
    apiFetch<{ results: PromoCode[]; plans: PlanOption[] }>('/api/panel/promocodes/')
      .then((res) => {
        setPromos(res.results || []);
        setPlans(res.plans || []);
        setLoading(false);
      })
      .catch((e) => {
        toast.error(e instanceof Error ? e.message : "Promokodlarni yuklashda xatolik");
        setLoading(false);
      });
  }

  useEffect(() => {
    loadPromos();
  }, []);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    if (!code.trim()) {
      toast.error('Promokod kodini kiriting');
      return;
    }
    setCreating(true);
    try {
      await apiFetch('/api/panel/promocodes/', {
        method: 'POST',
        body: JSON.stringify({
          code: code.trim(),
          description: description.trim(),
          discount_type: discountType,
          discount_value: parseFloat(discountValue) || 0,
          plan_id: planId ? parseInt(planId) : null,
          max_uses: parseInt(maxUses) || 0,
          valid_until: validUntil || null,
        }),
      });
      toast.success("Promokod muvaffaqiyatli yaratildi!");
      setShowCreate(false);
      setCode('');
      setDescription('');
      loadPromos();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Yaratishda xatolik");
    } finally {
      setCreating(false);
    }
  }

  async function toggleActive(id: number) {
    try {
      await apiFetch(`/api/panel/promocodes/${id}/toggle/`, { method: 'POST' });
      toast.success("Holati o'zgartirildi");
      loadPromos();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Xatolik yuz berdi");
    }
  }

  async function deletePromo(id: number, codeName: string) {
    if (!(await confirmAction(`'${codeName}' promokodini o'chirishni tasdiqlaysizmi?`, { destructive: true }))) return;
    try {
      await apiFetch(`/api/panel/promocodes/${id}/`, { method: 'DELETE' });
      toast.success("Promokod o'chirildi");
      loadPromos();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "O'chirishda xatolik");
    }
  }

  function copyCode(text: string) {
    navigator.clipboard.writeText(text);
    toast.success(`'${text}' nusxalandi!`);
  }

  const totalUsed = promos.reduce((sum, p) => sum + p.current_uses, 0);
  const totalRev = promos.reduce((sum, p) => sum + p.total_revenue, 0);
  const activeCount = promos.filter((p) => p.is_active).length;

  return (
    <>
      <div className="space-y-6">
        <PageHeader
          title="Promokodlar va Chegirmalar"
          description="Marketing aksiyalari, maxsus chegirmalar va promo kuponlar boshqaruvi."
          actions={
            <Button
              onClick={() => setShowCreate(true)}
              className="gap-2 font-medium shadow-sm bg-primary text-primary-foreground hover:bg-primary/90"
            >
              <Plus className="size-4" /> Yangi Promokod
            </Button>
          }
        />

        {/* 3 ta yuqori KPI kartochka */}
        <div data-kpi-row className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div className="rounded-xl border border-border bg-card p-5 shadow-xs">
            <div className="flex items-center gap-2 text-muted-foreground text-xs font-medium">
              <TicketPercent className="size-4 text-emerald-600" />
              <span>Jami Promokodlar</span>
            </div>
            <p className="mt-2 tabular-nums text-2xl font-bold tracking-tight text-foreground">{promos.length} ta</p>
            <p className="mt-1 text-xs text-muted-foreground/75">{activeCount} tasi ayni paytda faol</p>
          </div>
          <div className="rounded-xl border border-border bg-card p-5 shadow-xs">
            <div className="flex items-center gap-2 text-muted-foreground text-xs font-medium">
              <Users className="size-4 text-sky-600" />
              <span>Foydalanildi</span>
            </div>
            <p className="mt-2 tabular-nums text-2xl font-bold tracking-tight text-foreground">{totalUsed} marta</p>
            <p className="mt-1 text-xs text-muted-foreground/75">O&apos;quvchilar tomonidan qo&apos;llandi</p>
          </div>
          <div className="rounded-xl border border-border bg-card p-5 shadow-xs">
            <div className="flex items-center gap-2 text-muted-foreground text-xs font-medium">
              <TrendingUp className="size-4 text-amber-600" />
              <span>Keltirilgan Tushum</span>
            </div>
            <p className="mt-2 tabular-nums text-2xl font-bold tracking-tight text-foreground">{totalRev.toLocaleString('uz-UZ')} so&apos;m</p>
            <p className="mt-1 text-xs text-muted-foreground/75">Tasdiqlangan to&apos;lovlar orqali</p>
          </div>
        </div>

        {/* Promokodlar ro'yxati */}
        <div className="rounded-xl border border-border bg-card overflow-hidden shadow-xs">
          <div className="p-4 border-b border-border flex items-center justify-between">
            <h3 className="text-sm font-semibold text-foreground">Mavjud Promokodlar</h3>
            <span className="text-xs text-muted-foreground">Jami: {promos.length} ta</span>
          </div>

          {loading ? (
            <div className="p-8 text-center text-sm text-muted-foreground">Yuklanmoqda...</div>
          ) : promos.length === 0 ? (
            <div className="p-12 text-center">
              <TicketPercent className="mx-auto size-10 text-muted-foreground/60 mb-3" />
              <p className="text-sm font-medium text-foreground/85">Hozircha promokodlar yo&apos;q</p>
              <p className="text-xs text-muted-foreground/75 mt-1">Yangi aksiya yaratish uchun yuqoridagi tugmani bosing</p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-[13px]">
                <thead className="bg-card text-muted-foreground border-b border-border">
                  <tr>
                    <th className="py-3 px-4 font-medium">Kod</th>
                    <th className="py-3 px-4 font-medium">Chegirma</th>
                    <th className="py-3 px-4 font-medium">Tarif</th>
                    <th className="py-3 px-4 font-medium">Ishlatilishi</th>
                    <th className="py-3 px-4 font-medium">Tushum</th>
                    <th className="py-3 px-4 font-medium">Muddati</th>
                    <th className="py-3 px-4 font-medium">Holati</th>
                    <th className="py-3 px-4 font-medium text-right">Amallar</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {promos.map((p) => (
                    <tr key={p.id} className="hover:bg-muted transition-colors">
                      <td className="py-3 px-4 font-medium">
                        <div className="flex items-center gap-2">
                          <span className="text-[13px] font-semibold tracking-wide text-[#5B5BF6] bg-[#5B5BF6]/10 px-2.5 py-1 rounded-lg">
                            {p.code}
                          </span>
                          <button
                            onClick={() => copyCode(p.code)}
                            title="Nusxalash"
                            className="text-muted-foreground/75 hover:text-foreground/85"
                          >
                            <Copy className="size-3.5" />
                          </button>
                        </div>
                        {p.description && <p className="text-[12px] text-muted-foreground mt-0.5">{p.description}</p>}
                      </td>
                      <td className="py-3 px-4">
                        <span className="font-semibold text-rose-600">
                          {p.discount_type === 'percent' ? `-${p.discount_value}%` : `-${p.discount_value.toLocaleString()} so'm`}
                        </span>
                      </td>
                      <td className="py-3 px-4 text-foreground/85">
                        {p.plan_name}
                      </td>
                      <td className="py-3 px-4">
                        <span className="tabular-nums text-foreground">
                          {p.current_uses} / {p.max_uses === 0 ? '∞' : p.max_uses}
                        </span>
                      </td>
                      <td className="py-3 px-4 tabular-nums font-medium text-foreground">
                        {p.total_revenue.toLocaleString()} so&apos;m
                      </td>
                      <td className="py-3 px-4 text-muted-foreground tabular-nums">
                        {p.valid_until ? new Date(p.valid_until).toLocaleDateString('uz-UZ', { day: 'numeric', month: 'short', year: 'numeric' }) : 'Muddatsiz'}
                      </td>
                      <td className="py-3 px-4">
                        <Badge
                          variant="outline"
                          className={p.is_active ? 'border-emerald-500/40 text-emerald-600 bg-emerald-500/10' : 'border-border text-muted-foreground bg-muted'}
                        >
                          {p.is_active ? 'Faol' : 'To\'xtatilgan'}
                        </Badge>
                      </td>
                      <td className="py-3 px-4 text-right">
                        <div className="flex items-center justify-end gap-1.5">
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => toggleActive(p.id)}
                            className="size-8 p-0 text-muted-foreground hover:text-foreground"
                            title={p.is_active ? "To'xtatish" : "Faollashtirish"}
                          >
                            <Power className={`size-4 ${p.is_active ? 'text-amber-600' : 'text-emerald-600'}`} />
                          </Button>
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => deletePromo(p.id, p.code)}
                            className="size-8 p-0 text-rose-600 hover:text-rose-700 hover:bg-rose-950/30"
                            title="O'chirish"
                          >
                            <Trash2 className="size-4" />
                          </Button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Yangi Promokod Yaratish Dialogi */}
        <Dialog open={showCreate} onOpenChange={setShowCreate}>
          <DialogContent className="sm:max-w-md bg-card border-border text-foreground">
            <DialogHeader>
              <DialogTitle className="text-base font-semibold">Yangi Promokod Yaratish</DialogTitle>
              <DialogDescription className="text-xs text-muted-foreground">
                Aksiya, bayram yoki maxsus hamkorlar uchun chegirma kodi kiriting.
              </DialogDescription>
            </DialogHeader>

            <form onSubmit={handleCreate} className="space-y-4 py-2">
              <div className="space-y-1.5">
                <Label className="text-xs text-foreground/85">Promokod kodi (masalan: BAHOR2026)</Label>
                <Input
                  value={code}
                  onChange={(e) => setCode(e.target.value.toUpperCase())}
                  placeholder="KOD..."
                  className="font-mono uppercase bg-muted border-border text-foreground"
                  required
                />
              </div>

              <div className="space-y-1.5">
                <Label className="text-xs text-foreground/85">Tavsif (ixtiyoriy)</Label>
                <Input
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Masalan: Telegram kanal a'zolari uchun 20% chegirma"
                  className="bg-muted border-border text-foreground text-xs"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1.5">
                  <Label className="text-xs text-foreground/85">Chegirma turi</Label>
                  <select
                    value={discountType}
                    onChange={(e) => setDiscountType(e.target.value as 'percent' | 'fixed')}
                    className="w-full rounded-md border border-border bg-muted p-2 text-xs text-foreground"
                  >
                    <option value="percent">Foiz (%)</option>
                    <option value="fixed">Qat&apos;iy summa (so&apos;m)</option>
                  </select>
                </div>

                <div className="space-y-1.5">
                  <Label className="text-xs text-foreground/85">Chegirma miqdori</Label>
                  <Input
                    type="number"
                    value={discountValue}
                    onChange={(e) => setDiscountValue(e.target.value)}
                    placeholder={discountType === 'percent' ? '20' : '15000'}
                    className="bg-muted border-border text-foreground"
                    required
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1.5">
                  <Label className="text-xs text-foreground/85">Foydalanish limiti (0 = cheksiz)</Label>
                  <Input
                    type="number"
                    value={maxUses}
                    onChange={(e) => setMaxUses(e.target.value)}
                    placeholder="100"
                    className="bg-muted border-border text-foreground"
                  />
                </div>

                <div className="space-y-1.5">
                  <Label className="text-xs text-foreground/85">Amal qilish muddati</Label>
                  <Input
                    type="date"
                    value={validUntil}
                    onChange={(e) => setValidUntil(e.target.value)}
                    className="bg-muted border-border text-foreground text-xs"
                  />
                </div>
              </div>

              <div className="space-y-1.5">
                <Label className="text-xs text-foreground/85">Muayyan tarif (ixtiyoriy)</Label>
                <select
                  value={planId}
                  onChange={(e) => setPlanId(e.target.value)}
                  className="w-full rounded-md border border-border bg-muted p-2 text-xs text-foreground"
                >
                  <option value="">Barcha tariflar uchun amal qiladi</option>
                  {plans.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name} ({p.price.toLocaleString()} so&apos;m)
                    </option>
                  ))}
                </select>
              </div>

              <DialogFooter className="pt-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => setShowCreate(false)}
                  className="border-border text-foreground/85 hover:bg-muted"
                >
                  Bekor qilish
                </Button>
                <Button
                  type="submit"
                  size="sm"
                  disabled={creating}
                  className="bg-primary text-primary-foreground hover:bg-primary/90 font-medium"
                >
                  {creating ? "Yaratilmoqda..." : "Yaratish"}
                </Button>
              </DialogFooter>
            </form>
          </DialogContent>
        </Dialog>
      </div>
    </>
  );
}
