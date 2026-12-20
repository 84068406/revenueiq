"use client";

import React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Database, Download, FileSpreadsheet, Info, RotateCcw, Sparkles, UploadCloud } from "lucide-react";
import { toast } from "sonner";
import { apiDownload, apiFetch } from "@/lib/api";
import { useAppStore, type AuthUser } from "@/lib/store";
import { GlassCard } from "./glass-card";

export function EmptyWorkspaceOnboarding({
  state = "no_dataset",
  message,
  onResetFilters,
}: {
  state?: "no_dataset" | "unsupported_module" | "no_matching_records";
  message?: string;
  onResetFilters?: () => void;
}) {
  const router = useRouter();
  const setAuth = useAppStore((s) => s.setAuth);

  const launchDemo = async () => {
    try {
      const res = await apiFetch<{ access_token: string; user: AuthUser }>("/auth/demo", { method: "POST" });
      setAuth(res.user, res.access_token);
      useAppStore.getState().setActiveDatasetId(null);
      toast.success("Switched to Demo Enterprise Workspace");
      router.push("/overview");
    } catch (e) {
      toast.error((e as Error).message);
    }
  };

  if (state === "no_matching_records") {
    return (
      <GlassCard className="py-14 px-6 text-center max-w-xl mx-auto mt-6">
        <div className="mx-auto h-11 w-11 rounded-xl bg-muted flex items-center justify-center mb-3 text-muted-foreground">
          <Database className="h-5 w-5" />
        </div>
        <h2 className="text-base font-semibold">No records match the active filters</h2>
        <p className="text-xs text-muted-foreground mt-1.5">
          {message || "Broaden your date range, region, category, or channel filters to view data."}
        </p>
        {onResetFilters && (
          <button
            onClick={onResetFilters}
            className="mt-4 inline-flex items-center gap-1.5 rounded-lg bg-primary px-4 py-2 text-xs font-semibold text-primary-foreground"
          >
            <RotateCcw className="h-3.5 w-3.5" /> Reset Filters
          </button>
        )}
      </GlassCard>
    );
  }

  if (state === "unsupported_module") {
    return (
      <GlassCard className="py-12 px-6 text-center max-w-2xl mx-auto mt-6">
        <div className="mx-auto h-11 w-11 rounded-xl bg-amber-500/10 text-amber-500 flex items-center justify-center mb-3">
          <Info className="h-5 w-5" />
        </div>
        <h2 className="text-base font-semibold">Not supported by the current dataset</h2>
        <p className="text-xs text-muted-foreground mt-1.5 leading-relaxed max-w-lg mx-auto">
          {message || "This analytics module requires additional columns that were not mapped during dataset import. RevenueIQ never fabricates missing business metrics."}
        </p>
        <div className="mt-5 flex flex-wrap items-center justify-center gap-2.5">
          <Link
            href="/imports"
            className="inline-flex items-center gap-1.5 rounded-lg bg-primary px-4 py-2 text-xs font-semibold text-primary-foreground"
          >
            <UploadCloud className="h-3.5 w-3.5" /> Import Compatible Dataset
          </Link>
          <Link
            href="/datasets"
            className="inline-flex items-center gap-1.5 rounded-lg border border-border px-4 py-2 text-xs font-medium hover:bg-muted/60"
          >
            Manage Datasets
          </Link>
        </div>
      </GlassCard>
    );
  }

  return (
    <GlassCard className="p-6 sm:p-10 max-w-3xl mx-auto mt-4">
      <div className="flex flex-col items-center text-center">
        <div className="h-12 w-12 rounded-xl bg-sky-500/10 text-sky-500 ring-1 ring-sky-500/20 flex items-center justify-center mb-4">
          <FileSpreadsheet className="h-6 w-6" />
        </div>
        <h2 className="text-xl sm:text-2xl font-semibold tracking-tight text-foreground">
          Your business intelligence starts here.
        </h2>
        <p className="text-sm text-muted-foreground mt-2 max-w-xl leading-relaxed">
          Import your business data to unlock revenue analytics, financial insights, customer
          intelligence and predictive forecasting.
        </p>

        <div className="mt-6 flex flex-wrap items-center justify-center gap-2.5">
          <Link
            href="/imports"
            className="inline-flex items-center gap-2 rounded-lg bg-primary px-5 py-2.5 text-sm font-semibold text-primary-foreground hover:opacity-90 transition min-h-[42px]"
          >
            <UploadCloud className="h-4 w-4" /> Import Dataset
          </Link>
          <button
            onClick={() => apiDownload("/imports/sample-csv", "revenueiq_sample_dataset.csv").catch((e) => toast.error(e.message))}
            className="inline-flex items-center gap-2 rounded-lg border border-border px-4 py-2.5 text-sm font-medium hover:bg-muted/60 transition min-h-[42px]"
          >
            <Download className="h-4 w-4" /> Download Sample Dataset
          </button>
          <button
            onClick={launchDemo}
            className="inline-flex items-center gap-2 rounded-lg border border-border bg-muted/40 px-4 py-2.5 text-sm font-medium hover:bg-muted transition min-h-[42px]"
          >
            <Sparkles className="h-4 w-4 text-sky-400" /> Explore Demo Workspace
          </button>
        </div>
      </div>

      <div className="mt-8 pt-6 border-t border-border/60 grid grid-cols-1 sm:grid-cols-3 gap-4 text-left">
        {[
          { step: "01", title: "Upload CSV, XLSX or JSON", desc: "Multi-sheet Excel and custom header rows are detected automatically." },
          { step: "02", title: "Smart Column Mapping", desc: "Flexible semantic mapping handles Sales, Total Sales, Invoice Date, COGS, and Profit." },
          { step: "03", title: "Validate & Activate", desc: "Review data quality, fix warnings, and populate every dashboard instantaneously." },
        ].map((item) => (
          <div key={item.step} className="rounded-xl border border-border/60 bg-muted/20 p-3.5">
            <span className="text-[10px] font-semibold uppercase tracking-wider text-sky-500">Step {item.step}</span>
            <p className="text-xs font-semibold text-foreground mt-1">{item.title}</p>
            <p className="text-[11px] text-muted-foreground mt-1 leading-relaxed">{item.desc}</p>
          </div>
        ))}
      </div>
    </GlassCard>
  );
}
