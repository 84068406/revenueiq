"use client";

import React from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Scale, Trash2 } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { toast } from "sonner";
import { apiFetch, buildFilterQuery } from "@/lib/api";
import { formatCurrency, formatPct } from "@/lib/format";
import { useAppStore } from "@/lib/store";
import { GlassTooltip } from "@/components/charts";
import { DashboardSkeleton, ErrorPanel, GlassCard, PageHeader, SectionTitle, StatusPill } from "@/components/glass-card";
import { PageTransition } from "@/components/page-transition";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyData = Record<string, any>;

export default function ScenarioComparisonPage() {
  const { currency, activeDatasetId, user } = useAppStore();
  const qc = useQueryClient();
  const canEdit = user && ["admin", "manager", "analyst"].includes(user.role);

  const { data = [], isLoading, error, refetch } = useQuery<AnyData[]>({
    queryKey: ["scenarios", activeDatasetId],
    queryFn: () => apiFetch(`/scenarios${buildFilterQuery()}`),
  });

  const delMutation = useMutation({
    mutationFn: (id: string) => apiFetch(`/scenarios/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      toast.success("Scenario deleted");
      qc.invalidateQueries({ queryKey: ["scenarios"] });
    },
    onError: (err) => toast.error((err as Error).message),
  });

  if (isLoading) return <DashboardSkeleton />;
  if (error) return <ErrorPanel message={(error as Error).message} onRetry={() => refetch()} />;

  const chartData = data.map((s) => ({
    name: s.name,
    Revenue: s.results?.projected?.revenue || 0,
    Expenses: s.results?.projected?.expenses || 0,
    "Net Profit": s.results?.projected?.net_profit || 0,
  }));

  return (
    <PageTransition>
      <PageHeader
        title="Scenario Comparison"
        description="Side-by-side financial projections comparing Baseline, Optimistic, Realistic, Pessimistic, and custom saved scenarios."
        actions={
          <Link href="/simulator" className="inline-flex items-center gap-2 rounded-xl bg-primary px-4 py-2 text-xs font-semibold text-primary-foreground min-h-[40px]">
            <Plus className="h-4 w-4" /> New Custom Scenario
          </Link>
        }
      />

      <GlassCard className="mb-5">
        <SectionTitle title="Revenue, Expenses & Net Profit Comparison" subtitle="Annualized scenario outlook" />
        <div className="h-80">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" vertical={false} />
              <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#94A3B8" }} axisLine={false} tickLine={false} />
              <YAxis tickFormatter={(v) => formatCurrency(v, currency, true)} tick={{ fontSize: 11, fill: "#94A3B8" }} axisLine={false} tickLine={false} width={68} />
              <Tooltip content={<GlassTooltip currency={currency} />} />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              <Bar dataKey="Revenue" fill="#38BDF8" radius={[6, 6, 0, 0]} />
              <Bar dataKey="Expenses" fill="#818CF8" radius={[6, 6, 0, 0]} />
              <Bar dataKey="Net Profit" fill="#34D399" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </GlassCard>

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
        {data.map((sc) => {
          const p = sc.results?.projected || {};
          const imp = sc.results?.impact || {};
          return (
            <GlassCard key={sc.id} hover className="flex flex-col justify-between">
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2 min-w-0">
                    <Scale className="h-4 w-4 text-sky-400 shrink-0" />
                    <h3 className="text-sm font-semibold truncate">{sc.name}</h3>
                  </div>
                  <StatusPill status={sc.scenario_type} />
                </div>
                <p className="text-xs text-muted-foreground mt-2">{sc.description || "Saved simulation scenario"}</p>
                <div className="mt-4 space-y-2 text-xs">
                  <div className="flex justify-between"><span className="text-muted-foreground">Revenue</span><span className="font-semibold tabular-nums">{formatCurrency(p.revenue, currency, true)}</span></div>
                  <div className="flex justify-between"><span className="text-muted-foreground">Expenses</span><span className="tabular-nums">{formatCurrency(p.expenses, currency, true)}</span></div>
                  <div className="flex justify-between"><span className="text-muted-foreground">Net Profit</span><span className="font-semibold text-emerald-400 tabular-nums">{formatCurrency(p.net_profit, currency, true)}</span></div>
                  <div className="flex justify-between"><span className="text-muted-foreground">Margin</span><span className="tabular-nums">{formatPct(p.profit_margin_pct)}</span></div>
                  <div className="flex justify-between"><span className="text-muted-foreground">Revenue Delta</span><span className={`font-semibold tabular-nums ${(imp.revenue_delta_pct || 0) >= 0 ? "text-emerald-400" : "text-rose-400"}`}>{formatPct(imp.revenue_delta_pct, true)}</span></div>
                </div>
              </div>
              {canEdit && sc.scenario_type === "custom" && (
                <button
                  onClick={() => delMutation.mutate(sc.id)}
                  className="mt-4 flex items-center justify-center gap-1.5 rounded-xl border border-rose-500/30 text-rose-400 py-2 text-xs font-medium hover:bg-rose-500/10"
                >
                  <Trash2 className="h-3.5 w-3.5" /> Delete
                </button>
              )}
            </GlassCard>
          );
        })}
      </div>
    </PageTransition>
  );
}
