"use client";

import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Boxes, TrendingUp, AlertTriangle, Award } from "lucide-react";
import { Bar, ComposedChart, Line, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiFetch, buildFilterQuery } from "@/lib/api";
import { formatCurrency, formatNumber, formatPct } from "@/lib/format";
import { useAppStore } from "@/lib/store";
import { GlassTooltip } from "@/components/charts";
import { EmptyWorkspaceOnboarding } from "@/components/empty-workspace";
import { DashboardSkeleton, ErrorPanel, GlassCard, KpiCard, PageHeader, SectionTitle } from "@/components/glass-card";
import { PageTransition } from "@/components/page-transition";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyData = Record<string, any>;

export default function ProductIntelligencePage() {
  const { currency, activeDatasetId } = useAppStore();
  const [selectedCategory, setSelectedCategory] = useState("All");

  const { data, isLoading, error, refetch } = useQuery<AnyData>({
    queryKey: ["products", activeDatasetId, selectedCategory],
    queryFn: () => apiFetch(`/products/intelligence${buildFilterQuery({ category: selectedCategory })}`),
  });

  if (isLoading) return <DashboardSkeleton />;
  if (error) return <ErrorPanel message={(error as Error).message} onRetry={() => refetch()} />;
  if (!data || data.empty) return <EmptyWorkspaceOnboarding state={data?.state === "no_dataset" ? "no_dataset" : "no_matching_records"} message={data?.message} />;

  const topProd = data.products?.[0];
  const bestSeller = data.best_sellers?.[0];
  const worstMargin = data.underperforming?.[0];

  return (
    <PageTransition>
      <PageHeader
        title="Product Intelligence"
        description="Pareto 80/20 concentration, profitability ranking, return rates, and category-to-SKU drill-down."
        actions={
          <select
            value={selectedCategory}
            onChange={(e) => setSelectedCategory(e.target.value)}
            className="rounded-xl border border-border bg-background/70 px-3 py-2 text-xs font-medium min-h-[40px]"
          >
            <option value="All">All Categories</option>
            {(data.categories || []).map((c: AnyData) => (
              <option key={c.category} value={c.category}>{c.category}</option>
            ))}
          </select>
        }
      />

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-5">
        <KpiCard label="Total SKUs Analyzed" value={formatNumber(data.products.length)} icon={Boxes} accent="sky" />
        <KpiCard label="Top Revenue SKU" value={formatCurrency(topProd?.revenue, currency, true)} subtitle={topProd?.name} icon={Award} accent="emerald" />
        <KpiCard label="Most Units Sold" value={formatNumber(bestSeller?.units)} subtitle={bestSeller?.name} icon={TrendingUp} accent="indigo" />
        <KpiCard label="Lowest Margin Watch" value={worstMargin?.margin_pct !== null ? formatPct(worstMargin?.margin_pct) : "N/A"} subtitle={worstMargin?.name} icon={AlertTriangle} accent="amber" />
      </div>

      <GlassCard className="mb-5">
        <SectionTitle title="Pareto (80/20) Product Contribution" subtitle="Individual SKU revenue bars with cumulative revenue share curve" />
        <div className="h-80">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={data.pareto}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" vertical={false} />
              <XAxis dataKey="name" tick={{ fontSize: 10, fill: "#94A3B8" }} axisLine={false} tickLine={false} angle={-18} textAnchor="end" height={54} />
              <YAxis yAxisId="left" tickFormatter={(v) => formatCurrency(v, currency, true)} tick={{ fontSize: 10, fill: "#94A3B8" }} axisLine={false} tickLine={false} width={64} />
              <YAxis yAxisId="right" orientation="right" tickFormatter={(v) => `${v}%`} tick={{ fontSize: 10, fill: "#94A3B8" }} axisLine={false} tickLine={false} width={45} />
              <Tooltip content={<GlassTooltip currency={currency} />} />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              <Bar yAxisId="left" dataKey="revenue" name="Revenue" fill="#38BDF8" radius={[6, 6, 0, 0]} />
              <Line yAxisId="right" type="monotone" dataKey="cumulative_pct" name="Cumulative %" stroke="#34D399" strokeWidth={2.5} dot={{ r: 3 }} />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </GlassCard>

      <GlassCard>
        <SectionTitle title="Complete SKU Performance Catalog" subtitle="Click category selector above to drill down" />
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="text-left text-muted-foreground border-b border-border/60">
                <th className="py-2">Product</th>
                <th className="py-2">Category</th>
                <th className="py-2 text-right">Units</th>
                <th className="py-2 text-right">Revenue</th>
                <th className="py-2 text-right">Profit</th>
                <th className="py-2 text-right">Margin %</th>
                <th className="py-2 text-right">Return Rate</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border/40">
              {(data.products || []).map((p: AnyData) => (
                <tr key={p.product_id} className="hover:bg-muted/30">
                  <td className="py-2.5 font-medium pr-2">{p.name}</td>
                  <td className="py-2.5 text-muted-foreground pr-2">{p.category}</td>
                  <td className="py-2.5 text-right tabular-nums">{formatNumber(p.units)}</td>
                  <td className="py-2.5 text-right tabular-nums font-semibold">{formatCurrency(p.revenue, currency)}</td>
                  <td className="py-2.5 text-right tabular-nums">{p.profit !== null ? formatCurrency(p.profit, currency) : "N/A"}</td>
                  <td className={`py-2.5 text-right tabular-nums font-semibold ${p.margin_pct !== null && p.margin_pct < 15 ? "text-rose-400" : "text-emerald-400"}`}>
                    {p.margin_pct !== null ? formatPct(p.margin_pct) : "N/A"}
                  </td>
                  <td className="py-2.5 text-right tabular-nums text-amber-400">{formatPct(p.return_rate_pct)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </GlassCard>
    </PageTransition>
  );
}
