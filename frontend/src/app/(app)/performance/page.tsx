"use client";

import React from "react";
import { useQuery } from "@tanstack/react-query";
import { Gauge, Target, TrendingUp } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiFetch, buildFilterQuery } from "@/lib/api";
import { formatCurrency, formatNumber, formatPct } from "@/lib/format";
import { useAppStore } from "@/lib/store";
import { GlassTooltip } from "@/components/charts";
import { EmptyWorkspaceOnboarding } from "@/components/empty-workspace";
import { DashboardSkeleton, ErrorPanel, GlassCard, KpiCard, PageHeader, SectionTitle, StatusPill } from "@/components/glass-card";
import { PageTransition } from "@/components/page-transition";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyData = Record<string, any>;

export default function BusinessPerformancePage() {
  const { currency, activeDatasetId } = useAppStore();
  const { data, isLoading, error, refetch } = useQuery<AnyData>({
    queryKey: ["performance", activeDatasetId],
    queryFn: () => apiFetch(`/dashboard/performance${buildFilterQuery()}`),
  });

  if (isLoading) return <DashboardSkeleton />;
  if (error) return <ErrorPanel message={(error as Error).message} onRetry={() => refetch()} />;
  if (!data || data.empty) return <EmptyWorkspaceOnboarding state={data?.state === "no_dataset" ? "no_dataset" : "no_matching_records"} message={data?.message} />;

  const qv = data.quarterly_velocity;

  return (
    <PageTransition>
      <PageHeader
        title="Business Performance"
        description="Executive target-vs-actual scorecards, quarterly revenue velocity, and composite operational health."
      />

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-5">
        <KpiCard label="Recent 90D Revenue" value={formatCurrency(qv.recent_90d_revenue, currency, true)} delta={qv.qoq_revenue_growth_pct} deltaLabel="QoQ momentum" icon={TrendingUp} accent="sky" />
        <KpiCard label="Prior 90D Revenue" value={formatCurrency(qv.prior_90d_revenue, currency, true)} icon={Target} accent="indigo" />
        <KpiCard label="Recent 90D Orders" value={formatNumber(qv.recent_90d_orders)} delta={qv.qoq_orders_growth_pct} deltaLabel="order velocity" icon={Gauge} accent="emerald" />
        <KpiCard label="Overall Health Score" value={`${data.health_indicators?.[0]?.score ?? 0}/100`} subtitle={data.health_indicators?.[0]?.status} icon={Gauge} accent="violet" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 mb-5">
        <GlassCard>
          <SectionTitle title="Executive Scorecards" subtitle="Actual performance vs operational benchmarks" />
          <div className="space-y-4">
            {(data.scorecards || []).map((s: AnyData) => {
              const actualStr = s.unit === "currency" ? formatCurrency(s.actual, currency, true) : s.unit === "score" ? `${s.actual}` : formatPct(s.actual);
              const targetStr = s.unit === "currency" ? formatCurrency(s.target, currency, true) : s.unit === "score" ? `${s.target}` : formatPct(s.target);
              return (
                <div key={s.metric} className="rounded-xl border border-border/50 bg-background/40 p-3.5">
                  <div className="flex items-center justify-between gap-2 mb-1.5">
                    <span className="text-sm font-semibold">{s.metric}</span>
                    <StatusPill status={s.status} />
                  </div>
                  <div className="flex items-center justify-between text-xs text-muted-foreground mb-2">
                    <span>Actual: <strong className="text-foreground tabular-nums">{actualStr}</strong></span>
                    <span>Target: <strong className="tabular-nums">{targetStr}</strong></span>
                  </div>
                  <div className="h-2 rounded-full bg-muted overflow-hidden">
                    <div className="h-full rounded-full bg-gradient-to-r from-sky-400 to-emerald-400" style={{ width: `${Math.min(100, Math.max(4, s.attainment_pct))}%` }} />
                  </div>
                </div>
              );
            })}
          </div>
        </GlassCard>

        <GlassCard>
          <SectionTitle title="Monthly Net Revenue Momentum" subtitle="Historical pace across dataset window" />
          <div className="h-80">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.monthly_series}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" vertical={false} />
                <XAxis dataKey="month" tick={{ fontSize: 11, fill: "#94A3B8" }} axisLine={false} tickLine={false} />
                <YAxis tickFormatter={(v) => formatCurrency(v, currency, true)} tick={{ fontSize: 11, fill: "#94A3B8" }} axisLine={false} tickLine={false} width={68} />
                <Tooltip content={<GlassTooltip currency={currency} />} />
                <Bar dataKey="revenue" name="Net Revenue" fill="#38BDF8" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>
      </div>
    </PageTransition>
  );
}
