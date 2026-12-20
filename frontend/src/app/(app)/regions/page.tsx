"use client";

import React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Globe2, MapPin, TrendingUp, Users } from "lucide-react";
import { Area, AreaChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiFetch, buildFilterQuery } from "@/lib/api";
import { formatCurrency, formatNumber, formatPct } from "@/lib/format";
import { useAppStore } from "@/lib/store";
import { CHART_COLORS, GlassTooltip } from "@/components/charts";
import { EmptyWorkspaceOnboarding } from "@/components/empty-workspace";
import { DashboardSkeleton, ErrorPanel, GlassCard, KpiCard, PageHeader, SectionTitle } from "@/components/glass-card";
import { PageTransition } from "@/components/page-transition";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyData = Record<string, any>;

export default function RegionalAnalyticsPage() {
  const { currency, activeDatasetId } = useAppStore();
  const { data, isLoading, error, refetch } = useQuery<AnyData>({
    queryKey: ["regions", activeDatasetId],
    queryFn: () => apiFetch(`/regions/intelligence${buildFilterQuery()}`),
  });

  if (isLoading) return <DashboardSkeleton />;
  if (error) return <ErrorPanel message={(error as Error).message} onRetry={() => refetch()} />;
  if (!data || data.empty) return <EmptyWorkspaceOnboarding state={data?.state === "no_dataset" ? "no_dataset" : "no_matching_records"} message={data?.message} />;

  const topReg = data.regions?.[0];
  const maxRev = Math.max(...(data.regions || []).map((r: AnyData) => r.revenue), 1);

  return (
    <PageTransition>
      <PageHeader
        title="Regional Analytics"
        description="Geographical revenue distribution, regional profitability, country breakdown, and drill-down to transactions."
      />

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-5">
        <KpiCard label="Active Regions" value={formatNumber(data.regions.length)} icon={Globe2} accent="sky" />
        <KpiCard label="Top Market" value={topReg?.region || "—"} subtitle={`${formatPct(topReg?.share_pct)} share`} icon={MapPin} accent="emerald" />
        <KpiCard label="Top Market Revenue" value={formatCurrency(topReg?.revenue, currency, true)} icon={TrendingUp} accent="indigo" />
        <KpiCard label="Countries Served" value={formatNumber(data.countries.length)} icon={Users} accent="violet" />
      </div>

      {/* Interactive stylized global bubble visualization */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 mb-5">
        <GlassCard className="xl:col-span-7">
          <SectionTitle title="Global Revenue Distribution Map" subtitle="Bubble radius proportional to net regional revenue" />
          <div className="relative h-72 w-full rounded-2xl bg-gradient-to-br from-sky-950/30 via-indigo-950/20 to-emerald-950/20 border border-border/50 overflow-hidden">
            <svg viewBox="0 0 100 90" className="w-full h-full" preserveAspectRatio="xMidYMid meet">
              {/* Subtle latitude/longitude grid */}
              {[20, 40, 60, 80].map((y) => (
                <line key={y} x1="0" y1={y} x2="100" y2={y} stroke="rgba(148,163,184,0.12)" strokeDasharray="1.5 2" strokeWidth="0.3" />
              ))}
              {[20, 40, 60, 80].map((x) => (
                <line key={x} x1={x} y1="0" x2={x} y2="90" stroke="rgba(148,163,184,0.12)" strokeDasharray="1.5 2" strokeWidth="0.3" />
              ))}
              {(data.regions || []).map((r: AnyData, i: number) => {
                const rad = 5 + (r.revenue / maxRev) * 11;
                const color = CHART_COLORS[i % CHART_COLORS.length];
                return (
                  <g key={r.region}>
                    <circle cx={r.map_x} cy={r.map_y} r={rad + 2.5} fill={color} opacity="0.16" />
                    <circle cx={r.map_x} cy={r.map_y} r={rad} fill={color} opacity="0.65" stroke={color} strokeWidth="0.6" />
                    <text x={r.map_x} y={r.map_y - rad - 2} textAnchor="middle" fill="#E2E8F0" fontSize="2.9" fontWeight="600">
                      {r.region}
                    </text>
                    <text x={r.map_x} y={r.map_y + 1.1} textAnchor="middle" fill="#0F172A" fontSize="2.7" fontWeight="700">
                      {r.share_pct}%
                    </text>
                  </g>
                );
              })}
            </svg>
          </div>
        </GlassCard>

        <GlassCard className="xl:col-span-5">
          <SectionTitle title="Regional Monthly Trajectory" subtitle="Stacked revenue contribution by geography" />
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data.monthly_by_region}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" vertical={false} />
                <XAxis dataKey="month" tick={{ fontSize: 10, fill: "#94A3B8" }} axisLine={false} tickLine={false} />
                <YAxis hide />
                <Tooltip content={<GlassTooltip currency={currency} />} />
                <Legend wrapperStyle={{ fontSize: 10 }} />
                {(data.region_keys || []).map((rk: string, i: number) => (
                  <Area key={rk} type="monotone" stackId="1" dataKey={rk} stroke={CHART_COLORS[i % CHART_COLORS.length]} fill={CHART_COLORS[i % CHART_COLORS.length]} fillOpacity={0.35} />
                ))}
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <GlassCard>
          <SectionTitle title="Regional Performance Scorecard" />
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-left text-muted-foreground border-b border-border/60">
                  <th className="py-2">Region</th>
                  <th className="py-2 text-right">Orders</th>
                  <th className="py-2 text-right">Revenue</th>
                  <th className="py-2 text-right">Profit</th>
                  <th className="py-2 text-right">Margin</th>
                  <th className="py-2 text-right">Drill</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/40">
                {(data.regions || []).map((r: AnyData) => (
                  <tr key={r.region} className="hover:bg-muted/30">
                    <td className="py-2.5 font-medium">{r.region}</td>
                    <td className="py-2.5 text-right tabular-nums">{formatNumber(r.orders)}</td>
                    <td className="py-2.5 text-right tabular-nums font-semibold">{formatCurrency(r.revenue, currency)}</td>
                    <td className="py-2.5 text-right tabular-nums">{r.profit !== null ? formatCurrency(r.profit, currency) : "N/A"}</td>
                    <td className="py-2.5 text-right tabular-nums text-emerald-400">{r.margin_pct !== null ? formatPct(r.margin_pct) : "N/A"}</td>
                    <td className="py-2.5 text-right">
                      <Link href={`/transactions?region=${encodeURIComponent(r.region)}`} className="text-sky-400 hover:underline font-medium">
                        View →
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </GlassCard>

        <GlassCard>
          <SectionTitle title="Country Revenue Leaderboard" />
          <div className="overflow-x-auto max-h-72 overflow-y-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-left text-muted-foreground border-b border-border/60">
                  <th className="py-2">Country</th>
                  <th className="py-2">Region</th>
                  <th className="py-2 text-right">Customers</th>
                  <th className="py-2 text-right">Revenue</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/40">
                {(data.countries || []).map((c: AnyData) => (
                  <tr key={`${c.country}-${c.region}`} className="hover:bg-muted/30">
                    <td className="py-2 font-medium">{c.country}</td>
                    <td className="py-2 text-muted-foreground">{c.region}</td>
                    <td className="py-2 text-right tabular-nums">{c.customers}</td>
                    <td className="py-2 text-right tabular-nums font-semibold">{formatCurrency(c.revenue, currency)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </GlassCard>
      </div>
    </PageTransition>
  );
}
