"use client";

import React, { useEffect, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { DollarSign, Percent, RotateCcw, Save, SlidersHorizontal, TrendingUp } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { toast } from "sonner";
import { apiFetch, buildFilterQuery } from "@/lib/api";
import { formatCurrency, formatPct } from "@/lib/format";
import { useAppStore } from "@/lib/store";
import { GlassTooltip } from "@/components/charts";
import { GlassCard, KpiCard, PageHeader, SectionTitle } from "@/components/glass-card";
import { PageTransition } from "@/components/page-transition";

interface SimParams {
  price_change_pct: number;
  volume_change_pct: number;
  discount_change_pct: number;
  opex_change_pct: number;
  marketing_change_pct: number;
  shipping_change_pct: number;
  cogs_change_pct: number;
  acquisition_change_pct: number;
  retention_change_pts: number;
  growth_rate_pct: number;
  enable_elasticity: boolean;
  price_elasticity: number;
}

const DEFAULT_PARAMS: SimParams = {
  price_change_pct: 0,
  volume_change_pct: 0,
  discount_change_pct: 0,
  opex_change_pct: 0,
  marketing_change_pct: 0,
  shipping_change_pct: 0,
  cogs_change_pct: 0,
  acquisition_change_pct: 0,
  retention_change_pts: 0,
  growth_rate_pct: 0,
  enable_elasticity: false,
  price_elasticity: -0.8,
};

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyData = Record<string, any>;

export default function BusinessSimulatorPage() {
  const { currency, activeDatasetId, user } = useAppStore();
  const qc = useQueryClient();
  const [params, setParams] = useState<SimParams>(DEFAULT_PARAMS);
  const [result, setResult] = useState<AnyData | null>(null);
  const [scenarioName, setScenarioName] = useState("");
  const canSave = user && ["admin", "manager", "analyst"].includes(user.role);

  useEffect(() => {
    const timer = setTimeout(async () => {
      try {
        const res = await apiFetch<AnyData>(`/scenarios/simulate${buildFilterQuery()}`, {
          method: "POST",
          body: JSON.stringify(params),
        });
        setResult(res);
      } catch {
        // ignore transient errors
      }
    }, 120);
    return () => clearTimeout(timer);
  }, [params, activeDatasetId]);

  const saveMutation = useMutation({
    mutationFn: () =>
      apiFetch(`/scenarios${buildFilterQuery()}`, {
        method: "POST",
        body: JSON.stringify({
          name: scenarioName.trim() || `Custom Scenario (${new Date().toLocaleDateString()})`,
          scenario_type: "custom",
          description: `Price ${params.price_change_pct}%, Volume ${params.volume_change_pct}%, OpEx ${params.opex_change_pct}%`,
          parameters: params,
        }),
      }),
    onSuccess: () => {
      toast.success("Scenario saved for side-by-side comparison");
      setScenarioName("");
      qc.invalidateQueries({ queryKey: ["scenarios"] });
    },
    onError: (err) => toast.error((err as Error).message),
  });

  const sliders: { key: keyof SimParams; label: string; min: number; max: number; unit: string }[] = [
    { key: "price_change_pct", label: "Product Prices", min: -30, max: 40, unit: "%" },
    { key: "volume_change_pct", label: "Sales Volume", min: -40, max: 60, unit: "%" },
    { key: "discount_change_pct", label: "Discount Rate Change", min: -80, max: 80, unit: "%" },
    { key: "opex_change_pct", label: "Operating Expenses", min: -30, max: 50, unit: "%" },
    { key: "marketing_change_pct", label: "Marketing Expenditure", min: -50, max: 100, unit: "%" },
    { key: "shipping_change_pct", label: "Shipping Costs", min: -30, max: 50, unit: "%" },
    { key: "cogs_change_pct", label: "Unit Cost (COGS)", min: -30, max: 40, unit: "%" },
    { key: "acquisition_change_pct", label: "Customer Acquisition", min: -40, max: 80, unit: "%" },
    { key: "retention_change_pts", label: "Retention Lift", min: -20, max: 20, unit: " pts" },
    { key: "growth_rate_pct", label: "Macro / Market Growth", min: -25, max: 40, unit: "%" },
  ];

  const proj = result?.projected || {};
  const imp = result?.impact || {};

  return (
    <PageTransition>
      <PageHeader
        title="Interactive Business Simulator"
        description="Real-time annualized what-if engine. Demand stays independent of price unless you explicitly enable the elasticity model below."
        actions={
          <button
            onClick={() => setParams(DEFAULT_PARAMS)}
            className="inline-flex items-center gap-1.5 rounded-xl border border-border px-3.5 py-2 text-xs font-medium hover:bg-muted/60 min-h-[40px]"
          >
            <RotateCcw className="h-3.5 w-3.5" /> Reset Baseline
          </button>
        }
      />

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-5">
        <KpiCard label="Projected Revenue" value={formatCurrency(proj.revenue, currency, true)} delta={imp.revenue_delta_pct} deltaLabel="vs baseline" icon={DollarSign} accent="sky" />
        <KpiCard label="Projected Expenses" value={formatCurrency(proj.expenses, currency, true)} subtitle={`COGS: ${formatCurrency(proj.cogs, currency, true)}`} icon={SlidersHorizontal} accent="amber" />
        <KpiCard label="Projected Net Profit" value={formatCurrency(proj.net_profit, currency, true)} subtitle={`Delta: ${imp.net_profit_delta >= 0 ? "+" : ""}${formatCurrency(imp.net_profit_delta, currency, true)}`} icon={TrendingUp} accent={proj.net_profit >= 0 ? "emerald" : "rose"} />
        <KpiCard label="Projected Margin" value={formatPct(proj.profit_margin_pct)} subtitle={`Break-even: ${formatCurrency(proj.break_even_revenue, currency, true)}`} icon={Percent} accent="violet" />
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        {/* Controls */}
        <GlassCard className="xl:col-span-5">
          <SectionTitle title="Simulation Levers" subtitle="Adjust business parameters instantaneously" />
          <div className="space-y-4">
            {sliders.map((s) => (
              <div key={s.key}>
                <div className="flex justify-between text-xs mb-1">
                  <span className="font-medium">{s.label}</span>
                  <span className="tabular-nums font-semibold text-sky-400">
                    {(params[s.key] as number) > 0 ? "+" : ""}
                    {params[s.key] as number}
                    {s.unit}
                  </span>
                </div>
                <input
                  type="range"
                  min={s.min}
                  max={s.max}
                  step={1}
                  value={params[s.key] as number}
                  onChange={(e) => setParams({ ...params, [s.key]: Number(e.target.value) })}
                  className="w-full accent-sky-400 cursor-pointer"
                />
              </div>
            ))}

            <div className="rounded-xl border border-border/60 bg-background/40 p-3.5 space-y-2.5">
              <label className="flex items-center justify-between gap-3 cursor-pointer">
                <div>
                  <p className="text-xs font-semibold">Enable Demand Elasticity Model</p>
                  <p className="text-[11px] text-muted-foreground">When off, changing price does not alter unit demand.</p>
                </div>
                <input
                  type="checkbox"
                  checked={params.enable_elasticity}
                  onChange={(e) => setParams({ ...params, enable_elasticity: e.target.checked })}
                  className="h-4 w-4 accent-sky-400"
                />
              </label>
              {params.enable_elasticity && (
                <div>
                  <div className="flex justify-between text-[11px] mb-1">
                    <span className="text-muted-foreground">Price Elasticity Coefficient (ε)</span>
                    <span className="font-semibold tabular-nums">{params.price_elasticity.toFixed(1)}</span>
                  </div>
                  <input
                    type="range"
                    min={-2.5}
                    max={-0.1}
                    step={0.1}
                    value={params.price_elasticity}
                    onChange={(e) => setParams({ ...params, price_elasticity: Number(e.target.value) })}
                    className="w-full accent-indigo-400"
                  />
                </div>
              )}
            </div>

            {canSave && (
              <div className="flex gap-2 pt-2">
                <input
                  type="text"
                  placeholder="Scenario name (e.g., Q4 Stretch)"
                  value={scenarioName}
                  onChange={(e) => setScenarioName(e.target.value)}
                  className="flex-1 rounded-xl border border-border bg-background/60 px-3 py-2 text-xs min-h-[42px]"
                />
                <button
                  onClick={() => saveMutation.mutate()}
                  disabled={saveMutation.isPending}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-sky-500 to-indigo-500 px-4 py-2 text-xs font-semibold text-white min-h-[42px]"
                >
                  <Save className="h-3.5 w-3.5" /> Save
                </button>
              </div>
            )}
          </div>
        </GlassCard>

        {/* Visualization */}
        <div className="xl:col-span-7 space-y-5">
          <GlassCard>
            <SectionTitle title="Profit Bridge Waterfall" subtitle={result?.basis || "Annualized run-rate comparison"} />
            <div className="h-80">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={result?.waterfall || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" vertical={false} />
                  <XAxis dataKey="stage" tick={{ fontSize: 10, fill: "#94A3B8" }} axisLine={false} tickLine={false} />
                  <YAxis tickFormatter={(v) => formatCurrency(v, currency, true)} tick={{ fontSize: 11, fill: "#94A3B8" }} axisLine={false} tickLine={false} width={68} />
                  <Tooltip content={<GlassTooltip currency={currency} />} />
                  <Bar dataKey="value" name="Profit Impact" radius={[8, 8, 8, 8]}>
                    {(result?.waterfall || []).map((w: { value: number }, i: number) => (
                      <Cell key={i} fill={i === 0 ? "#818CF8" : i === 4 ? "#38BDF8" : w.value >= 0 ? "#34D399" : "#F43F5E"} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </GlassCard>

          <GlassCard>
            <SectionTitle title="Quick Presets" subtitle="Apply realistic executive scenarios instantly" />
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
              {[
                { name: "Baseline", p: DEFAULT_PARAMS },
                { name: "Optimistic", p: { ...DEFAULT_PARAMS, price_change_pct: 6, volume_change_pct: 12, discount_change_pct: -20, growth_rate_pct: 6 } },
                { name: "Cost Trim", p: { ...DEFAULT_PARAMS, opex_change_pct: -12, cogs_change_pct: -5, shipping_change_pct: -8 } },
                { name: "Downside", p: { ...DEFAULT_PARAMS, volume_change_pct: -15, discount_change_pct: 25, opex_change_pct: 8 } },
              ].map((pr) => (
                <button
                  key={pr.name}
                  onClick={() => setParams(pr.p)}
                  className="rounded-xl border border-border/70 bg-background/40 hover:border-sky-400/50 py-3 px-3 text-xs font-semibold transition"
                >
                  {pr.name}
                </button>
              ))}
            </div>
          </GlassCard>
        </div>
      </div>
    </PageTransition>
  );
}
