"use client";

import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, RefreshCw, ShieldAlert, AlertTriangle, SearchCheck } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { toast } from "sonner";
import { apiFetch, buildFilterQuery } from "@/lib/api";
import { formatCurrency, formatNumber, formatPct } from "@/lib/format";
import { useAppStore } from "@/lib/store";
import { CHART_COLORS, GlassTooltip } from "@/components/charts";
import { DashboardSkeleton, ErrorPanel, GlassCard, KpiCard, PageHeader, SectionTitle, StatusPill } from "@/components/glass-card";
import { PageTransition } from "@/components/page-transition";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyData = Record<string, any>;

export default function RevenueLeakagePage() {
  const { currency, activeDatasetId, user } = useAppStore();
  const qc = useQueryClient();
  const [statusFilter, setStatusFilter] = useState("all");
  const canEdit = user && ["admin", "manager", "analyst"].includes(user.role);

  const { data, isLoading, error, refetch } = useQuery<AnyData>({
    queryKey: ["leakage", activeDatasetId],
    queryFn: () => apiFetch(`/leakage${buildFilterQuery()}`),
  });

  const scanMutation = useMutation({
    mutationFn: () => apiFetch(`/leakage/scan${buildFilterQuery()}`, { method: "POST" }),
    onSuccess: () => {
      toast.success("Revenue leakage scan completed");
      qc.invalidateQueries({ queryKey: ["leakage"] });
      qc.invalidateQueries({ queryKey: ["overview"] });
    },
    onError: (err) => toast.error((err as Error).message),
  });

  const updateStatus = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      apiFetch(`/leakage/${id}`, { method: "PATCH", body: JSON.stringify({ status }) }),
    onSuccess: () => {
      toast.success("Finding status updated");
      qc.invalidateQueries({ queryKey: ["leakage"] });
      qc.invalidateQueries({ queryKey: ["overview"] });
    },
    onError: (err) => toast.error((err as Error).message),
  });

  if (isLoading) return <DashboardSkeleton />;
  if (error) return <ErrorPanel message={(error as Error).message} onRetry={() => refetch()} />;

  const s = data?.summary || {};
  const findings: AnyData[] = (data?.findings || []).filter((f: AnyData) =>
    statusFilter === "all" ? true : f.status === statusFilter
  );

  return (
    <PageTransition>
      <PageHeader
        title="Revenue Leakage Detection"
        description="Automated audit distinguishing confirmed billing discrepancies from suspected margin, discount, and duplicate anomalies."
        actions={
          canEdit && (
            <button
              onClick={() => scanMutation.mutate()}
              disabled={scanMutation.isPending}
              className="inline-flex items-center gap-2 rounded-xl bg-primary px-4 py-2 text-xs font-semibold text-primary-foreground min-h-[40px]"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${scanMutation.isPending ? "animate-spin" : ""}`} />
              {scanMutation.isPending ? "Scanning…" : "Re-Run Audit Scan"}
            </button>
          )
        }
      />

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-5">
        <KpiCard label="Open Leakage Exposure" value={formatCurrency(s.total_open_amount, currency, true)} subtitle={`${formatPct(s.leakage_pct)} of gross sales`} icon={ShieldAlert} accent="rose" />
        <KpiCard label="Confirmed Discrepancies" value={formatCurrency(s.confirmed_amount, currency, true)} subtitle="Missing payments, neg. margin" icon={AlertTriangle} accent="amber" />
        <KpiCard label="Suspected Findings" value={formatCurrency(s.suspected_amount, currency, true)} subtitle="Excessive discounts, refunds" icon={SearchCheck} accent="sky" />
        <KpiCard label="Resolved Findings" value={formatNumber(s.resolved_findings)} subtitle={`${formatNumber(s.open_findings)} still open`} icon={CheckCircle2} accent="emerald" />
      </div>

      <GlassCard className="mb-5">
        <SectionTitle title="Exposure by Leakage Category" subtitle="Estimated dollar impact of unresolved findings" />
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data?.by_category || []}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" vertical={false} />
              <XAxis dataKey="category" tick={{ fontSize: 10, fill: "#94A3B8" }} axisLine={false} tickLine={false} />
              <YAxis tickFormatter={(v) => formatCurrency(v, currency, true)} tick={{ fontSize: 11, fill: "#94A3B8" }} axisLine={false} tickLine={false} width={64} />
              <Tooltip content={<GlassTooltip currency={currency} />} />
              <Bar dataKey="amount" name="Open Exposure" radius={[8, 8, 0, 0]}>
                {(data?.by_category || []).map((_: unknown, i: number) => (
                  <Cell key={i} fill={CHART_COLORS[i % CHART_COLORS.length]} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </GlassCard>

      <GlassCard>
        <SectionTitle
          title="Audit Findings Queue"
          subtitle="Evidence-backed records with corrective action workflows"
          right={
            <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="rounded-xl border border-border bg-background/70 px-3 py-1.5 text-xs font-medium min-h-[36px]">
              <option value="all">All Statuses</option>
              <option value="open">Open</option>
              <option value="investigating">Investigating</option>
              <option value="resolved">Resolved</option>
            </select>
          }
        />
        <div className="space-y-3 max-h-[540px] overflow-y-auto pr-1">
          {findings.map((f) => (
            <div key={f.id} className="rounded-2xl border border-border/60 bg-background/40 p-4 flex flex-col md:flex-row md:items-center justify-between gap-4">
              <div className="min-w-0 flex-1 space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-xs text-sky-400">{f.external_order_id}</span>
                  <span className="text-sm font-semibold">{f.category}</span>
                  <StatusPill status={f.severity} />
                  <StatusPill status={f.confidence_type} />
                  <StatusPill status={f.status} />
                </div>
                <p className="text-xs text-muted-foreground">{f.evidence}</p>
                <p className="text-[11px] text-emerald-500 dark:text-emerald-400">
                  <strong>Action:</strong> {f.recommended_action}
                </p>
              </div>
              <div className="flex sm:flex-col items-center sm:items-end justify-between gap-2 shrink-0">
                <div className="text-lg font-bold tabular-nums text-rose-400">
                  {formatCurrency(f.estimated_amount, currency)}
                </div>
                {canEdit && (
                  <div className="flex items-center gap-1.5">
                    {f.status !== "investigating" && f.status !== "resolved" && (
                      <button
                        onClick={() => updateStatus.mutate({ id: f.id, status: "investigating" })}
                        className="rounded-lg border border-border px-2.5 py-1.5 text-[11px] font-medium hover:bg-muted/60"
                      >
                        Investigate
                      </button>
                    )}
                    {f.status !== "resolved" && (
                      <button
                        onClick={() => updateStatus.mutate({ id: f.id, status: "resolved" })}
                        className="rounded-lg bg-emerald-500/20 text-emerald-400 px-2.5 py-1.5 text-[11px] font-semibold hover:bg-emerald-500/30"
                      >
                        Resolve
                      </button>
                    )}
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      </GlassCard>
    </PageTransition>
  );
}
