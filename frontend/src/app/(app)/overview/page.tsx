"use client";

import React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  BarChart3,
  DollarSign,
  Percent,
  RefreshCcw,
  ShieldAlert,
  ShoppingCart,
  Sparkles,
  TrendingUp,
  Users,
  Wallet,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiFetch, buildFilterQuery } from "@/lib/api";
import { formatCurrency, formatNumber, formatPct } from "@/lib/format";
import { useAppStore } from "@/lib/store";
import { CHART_COLORS, GlassTooltip } from "@/components/charts";
import { GlobalFilterBar } from "@/components/global-filters";
import { EmptyWorkspaceOnboarding } from "@/components/empty-workspace";
import {
  DashboardSkeleton,
  ErrorPanel,
  GlassCard,
  KpiCard,
  PageHeader,
  SectionTitle,
  StatusPill,
} from "@/components/glass-card";
import { PageTransition } from "@/components/page-transition";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type OverviewData = Record<string, any>;

export default function ExecutiveOverviewPage() {
  const { filters, currency, activeDatasetId } = useAppStore();
  const qs = buildFilterQuery();

  const { data, isLoading, error, refetch } = useQuery<OverviewData>({
    queryKey: ["overview", activeDatasetId, filters],
    queryFn: () => apiFetch<OverviewData>(`/dashboard/overview${qs}`),
  });

  if (isLoading) return <DashboardSkeleton rows={3} />;
  if (error) return <ErrorPanel message={(error as Error).message} onRetry={() => refetch()} />;
  if (!data || data.empty) {
    const emptyState = data?.state === "no_matching_records" ? "no_matching_records" : "no_dataset";
    return (
      <PageTransition>
        <PageHeader title="Executive Overview" description="Financial telemetry, customer intelligence, and predictive analytics." />
        <EmptyWorkspaceOnboarding
          state={emptyState}
          message={data?.message}
          onResetFilters={() => useAppStore.getState().resetFilters()}
        />
      </PageTransition>
    );
  }

  const k = data.kpis;
  const ds = data.dataset;
  const yoyYears: string[] = data.yoy_years || [];

  return (
    <PageTransition>
      <PageHeader
        title="Executive Overview"
        description={`Real-time financial telemetry and business intelligence for ${ds.name}.`}
        badge={
          <div className="flex items-center gap-2">
            {ds.is_demo && <StatusPill status="demo" />}
            <span className="text-[11px] font-medium text-muted-foreground rounded-full border border-border px-2.5 py-0.5">
              Quality {ds.quality_score}%
            </span>
          </div>
        }
        actions={
          <Link
            href="/reports"
            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-sky-500 to-indigo-500 px-4 py-2 text-xs font-semibold text-white shadow-glow hover:opacity-95 transition min-h-[40px]"
          >
            Export Executive Report <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        }
      />

      <GlobalFilterBar options={data.filters} />

      {ds.has_date_data === false && (
        <div className="mb-4 rounded-xl border border-amber-500/25 bg-amber-500/8 px-4 py-2.5 text-xs text-amber-700 dark:text-amber-300">
          <strong>Undated dataset detected:</strong> This file does not contain a Transaction Date column. Cross-sectional revenue, profitability, product, and regional analytics are active; time-series growth trends and ML forecasting are disabled.
        </div>
      )}

      {/* 12 Executive KPIs */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4 mb-5">
        <KpiCard
          label="Total Net Revenue"
          rawNumber={k.total_revenue}
          formatter={(v) => formatCurrency(v, currency, true)}
          delta={k.revenue_growth_pct}
          deltaLabel="vs prior window"
          icon={DollarSign}
          accent="sky"
        />
        <KpiCard
          label="Gross Profit"
          rawNumber={k.gross_profit}
          formatter={(v) => formatCurrency(v, currency, true)}
          subtitle={k.gross_margin_pct !== null ? `${formatPct(k.gross_margin_pct)} gross margin` : "Requires cost data"}
          icon={TrendingUp}
          accent="emerald"
        />
        <KpiCard
          label="Net Profit"
          rawNumber={k.net_profit}
          formatter={(v) => formatCurrency(v, currency, true)}
          subtitle={k.net_margin_pct !== null ? `${formatPct(k.net_margin_pct)} net margin` : "Requires expense data"}
          icon={Activity}
          accent="indigo"
        />
        <KpiCard
          label="Total Expenses"
          rawNumber={k.total_expenses}
          formatter={(v) => formatCurrency(v, currency, true)}
          subtitle="OpEx + Shipping"
          icon={Wallet}
          accent="amber"
        />
        <KpiCard
          label="Profit Margin"
          rawNumber={k.net_margin_pct}
          formatter={(v) => formatPct(v)}
          subtitle="Net / Net Revenue"
          icon={Percent}
          accent="violet"
        />
        <KpiCard
          label="Revenue Growth"
          rawNumber={k.revenue_growth_pct}
          formatter={(v) => formatPct(v, true)}
          subtitle="Benchmark comparison"
          icon={Sparkles}
          accent="sky"
        />
        <KpiCard
          label="Total Orders"
          rawNumber={k.total_orders}
          formatter={(v) => formatNumber(Math.round(v))}
          delta={k.orders_growth_pct}
          deltaLabel="order velocity"
          icon={ShoppingCart}
          accent="emerald"
        />
        <KpiCard
          label="Average Order Value"
          rawNumber={k.avg_order_value}
          formatter={(v) => formatCurrency(v, currency)}
          subtitle="Per net order"
          icon={BarChart3}
          accent="indigo"
        />
        <KpiCard
          label="Active Customers"
          rawNumber={k.active_customers}
          formatter={(v) => formatNumber(Math.round(v))}
          subtitle="Unique accounts"
          icon={Users}
          accent="sky"
        />
        <KpiCard
          label="Retention Rate"
          rawNumber={k.retention_rate_pct}
          formatter={(v) => formatPct(v)}
          subtitle="Repeat purchasing accounts"
          icon={RefreshCcw}
          accent="emerald"
        />
        <KpiCard
          label="Refund Rate"
          rawNumber={k.refund_rate_pct}
          formatter={(v) => formatPct(v)}
          subtitle={formatCurrency(k.total_refunds, currency, true) + " refunded"}
          icon={AlertTriangle}
          accent="amber"
        />
        <KpiCard
          label="Open Revenue Leakage"
          rawNumber={k.revenue_leakage}
          formatter={(v) => formatCurrency(v, currency, true)}
          subtitle={`${formatPct(k.leakage_pct)} of gross sales`}
          icon={ShieldAlert}
          accent="rose"
        />
      </div>

      {/* Revenue vs Expenses + Monthly Trends */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 mb-5">
        <GlassCard className="xl:col-span-8">
          <SectionTitle
            title="Revenue vs Expenses & Net Profit"
            subtitle="Monthly net revenue trajectory compared against total operating costs"
            right={
              <Link href="/revenue" className="text-xs font-semibold text-sky-400 hover:underline">
                Deep Dive →
              </Link>
            }
          />
          <div className="h-72 sm:h-80 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={data.monthly_series} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
                <defs>
                  <linearGradient id="revGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#38BDF8" stopOpacity={0.38} />
                    <stop offset="95%" stopColor="#38BDF8" stopOpacity={0.02} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" vertical={false} />
                <XAxis dataKey="month" tick={{ fontSize: 11, fill: "#94A3B8" }} axisLine={false} tickLine={false} />
                <YAxis
                  tick={{ fontSize: 11, fill: "#94A3B8" }}
                  axisLine={false}
                  tickLine={false}
                  tickFormatter={(v) => formatCurrency(v, currency, true)}
                  width={68}
                />
                <Tooltip content={<GlassTooltip currency={currency} />} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Area type="monotone" dataKey="revenue" name="Net Revenue" stroke="#38BDF8" strokeWidth={2.5} fill="url(#revGrad)" />
                <Bar dataKey="expenses" name="Total Costs" fill="#818CF8" fillOpacity={0.65} radius={[6, 6, 0, 0]} maxBarSize={24} />
                <Line type="monotone" dataKey="net_profit" name="Net Profit" stroke="#34D399" strokeWidth={2.2} dot={false} />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>

        {/* Business Health + Forecast Summary */}
        <div className="xl:col-span-4 space-y-4">
          <GlassCard>
            <SectionTitle title="Business Health Indicators" subtitle="Composite 0–100 enterprise index" />
            <div className="space-y-3">
              {(data.health_indicators || []).map((h: { label: string; score: number; status: string }) => (
                <div key={h.label}>
                  <div className="flex items-center justify-between text-xs mb-1">
                    <span className="font-medium text-foreground">{h.label}</span>
                    <span className="tabular-nums font-semibold text-muted-foreground">
                      {h.score} <span className="text-[10px]">/100</span>
                    </span>
                  </div>
                  <div className="h-2 rounded-full bg-muted/70 overflow-hidden">
                    <div
                      className="h-full rounded-full bg-gradient-to-r from-sky-500 via-indigo-400 to-emerald-400 transition-all duration-500"
                      style={{ width: `${Math.min(100, Math.max(4, h.score))}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </GlassCard>

          <GlassCard>
            <SectionTitle
              title="ML Forecast Summary"
              subtitle={data.forecast_summary ? `Model: ${data.forecast_summary.model}` : "Run model training to forecast"}
              right={
                <Link href="/forecasting" className="text-xs font-semibold text-sky-400 hover:underline">
                  Forecast →
                </Link>
              }
            />
            {data.forecast_summary ? (
              <div className="space-y-2">
                <div className="text-2xl font-bold tabular-nums text-foreground">
                  {formatCurrency(data.forecast_summary.projected_revenue, currency, true)}
                </div>
                <p className="text-xs text-muted-foreground">
                  Next {data.forecast_summary.horizon_days} days projected revenue
                </p>
                <div className="rounded-xl bg-muted/50 px-3 py-2 text-[11px] flex justify-between">
                  <span className="text-muted-foreground">80% Interval</span>
                  <span className="font-semibold tabular-nums">
                    {formatCurrency(data.forecast_summary.lower_bound, currency, true)} –{" "}
                    {formatCurrency(data.forecast_summary.upper_bound, currency, true)}
                  </span>
                </div>
              </div>
            ) : (
              <Link
                href="/forecasting"
                className="inline-flex items-center gap-2 rounded-xl bg-sky-500/15 text-sky-400 px-3.5 py-2 text-xs font-semibold hover:bg-sky-500/20 transition"
              >
                <Sparkles className="h-3.5 w-3.5" /> Train Forecasting Pipeline
              </Link>
            )}
          </GlassCard>
        </div>
      </div>

      {/* Category, Region & YoY */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 mb-5">
        <GlassCard>
          <SectionTitle title="Revenue by Category" subtitle="Share of product revenue" />
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={data.by_category}
                  dataKey="revenue"
                  nameKey="category"
                  innerRadius={56}
                  outerRadius={88}
                  paddingAngle={3}
                >
                  {(data.by_category || []).map((_: unknown, idx: number) => (
                    <Cell key={idx} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip content={<GlassTooltip currency={currency} />} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>

        <GlassCard>
          <SectionTitle title="Revenue by Region" subtitle="Geographic contribution" />
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.by_region} layout="vertical" margin={{ left: 6, right: 16 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" horizontal={false} />
                <XAxis type="number" hide />
                <YAxis type="category" dataKey="region" width={110} tick={{ fontSize: 11, fill: "#94A3B8" }} axisLine={false} tickLine={false} />
                <Tooltip content={<GlassTooltip currency={currency} />} />
                <Bar dataKey="revenue" name="Revenue" radius={[0, 8, 8, 0]} maxBarSize={22}>
                  {(data.by_region || []).map((_: unknown, idx: number) => (
                    <Cell key={idx} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>

        <GlassCard>
          <SectionTitle title="Year-over-Year Comparison" subtitle="Monthly seasonal comparison" />
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.yoy_series}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" vertical={false} />
                <XAxis dataKey="month" tick={{ fontSize: 10, fill: "#94A3B8" }} axisLine={false} tickLine={false} />
                <YAxis hide />
                <Tooltip content={<GlassTooltip currency={currency} />} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                {yoyYears.map((yr, idx) => (
                  <Line
                    key={yr}
                    type="monotone"
                    dataKey={yr}
                    name={yr}
                    stroke={idx === 0 ? "#818CF8" : "#38BDF8"}
                    strokeWidth={2.3}
                    dot={false}
                  />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>
      </div>

      {/* Acquisition + Profitability Breakdown + Automated Insights */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 mb-5">
        <GlassCard>
          <SectionTitle title="Customer Acquisition Trend" subtitle="New accounts by first order month" />
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data.acquisition_series}>
                <defs>
                  <linearGradient id="acqGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#34D399" stopOpacity={0.4} />
                    <stop offset="95%" stopColor="#34D399" stopOpacity={0.02} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" vertical={false} />
                <XAxis dataKey="month" tick={{ fontSize: 10, fill: "#94A3B8" }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fontSize: 10, fill: "#94A3B8" }} axisLine={false} tickLine={false} width={34} />
                <Tooltip content={<GlassTooltip mode="number" />} />
                <Area type="monotone" dataKey="new_customers" name="New Customers" stroke="#34D399" fill="url(#acqGrad)" strokeWidth={2.2} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>

        <GlassCard>
          <SectionTitle title="Profitability Cost Split" subtitle="Revenue allocation structure" />
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.profitability_breakdown}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" vertical={false} />
                <XAxis dataKey="name" tick={{ fontSize: 10, fill: "#94A3B8" }} axisLine={false} tickLine={false} />
                <YAxis hide />
                <Tooltip content={<GlassTooltip currency={currency} />} />
                <Bar dataKey="value" name="Amount" radius={[8, 8, 0, 0]} maxBarSize={42}>
                  {(data.profitability_breakdown || []).map((_: unknown, idx: number) => (
                    <Cell key={idx} fill={["#818CF8", "#FBBF24", "#38BDF8", "#34D399"][idx % 4]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>

        <GlassCard>
          <SectionTitle
            title="Automated Insights"
            subtitle="Deterministic findings from live metrics"
            right={
              <Link href="/recommendations" className="text-xs font-semibold text-sky-400 hover:underline">
                All →
              </Link>
            }
          />
          <div className="space-y-2.5 max-h-56 overflow-y-auto pr-1">
            {(data.insights || []).map((ins: { title: string; detail: string; severity: string }, idx: number) => (
              <div key={idx} className="rounded-xl border border-border/60 bg-background/40 p-3">
                <div className="flex items-start justify-between gap-2">
                  <p className="text-xs font-semibold text-foreground">{ins.title}</p>
                  <StatusPill status={ins.severity} />
                </div>
                <p className="text-[11px] text-muted-foreground mt-1 leading-snug">{ins.detail}</p>
              </div>
            ))}
          </div>
        </GlassCard>
      </div>

      {/* Top & Underperforming Products */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 mb-5">
        <GlassCard>
          <SectionTitle title="Top-Performing Products" subtitle="Highest net line revenue" />
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-left text-muted-foreground border-b border-border/60">
                  <th className="py-2 font-medium">Product</th>
                  <th className="py-2 font-medium">Category</th>
                  <th className="py-2 font-medium text-right">Revenue</th>
                  <th className="py-2 font-medium text-right">Margin</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/40">
                {(data.top_products || []).map((p: { product_id: string; name: string; category: string; revenue: number; margin_pct: number | null }) => (
                  <tr key={p.product_id} className="hover:bg-muted/30 transition">
                    <td className="py-2.5 font-medium text-foreground pr-2">{p.name}</td>
                    <td className="py-2.5 text-muted-foreground pr-2">{p.category}</td>
                    <td className="py-2.5 text-right tabular-nums font-semibold">{formatCurrency(p.revenue, currency)}</td>
                    <td className="py-2.5 text-right tabular-nums text-emerald-400">{p.margin_pct !== null ? formatPct(p.margin_pct) : "N/A"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </GlassCard>

        <GlassCard>
          <SectionTitle title="Margin Watch — Underperforming" subtitle="Lowest gross margin SKUs requiring attention" />
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-left text-muted-foreground border-b border-border/60">
                  <th className="py-2 font-medium">Product</th>
                  <th className="py-2 font-medium text-right">Units</th>
                  <th className="py-2 font-medium text-right">Revenue</th>
                  <th className="py-2 font-medium text-right">Margin</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/40">
                {(data.underperforming_products || []).map((p: { product_id: string; name: string; units: number; revenue: number; margin_pct: number | null }) => (
                  <tr key={p.product_id} className="hover:bg-muted/30 transition">
                    <td className="py-2.5 font-medium text-foreground pr-2">{p.name}</td>
                    <td className="py-2.5 text-right tabular-nums text-muted-foreground">{formatNumber(p.units)}</td>
                    <td className="py-2.5 text-right tabular-nums">{formatCurrency(p.revenue, currency)}</td>
                    <td className="py-2.5 text-right tabular-nums font-semibold text-amber-400">
                      {p.margin_pct !== null ? formatPct(p.margin_pct) : "N/A"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </GlassCard>
      </div>

      {/* Recent Transactions */}
      <GlassCard>
        <SectionTitle
          title="Recent Transactions"
          subtitle="Latest records from active dataset"
          right={
            <Link href="/transactions" className="text-xs font-semibold text-sky-400 hover:underline">
              Explore All →
            </Link>
          }
        />
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="text-left text-muted-foreground border-b border-border/60">
                <th className="py-2 font-medium">Order ID</th>
                <th className="py-2 font-medium">Date</th>
                <th className="py-2 font-medium">Customer</th>
                <th className="py-2 font-medium">Region</th>
                <th className="py-2 font-medium">Channel</th>
                <th className="py-2 font-medium">Status</th>
                <th className="py-2 font-medium text-right">Net Amount</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border/40">
              {(data.recent_transactions || []).map((t: { id: string; external_order_id: string; order_date: string; customer_name: string; region: string; channel: string; status: string; amount: number }) => (
                <tr key={t.id} className="hover:bg-muted/30 transition">
                  <td className="py-2.5 font-mono text-[11px] text-sky-400 pr-2 whitespace-nowrap">{t.external_order_id}</td>
                  <td className="py-2.5 text-muted-foreground pr-2 whitespace-nowrap">{t.order_date}</td>
                  <td className="py-2.5 font-medium pr-2">{t.customer_name}</td>
                  <td className="py-2.5 text-muted-foreground pr-2">{t.region}</td>
                  <td className="py-2.5 text-muted-foreground pr-2">{t.channel}</td>
                  <td className="py-2.5 pr-2"><StatusPill status={t.status} /></td>
                  <td className="py-2.5 text-right tabular-nums font-semibold whitespace-nowrap">{formatCurrency(t.amount, currency)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </GlassCard>
    </PageTransition>
  );
}
