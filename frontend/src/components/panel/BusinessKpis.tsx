'use client';

import { useEffect, useState } from 'react';
import { toast } from 'sonner';
import { apiFetch } from '@/lib/api-client';

/* bizness.md 18 — biznes KPI. Qiymat yo'q bo'lsa "N/A" (backend None qaytaradi), taxminiy raqam yo'q. */

type Val = string | number | null;
type Kpis = {
  window_days: number;
  premium: Record<string, Val>; mock: Record<string, Val>; ads: Record<string, Val>; b2b: Record<string, Val>;
  definitions: Record<string, string>;
};

type Kind = 'n' | 'som' | 'pct' | 'h';
const GROUPS: { key: keyof Omit<Kpis, 'window_days' | 'definitions'>; title: string; rows: [string, string, Kind][] }[] = [
  { key: 'premium', title: 'Premium', rows: [
    ['active_pro', 'Faol PRO', 'n'], ['active_pro_max', 'Faol PRO MAX', 'n'],
    ['subscription_revenue_30d', 'Obuna tushumi', 'som'], ['arppu_30d', 'ARPPU', 'som'],
    ['conversion_rate', "To'lovga o'tish", 'pct'], ['renewal_rate', 'Uzaytirish', 'pct'], ['churn_rate', 'Churn', 'pct'],
    ['mock_credit_utilization', 'Kredit ishlatilishi', 'pct'], ['unused_credit_rate', 'Ishlatilmagan kredit', 'pct'],
    ['subscription_refunds', 'Obuna refundlari', 'n'],
  ] },
  { key: 'mock', title: 'Mock', rows: [
    ['registrations', "Ro'yxatlar", 'n'], ['paid_registrations', 'Pullik ro\'yxatlar', 'n'], ['attendance', 'Qatnashdi', 'n'],
    ['gross_revenue', 'Yalpi tushum', 'som'], ['net_revenue', 'Sof natija', 'som'], ['prize_cost', 'Sovrinlar', 'som'],
    ['organizer_commission', 'Tashkilotchilarga', 'som'], ['payment_fee', "To'lov komissiyasi", 'som'],
    ['participant_retention', 'Qaytgan qatnashchilar', 'pct'], ['repeat_purchase_rate', 'Takroriy xarid', 'pct'],
  ] },
  { key: 'ads', title: 'Reklama', rows: [
    ['active_advertisers', 'Faol advertiserlar', 'n'], ['active_campaigns', 'Faol kampaniyalar', 'n'],
    ['gross_ad_revenue', 'Reklama tushumi', 'som'], ['impressions', "Ko'rsatishlar", 'n'], ['clicks', 'Bosishlar', 'n'],
    ['ctr', 'CTR', 'pct'], ['valid_leads', 'Valid lidlar', 'n'], ['cpl', 'CPL', 'som'],
    ['budget_utilization', 'Budjet ishlatilishi', 'pct'], ['avg_approval_hours', "O'rtacha tasdiq (soat)", 'h'],
    ['invalid_event_rate', "Noto'g'ri hodisalar", 'pct'], ['advertiser_retention', 'Advertiser retention', 'pct'],
  ] },
  { key: 'b2b', title: 'B2B / Hamkorlar', rows: [
    ['active_partners', 'Faol hamkorlar', 'n'], ['partner_attributed_revenue', 'Hamkor orqali tushum', 'som'],
    ['partner_commissions', 'Hamkor komissiyalari', 'som'], ['leads_delivered', 'Yetkazilgan lidlar', 'n'],
    ['valid_lead_rate', 'Valid lid ulushi', 'pct'], ['enrollments_confirmed', 'Tasdiqlangan ro\'yxat', 'n'],
    ['partner_renewal', 'Hamkor uzaytirishi', 'pct'],
  ] },
];

function show(v: Val, kind: Kind) {
  if (v === null || v === undefined) return 'N/A';
  if (kind === 'som') return `${Number(v).toLocaleString('uz-UZ', { maximumFractionDigits: 0 })} so'm`;
  if (kind === 'pct') return `${v}%`;
  return Number(v).toLocaleString('uz-UZ');
}

export default function BusinessKpis() {
  const [data, setData] = useState<Kpis | null>(null);
  useEffect(() => {
    apiFetch<Kpis>('/api/analytics/business/').then(setData)
      .catch((e) => toast.error(e instanceof Error ? e.message : 'Biznes KPI yuklanmadi'));
  }, []);

  if (!data) return null;
  return (
    <section className="space-y-4">
      <h2 className="text-lg font-semibold">Biznes KPI <span className="text-sm font-normal text-muted-foreground">· oxirgi {data.window_days} kun</span></h2>
      <div className="grid gap-4 lg:grid-cols-2">
        {GROUPS.map((g) => (
          <div key={g.key} className="rounded-2xl border border-border bg-[#0f1219] p-4">
            <h3 className="mb-3 text-sm font-semibold text-foreground">{g.title}</h3>
            <dl className="grid grid-cols-2 gap-x-4 gap-y-1.5 text-sm">
              {g.rows.map(([k, label, kind]) => (
                <div key={k} className="contents">
                  <dt className="text-muted-foreground" title={data.definitions[k] || undefined}>{label}</dt>
                  <dd className="text-right tabular-nums text-foreground">{show(data[g.key][k], kind)}</dd>
                </div>
              ))}
            </dl>
          </div>
        ))}
      </div>
      <p className="text-xs text-muted-foreground/75">Sichqonchani ko&apos;rsatkich nomi ustiga olib boring — manba va formula ko&apos;rinadi. N/A — ma&apos;lumot manbai hali yo&apos;q.</p>
    </section>
  );
}
