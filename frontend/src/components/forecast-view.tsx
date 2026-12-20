"use client";

import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Cpu, RefreshCw, Sparkles, TrendingUp, CheckCircle2 } from "lucide-react";
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { toast } from "sonner";
import { apiFetch, buildFilterQuery } from "@/lib/api";
import { formatCurrency, formatNumber, formatPct } from "@/lib/format";
import { useAppStore } from "@/lib/store";
import { GlassTooltip } from "@/components/charts";
import { EmptyWorkspaceOnboarding } from "@/components/empty-workspace";
import { DashboardSkeleton, ErrorPanel, GlassCard, KpiCard, PageHeader, SectionTitle, StatusPill } from "@/components/glass-card";
import { PageTransition } from "@/components/page-transition";
import { cn } from "@/lib/utils";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyData = Record<string, any>;

const HORIZONS = [
  { days: 7, label: "7 Days" },
  { days: 30, label: "30 Days" },
  { days: 90, label: "90 Days" },
  { days: 180, label: "6 Months" },
  { days: 365, label: "12 Months" },
];

export function ForecastView({ target, title, description }: { target: "revenue" | "orders"; title: string; description: string }) {
  const { currency, activeDatasetId, user, uiMode } = useAppStore();
  const qc = useQueryClient();
  const [horizonDays, setHorizonDays] = useState(90);
  const [showTech, setShowTech] = useState(false);
  const canTrain = user && ["admin", "manager", "analyst"].includes(user.role);
  const isCurrency = target === "revenue";

  const { data, isLoading, error, refetch } = useQuery<AnyData>({
    queryKey: ["forecast", target, horizonDays, activeDatasetId],
    queryFn: () => apiFetch(`/forecasting/latest${buildFilterQuery({ target, horizon_days: horizonDays })}`),
  });

  const trainMutation = useMutation({
    mutationFn: () =>
      apiFetch<AnyData>("/forecasting/train", {
        method: "POST",
        body: JSON.stringify({ dataset_id: activeDatasetId, target, horizon_days: horizonDays }),
      }),
    onSuccess: (res) => {
      if (res.error) toast.error(res.error);
      else toast.success(`Trained & selected ${res.selected_model}`);
      qc.invalidateQueries({ queryKey: ["forecast", target, horizonDays] });
      qc.invalidateQueries({ queryKey: ["overview"] });
    },
    onError: (err) => toast.error((err as Error).message),
  });

  if (isLoading) return <DashboardSkeleton />;
  if (error) return <ErrorPanel message={(error as Error).message} onRetry={() => refetch()} />;
  if (data?.error || data?.empty) {
    const mode = data?.state === "unsupported_module" ? "unsupported_module" : "no_dataset";
    return (
      <PageTransition>
        <PageHeader title={title} description={description} />
        <EmptyWorkspaceOnboarding state={mode} message={data?.error || data?.message} />
      </PageTransition>
    );
  }

  const s = data?.summary || {};
  const m = data?.metrics || {};
  const fmtVal = (v: number | null | undefined, compact = true) =>
    isCurrency ? formatCurrency(v, currency, compact) : formatNumber(Math.round(v || 0));

  return (
    <PageTransition>
      <PageHeader
        title={title}
        description={description}
        badge={data?.selected_model ? <span className="rounded-full bg-indigo-500/15 text-indigo-300 px-3 py-0.5 text-[11px] font-semibold ring-1 ring-indigo-400/30">{data.selected_model}</span> : null}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <div className="flex items-center rounded-xl bg-muted/60 p-0.5 gap-0.5">
              {HORIZONS.map((h) => (
                <button
                  key={h.days}
                  onClick={() => setHorizonDays(h.days)}
                  className={cn(
                    "px-2.5 py-1.5 rounded-lg text-xs font-medium transition min-h-[34px]",
                    horizonDays === h.days ? "bg-primary text-primary-foreground shadow-sm" : "text-muted-foreground hover:text-foreground"
                  )}
                >
                  {h.label}
                </button>
              ))}
            </div>
            {canTrain && (
              <button
                onClick={() => trainMutation.mutate()}
                disabled={trainMutation.isPending}
                className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-sky-500 to-indigo-500 px-4 py-2 text-xs font-semibold text-white shadow-glow min-h-[40px] disabled:opacity-60"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${trainMutation.isPending ? "animate-spin" : ""}`} />
                {trainMutation.isPending ? "Training Models…" : "Retrain Pipeline"}
              </button>
            )}
          </div>
        }
      />

      <div className="mb-5 rounded-xl border border-sky-500/20 bg-sky-500/5 px-4 py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="text-xs leading-relaxed">
          <strong className="text-foreground block mb-0.5">Plain-Language Summary</strong>
          <span className="text-muted-foreground">
            Based on your historical {target === "revenue" ? "sales" : "order"} patterns, your business is expected to generate approximately{" "}
            <strong className="text-foreground tabular-nums">{fmtVal(s.projected_total)}</strong> over the next{" "}
            <strong>{horizonDays} days</strong> (typical range:{" "}
            <strong className="tabular-nums">{fmtVal(s.lower_bound)}</strong> – <strong className="tabular-nums">{fmtVal(s.upper_bound)}</strong>).
            Predictions are estimates, not guaranteed outcomes.
          </span>
        </div>
        {uiMode === "simple" && (
          <button
            onClick={() => setShowTech((v) => !v)}
            className="shrink-0 rounded-lg border border-border bg-background px-3 py-1.5 text-xs font-medium hover:bg-muted/60"
          >
            {showTech ? "Hide Technical Details" : "View Technical Details"}
          </button>
        )}
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-5">
        <KpiCard label={`Projected ${horizonDays}D Total`} value={fmtVal(s.projected_total)} subtitle={`Avg ${fmtVal(s.projected_daily_avg, false)}/day`} icon={Sparkles} accent="sky" />
        <KpiCard label="80% Lower Bound" value={fmtVal(s.lower_bound)} subtitle="Conservative estimate" icon={TrendingUp} accent="amber" />
        <KpiCard label="80% Upper Bound" value={fmtVal(s.upper_bound)} subtitle="Upside estimate" icon={TrendingUp} accent="emerald" />
        <KpiCard label="Out-of-Sample WAPE" value={formatPct(m.wape)} subtitle={`R² = ${m.r2 ?? "—"} · MAE = ${fmtVal(m.mae, false)}`} icon={Cpu} accent="violet" />
      </div>

      <GlassCard className="mb-5">
        <SectionTitle
          title={`Actual vs Predicted ${target === "revenue" ? "Revenue" : "Order Volume"}`}
          subtitle="Historical 90-day baseline transitioning into ML forecast with 80% prediction interval"
        />
        <div className="h-80">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={data?.series || []}>
              <defs>
                <linearGradient id="fcBand" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#818CF8" stopOpacity={0.28} />
                  <stop offset="95%" stopColor="#818CF8" stopOpacity={0.04} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" vertical={false} />
              <XAxis dataKey="date" tick={{ fontSize: 10, fill: "#94A3B8" }} axisLine={false} tickLine={false} />
              <YAxis tickFormatter={(v) => fmtVal(v)} tick={{ fontSize: 11, fill: "#94A3B8" }} axisLine={false} tickLine={false} width={68} />
              <Tooltip content={<GlassTooltip currency={currency} mode={isCurrency ? "currency" : "number"} />} />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              <Area type="monotone" dataKey="upper" name="Upper 80%" stroke="none" fill="url(#fcBand)" />
              <Area type="monotone" dataKey="lower" name="Lower 80%" stroke="none" fill="transparent" />
              <Line type="monotone" dataKey="actual" name="Actual" stroke="#38BDF8" strokeWidth={2.4} dot={false} connectNulls />
              <Line type="monotone" dataKey="predicted" name="Forecast" stroke="#34D399" strokeWidth={2.6} strokeDasharray="6 3" dot={false} connectNulls />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </GlassCard>

      {(uiMode === "advanced" || showTech) && (
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <GlassCard className="lg:col-span-7">
          <SectionTitle title="Multi-Model Benchmark Leaderboard" subtitle="Chronological holdout evaluation — zero future data leakage" />
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-left text-muted-foreground border-b border-border/60">
                  <th className="py-2">Model</th>
                  <th className="py-2 text-right">MAE</th>
                  <th className="py-2 text-right">RMSE</th>
                  <th className="py-2 text-right">WAPE %</th>
                  <th className="py-2 text-right">MAPE %</th>
                  <th className="py-2 text-right">R²</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/40">
                {(data?.model_comparison || []).map((row: AnyData) => (
                  <tr key={row.model} className={row.selected ? "bg-emerald-500/10" : "hover:bg-muted/30"}>
                    <td className="py-2.5 font-medium flex items-center gap-2 pr-2">
                      {row.selected && <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400 shrink-0" />}
                      <span>{row.model}</span>
                      {row.selected && <StatusPill status="selected" />}
                    </td>
                    <td className="py-2.5 text-right tabular-nums">{fmtVal(row.mae, false)}</td>
                    <td className="py-2.5 text-right tabular-nums">{fmtVal(row.rmse, false)}</td>
                    <td className="py-2.5 text-right tabular-nums font-semibold text-sky-400">{row.wape}%</td>
                    <td className="py-2.5 text-right tabular-nums text-muted-foreground">{row.mape}%</td>
                    <td className="py-2.5 text-right tabular-nums">{row.r2}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </GlassCard>

        <GlassCard className="lg:col-span-5">
          <SectionTitle title="Methodology & Assumptions" subtitle={`${data?.data_points || 0} daily observations analyzed`} />
          <ul className="space-y-2.5 text-xs text-muted-foreground">
            {(data?.assumptions || []).map((a: string, i: number) => (
              <li key={i} className="rounded-xl border border-border/50 bg-background/40 p-3 leading-relaxed">
                {a}
              </li>
            ))}
          </ul>
        </GlassCard>
      </div>
      )}
    </PageTransition>
  );
}
