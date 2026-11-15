'use client';

import { useCallback, useEffect, useState } from 'react';
import { ErrorNote, Field, inputCls, Metric, PageTitle, Panel, PanelHeader, SkeletonRows } from '@/components/ads/ui';
import { adsApi, type BillingData } from '@/lib/ads-api';

const som = (v: string) => `${Number(v).toLocaleString('uz-UZ', { maximumFractionDigits: 2 })} so'm`;
const KIND: Record<string, string> = { deposit: "To'ldirish", charge: 'Yechildi', refund: 'Qaytarildi', adjustment: 'Tuzatish' };
const DEP: Record<string, string> = { pending: "Ko'rib chiqilmoqda", approved: 'Tasdiqlandi', rejected: 'Rad etildi' };
const MODEL_HINT: Record<string, string> = { cpm: "1 000 ko'rsatish", cpc: 'bitta bosish', cpl: 'bitta lid' };

export default function BillingPage() {
  const [data, setData] = useState<BillingData | null>(null);
  const [error, setError] = useState('');
  const [amount, setAmount] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [sending, setSending] = useState(false);
  const [sent, setSent] = useState('');

  const load = useCallback(() => {
    adsApi.billing().then(setData).catch((e) => setError(e.message));
  }, []);
  useEffect(load, [load]);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!file || !amount) return;
    setSending(true);
    setError('');
    try {
      await adsApi.requestDeposit(amount, file);
      setSent("So'rov yuborildi. Admin tasdiqlagach balans to'ldiriladi.");
      setAmount('');
      setFile(null);
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Xatolik');
    } finally {
      setSending(false);
    }
  }

  return (
    <>
      <PageTitle title="Billing" description="Hamyon balansi, to'ldirish va har bir yechilgan summa." />
      {error && <ErrorNote message={error} />}
      {!data ? <SkeletonRows rows={3} /> : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-3">
            <Metric label="Balans" value={som(data.balance)} />
            <Metric label="Kutilayotgan to'ldirish" value={String(data.deposits.filter((d) => d.status === 'pending').length)} />
            <Metric
              label="Faol narxlar"
              value={data.pricing.length ? data.pricing.map((p) => p.billing_model.toUpperCase()).join(', ') : '—'}
              hint={data.pricing.length ? undefined : 'Pullik billing hali yoqilmagan'}
              muted={!data.pricing.length}
            />
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Panel>
              <PanelHeader
                title="Balansni to'ldirish"
                description={`Kartaga o'tkazing: ${data.card_number} (${data.card_holder}), keyin chekni yuklang.`}
              />
              <form onSubmit={submit} className="space-y-4 px-5 py-4">
                <Field label="Summa (so'm)" htmlFor="dep-amount">
                  <input
                    id="dep-amount" className={inputCls} inputMode="numeric" value={amount} required
                    onChange={(e) => setAmount(e.target.value.replace(/[^\d]/g, ''))}
                  />
                </Field>
                <Field label="To'lov cheki (JPG, PNG, WEBP)" htmlFor="dep-file">
                  <input
                    id="dep-file" type="file" accept="image/jpeg,image/png,image/webp" required
                    onChange={(e) => setFile(e.target.files?.[0] ?? null)}
                  />
                </Field>
                {sent && <p className="text-[13px] text-[var(--text-secondary)]">{sent}</p>}
                <button
                  type="submit" disabled={sending || !file || !amount}
                  className="h-10 rounded-lg bg-[var(--text-primary)] px-4 text-[14px] font-semibold text-white disabled:opacity-50"
                >
                  {sending ? 'Yuborilmoqda…' : "So'rov yuborish"}
                </button>
              </form>
            </Panel>

            <Panel>
              <PanelHeader title="Narxlar" description="Kampaniya yuborilgan paytdagi narx shu kampaniya uchun o'zgarmaydi." />
              <div className="px-5 py-4 text-[14px]">
                {data.pricing.length === 0 ? (
                  <p className="text-[var(--text-muted)]">Pullik billing hozircha yoqilmagan — kampaniyalar lid limiti bilan ishlaydi.</p>
                ) : (
                  <ul className="space-y-2">
                    {data.pricing.map((p) => (
                      <li key={p.billing_model} className="flex justify-between gap-3">
                        <span>{p.billing_model.toUpperCase()} — {MODEL_HINT[p.billing_model]}</span>
                        <span className="font-semibold">
                          {som(p.price)} <span className="font-normal text-[var(--text-muted)]">· min {som(p.min_campaign_budget)}</span>
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </Panel>
          </div>

          {data.daily_spend.length > 0 && (
            <Panel>
              <PanelHeader title="Kunlik xarajat" description="Oxirgi 30 kun" />
              <ul className="divide-y px-5 py-2 text-[14px]">
                {data.daily_spend.map((d) => (
                  <li key={d.day} className="flex justify-between py-2"><span>{d.day}</span><span>{som(d.spend)}</span></li>
                ))}
              </ul>
            </Panel>
          )}

          <Panel>
            <PanelHeader title="Tranzaksiyalar" description="Oxirgi 100 ta yozuv" />
            <div className="overflow-x-auto px-5 py-4">
              {data.transactions.length === 0 ? (
                <p className="text-[14px] text-[var(--text-muted)]">Hali tranzaksiya yo&apos;q.</p>
              ) : (
                <table className="w-full text-[13px]">
                  <thead className="text-left text-[var(--text-muted)]">
                    <tr>
                      <th className="py-2">Sana</th><th>Turi</th><th>Kampaniya</th>
                      <th className="text-right">Summa</th><th className="text-right">Balans</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.transactions.map((t) => (
                      <tr key={t.id} className="border-t border-[var(--border)]">
                        <td className="py-2">{new Date(t.created_at).toLocaleString('uz-UZ')}</td>
                        <td>{KIND[t.kind] ?? t.kind}{t.event ? ` (${t.event})` : ''}{t.refunded ? ' · qaytarilgan' : ''}</td>
                        <td>{t.campaign_id ?? '—'}</td>
                        <td className="text-right">{som(t.amount)}</td>
                        <td className="text-right">{som(t.balance_after)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          </Panel>

          {data.deposits.length > 0 && (
            <Panel>
              <PanelHeader title="To'ldirish so'rovlari" />
              <ul className="divide-y px-5 py-2 text-[14px]">
                {data.deposits.map((d) => (
                  <li key={d.id} className="flex justify-between py-2">
                    <span>{new Date(d.created_at).toLocaleDateString('uz-UZ')} — {som(d.amount)}</span>
                    <span className="text-[var(--text-muted)]">{DEP[d.status]}{d.admin_note ? ` · ${d.admin_note}` : ''}</span>
                  </li>
                ))}
              </ul>
            </Panel>
          )}
        </div>
      )}
    </>
  );
}
