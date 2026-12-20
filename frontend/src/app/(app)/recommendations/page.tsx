"use client";

import React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Lightbulb, RefreshCw, X } from "lucide-react";
import { toast } from "sonner";
import { apiFetch, buildFilterQuery } from "@/lib/api";
import { formatCurrency } from "@/lib/format";
import { useAppStore } from "@/lib/store";
import { DashboardSkeleton, ErrorPanel, GlassCard, PageHeader, StatusPill } from "@/components/glass-card";
import { PageTransition } from "@/components/page-transition";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyData = Record<string, any>;

export default function RecommendationsPage() {
  const { currency, activeDatasetId, user } = useAppStore();
  const qc = useQueryClient();
  const canEdit = user && ["admin", "manager", "analyst"].includes(user.role);

  const { data = [], isLoading, error, refetch } = useQuery<AnyData[]>({
    queryKey: ["recommendations", activeDatasetId],
    queryFn: () => apiFetch(`/recommendations${buildFilterQuery()}`),
  });

  const refreshMutation = useMutation({
    mutationFn: () => apiFetch(`/recommendations/refresh${buildFilterQuery()}`, { method: "POST" }),
    onSuccess: () => {
      toast.success("Recommendations regenerated from live metrics");
      qc.invalidateQueries({ queryKey: ["recommendations"] });
    },
    onError: (err) => toast.error((err as Error).message),
  });

  const statusMutation = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      apiFetch(`/recommendations/${id}`, { method: "PATCH", body: JSON.stringify({ status }) }),
    onSuccess: () => {
      toast.success("Recommendation status updated");
      qc.invalidateQueries({ queryKey: ["recommendations"] });
    },
  });

  if (isLoading) return <DashboardSkeleton />;
  if (error) return <ErrorPanel message={(error as Error).message} onRetry={() => refetch()} />;

  return (
    <PageTransition>
      <PageHeader
        title="Smart Recommendations"
        description="Deterministic rule-based recommendation engine deriving prioritized, evidence-backed executive actions strictly from real calculated metrics."
        actions={
          canEdit && (
            <button
              onClick={() => refreshMutation.mutate()}
              disabled={refreshMutation.isPending}
              className="inline-flex items-center gap-2 rounded-xl bg-primary px-4 py-2 text-xs font-semibold text-primary-foreground min-h-[40px]"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${refreshMutation.isPending ? "animate-spin" : ""}`} /> Refresh Engine
            </button>
          )
        }
      />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {data.map((r) => (
          <GlassCard key={r.id} hover className="flex flex-col justify-between">
            <div>
              <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                <div className="flex items-center gap-2">
                  <div className="h-8 w-8 rounded-xl bg-sky-500/15 text-sky-400 flex items-center justify-center">
                    <Lightbulb className="h-4 w-4" />
                  </div>
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">{r.category}</span>
                </div>
                <div className="flex items-center gap-1.5">
                  <StatusPill status={r.priority} />
                  <StatusPill status={r.status} />
                </div>
              </div>
              <h3 className="text-base font-semibold text-foreground">{r.title}</h3>
              <p className="text-xs text-muted-foreground mt-2 leading-relaxed">{r.explanation}</p>
              <div className="mt-3 rounded-xl bg-emerald-500/10 border border-emerald-500/20 p-3 text-xs">
                <strong className="text-emerald-500 dark:text-emerald-400">Suggested Action:</strong>{" "}
                <span className="text-foreground/90">{r.suggested_action}</span>
              </div>
            </div>

            <div className="mt-4 pt-3 border-t border-border/50 flex flex-wrap items-center justify-between gap-3">
              <div className="text-xs">
                <span className="text-muted-foreground">Est. Impact: </span>
                <span className="font-bold tabular-nums text-sky-400">
                  {r.estimated_impact > 0 ? formatCurrency(r.estimated_impact, currency) : "Risk Mitigation"}
                </span>
                <span className="text-muted-foreground ml-2">· Confidence: {r.confidence}</span>
              </div>
              {canEdit && r.status === "active" && (
                <div className="flex items-center gap-1.5">
                  <button
                    onClick={() => statusMutation.mutate({ id: r.id, status: "accepted" })}
                    className="inline-flex items-center gap-1 rounded-lg bg-emerald-500/20 text-emerald-400 px-3 py-1.5 text-xs font-semibold hover:bg-emerald-500/30"
                  >
                    <Check className="h-3.5 w-3.5" /> Accept
                  </button>
                  <button
                    onClick={() => statusMutation.mutate({ id: r.id, status: "dismissed" })}
                    className="inline-flex items-center gap-1 rounded-lg border border-border px-2.5 py-1.5 text-xs text-muted-foreground hover:bg-muted/60"
                  >
                    <X className="h-3.5 w-3.5" /> Dismiss
                  </button>
                </div>
              )}
            </div>
          </GlassCard>
        ))}
      </div>
    </PageTransition>
  );
}
