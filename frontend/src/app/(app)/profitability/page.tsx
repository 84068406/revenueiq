"use client";

import React from "react";
import { useQuery } from "@tanstack/react-query";
import { BarChart3, Percent, Target, TrendingUp } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Legend, Line, ComposedChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiFetch, buildFilterQuery } from "@/lib/api";
import { formatCurrency, formatPct } from "@/lib/format";
import { useAppStore } from "@/lib/store";
import { GlassTooltip } from "@/components/charts";
import { GlobalFilterBar } from "@/components/global-filters";
import { EmptyWorkspaceOnboarding } from "@/components/empty-workspace";
import { DashboardSkeleton, ErrorPanel, GlassCard, KpiCard, PageHeader, SectionTitle } from "@/components/glass-card";
import { PageTransition } from "@/components/page-transition";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyData = Record<string, any>;

export default function ProfitabilityPage() {
  const { filters, currency, activeDatasetId } = useAppStore();
  const { data, isLoading, error, refetch } = useQuery<AnyData>({
    queryKey: ["profitability", activeDatasetId, filters],
    queryFn: () => apiFetch(`/profitability/analytics${buildFilterQuery()}`),
  });

  if (isLoading) return <DashboardSkeleton />;
  if (error) return <ErrorPanel message={(error as Error).message} onRetry={() => refetch()} />;
  if (!data || data.empty) return <EmptyWorkspaceOnboarding state={data?.state === "no_dataset" ? "no_dataset" : "no_matching_records"} message={data?.message} />;

  const s = data.summary;

  return (
    <PageTransition>
      <PageHeader
        title="Profitability Analysis"
        description="Gross profit, net profit, COGS, break-even analysis, and SKU-level margin intelligence. Missing cost data is explicitly marked unavailable."
      />
      <GlobalFilterBar showChannel={false} />

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-5">
        <KpiCard label="Gross Profit" rawNumber={s.gross_profit} formatter={(v) => formatCurrency(v, currency, true)} subtitle={s.gross_margin_pct !== null ? `${formatPct(s.gross_margin_pct)} margin` : "Cost data required"} icon={TrendingUp} accent="emerald" />
        <KpiCard label="Net Profit" rawNumber={s.net_profit} formatter={(v) => formatCurrency(v, currency, true)} subtitle={s.net_margin_pct !== null ? `${formatPct(s.net_margin_pct)} margin` : "Expense data required"} icon={BarChart3} accent="sky" />
        <KpiCard label="Cost of Goods Sold" rawNumber={s.cogs} formatter={(v) => formatCurrency(v, currency, true)} subtitle={`Shipping: ${formatCurrency(s.shipping_costs, currency, true)}`} icon={Percent} accent="amber" />
        <KpiCard label="Break-Even Revenue" rawNumber={s.break_even_revenue} formatter={(v) => formatCurrency(v, currency, true)} subtitle={s.break_even_attainment_pct ? `${s.break_even_attainment_pct}% attained` : "Insufficient fixed cost data"} icon={Target} accent="violet" />
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 mb-5">
        <GlassCard className="xl:col-span-8">
          <SectionTitle title="Monthly Profit & Margin Trend" subtitle="Gross and net profitability over time" />
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={data.monthly_profit}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" vertical={false} />
                <XAxis dataKey="month" tick={{ fontSize: 11, fill: "#94A3B8" }} axisLine={false} tickLine={false} />
                <YAxis tickFormatter={(v) => formatCurrency(v, currency, true)} tick={{ fontSize: 11, fill: "#94A3B8" }} axisLine={false} tickLine={false} width={68} />
                <Tooltip content={<GlassTooltip currency={currency} />} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="gross_profit" name="Gross Profit" fill="#38BDF8" fillOpacity={0.75} radius={[6, 6, 0, 0]} />
                <Line type="monotone" dataKey="net_profit" name="Net Profit" stroke="#34D399" strokeWidth={2.5} dot={false} />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>

        <GlassCard className="xl:col-span-4">
          <SectionTitle title="Category Profitability" subtitle="Gross margin % by line of business" />
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.category_profitability} layout="vertical">
                <XAxis type="number" hide />
                <YAxis type="category" dataKey="category" width={120} tick={{ fontSize: 10, fill: "#94A3B8" }} axisLine={false} tickLine={false} />
                <Tooltip content={<GlassTooltip currency={currency} />} />
                <Bar dataKey="gross_profit" name="Gross Profit" fill="#34D399" radius={[0, 8, 8, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 mb-5">
        <GlassCard className="lg:col-span-2">
          <SectionTitle title="Product-Level Profitability Matrix" subtitle="Prevents double-counting of discounts, tax, and refunds" />
          <div className="overflow-x-auto max-h-80 overflow-y-auto">
            <table className="w-full text-xs">
              <thead className="sticky top-0 bg-card/90 backdrop-blur">
                <tr className="text-left text-muted-foreground border-b border-border/60">
                  <th className="py-2">Product</th>
                  <th className="py-2 text-right">Revenue</th>
                  <th className="py-2 text-right">COGS</th>
                  <th className="py-2 text-right">Gross Profit</th>
                  <th className="py-2 text-right">Margin %</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/40">
                {(data.product_profitability || []).map((p: AnyData) => (
                  <tr key={p.product_id} className="hover:bg-muted/30">
                    <td className="py-2.5 font-medium pr-2">{p.name}</td>
                    <td className="py-2.5 text-right tabular-nums">{formatCurrency(p.revenue, currency)}</td>
                    <td className="py-2.5 text-right tabular-nums text-muted-foreground">{formatCurrency(p.cogs, currency)}</td>
                    <td className="py-2.5 text-right tabular-nums font-semibold">{formatCurrency(p.gross_profit, currency)}</td>
                    <td className={`py-2.5 text-right tabular-nums font-semibold ${p.margin_pct < 15 ? "text-rose-400" : "text-emerald-400"}`}>{formatPct(p.margin_pct)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </GlassCard>

        <GlassCard>
          <SectionTitle title="Metric Definitions" subtitle="Transparent accounting formulas" />
          <div className="space-y-3">
            {(data.definitions || []).map((d: { metric: string; formula: string }) => (
              <div key={d.metric} className="rounded-xl border border-border/50 bg-background/40 p-3">
                <p className="text-xs font-semibold text-sky-400">{d.metric}</p>
                <p className="text-[11px] text-muted-foreground mt-1">{d.formula}</p>
              </div>
            ))}
          </div>
        </GlassCard>
      </div>
    </PageTransition>
  );
}
