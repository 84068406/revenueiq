"use client";

import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Wallet, TrendingDown, PieChart as PieIcon, Layers } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { toast } from "sonner";
import { apiFetch, buildFilterQuery } from "@/lib/api";
import { formatCurrency, formatPct } from "@/lib/format";
import { useAppStore } from "@/lib/store";
import { CHART_COLORS, GlassTooltip } from "@/components/charts";
import { DashboardSkeleton, ErrorPanel, GlassCard, KpiCard, PageHeader, SectionTitle } from "@/components/glass-card";
import { PageTransition } from "@/components/page-transition";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyData = Record<string, any>;

export default function ExpensesPage() {
  const { currency, activeDatasetId, user } = useAppStore();
  const qc = useQueryClient();
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({
    expense_date: new Date().toISOString().slice(0, 10),
    category: "Marketing",
    department: "Growth",
    vendor: "",
    amount: "",
    budget_amount: "",
    description: "",
    is_fixed: false,
  });

  const { data, isLoading, error, refetch } = useQuery<AnyData>({
    queryKey: ["expenses", activeDatasetId],
    queryFn: () => apiFetch(`/expenses/analytics${buildFilterQuery()}`),
  });

  const addMutation = useMutation({
    mutationFn: () =>
      apiFetch(`/expenses${buildFilterQuery()}`, {
        method: "POST",
        body: JSON.stringify({
          ...form,
          amount: Number(form.amount),
          budget_amount: form.budget_amount ? Number(form.budget_amount) : null,
        }),
      }),
    onSuccess: () => {
      toast.success("Expense recorded");
      setShowForm(false);
      setForm({ ...form, vendor: "", amount: "", budget_amount: "", description: "" });
      qc.invalidateQueries({ queryKey: ["expenses"] });
      qc.invalidateQueries({ queryKey: ["overview"] });
    },
    onError: (err) => toast.error((err as Error).message),
  });

  if (isLoading) return <DashboardSkeleton />;
  if (error) return <ErrorPanel message={(error as Error).message} onRetry={() => refetch()} />;

  const s = data?.summary || {};
  const canEdit = user && ["admin", "manager"].includes(user.role);

  return (
    <PageTransition>
      <PageHeader
        title="Expense Intelligence"
        description="Operating cost breakdown, budget variance tracking, fixed vs variable structure, and cost growth analysis."
        actions={
          canEdit && (
            <button
              onClick={() => setShowForm((v) => !v)}
              className="inline-flex items-center gap-2 rounded-xl bg-primary px-4 py-2 text-xs font-semibold text-primary-foreground min-h-[40px]"
            >
              <Plus className="h-4 w-4" /> Log Expense
            </button>
          )
        }
      />

      {showForm && (
        <GlassCard className="mb-5">
          <SectionTitle title="Record Operating Expense" />
          <form
            onSubmit={(e) => {
              e.preventDefault();
              addMutation.mutate();
            }}
            className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3"
          >
            <input type="date" required value={form.expense_date} onChange={(e) => setForm({ ...form, expense_date: e.target.value })} className="rounded-xl border border-border bg-background/60 px-3 py-2 text-sm min-h-[42px]" />
            <select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} className="rounded-xl border border-border bg-background/60 px-3 py-2 text-sm min-h-[42px]">
              {["Payroll", "Marketing", "Cloud Infra", "R&D", "Operations", "G&A"].map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
            <input type="number" step="0.01" required placeholder="Amount ($)" value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} className="rounded-xl border border-border bg-background/60 px-3 py-2 text-sm min-h-[42px]" />
            <input type="number" step="0.01" placeholder="Budget ($ optional)" value={form.budget_amount} onChange={(e) => setForm({ ...form, budget_amount: e.target.value })} className="rounded-xl border border-border bg-background/60 px-3 py-2 text-sm min-h-[42px]" />
            <input type="text" placeholder="Vendor" value={form.vendor} onChange={(e) => setForm({ ...form, vendor: e.target.value })} className="rounded-xl border border-border bg-background/60 px-3 py-2 text-sm min-h-[42px]" />
            <input type="text" placeholder="Description" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} className="rounded-xl border border-border bg-background/60 px-3 py-2 text-sm lg:col-span-2 min-h-[42px]" />
            <button type="submit" disabled={addMutation.isPending} className="rounded-xl bg-emerald-500 text-white font-semibold text-sm min-h-[42px] hover:opacity-90">
              {addMutation.isPending ? "Saving…" : "Save Expense"}
            </button>
          </form>
        </GlassCard>
      )}

      {data?.empty ? (
        <GlassCard className="py-12 text-center text-sm text-muted-foreground">
          No operating expense entries exist for this dataset yet. Managers can log expenses above.
        </GlassCard>
      ) : (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-5">
            <KpiCard label="Total Operating Expenses" value={formatCurrency(s.total_expenses, currency, true)} icon={Wallet} accent="amber" />
            <KpiCard label="OpEx / Revenue Ratio" value={formatPct(s.opex_to_revenue_pct)} icon={PieIcon} accent="sky" />
            <KpiCard label="Budget Variance" value={formatCurrency(s.budget_variance, currency, true)} subtitle={`Budget: ${formatCurrency(s.total_budget, currency, true)}`} icon={TrendingDown} accent={s.budget_variance > 0 ? "rose" : "emerald"} />
            <KpiCard label="Fixed vs Variable" value={formatCurrency(s.fixed_expenses, currency, true)} subtitle={`Variable: ${formatCurrency(s.variable_expenses, currency, true)}`} icon={Layers} accent="violet" />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 mb-5">
            <GlassCard className="lg:col-span-8">
              <SectionTitle title="Monthly Actual vs Budget" subtitle="Operating expense trend and variance" />
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data?.monthly || []}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" vertical={false} />
                    <XAxis dataKey="month" tick={{ fontSize: 11, fill: "#94A3B8" }} axisLine={false} tickLine={false} />
                    <YAxis tickFormatter={(v) => formatCurrency(v, currency, true)} tick={{ fontSize: 11, fill: "#94A3B8" }} axisLine={false} tickLine={false} width={68} />
                    <Tooltip content={<GlassTooltip currency={currency} />} />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Bar dataKey="actual" name="Actual Spend" fill="#38BDF8" radius={[6, 6, 0, 0]} />
                    <Bar dataKey="budget" name="Budget" fill="#818CF8" fillOpacity={0.55} radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </GlassCard>

            <GlassCard className="lg:col-span-4">
              <SectionTitle title="Spend by Category" />
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={data?.by_category || []} dataKey="amount" nameKey="category" innerRadius={52} outerRadius={84} paddingAngle={3}>
                      {(data?.by_category || []).map((_: unknown, idx: number) => (
                        <Cell key={idx} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip content={<GlassTooltip currency={currency} />} />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </GlassCard>
          </div>

          <GlassCard>
            <SectionTitle title="Expense Ledger" subtitle="Latest operating expense records" />
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="text-left text-muted-foreground border-b border-border/60">
                    <th className="py-2">Date</th>
                    <th className="py-2">Category</th>
                    <th className="py-2">Vendor</th>
                    <th className="py-2">Type</th>
                    <th className="py-2 text-right">Budget</th>
                    <th className="py-2 text-right">Actual</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border/40">
                  {(data?.entries || []).slice(0, 25).map((e: AnyData) => (
                    <tr key={e.id} className="hover:bg-muted/30">
                      <td className="py-2.5 text-muted-foreground whitespace-nowrap">{e.expense_date}</td>
                      <td className="py-2.5 font-medium">{e.category}</td>
                      <td className="py-2.5 text-muted-foreground">{e.vendor || "—"}</td>
                      <td className="py-2.5 text-muted-foreground">{e.is_fixed ? "Fixed" : "Variable"}</td>
                      <td className="py-2.5 text-right tabular-nums text-muted-foreground">{formatCurrency(e.budget_amount, currency)}</td>
                      <td className="py-2.5 text-right tabular-nums font-semibold">{formatCurrency(e.amount, currency)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </GlassCard>
        </>
      )}
    </PageTransition>
  );
}
