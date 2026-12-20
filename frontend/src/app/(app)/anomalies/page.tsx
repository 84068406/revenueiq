"use client";

import React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertCircle, CheckCircle2, Radar, RefreshCw } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { toast } from "sonner";
import { apiFetch, buildFilterQuery } from "@/lib/api";
import { formatCurrency, formatNumber } from "@/lib/format";
import { useAppStore } from "@/lib/store";
import { CHART_COLORS, GlassTooltip } from "@/components/charts";
import { DashboardSkeleton, ErrorPanel, GlassCard, KpiCard, PageHeader, SectionTitle, StatusPill } from "@/components/glass-card";
import { PageTransition } from "@/components/page-transition";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyData = Record<string, any>;

export default function AnomalyDetectionPage() {
  const { currency, activeDatasetId, user } = useAppStore();
  const qc = useQueryClient();
  const canEdit = user && ["admin", "manager", "analyst"].includes(user.role);

  const { data, isLoading, error, refetch } = useQuery<AnyData>({
    queryKey: ["anomalies", activeDatasetId],
    queryFn: () => apiFetch(`/anomalies${buildFilterQuery()}`),
  });

  const scanMutation = useMutation({
    mutationFn: () => apiFetch(`/anomalies/scan${buildFilterQuery()}`, { method: "POST" }),
    onSuccess: () => {
      toast.success("ML & statistical anomaly scan completed");
      qc.invalidateQueries({ queryKey: ["anomalies"] });
    },
    onError: (err) => toast.error((err as Error).message),
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      apiFetch(`/anomalies/${id}`, { method: "PATCH", body: JSON.stringify({ status }) }),
    onSuccess: () => {
      toast.success("Anomaly updated");
      qc.invalidateQueries({ queryKey: ["anomalies"] });
    },
    onError: (err) => toast.error((err as Error).message),
  });

  if (isLoading) return <DashboardSkeleton />;
  if (error) return <ErrorPanel message={(error as Error).message} onRetry={() => refetch()} />;

  const s = data?.summary || {};

  return (
    <PageTransition>
      <PageHeader
        title="Anomaly Detection"
        description="Unsupervised Isolation Forest, Z-Score, and IQR scans identifying unusual patterns across revenue, orders, refunds, and expenses."
        actions={
          canEdit && (
            <button
              onClick={() => scanMutation.mutate()}
              disabled={scanMutation.isPending}
              className="inline-flex items-center gap-2 rounded-xl bg-primary px-4 py-2 text-xs font-semibold text-primary-foreground min-h-[40px]"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${scanMutation.isPending ? "animate-spin" : ""}`} />
              Re-Run ML Scan
            </button>
          )
        }
      />

      <div className="mb-5 rounded-2xl border border-sky-500/25 bg-sky-500/10 px-4 py-3 text-xs text-sky-600 dark:text-sky-300">
        <strong>Note:</strong> {data?.disclaimer}
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-5">
        <KpiCard label="Total Anomalies" value={formatNumber(s.total)} icon={Radar} accent="sky" />
        <KpiCard label="Open for Review" value={formatNumber(s.open)} icon={AlertCircle} accent="amber" />
        <KpiCard label="Critical / High" value={formatNumber((s.critical || 0) + (s.high || 0))} icon={AlertCircle} accent="rose" />
        <KpiCard label="Resolved" value={formatNumber(s.resolved)} icon={CheckCircle2} accent="emerald" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 mb-5">
        <GlassCard>
          <SectionTitle title="Anomalies by Domain" />
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.by_domain || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" vertical={false} />
                <XAxis dataKey="domain" tick={{ fontSize: 11, fill: "#94A3B8" }} />
                <YAxis hide />
                <Tooltip content={<GlassTooltip mode="number" />} />
                <Bar dataKey="count" name="Findings" radius={[8, 8, 0, 0]}>
                  {(data?.by_domain || []).map((_: unknown, i: number) => (
                    <Cell key={i} fill={CHART_COLORS[i % CHART_COLORS.length]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>

        <GlassCard>
          <SectionTitle title="Detection Method Mix" />
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.by_method || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" vertical={false} />
                <XAxis dataKey="method" tick={{ fontSize: 11, fill: "#94A3B8" }} />
                <YAxis hide />
                <Tooltip content={<GlassTooltip mode="number" />} />
                <Bar dataKey="count" name="Findings" fill="#818CF8" radius={[8, 8, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>
      </div>

      <GlassCard>
        <SectionTitle title="Detected Statistical & ML Anomalies" />
        <div className="space-y-3">
          {(data?.anomalies || []).map((a: AnyData) => (
            <div key={a.id} className="rounded-2xl border border-border/60 bg-background/40 p-4 flex flex-col md:flex-row md:items-center justify-between gap-4">
              <div className="space-y-1 flex-1 min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-sm font-semibold">{a.title}</span>
                  <StatusPill status={a.severity} />
                  <StatusPill status={a.domain} />
                  <span className="text-[11px] rounded-full bg-indigo-500/15 text-indigo-300 px-2.5 py-0.5 font-medium">{a.method}</span>
                  <StatusPill status={a.status} />
                </div>
                <p className="text-xs text-muted-foreground">{a.explanation}</p>
                <div className="text-[11px] text-muted-foreground tabular-nums">
                  Date: <strong>{a.detection_date}</strong> · Actual: <strong className="text-foreground">{formatCurrency(a.metric_value, currency)}</strong> · Baseline: <strong>{formatCurrency(a.expected_value, currency)}</strong> · Deviation: <strong className={a.deviation_pct > 0 ? "text-amber-400" : "text-rose-400"}>{a.deviation_pct > 0 ? "+" : ""}{a.deviation_pct}%</strong>
                </div>
              </div>
              {canEdit && a.status !== "resolved" && (
                <div className="flex items-center gap-2 shrink-0">
                  {a.status === "open" && (
                    <button onClick={() => updateMutation.mutate({ id: a.id, status: "reviewed" })} className="rounded-lg border border-border px-3 py-1.5 text-xs font-medium hover:bg-muted/60">
                      Mark Reviewed
                    </button>
                  )}
                  <button onClick={() => updateMutation.mutate({ id: a.id, status: "resolved" })} className="rounded-lg bg-emerald-500/20 text-emerald-400 px-3 py-1.5 text-xs font-semibold hover:bg-emerald-500/30">
                    Resolve
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      </GlassCard>
    </PageTransition>
  );
}
