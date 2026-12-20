"use client";

import React from "react";
import { RotateCcw, SlidersHorizontal } from "lucide-react";
import { useAppStore } from "@/lib/store";
import { cn } from "@/lib/utils";

interface FilterOptions {
  regions?: string[];
  categories?: string[];
  channels?: string[];
}

export function GlobalFilterBar({
  options,
  showCategory = true,
  showChannel = true,
  className,
}: {
  options?: FilterOptions;
  showCategory?: boolean;
  showChannel?: boolean;
  className?: string;
}) {
  const { filters, setFilters, resetFilters, currency, setCurrency } = useAppStore();

  const applyPreset = (preset: string) => {
    const today = new Date();
    const fmt = (d: Date) => d.toISOString().slice(0, 10);
    if (preset === "all") {
      setFilters({ preset, start_date: "", end_date: "" });
      return;
    }
    const start = new Date(today);
    if (preset === "30d") start.setDate(today.getDate() - 30);
    else if (preset === "90d") start.setDate(today.getDate() - 90);
    else if (preset === "180d") start.setDate(today.getDate() - 180);
    else if (preset === "1y") start.setFullYear(today.getFullYear() - 1);
    setFilters({ preset, start_date: fmt(start), end_date: fmt(today) });
  };

  const hasActive =
    filters.preset !== "all" ||
    filters.region !== "All" ||
    filters.category !== "All" ||
    filters.channel !== "All";

  return (
    <div className={cn("glass-panel rounded-2xl p-3 mb-5 flex flex-wrap items-center gap-2.5", className)}>
      <div className="flex items-center gap-1.5 text-xs font-semibold text-muted-foreground mr-1">
        <SlidersHorizontal className="h-3.5 w-3.5 text-sky-400" />
        <span className="hidden sm:inline">Filters</span>
      </div>

      {/* Period presets */}
      <div className="flex items-center rounded-xl bg-muted/60 p-0.5 gap-0.5">
        {[
          { id: "30d", label: "30D" },
          { id: "90d", label: "90D" },
          { id: "180d", label: "6M" },
          { id: "1y", label: "1Y" },
          { id: "all", label: "All" },
        ].map((p) => (
          <button
            key={p.id}
            onClick={() => applyPreset(p.id)}
            className={cn(
              "px-2.5 py-1.5 rounded-lg text-xs font-medium transition min-h-[34px]",
              filters.preset === p.id
                ? "bg-primary text-primary-foreground shadow-sm"
                : "text-muted-foreground hover:text-foreground"
            )}
          >
            {p.label}
          </button>
        ))}
      </div>

      <select
        aria-label="Filter by region"
        value={filters.region}
        onChange={(e) => setFilters({ region: e.target.value })}
        className="rounded-xl border border-border bg-background/70 px-3 py-1.5 text-xs font-medium text-foreground focus:outline-none focus:ring-2 focus:ring-ring min-h-[38px]"
      >
        <option value="All">All Regions</option>
        {(options?.regions || []).map((r) => (
          <option key={r} value={r}>{r}</option>
        ))}
      </select>

      {showCategory && (
        <select
          aria-label="Filter by category"
          value={filters.category}
          onChange={(e) => setFilters({ category: e.target.value })}
          className="rounded-xl border border-border bg-background/70 px-3 py-1.5 text-xs font-medium text-foreground focus:outline-none focus:ring-2 focus:ring-ring min-h-[38px]"
        >
          <option value="All">All Categories</option>
          {(options?.categories || []).map((c) => (
            <option key={c} value={c}>{c}</option>
          ))}
        </select>
      )}

      {showChannel && (
        <select
          aria-label="Filter by sales channel"
          value={filters.channel}
          onChange={(e) => setFilters({ channel: e.target.value })}
          className="rounded-xl border border-border bg-background/70 px-3 py-1.5 text-xs font-medium text-foreground focus:outline-none focus:ring-2 focus:ring-ring min-h-[38px]"
        >
          <option value="All">All Channels</option>
          {(options?.channels || []).map((ch) => (
            <option key={ch} value={ch}>{ch}</option>
          ))}
        </select>
      )}

      <div className="flex items-center gap-2 ml-auto">
        <select
          aria-label="Display currency"
          value={currency}
          onChange={(e) => setCurrency(e.target.value)}
          className="rounded-xl border border-border bg-background/70 px-2.5 py-1.5 text-xs font-semibold text-foreground focus:outline-none focus:ring-2 focus:ring-ring min-h-[38px]"
        >
          <option value="USD">USD ($)</option>
          <option value="EUR">EUR (€)</option>
          <option value="GBP">GBP (£)</option>
          <option value="INR">INR (₹)</option>
        </select>

        {hasActive && (
          <button
            onClick={resetFilters}
            className="inline-flex items-center gap-1 rounded-xl border border-border px-2.5 py-1.5 text-xs font-medium text-muted-foreground hover:text-foreground hover:bg-muted/60 transition min-h-[38px]"
          >
            <RotateCcw className="h-3.5 w-3.5" /> Reset
          </button>
        )}
      </div>
    </div>
  );
}
