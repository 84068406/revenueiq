"use client";

import React from "react";
import { useQuery } from "@tanstack/react-query";
import { Award, RefreshCcw, UserCheck, Users } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from "recharts";
import { apiFetch, buildFilterQuery } from "@/lib/api";
import { formatCurrency, formatNumber, formatPct } from "@/lib/format";
import { useAppStore } from "@/lib/store";
import { CHART_COLORS, GlassTooltip } from "@/components/charts";
import { EmptyWorkspaceOnboarding } from "@/components/empty-workspace";
import { DashboardSkeleton, ErrorPanel, GlassCard, KpiCard, PageHeader, SectionTitle, StatusPill } from "@/components/glass-card";
import { PageTransition } from "@/components/page-transition";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyData = Record<string, any>;

export default function CustomerIntelligencePage() {
  const { currency, activeDatasetId } = useAppStore();
  const { data, isLoading, error, refetch } = useQuery<AnyData>({
    queryKey: ["customers", activeDatasetId],
    queryFn: () => apiFetch(`/customers/intelligence${buildFilterQuery()}`),
  });

  if (isLoading) return <DashboardSkeleton rows={3} />;
  if (error) return <ErrorPanel message={(error as Error).message} onRetry={() => refetch()} />;
  if (!data || data.empty) {
    return (
      <PageTransition>
        <PageHeader title="Customer Intelligence" description="RFM segmentation, K-Means clustering, CLV, and cohort retention analysis." />
        <EmptyWorkspaceOnboarding
          state={data?.state === "unsupported_module" ? "unsupported_module" : "no_dataset"}
          message={data?.message}
        />
      </PageTransition>
    );
  }

  const s = data.summary;
  const clusterNames: string[] = Array.from(new Set((data.clusters || []).map((c: AnyData) => c.cluster as string)));

  return (
    <PageTransition>
      <PageHeader
        title="Customer Intelligence"
        description="RFM segmentation, scikit-learn K-Means clustering, CLV estimation, cohort retention heatmaps, and churn-risk scoring."
      />

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-5">
        <KpiCard label="Total Customers" value={formatNumber(s.total_customers)} subtitle={`${s.champions_count} Champions`} icon={Users} accent="sky" />
        <KpiCard label="Average CLV" value={formatCurrency(s.avg_clv, currency)} subtitle={`Avg Spend: ${formatCurrency(s.avg_customer_spend, currency)}`} icon={Award} accent="emerald" />
        <KpiCard label="Repeat Purchase Rate" value={formatPct(s.repeat_purchase_rate_pct)} subtitle={`Avg ${s.avg_purchase_frequency} orders/acct`} icon={RefreshCcw} accent="indigo" />
        <KpiCard label="90-Day Active Retention" value={formatPct(s.retention_rate_pct)} subtitle={`${s.at_risk_count} At-Risk accounts`} icon={UserCheck} accent="amber" />
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 mb-5">
        <GlassCard className="xl:col-span-6">
          <SectionTitle title="Revenue by RFM Segment" subtitle="Quantile-scored Recency, Frequency & Monetary tiers" />
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.segments} layout="vertical">
                <XAxis type="number" hide />
                <YAxis type="category" dataKey="segment" width={135} tick={{ fontSize: 11, fill: "#94A3B8" }} axisLine={false} tickLine={false} />
                <Tooltip content={<GlassTooltip currency={currency} />} />
                <Bar dataKey="revenue" name="Segment Revenue" radius={[0, 8, 8, 0]}>
                  {(data.segments || []).map((_: unknown, idx: number) => (
                    <Cell key={idx} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>

        <GlassCard className="xl:col-span-6">
          <SectionTitle title="K-Means Customer Clusters" subtitle="Standardized Frequency vs Recency (bubble = Monetary value)" />
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <ScatterChart margin={{ top: 10, right: 16, bottom: 10, left: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" />
                <XAxis type="number" dataKey="recency_days" name="Recency (days)" tick={{ fontSize: 11, fill: "#94A3B8" }} />
                <YAxis type="number" dataKey="frequency" name="Orders" tick={{ fontSize: 11, fill: "#94A3B8" }} width={40} />
                <ZAxis type="number" dataKey="monetary" range={[40, 320]} />
                <Tooltip cursor={{ strokeDasharray: "3 3" }} content={<GlassTooltip mode="number" />} />
                {clusterNames.map((cname, i) => (
                  <Scatter
                    key={cname}
                    name={cname}
                    data={(data.clusters || []).filter((c: AnyData) => c.cluster === cname)}
                    fill={CHART_COLORS[i % CHART_COLORS.length]}
                    fillOpacity={0.78}
                  />
                ))}
              </ScatterChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>
      </div>

      {/* Cohort Retention Heatmap */}
      <GlassCard className="mb-5">
        <SectionTitle title="Cohort Retention Heatmap" subtitle="Percentage of customers returning in subsequent months (M0 = acquisition month)" />
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="text-muted-foreground border-b border-border/60">
                <th className="py-2 text-left">Cohort</th>
                <th className="py-2 text-right pr-3">Size</th>
                {["M0", "M1", "M2", "M3", "M4", "M5"].map((m) => (
                  <th key={m} className="py-2 text-center">{m}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {(data.cohorts || []).map((c: { cohort: string; size: number; retention: (number | null)[] }) => (
                <tr key={c.cohort} className="border-b border-border/30 last:border-0">
                  <td className="py-2 font-mono font-medium">{c.cohort}</td>
                  <td className="py-2 text-right pr-3 tabular-nums text-muted-foreground">{c.size}</td>
                  {c.retention.map((val, idx) => (
                    <td key={idx} className="p-1 text-center">
                      {val === null ? (
                        <span className="text-muted-foreground/40">—</span>
                      ) : (
                        <div
                          className="rounded-lg py-1.5 font-semibold tabular-nums"
                          style={{
                            backgroundColor: `rgba(56, 189, 248, ${Math.max(0.08, val / 115)})`,
                            color: val > 55 ? "#0B1120" : undefined,
                          }}
                        >
                          {val.toFixed(0)}%
                        </div>
                      )}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </GlassCard>

      {/* Methodology Note + Customer Table */}
      <GlassCard className="mb-5">
        <p className="text-xs text-muted-foreground leading-relaxed">
          <strong className="text-sky-400">Methodology:</strong> {data.methodology}
        </p>
      </GlassCard>

      <GlassCard>
        <SectionTitle title="High-Value Customer Directory" subtitle="Ranked by total net lifetime spend" />
        <div className="overflow-x-auto max-h-96 overflow-y-auto">
          <table className="w-full text-xs">
            <thead className="sticky top-0 bg-card/95 backdrop-blur">
              <tr className="text-left text-muted-foreground border-b border-border/60">
                <th className="py-2">Customer</th>
                <th className="py-2">Segment</th>
                <th className="py-2">RFM</th>
                <th className="py-2 text-right">Orders</th>
                <th className="py-2 text-right">Revenue</th>
                <th className="py-2 text-right">Est. CLV</th>
                <th className="py-2 text-right">Churn Risk</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border/40">
              {(data.customers || []).slice(0, 40).map((c: AnyData) => (
                <tr key={c.customer_id} className="hover:bg-muted/30">
                  <td className="py-2.5 font-medium pr-2">
                    <div>{c.name}</div>
                    <div className="text-[10px] text-muted-foreground">{c.region} · {c.tier}</div>
                  </td>
                  <td className="py-2.5 pr-2"><StatusPill status={c.segment} /></td>
                  <td className="py-2.5 font-mono text-sky-400">{c.rfm_score}</td>
                  <td className="py-2.5 text-right tabular-nums">{c.frequency}</td>
                  <td className="py-2.5 text-right tabular-nums font-semibold">{formatCurrency(c.monetary, currency)}</td>
                  <td className="py-2.5 text-right tabular-nums text-emerald-400">{formatCurrency(c.clv, currency)}</td>
                  <td className={`py-2.5 text-right tabular-nums font-semibold ${c.churn_risk_score > 65 ? "text-rose-400" : c.churn_risk_score > 35 ? "text-amber-400" : "text-emerald-400"}`}>
                    {c.churn_risk_score}%
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </GlassCard>
    </PageTransition>
  );
}
