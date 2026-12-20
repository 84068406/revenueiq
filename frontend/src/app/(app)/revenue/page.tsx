"use client";

import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Repeat, TrendingUp, Layers, Users } from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiFetch, buildFilterQuery } from "@/lib/api";
import { formatCurrency, formatPct } from "@/lib/format";
import { useAppStore } from "@/lib/store";
import { CHART_COLORS, GlassTooltip } from "@/components/charts";
import { GlobalFilterBar } from "@/components/global-filters";
import { EmptyWorkspaceOnboarding } from "@/components/empty-workspace";
import { DashboardSkeleton, ErrorPanel, GlassCard, KpiCard, PageHeader, SectionTitle } from "@/components/glass-card";
import { PageTransition } from "@/components/page-transition";
import { cn } from "@/lib/utils";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyData = Record<string, any>;

export default function RevenueAnalyticsPage() {
  const { filters, currency, activeDatasetId } = useAppStore();
  const [granularity, setGranularity] = useState<"daily" | "weekly" | "monthly" | "quarterly" | "yearly">("monthly");

  const { data, isLoading, error, refetch } = useQuery<AnyData>({
    queryKey: ["revenue", activeDatasetId, filters, granularity],
    queryFn: () => apiFetch(`/revenue/analytics${buildFilterQuery({ granularity })}`),
  });

  if (isLoading) return <DashboardSkeleton />;
  if (error) return <ErrorPanel message={(error as Error).message} onRetry={() => refetch()} />;
  if (!data || data.empty) return <EmptyWorkspaceOnboarding state={data?.state === "no_dataset" ? "no_dataset" : "no_matching_records"} message={data?.message} />;

  const s = data.summary;

  return (
    <PageTransition>
      <PageHeader
        title="Revenue Analytics"
        description="Multi-granularity revenue trends, recurring vs non-recurring mix, waterfall reconciliation, seasonality, and customer concentration."
        actions={
          <div className="flex items-center rounded-xl bg-muted/60 p-1 gap-0.5">
            {(["daily", "weekly", "monthly", "quarterly", "yearly"] as const).map((g) => (
              <button
                key={g}
                onClick={() => setGranularity(g)}
                className={cn(
                  "px-3 py-1.5 rounded-lg text-xs font-medium capitalize transition min-h-[34px]",
                  granularity === g ? "bg-primary text-primary-foreground shadow-sm" : "text-muted-foreground hover:text-foreground"
                )}
              >
                {g}
              </button>
            ))}
          </div>
        }
      />

      <GlobalFilterBar />

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-5">
        <KpiCard label="Total Net Revenue" value={formatCurrency(s.total_revenue, currency, true)} icon={TrendingUp} accent="sky" subtitle={`AOV ${formatCurrency(s.avg_order_value, currency)}`} />
        <KpiCard label="Recurring Revenue" value={formatCurrency(s.recurring_revenue, currency, true)} icon={Repeat} accent="emerald" subtitle={`${formatPct(s.recurring_share_pct)} share`} />
        <KpiCard label="Non-Recurring Revenue" value={formatCurrency(s.non_recurring_revenue, currency, true)} icon={Layers} accent="violet" />
        <KpiCard label="Top-10 Concentration" value={formatPct(s.top_10_customer_concentration_pct)} icon={Users} accent="amber" subtitle="Share of revenue from top 10 accounts" />
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 mb-5">
        <GlassCard className="xl:col-span-8">
          <SectionTitle title={`Recurring vs Non-Recurring Revenue (${granularity})`} subtitle="Stacked revenue stream trend" />
          <div className="h-80">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data.series}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" vertical={false} />
                <XAxis dataKey="period" tick={{ fontSize: 11, fill: "#94A3B8" }} axisLine={false} tickLine={false} />
                <YAxis tickFormatter={(v) => formatCurrency(v, currency, true)} tick={{ fontSize: 11, fill: "#94A3B8" }} axisLine={false} tickLine={false} width={68} />
                <Tooltip content={<GlassTooltip currency={currency} />} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Area type="monotone" stackId="1" dataKey="recurring" name="Recurring" stroke="#38BDF8" fill="#38BDF8" fillOpacity={0.35} strokeWidth={2} />
                <Area type="monotone" stackId="1" dataKey="non_recurring" name="Non-Recurring" stroke="#818CF8" fill="#818CF8" fillOpacity={0.35} strokeWidth={2} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>

        <GlassCard className="xl:col-span-4">
          <SectionTitle title="Revenue Waterfall" subtitle="Gross sales → Net revenue reconciliation" />
          <div className="h-80">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.waterfall}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" vertical={false} />
                <XAxis dataKey="stage" tick={{ fontSize: 10, fill: "#94A3B8" }} axisLine={false} tickLine={false} />
                <YAxis hide />
                <Tooltip content={<GlassTooltip currency={currency} />} />
                <Bar dataKey="amount" name="Amount" radius={[8, 8, 8, 8]}>
                  {(data.waterfall || []).map((w: { type: string }, idx: number) => (
                    <Cell key={idx} fill={w.type === "negative" ? "#F43F5E" : w.type === "end" ? "#34D399" : "#38BDF8"} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <GlassCard>
          <SectionTitle title="Revenue by Channel" />
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.by_channel} layout="vertical">
                <XAxis type="number" hide />
                <YAxis type="category" dataKey="channel" width={110} tick={{ fontSize: 11, fill: "#94A3B8" }} axisLine={false} tickLine={false} />
                <Tooltip content={<GlassTooltip currency={currency} />} />
                <Bar dataKey="revenue" name="Revenue" radius={[0, 8, 8, 0]}>
                  {(data.by_channel || []).map((_: unknown, idx: number) => (
                    <Cell key={idx} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>

        <GlassCard>
          <SectionTitle title="Seasonality Index" subtitle="100 = average monthly order value" />
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.seasonality}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" vertical={false} />
                <XAxis dataKey="month" tick={{ fontSize: 10, fill: "#94A3B8" }} axisLine={false} tickLine={false} />
                <YAxis hide />
                <Tooltip content={<GlassTooltip mode="number" />} />
                <Bar dataKey="index" name="Seasonality Index" fill="#818CF8" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>

        <GlassCard>
          <SectionTitle title="Top Customers by Revenue" subtitle="Revenue concentration leaders" />
          <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
            {(data.top_customers || []).map((c: AnyData) => (
              <div key={c.customer_id} className="flex items-center justify-between text-xs py-1.5 border-b border-border/40 last:border-0">
                <span className="font-medium truncate pr-2">{c.name}</span>
                <div className="text-right shrink-0 tabular-nums">
                  <span className="font-semibold">{formatCurrency(c.revenue, currency)}</span>
                  <span className="text-muted-foreground ml-2">{c.share_pct}%</span>
                </div>
              </div>
            ))}
          </div>
        </GlassCard>
      </div>
    </PageTransition>
  );
}
