"use client";

import React from "react";
import { formatCurrency, formatNumber } from "@/lib/format";

export const CHART_COLORS = [
  "#38BDF8", // sky/cyan
  "#34D399", // emerald
  "#818CF8", // indigo/violet
  "#FBBF24", // amber
  "#F472B6", // pink/rose
  "#2DD4BF", // teal
];

interface TooltipPayloadItem {
  name?: string;
  value?: number;
  color?: string;
  dataKey?: string;
}

export function GlassTooltip({
  active,
  payload,
  label,
  currency = "USD",
  mode = "currency",
}: {
  active?: boolean;
  payload?: TooltipPayloadItem[];
  label?: string;
  currency?: string;
  mode?: "currency" | "number" | "pct";
}) {
  if (!active || !payload || payload.length === 0) return null;
  return (
    <div className="rounded-xl border border-border/80 bg-popover/95 px-3.5 py-2.5 shadow-xl backdrop-blur-xl text-xs">
      {label && <p className="font-semibold text-foreground mb-1.5">{label}</p>}
      <div className="space-y-1">
        {payload.map((item, idx) => {
          const val = Number(item.value ?? 0);
          const formatted =
            mode === "currency"
              ? formatCurrency(val, currency)
              : mode === "pct"
              ? `${val.toFixed(1)}%`
              : formatNumber(val);
          return (
            <div key={idx} className="flex items-center justify-between gap-4">
              <span className="flex items-center gap-1.5 text-muted-foreground">
                <span
                  className="h-2 w-2 rounded-full shrink-0"
                  style={{ backgroundColor: item.color || CHART_COLORS[idx % CHART_COLORS.length] }}
                />
                {item.name}
              </span>
              <span className="font-semibold tabular-nums text-foreground">{formatted}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
