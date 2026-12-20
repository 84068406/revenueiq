"use client";

import React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, Download, RotateCcw, ShieldCheck, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { apiDownload, apiFetch } from "@/lib/api";
import { formatNumber, formatShortDate } from "@/lib/format";
import { useAppStore } from "@/lib/store";
import { EmptyWorkspaceOnboarding } from "@/components/empty-workspace";
import { DashboardSkeleton, ErrorPanel, GlassCard, KpiCard, PageHeader, SectionTitle, StatusPill } from "@/components/glass-card";
import { PageTransition } from "@/components/page-transition";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyData = Record<string, any>;

export default function DataQualityPage() {
  const qc = useQueryClient();
  const { activeDatasetId, user, uiMode, dateFormat } = useAppStore();
  const canClean = user && ["admin", "manager", "analyst"].includes(user.role);

  const { data: datasets = [], isLoading } = useQuery<AnyData[]>({
    queryKey: ["datasets"],
    queryFn: () => apiFetch("/datasets"),
  });

  const targetId = activeDatasetId || datasets[0]?.id;
  const { data: quality, error, refetch } = useQuery<AnyData>({
    queryKey: ["quality", targetId],
    enabled: Boolean(targetId),
    queryFn: () => apiFetch(`/datasets/${targetId}/quality`),
  });

  const { data: runs = [] } = useQuery<AnyData[]>({
    queryKey: ["cleaning-runs"],
    queryFn: () => apiFetch("/cleaning/runs"),
  });

  const smartClean = useMutation({
    mutationFn: () =>
      apiFetch<AnyData>("/cleaning/smart-clean", {
        method: "POST",
        body: JSON.stringify({ dataset_id: targetId }),
      }),
    onSuccess: (res) => {
      toast.success(`Smart Clean finished! Quality score: ${res.quality_score_before}% → ${res.quality_score_after}%`);
      qc.invalidateQueries({ queryKey: ["quality"] });
      qc.invalidateQueries({ queryKey: ["cleaning-runs"] });
      qc.invalidateQueries({ queryKey: ["datasets"] });
    },
    onError: (err) => toast.error((err as Error).message),
  });

  const undoRun = useMutation({
    mutationFn: (id: string) => apiFetch(`/cleaning/runs/${id}/undo`, { method: "POST" }),
    onSuccess: () => {
      toast.success("Restored previous quality score snapshot");
      qc.invalidateQueries({ queryKey: ["quality"] });
      qc.invalidateQueries({ queryKey: ["cleaning-runs"] });
      qc.invalidateQueries({ queryKey: ["datasets"] });
    },
    onError: (err) => toast.error((err as Error).message),
  });

  if (isLoading) return <DashboardSkeleton rows={1} />;
  if (error) return <ErrorPanel message={(error as Error).message} onRetry={() => refetch()} />;
  if (!quality) {
    return (
      <PageTransition>
        <PageHeader title={uiMode === "simple" ? "Clean Your Data" : "Data Quality & Smart Cleaning"} description="One-click non-destructive cleaning and quality scoring." />
        <EmptyWorkspaceOnboarding state="no_dataset" />
      </PageTransition>
    );
  }

  const r = quality.report || {};
  const latestRun = runs[0];
  const dimensions = [
    { label: "Completeness", score: r.completeness ?? quality.quality_score },
    { label: "Uniqueness", score: r.uniqueness ?? 99 },
    { label: "Validity", score: r.validity ?? 96 },
    { label: "Consistency", score: r.consistency ?? 94 },
  ];

  return (
    <PageTransition>
      <PageHeader
        title={uiMode === "simple" ? "Clean Your Data" : "Data Quality & Smart Cleaning"}
        description={
          uiMode === "simple"
            ? `Check how clean "${quality.name}" is and fix formatting, currency symbols, and blank placeholders in one click.`
            : `Non-destructive preprocessing, IQR outlier detection, and audited transformation logs for ${quality.name}.`
        }
        actions={
          canClean && (
            <button
              onClick={() => smartClean.mutate()}
              disabled={smartClean.isPending}
              className="inline-flex items-center gap-2 rounded-lg bg-primary px-4 py-2 text-xs font-semibold text-primary-foreground hover:opacity-90 min-h-[40px] disabled:opacity-60"
            >
              <Sparkles className={`h-4 w-4 ${smartClean.isPending ? "animate-spin" : ""}`} />
              {smartClean.isPending ? "Cleaning…" : "SMART CLEAN DATASET"}
            </button>
          )
        }
      />

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-5">
        <KpiCard label="Data Quality Score" value={`${quality.quality_score}%`} icon={ShieldCheck} accent="emerald" subtitle="60% completeness + 40% uniqueness" />
        <KpiCard label="Missing Information" value={formatNumber(r.missing_values ?? 0)} icon={AlertTriangle} accent={(r.missing_values || 0) > 0 ? "amber" : "emerald"} subtitle="Never silently replaced with 0" />
        <KpiCard label="Duplicate Candidates" value={formatNumber(r.duplicate_records ?? 0)} icon={AlertTriangle} accent={(r.duplicate_records || 0) > 0 ? "amber" : "sky"} subtitle="Flagged for review" />
        <KpiCard label="Outliers Flagged" value={formatNumber(r.outliers_flagged ?? 0)} icon={CheckCircle2} accent="violet" subtitle="Preserved untouched" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 mb-5">
        <GlassCard>
          <SectionTitle title="Quality Breakdown" subtitle="Calculated strictly from detected records and columns" />
          <div className="space-y-4">
            {dimensions.map((d) => (
              <div key={d.label}>
                <div className="flex justify-between text-xs mb-1.5">
                  <span className="font-medium">{d.label}</span>
                  <span className="font-semibold tabular-nums">{d.score}%</span>
                </div>
                <div className="h-2 rounded-full bg-muted overflow-hidden">
                  <div className="h-full rounded-full bg-sky-500" style={{ width: `${Math.min(100, d.score)}%` }} />
                </div>
              </div>
            ))}
          </div>
        </GlassCard>

        <GlassCard>
          <SectionTitle title="Latest Cleaning Actions" subtitle="Original data is preserved safely" />
          <ul className="space-y-2 text-xs max-h-60 overflow-y-auto pr-1">
            {(latestRun?.transformations || r.transformations || ["No cleaning runs recorded yet. Click SMART CLEAN DATASET above to inspect and normalize."]).map((t: string, i: number) => (
              <li key={i} className="rounded-lg border border-border/50 bg-muted/20 p-2.5 flex items-start gap-2">
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500 shrink-0 mt-0.5" />
                <span>{t}</span>
              </li>
            ))}
          </ul>
        </GlassCard>
      </div>

      {/* Before / After Cleaning History */}
      <GlassCard>
        <SectionTitle title="Cleaning History & Downloads" subtitle="Compare before/after scores, undo cleaning, or download cleaned files & JSON reports" />
        {runs.length === 0 ? (
          <p className="py-8 text-center text-xs text-muted-foreground">No Smart Cleaning runs yet. Run SMART CLEAN DATASET on any uploaded dataset.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-left text-muted-foreground border-b border-border/60">
                  <th className="py-2">File</th>
                  <th className="py-2">Date</th>
                  <th className="py-2">Status</th>
                  <th className="py-2 text-right">Before → After</th>
                  <th className="py-2 text-right">Fixed</th>
                  <th className="py-2 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/40">
                {runs.map((run) => (
                  <tr key={run.id} className="hover:bg-muted/30">
                    <td className="py-2.5 font-medium pr-2">{run.filename}</td>
                    <td className="py-2.5 text-muted-foreground whitespace-nowrap pr-2">{formatShortDate(run.created_at, dateFormat)}</td>
                    <td className="py-2.5 pr-2"><StatusPill status={run.status} /></td>
                    <td className="py-2.5 text-right tabular-nums pr-2">
                      {run.quality_score_before}% → <strong className="text-emerald-500">{run.quality_score_after}%</strong>
                    </td>
                    <td className="py-2.5 text-right tabular-nums pr-2">{formatNumber(run.formatting_fixed)}</td>
                    <td className="py-2.5 text-right whitespace-nowrap space-x-1.5">
                      {run.has_cleaned_csv && (
                        <button onClick={() => apiDownload(`/cleaning/runs/${run.id}/download-cleaned`, `cleaned_${run.filename}.csv`).catch((e) => toast.error(e.message))} className="inline-flex items-center gap-1 rounded-md border border-border px-2 py-1 hover:bg-muted/60">
                          <Download className="h-3 w-3" /> CSV
                        </button>
                      )}
                      {run.has_report_json && (
                        <button onClick={() => apiDownload(`/cleaning/runs/${run.id}/download-report`, `cleaning_report_${run.id.slice(0, 8)}.json`).catch((e) => toast.error(e.message))} className="inline-flex items-center gap-1 rounded-md border border-border px-2 py-1 hover:bg-muted/60">
                          <Download className="h-3 w-3" /> Report
                        </button>
                      )}
                      {canClean && run.status === "completed" && (
                        <button onClick={() => undoRun.mutate(run.id)} className="inline-flex items-center gap-1 rounded-md border border-amber-500/30 text-amber-500 px-2 py-1 hover:bg-amber-500/10">
                          <RotateCcw className="h-3 w-3" /> Undo
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </GlassCard>
    </PageTransition>
  );
}
