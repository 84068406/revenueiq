"use client";

import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ArrowUpDown, ChevronLeft, ChevronRight, Download, Search, X } from "lucide-react";
import { toast } from "sonner";
import { apiDownload, apiFetch, buildFilterQuery } from "@/lib/api";
import { formatCurrency } from "@/lib/format";
import { useAppStore } from "@/lib/store";
import { GlassCard, PageHeader, StatusPill } from "@/components/glass-card";
import { PageTransition } from "@/components/page-transition";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyData = Record<string, any>;

export default function TransactionExplorerPage() {
  const { currency, activeDatasetId } = useAppStore();
  const [search, setSearch] = useState("");
  const [region, setRegion] = useState("All");
  const [status, setStatus] = useState("All");
  const [sortBy, setSortBy] = useState("order_date");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");
  const [page, setPage] = useState(1);
  const [detail, setDetail] = useState<AnyData | null>(null);

  const qs = buildFilterQuery({ search, region, status, sort_by: sortBy, sort_dir: sortDir, page, page_size: 20 });
  const { data, isLoading } = useQuery<AnyData>({
    queryKey: ["transactions", activeDatasetId, search, region, status, sortBy, sortDir, page],
    queryFn: () => apiFetch(`/transactions${qs}`),
  });

  const toggleSort = (col: string) => {
    if (sortBy === col) setSortDir((d) => (d === "desc" ? "asc" : "desc"));
    else {
      setSortBy(col);
      setSortDir("desc");
    }
  };

  const openDetail = async (id: string) => {
    try {
      const d = await apiFetch<AnyData>(`/transactions/${id}`);
      setDetail(d);
    } catch (e) {
      toast.error((e as Error).message);
    }
  };

  const exportCsv = () => {
    const expQs = buildFilterQuery({ search, region, status });
    apiDownload(`/transactions/export${expQs}`, "revenueiq_transactions.csv").catch((e) => toast.error(e.message));
  };

  return (
    <PageTransition>
      <PageHeader
        title="Transaction Explorer"
        description="Server-side paginated, searchable, and sortable ledger backed by the active dataset."
        actions={
          <button
            onClick={exportCsv}
            className="inline-flex items-center gap-2 rounded-xl bg-primary px-4 py-2 text-xs font-semibold text-primary-foreground min-h-[40px]"
          >
            <Download className="h-3.5 w-3.5" /> Export CSV
          </button>
        }
      />

      <GlassCard className="mb-4 p-3 flex flex-wrap items-center gap-2.5">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="h-3.5 w-3.5 text-muted-foreground absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            placeholder="Search order ID, customer, country…"
            className="w-full rounded-xl border border-border bg-background/60 pl-9 pr-3 py-2 text-xs min-h-[38px]"
          />
        </div>
        <select value={region} onChange={(e) => { setRegion(e.target.value); setPage(1); }} className="rounded-xl border border-border bg-background/60 px-3 py-2 text-xs min-h-[38px]">
          <option value="All">All Regions</option>
          {["North America", "Europe", "Asia-Pacific", "Latin America", "Middle East & Africa"].map((r) => (
            <option key={r} value={r}>{r}</option>
          ))}
        </select>
        <select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }} className="rounded-xl border border-border bg-background/60 px-3 py-2 text-xs min-h-[38px]">
          <option value="All">All Statuses</option>
          {["completed", "partial_refund", "refunded"].map((s) => (
            <option key={s} value={s}>{s.replace("_", " ")}</option>
          ))}
        </select>
      </GlassCard>

      <GlassCard>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="text-left text-muted-foreground border-b border-border/60">
                <th className="py-2.5 cursor-pointer" onClick={() => toggleSort("external_order_id")}>
                  <span className="inline-flex items-center gap-1">Order ID <ArrowUpDown className="h-3 w-3" /></span>
                </th>
                <th className="py-2.5 cursor-pointer" onClick={() => toggleSort("order_date")}>
                  <span className="inline-flex items-center gap-1">Date <ArrowUpDown className="h-3 w-3" /></span>
                </th>
                <th className="py-2.5">Customer</th>
                <th className="py-2.5">Region</th>
                <th className="py-2.5">Status</th>
                <th className="py-2.5">Payment</th>
                <th className="py-2.5 text-right cursor-pointer" onClick={() => toggleSort("net_revenue")}>
                  <span className="inline-flex items-center gap-1 justify-end">Net Revenue <ArrowUpDown className="h-3 w-3" /></span>
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border/40">
              {isLoading ? (
                <tr><td colSpan={7} className="py-10 text-center text-muted-foreground">Loading transactions…</td></tr>
              ) : (data?.items || []).length === 0 ? (
                <tr><td colSpan={7} className="py-10 text-center text-muted-foreground">No matching transactions.</td></tr>
              ) : (
                (data?.items || []).map((t: AnyData) => (
                  <tr key={t.id} onClick={() => openDetail(t.id)} className="hover:bg-sky-500/10 cursor-pointer transition">
                    <td className="py-2.5 font-mono text-[11px] text-sky-400 pr-2 whitespace-nowrap">{t.external_order_id}</td>
                    <td className="py-2.5 text-muted-foreground pr-2 whitespace-nowrap">{t.order_date}</td>
                    <td className="py-2.5 font-medium pr-2">{t.customer_name}</td>
                    <td className="py-2.5 text-muted-foreground pr-2">{t.region}</td>
                    <td className="py-2.5 pr-2"><StatusPill status={t.status} /></td>
                    <td className="py-2.5 pr-2"><StatusPill status={t.payment_status} /></td>
                    <td className="py-2.5 text-right tabular-nums font-semibold whitespace-nowrap">{formatCurrency(t.net_revenue, currency)}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        <div className="mt-4 pt-3 border-t border-border/50 flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
          <span>
            Showing page <strong className="text-foreground">{data?.page || 1}</strong> of{" "}
            <strong className="text-foreground">{data?.total_pages || 1}</strong> ({data?.total?.toLocaleString() || 0} total)
          </span>
          <div className="flex items-center gap-2">
            <button disabled={page <= 1} onClick={() => setPage((p) => p - 1)} className="inline-flex items-center gap-1 rounded-lg border border-border px-3 py-1.5 disabled:opacity-40 hover:bg-muted/60">
              <ChevronLeft className="h-3.5 w-3.5" /> Prev
            </button>
            <button disabled={page >= (data?.total_pages || 1)} onClick={() => setPage((p) => p + 1)} className="inline-flex items-center gap-1 rounded-lg border border-border px-3 py-1.5 disabled:opacity-40 hover:bg-muted/60">
              Next <ChevronRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </GlassCard>

      {/* Transaction Detail Modal */}
      {detail && (
        <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4" onClick={() => setDetail(null)}>
          <div className="glass-sidebar rounded-3xl p-6 w-full max-w-lg max-h-[85vh] overflow-y-auto" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-center justify-between mb-4">
              <div>
                <h3 className="text-base font-bold font-mono text-sky-400">{detail.external_order_id}</h3>
                <p className="text-xs text-muted-foreground">{detail.order_date} · {detail.customer_name}</p>
              </div>
              <button onClick={() => setDetail(null)} className="h-9 w-9 rounded-xl flex items-center justify-center hover:bg-muted/60"><X className="h-4 w-4" /></button>
            </div>
            <div className="grid grid-cols-2 gap-3 text-xs mb-4">
              <div className="rounded-xl bg-muted/40 p-3"><div className="text-muted-foreground">Gross Amount</div><div className="font-semibold tabular-nums mt-0.5">{formatCurrency(detail.gross_amount, currency)}</div></div>
              <div className="rounded-xl bg-muted/40 p-3"><div className="text-muted-foreground">Discount</div><div className="font-semibold tabular-nums mt-0.5 text-amber-400">{formatCurrency(detail.discount_amount, currency)}</div></div>
              <div className="rounded-xl bg-muted/40 p-3"><div className="text-muted-foreground">Refund</div><div className="font-semibold tabular-nums mt-0.5 text-rose-400">{formatCurrency(detail.refund_amount, currency)}</div></div>
              <div className="rounded-xl bg-muted/40 p-3"><div className="text-muted-foreground">Net Revenue</div><div className="font-bold tabular-nums mt-0.5 text-emerald-400">{formatCurrency(detail.net_revenue, currency)}</div></div>
            </div>
            <h4 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground mb-2">Line Items</h4>
            <div className="space-y-2">
              {(detail.items || []).map((it: AnyData, i: number) => (
                <div key={i} className="rounded-xl border border-border/50 p-3 flex justify-between text-xs">
                  <div>
                    <div className="font-medium">{it.product_name}</div>
                    <div className="text-muted-foreground">{it.category} · Qty {it.quantity}</div>
                  </div>
                  <div className="font-semibold tabular-nums">{formatCurrency(it.line_revenue, currency)}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </PageTransition>
  );
}
