"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Database, Download, Pencil, Trash2, UploadCloud } from "lucide-react";
import { toast } from "sonner";
import { apiDownload, apiFetch } from "@/lib/api";
import { formatNumber, formatShortDate } from "@/lib/format";
import { useAppStore } from "@/lib/store";
import { EmptyWorkspaceOnboarding } from "@/components/empty-workspace";
import { DashboardSkeleton, ErrorPanel, GlassCard, PageHeader, StatusPill } from "@/components/glass-card";
import { PageTransition } from "@/components/page-transition";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyData = Record<string, any>;

export default function DatasetsPage() {
  const qc = useQueryClient();
  const { activeDatasetId, setActiveDatasetId, user } = useAppStore();
  const canManage = user && ["admin", "manager"].includes(user.role);
  const [renamingId, setRenamingId] = useState<string | null>(null);
  const [renameVal, setRenameVal] = useState("");

  const { data: datasets = [], isLoading, error, refetch } = useQuery<AnyData[]>({
    queryKey: ["datasets"],
    queryFn: () => apiFetch("/datasets"),
  });

  const activate = useMutation({
    mutationFn: (id: string) => apiFetch(`/datasets/${id}/activate`, { method: "POST" }),
    onSuccess: (_res, id) => {
      setActiveDatasetId(id);
      toast.success("Active dataset switched");
      qc.invalidateQueries();
    },
    onError: (err) => toast.error((err as Error).message),
  });

  const rename = useMutation({
    mutationFn: ({ id, name }: { id: string; name: string }) =>
      apiFetch(`/datasets/${id}`, { method: "PATCH", body: JSON.stringify({ name }) }),
    onSuccess: () => {
      setRenamingId(null);
      toast.success("Dataset renamed");
      qc.invalidateQueries({ queryKey: ["datasets"] });
    },
    onError: (err) => toast.error((err as Error).message),
  });

  const remove = useMutation({
    mutationFn: (id: string) => apiFetch(`/datasets/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      toast.success("Dataset deleted");
      setActiveDatasetId(null);
      qc.invalidateQueries();
    },
    onError: (err) => toast.error((err as Error).message),
  });

  if (isLoading) return <DashboardSkeleton rows={1} />;
  if (error) return <ErrorPanel message={(error as Error).message} onRetry={() => refetch()} />;

  return (
    <PageTransition>
      <PageHeader
        title="Dataset Manager"
        description="Switch active datasets, inspect analytics capabilities, rename, download originals, or delete datasets."
        actions={
          <Link href="/imports" className="inline-flex items-center gap-2 rounded-lg bg-primary px-4 py-2 text-xs font-semibold text-primary-foreground min-h-[38px]">
            <UploadCloud className="h-4 w-4" /> Import Dataset
          </Link>
        }
      />

      {datasets.length === 0 ? (
        <EmptyWorkspaceOnboarding state="no_dataset" />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {datasets.map((ds) => {
            const isActive = activeDatasetId === ds.id || (!activeDatasetId && datasets[0]?.id === ds.id);
            const enabledMods = (ds.capabilities?.modules || []).filter((m: AnyData) => m.enabled).length;
            const totalMods = (ds.capabilities?.modules || []).length;
            return (
              <GlassCard key={ds.id} hover className={isActive ? "ring-1 ring-sky-500/40" : ""}>
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-center gap-3 min-w-0 flex-1">
                    <div className="h-9 w-9 rounded-lg bg-sky-500/10 text-sky-500 flex items-center justify-center shrink-0">
                      <Database className="h-4 w-4" />
                    </div>
                    <div className="min-w-0 flex-1">
                      {renamingId === ds.id ? (
                        <div className="flex gap-1.5">
                          <input
                            value={renameVal}
                            onChange={(e) => setRenameVal(e.target.value)}
                            className="flex-1 rounded-md border border-border bg-background px-2 py-1 text-xs"
                          />
                          <button
                            onClick={() => rename.mutate({ id: ds.id, name: renameVal })}
                            className="rounded-md bg-primary px-2.5 py-1 text-[11px] font-semibold text-primary-foreground"
                          >
                            Save
                          </button>
                        </div>
                      ) : (
                        <h3 className="text-sm font-semibold truncate">{ds.name}</h3>
                      )}
                      <p className="text-[11px] text-muted-foreground">
                        {ds.source_type.toUpperCase()} · {ds.currency} · Quality {ds.quality_score}%
                        {totalMods > 0 ? ` · ${enabledMods}/${totalMods} modules` : ""}
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-1.5 shrink-0">
                    {ds.is_demo && <StatusPill status="demo" />}
                    {isActive && <StatusPill status="active" />}
                  </div>
                </div>

                <p className="text-xs text-muted-foreground mt-3 leading-relaxed">{ds.description}</p>

                <div className="mt-4 grid grid-cols-3 gap-2 rounded-lg bg-muted/40 p-2.5 text-center text-xs">
                  <div><div className="font-semibold tabular-nums">{formatNumber(ds.row_count)}</div><div className="text-[10px] text-muted-foreground">Rows</div></div>
                  <div><div className="font-semibold tabular-nums">{formatNumber(ds.customer_count)}</div><div className="text-[10px] text-muted-foreground">Customers</div></div>
                  <div><div className="font-semibold tabular-nums">{formatNumber(ds.product_count)}</div><div className="text-[10px] text-muted-foreground">Products</div></div>
                </div>

                <div className="mt-3 text-[11px] text-muted-foreground flex flex-wrap justify-between gap-1">
                  <span>Dates: {ds.date_min ? `${formatShortDate(ds.date_min)} – ${formatShortDate(ds.date_max)}` : "None (undated)"}</span>
                  <span>Cost Data: {ds.has_cost_data ? "Available" : "Unavailable"}</span>
                </div>

                <div className="mt-4 flex flex-wrap items-center gap-2">
                  {!isActive && (
                    <button
                      onClick={() => activate.mutate(ds.id)}
                      className="flex-1 inline-flex items-center justify-center gap-1.5 rounded-lg bg-sky-500/12 text-sky-500 py-2 text-xs font-semibold hover:bg-sky-500/20 min-h-[36px]"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" /> Set Active
                    </button>
                  )}
                  {canManage && (
                    <button
                      onClick={() => {
                        setRenamingId(ds.id);
                        setRenameVal(ds.name);
                      }}
                      className="inline-flex items-center gap-1 rounded-lg border border-border px-2.5 py-2 text-xs hover:bg-muted/60 min-h-[36px]"
                    >
                      <Pencil className="h-3.5 w-3.5" /> Rename
                    </button>
                  )}
                  {ds.has_original_file && (
                    <button
                      onClick={() => apiDownload(`/datasets/${ds.id}/download`, ds.source_filename || "source.csv").catch((e) => toast.error(e.message))}
                      className="inline-flex items-center gap-1 rounded-lg border border-border px-2.5 py-2 text-xs hover:bg-muted/60 min-h-[36px]"
                    >
                      <Download className="h-3.5 w-3.5" /> Original
                    </button>
                  )}
                  {canManage && !ds.is_demo && (
                    <button
                      onClick={() => {
                        if (window.confirm(`Delete dataset "${ds.name}" permanently?`)) remove.mutate(ds.id);
                      }}
                      className="inline-flex items-center gap-1 rounded-lg border border-rose-500/30 text-rose-500 px-2.5 py-2 text-xs hover:bg-rose-500/10 min-h-[36px]"
                    >
                      <Trash2 className="h-3.5 w-3.5" /> Delete
                    </button>
                  )}
                </div>
              </GlassCard>
            );
          })}
        </div>
      )}
    </PageTransition>
  );
}
