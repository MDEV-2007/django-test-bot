'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import {
  Wallet, TrendingUp, Calendar, CreditCard, ArrowUpRight, CheckCircle2,
  Clock, AlertCircle, ShoppingBag, Globe, Send, RefreshCw, BarChart3,
} from 'lucide-react';
import { Area, AreaChart, CartesianGrid, XAxis, YAxis } from 'recharts';
import { toast } from 'sonner';
import { apiFetch } from '@/lib/api-client';
import PageHeader from '@/components/panel/PageHeader';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Progress } from '@/components/ui/progress';
import {
  ChartContainer, ChartTooltip, ChartTooltipContent, type ChartConfig,
} from '@/components/ui/chart';

type FinanceData = {
  summary: {
    total_revenue: number;
    today_revenue: number;
    month_revenue: number;
    approved_count: number;
    pending_count: number;
    avg_check: number;
  };
  daily_revenue: { date: string; amount: number; count: number }[];
  by_plan: { name: string; plan_type: string; amount: number; count: number }[];
  by_source: { source: string; label: string; amount: number; count: number }[];
  status_counts: {
    approved: number;
    pending: number;
    rejected: number;
    awaiting_screenshot: number;
  };
};

const chartConfig = {
  amount: { label: "Tushum (so'm)", color: '#6366f1' },
} satisfies ChartConfig;

export default function FinancePage() {
  const [data, setData] = useState<FinanceData | null>(null);
  const [loading, setLoading] = useState(true);

  function loadFinance() {
    setLoading(true);
    apiFetch<FinanceData>('/api/panel/finance/')
      .then((res) => {
        setData(res);
        setLoading(false);
      })
      .catch((e) => {
        toast.error(e instanceof Error ? e.message : "Moliya ma'lumotlarini yuklashda xatolik");
        setLoading(false);
      });
  }

  useEffect(() => {
    loadFinance();
  }, []);

  const summary = data?.summary;
  const dailySeries = data?.daily_revenue || [];
  const byPlan = data?.by_plan || [];
  const bySource = data?.by_source || [];
  const statusCounts = data?.status_counts;

  const totalPlanRevenue = byPlan.reduce((sum, p) => sum + p.amount, 0) || 1;
  const totalSourceRevenue = bySource.reduce((sum, s) => sum + s.amount, 0) || 1;

  return (
    <>
      <div className="space-y-6">
        <PageHeader
          title="Moliya va Daromad Analitikasi"
          description="Platformaning real tushumlari, o'sish sur'ati, tariflar va to'lov manbalari tahlili."
          actions={
            <div className="flex items-center gap-2">
              <Button
                variant="outline"
                size="sm"
                onClick={loadFinance}
                disabled={loading}
                className="gap-1.5 text-xs h-9 border-border bg-card text-foreground/85 hover:text-foreground"
              >
                <RefreshCw className={`size-3.5 ${loading ? 'animate-spin' : ''}`} /> Yangilash
              </Button>
              <Link href="/panel/payments">
                <Button size="sm" className="gap-1.5 text-xs h-9 bg-primary text-primary-foreground hover:bg-primary/90 font-medium">
                  <CreditCard className="size-3.5" /> Barcha To&apos;lovlar
                </Button>
              </Link>
            </div>
          }
        />

        {/* 4 ta asosiy moliyaviy KPI kartochkasi */}
        <div data-kpi-row className="grid grid-cols-2 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-xl border border-border bg-card p-5 shadow-xs">
            <div className="flex items-center gap-2 text-muted-foreground text-xs font-medium">
              <Wallet className="size-4 text-emerald-600" />
              <span>Jami Sof Tushum</span>
            </div>
            <p className="mt-2 tabular-nums text-2xl font-bold tracking-tight text-foreground">
              {(summary?.total_revenue || 0).toLocaleString('uz-UZ')} so&apos;m
            </p>
            <p className="mt-1 text-xs text-muted-foreground/75">{summary?.approved_count || 0} ta tasdiqlangan to&apos;lov</p>
          </div>

          <div className="rounded-xl border border-border bg-card p-5 shadow-xs">
            <div className="flex items-center gap-2 text-muted-foreground text-xs font-medium">
              <Calendar className="size-4 text-sky-600" />
              <span>Shu Oydagi Tushum</span>
            </div>
            <p className="mt-2 tabular-nums text-2xl font-bold tracking-tight text-foreground">
              {(summary?.month_revenue || 0).toLocaleString('uz-UZ')} so&apos;m
            </p>
            <p className="mt-1 text-xs text-muted-foreground/75">Oy boshidan buyon</p>
          </div>

          <div className="rounded-xl border border-border bg-card p-5 shadow-xs">
            <div className="flex items-center gap-2 text-muted-foreground text-xs font-medium">
              <TrendingUp className="size-4 text-amber-600" />
              <span>Bugungi Tushum</span>
            </div>
            <p className="mt-2 tabular-nums text-2xl font-bold tracking-tight text-foreground">
              {(summary?.today_revenue || 0).toLocaleString('uz-UZ')} so&apos;m
            </p>
            <p className="mt-1 text-xs text-muted-foreground/75">Bugun tasdiqlangan</p>
          </div>

          <div className="rounded-xl border border-border bg-card p-5 shadow-xs">
            <div className="flex items-center gap-2 text-muted-foreground text-xs font-medium">
              <CreditCard className="size-4 text-purple-600" />
              <span>O&apos;rtacha Chek (ARPU)</span>
            </div>
            <p className="mt-2 tabular-nums text-2xl font-bold tracking-tight text-foreground">
              {(summary?.avg_check || 0).toLocaleString('uz-UZ')} so&apos;m
            </p>
            <p className="mt-1 text-xs text-muted-foreground/75">Bitta to&apos;lovga to&apos;g&apos;ri keladi</p>
          </div>
        </div>

        {/* 30 Kunlik Daromad Grafigi */}
        <div className="rounded-xl border border-border bg-card p-5 shadow-xs">
          <div className="mb-4">
            <h3 className="text-base font-semibold text-foreground">30 Kunlik Daromad Dinamikasi</h3>
            <p className="text-xs text-muted-foreground mt-0.5">Kunlik tasdiqlangan tushumlar hajmi (so&apos;mda)</p>
          </div>

          {dailySeries.length > 0 && (
            <ChartContainer config={chartConfig} className="h-64 w-full">
              <AreaChart data={dailySeries} margin={{ left: -10, right: 10, top: 10, bottom: 0 }}>
                <defs>
                  <linearGradient id="revGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#6366f1" stopOpacity={0.4} />
                    <stop offset="95%" stopColor="#6366f1" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#EEF1F6" />
                <XAxis dataKey="date" stroke="#7A809C" fontSize={11} tickLine={false} axisLine={false} />
                <YAxis
                  stroke="#7A809C"
                  fontSize={11}
                  tickLine={false}
                  axisLine={false}
                  tickFormatter={(v) => `${(v / 1000).toFixed(0)}k`}
                />
                <ChartTooltip content={<ChartTooltipContent />} />
                <Area
                  type="monotone"
                  dataKey="amount"
                  stroke="#6366f1"
                  strokeWidth={2.5}
                  fillOpacity={1}
                  fill="url(#revGrad)"
                />
              </AreaChart>
            </ChartContainer>
          )}
        </div>

        {/* Ikki ustunli tahlil: Tariflar va Manbalar */}
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          {/* Tariflar bo'yicha tushum */}
          <div className="rounded-xl border border-border bg-card p-5 shadow-xs space-y-4">
            <div className="flex items-center justify-between border-b border-border pb-3">
              <div>
                <h3 className="text-sm font-semibold text-foreground">Tariflar Bo&apos;yicha Tushum</h3>
                <p className="text-xs text-muted-foreground mt-0.5">Qaysi tarif paketi eng ko&apos;p daromad keltirmoqda</p>
              </div>
              <ShoppingBag className="size-4 text-sky-600" />
            </div>

            <div className="space-y-4">
              {byPlan.map((p, i) => {
                const pct = Math.round((p.amount / totalPlanRevenue) * 100);
                return (
                  <div key={i} className="space-y-1.5">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-medium text-foreground">{p.name}</span>
                      <span className="font-mono text-muted-foreground">
                        {p.amount.toLocaleString()} so&apos;m ({pct}%) • {p.count} ta
                      </span>
                    </div>
                    <Progress value={pct} className="h-2 bg-[#1b202c]" />
                  </div>
                );
              })}
            </div>
          </div>

          {/* Manbalar va To'lov holatlari */}
          <div className="rounded-xl border border-border bg-card p-5 shadow-xs space-y-4">
            <div className="flex items-center justify-between border-b border-border pb-3">
              <div>
                <h3 className="text-sm font-semibold text-foreground">To&apos;lov Manbalari & Voronka</h3>
                <p className="text-xs text-muted-foreground mt-0.5">Web ilova va Telegram bot orqali tushumlar</p>
              </div>
              <Globe className="size-4 text-emerald-600" />
            </div>

            <div className="space-y-3">
              {bySource.map((s, i) => {
                const pct = Math.round((s.amount / totalSourceRevenue) * 100);
                return (
                  <div key={i} className="flex items-center justify-between p-3 rounded-xl bg-muted border border-border">
                    <div className="flex items-center gap-2.5">
                      {s.source === 'bot' ? (
                        <Send className="size-4 text-sky-600" />
                      ) : (
                        <Globe className="size-4 text-emerald-600" />
                      )}
                      <div>
                        <p className="text-xs font-semibold text-foreground">{s.label}</p>
                        <p className="text-[12px] text-muted-foreground">{s.count} ta muvaffaqiyatli to&apos;lov</p>
                      </div>
                    </div>
                    <div className="text-right">
                      <p className="font-mono text-xs font-bold text-foreground">{s.amount.toLocaleString()} so&apos;m</p>
                      <p className="text-[12px] text-muted-foreground font-mono">{pct}% ulush</p>
                    </div>
                  </div>
                );
              })}

              <div className="grid grid-cols-3 gap-2 pt-2">
                <div className="rounded-xl border border-emerald-900/40 bg-emerald-950/20 p-3 text-center">
                  <p className="text-[12px] text-emerald-600 font-medium">Tasdiqlangan</p>
                  <p className="font-mono text-lg font-bold text-emerald-700 mt-0.5">{statusCounts?.approved || 0}</p>
                </div>
                <div className="rounded-xl border border-amber-900/40 bg-amber-950/20 p-3 text-center">
                  <p className="text-[12px] text-amber-600 font-medium">Kutayotgan</p>
                  <p className="font-mono text-lg font-bold text-amber-700 mt-0.5">{statusCounts?.pending || 0}</p>
                </div>
                <div className="rounded-xl border border-rose-900/40 bg-rose-950/20 p-3 text-center">
                  <p className="text-[12px] text-rose-600 font-medium">Rad etilgan</p>
                  <p className="font-mono text-lg font-bold text-rose-700 mt-0.5">{statusCounts?.rejected || 0}</p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </>
  );
}
