"use client";

import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, FileBarChart2, FileSpreadsheet, FileText, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { apiDownload, apiFetch } from "@/lib/api";
import { formatBytes, formatShortDate } from "@/lib/format";
import { useAppStore } from "@/lib/store";
import { GlassCard, PageHeader, SectionTitle, StatusPill } from "@/components/glass-card";
import { PageTransition } from "@/components/page-transition";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyData = Record<string, any>;

const REPORT_TYPES = [
  { id: "executive_summary", label: "Executive Summary Report", desc: "KPI snapshot, regional split, and automated insights" },
  { id: "monthly_revenue", label: "Monthly Revenue Report", desc: "Monthly net revenue, gross, discounts, refunds, and growth" },
  { id: "profitability", label: "Profitability & Margin Report", desc: "SKU-level COGS, gross profit, and margin matrix" },
  { id: "customer_intelligence", label: "Customer Intelligence Report", desc: "RFM segmentation, revenue share, and CLV summary" },
  { id: "forecast", label: "Predictive Forecast Report", desc: "Selected ML model, 90D bounds, and model benchmark table" },
  { id: "revenue_leakage", label: "Revenue Leakage Audit Report", desc: "Confirmed & suspected discrepancies with actions" },
  { id: "scenario_comparison", label: "Scenario Comparison Report", desc: "Baseline, Optimistic, Realistic, Pessimistic & custom runs" },
];

export default function ReportsPage() {
  const qc = useQueryClient();
  const { activeDatasetId } = useAppStore();
  const [reportType, setReportType] = useState("executive_summary");
  const [format, setFormat] = useState<"pdf" | "xlsx" | "csv">("pdf");
  const [customName, setCustomName] = useState("");

  const { data: history = [] } = useQuery<AnyData[]>({
    queryKey: ["reports"],
    queryFn: () => apiFetch("/reports"),
  });

  const genMutation = useMutation({
    mutationFn: () =>
      apiFetch<AnyData>("/reports/generate", {
        method: "POST",
        body: JSON.stringify({
          dataset_id: activeDatasetId,
          report_type: reportType,
          file_format: format,
          name: customName.trim() || undefined,
        }),
      }),
    onSuccess: (res) => {
      toast.success(`Generated ${res.file_format.toUpperCase()} report — downloading…`);
      setCustomName("");
      qc.invalidateQueries({ queryKey: ["reports"] });
      apiDownload(`/reports/${res.id}/download`, `revenueiq_${res.report_type}.${res.file_format}`).catch(() => {});
    },
    onError: (err) => toast.error((err as Error).message),
  });

  return (
    <PageTransition>
      <PageHeader
        title="Reports & Exporting"
        description="Generate audit-ready PDF, formula-safe Excel (.xlsx), and CSV exports directly from your active dataset."
      />

      <GlassCard className="mb-5">
        <SectionTitle title="Generate New Report" subtitle="Files include dataset metadata, timestamps, and active business metrics" />
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3 mb-5">
          {REPORT_TYPES.map((rt) => (
            <button
              key={rt.id}
              onClick={() => setReportType(rt.id)}
              className={`rounded-2xl border p-3.5 text-left transition ${
                reportType === rt.id
                  ? "border-sky-400 bg-sky-500/10 ring-1 ring-sky-400/30"
                  : "border-border/60 bg-background/40 hover:border-sky-400/40"
              }`}
            >
              <div className="flex items-center gap-2 text-sm font-semibold">
                <FileBarChart2 className="h-4 w-4 text-sky-400 shrink-0" />
                <span className="truncate">{rt.label}</span>
              </div>
              <p className="text-[11px] text-muted-foreground mt-1">{rt.desc}</p>
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <input
            value={customName}
            onChange={(e) => setCustomName(e.target.value)}
            placeholder="Optional custom report title…"
            className="flex-1 min-w-[220px] rounded-xl border border-border bg-background/60 px-3.5 py-2.5 text-xs min-h-[42px]"
          />
          <div className="flex items-center rounded-xl bg-muted/60 p-1 gap-1">
            {(["pdf", "xlsx", "csv"] as const).map((f) => (
              <button
                key={f}
                onClick={() => setFormat(f)}
                className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold uppercase transition min-h-[34px] ${
                  format === f ? "bg-primary text-primary-foreground" : "text-muted-foreground hover:text-foreground"
                }`}
              >
                {f}
              </button>
            ))}
          </div>
          <button
            onClick={() => genMutation.mutate()}
            disabled={genMutation.isPending}
            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-sky-500 to-indigo-500 px-5 py-2.5 text-xs font-semibold text-white shadow-glow min-h-[42px] disabled:opacity-60"
          >
            <Sparkles className="h-4 w-4" />
            {genMutation.isPending ? "Generating…" : `Generate ${format.toUpperCase()}`}
          </button>
        </div>
      </GlassCard>

      <GlassCard>
        <SectionTitle title="Report Archive" subtitle="Previously generated downloadable exports" />
        {history.length === 0 ? (
          <p className="py-8 text-center text-xs text-muted-foreground">No reports generated yet. Create your first executive PDF or Excel report above.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-left text-muted-foreground border-b border-border/60">
                  <th className="py-2">Report Name</th>
                  <th className="py-2">Format</th>
                  <th className="py-2">Generated</th>
                  <th className="py-2 text-right">Size</th>
                  <th className="py-2 text-right">Download</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/40">
                {history.map((r) => (
                  <tr key={r.id} className="hover:bg-muted/30">
                    <td className="py-2.5 font-medium flex items-center gap-2">
                      {r.file_format === "xlsx" ? <FileSpreadsheet className="h-4 w-4 text-emerald-400" /> : <FileText className="h-4 w-4 text-sky-400" />}
                      {r.name}
                    </td>
                    <td className="py-2.5"><StatusPill status={r.file_format.toUpperCase()} /></td>
                    <td className="py-2.5 text-muted-foreground">{formatShortDate(r.created_at)}</td>
                    <td className="py-2.5 text-right tabular-nums text-muted-foreground">{formatBytes(r.file_size_bytes)}</td>
                    <td className="py-2.5 text-right">
                      <button
                        onClick={() => apiDownload(`/reports/${r.id}/download`, `revenueiq_${r.report_type}.${r.file_format}`).catch((e) => toast.error(e.message))}
                        className="inline-flex items-center gap-1 rounded-lg bg-sky-500/15 text-sky-400 px-3 py-1.5 font-semibold hover:bg-sky-500/25"
                      >
                        <Download className="h-3.5 w-3.5" /> Download
                      </button>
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
