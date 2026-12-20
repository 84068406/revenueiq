"use client";

import React from "react";
import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, LineChart, Percent, ShoppingCart } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiFetch, buildFilterQuery } from "@/lib/api";
import { formatCurrency, formatNumber, formatPct } from "@/lib/format";
import { useAppStore } from "@/lib/store";
import { CHART_COLORS, GlassTooltip } from "@/components/charts";
import { GlobalFilterBar } from "@/components/global-filters";
import { EmptyWorkspaceOnboarding } from "@/components/empty-workspace";
import { DashboardSkeleton, ErrorPanel, GlassCard, KpiCard, PageHeader, SectionTitle } from "@/components/glass-card";
import { PageTransition } from "@/components/page-transition";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyData = Record<string, any>;

export default function SalesAnalyticsPage() {
  const { filters, currency, activeDatasetId } = useAppStore();
  const { data, isLoading, error, refetch } = useQuery<AnyData>({
    queryKey: ["sales", activeDatasetId, filters],
    queryFn: () => apiFetch(`/sales/analytics${buildFilterQuery()}`),
  });

  if (isLoading) return <DashboardSkeleton />;
  if (error) return <ErrorPanel message={(error as Error).message} onRetry={() => refetch()} />;
  if (!data || data.empty) return <EmptyWorkspaceOnboarding state={data?.state === "no_dataset" ? "no_dataset" : "no_matching_records"} message={data?.message} />;
  const s = data.summary;

  return (
    <PageTransition>
      <PageHeader
        title="Sales Analytics"
        description="Channel velocity, day-of-week demand cadence, order size distribution, and discount effectiveness."
      />
      <GlobalFilterBar showCategory={false} showChannel={false} />

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-5">
        <KpiCard label="Total Orders" value={formatNumber(s.total_orders)} icon={ShoppingCart} accent="sky" />
        <KpiCard label="Completed Orders" value={formatNumber(s.completed_orders)} subtitle={`${formatNumber(s.refunded_orders)} refunded/partial`} icon={CheckCircle2} accent="emerald" />
        <KpiCard label="Avg Order Value" value={formatCurrency(s.avg_order_value, currency)} icon={LineChart} accent="indigo" />
        <KpiCard label="Avg Discount Rate" value={formatPct(s.avg_discount_pct)} icon={Percent} accent="amber" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 mb-5">
        <GlassCard>
          <SectionTitle title="Revenue by Day of Week" subtitle="Weekly order velocity cadence" />
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.by_dow}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" vertical={false} />
                <XAxis dataKey="day" tick={{ fontSize: 11, fill: "#94A3B8" }} axisLine={false} tickLine={false} />
                <YAxis tickFormatter={(v) => formatCurrency(v, currency, true)} tick={{ fontSize: 11, fill: "#94A3B8" }} axisLine={false} tickLine={false} width={68} />
                <Tooltip content={<GlassTooltip currency={currency} />} />
                <Bar dataKey="revenue" name="Revenue" fill="#38BDF8" radius={[8, 8, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>

        <GlassCard>
          <SectionTitle title="Order Size Distribution" subtitle="Revenue across deal size buckets" />
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.order_distribution}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" vertical={false} />
                <XAxis dataKey="bucket" tick={{ fontSize: 11, fill: "#94A3B8" }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fontSize: 11, fill: "#94A3B8" }} axisLine={false} tickLine={false} width={45} />
                <Tooltip content={<GlassTooltip mode="number" />} />
                <Bar dataKey="orders" name="Orders" radius={[8, 8, 0, 0]}>
                  {(data.order_distribution || []).map((_: unknown, i: number) => (
                    <Cell key={i} fill={CHART_COLORS[i % CHART_COLORS.length]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <GlassCard>
          <SectionTitle title="Sales Channel Scorecard" />
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-left text-muted-foreground border-b border-border/60">
                  <th className="py-2">Channel</th>
                  <th className="py-2 text-right">Orders</th>
                  <th className="py-2 text-right">Revenue</th>
                  <th className="py-2 text-right">Discount %</th>
                  <th className="py-2 text-right">Refund %</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/40">
                {(data.by_channel || []).map((c: AnyData) => (
                  <tr key={c.channel} className="hover:bg-muted/30">
                    <td className="py-2.5 font-medium">{c.channel}</td>
                    <td className="py-2.5 text-right tabular-nums text-muted-foreground">{formatNumber(c.orders)}</td>
                    <td className="py-2.5 text-right tabular-nums font-semibold">{formatCurrency(c.revenue, currency)}</td>
                    <td className="py-2.5 text-right tabular-nums text-amber-400">{formatPct(c.discount_rate_pct)}</td>
                    <td className="py-2.5 text-right tabular-nums text-rose-400">{formatPct(c.refund_rate_pct)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </GlassCard>

        <GlassCard>
          <SectionTitle title="Discount Band Impact" subtitle="Average net order value by discount tier" />
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.discount_impact}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" vertical={false} />
                <XAxis dataKey="band" tick={{ fontSize: 10, fill: "#94A3B8" }} axisLine={false} tickLine={false} />
                <YAxis hide />
                <Tooltip content={<GlassTooltip currency={currency} />} />
                <Bar dataKey="avg_order" name="Avg Net Order" fill="#34D399" radius={[8, 8, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>
      </div>
    </PageTransition>
  );
}
