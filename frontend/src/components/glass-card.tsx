"use client";

import React, { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { AlertCircle, ArrowDownRight, ArrowUpRight, RefreshCw, type LucideIcon } from "lucide-react";
import { cn } from "@/lib/utils";

export function GlassCard({
  children,
  className,
  hover = false,
}: {
  children: React.ReactNode;
  className?: string;
  hover?: boolean;
}) {
  return (
    <div
      className={cn(
        "glass-panel rounded-2xl p-5",
        hover && "glass-hover",
        className
      )}
    >
      {children}
    </div>
  );
}

export function PageHeader({
  title,
  description,
  badge,
  actions,
}: {
  title: string;
  description?: string;
  badge?: React.ReactNode;
  actions?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between mb-6">
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-2.5">
          <h1 className="text-2xl sm:text-[26px] font-semibold tracking-tight text-foreground">
            {title}
          </h1>
          {badge}
        </div>
        {description && (
          <p className="text-sm text-muted-foreground mt-1 max-w-3xl leading-relaxed">
            {description}
          </p>
        )}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2 shrink-0">{actions}</div>}
    </div>
  );
}

function useAnimatedValue(target: number | null | undefined): number {
  const [display, setDisplay] = useState(0);
  useEffect(() => {
    if (target === null || target === undefined || Number.isNaN(target)) return;
    let raf = 0;
    const start = performance.now();
    const duration = 520;
    const initial = 0;
    const tick = (now: number) => {
      const progress = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - progress, 3);
      setDisplay(initial + (target - initial) * eased);
      if (progress < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [target]);
  return display;
}

export function KpiCard({
  label,
  value,
  rawNumber,
  formatter,
  delta,
  deltaLabel,
  icon: Icon,
  accent = "sky",
  subtitle,
  invertDelta = false,
}: {
  label: string;
  value?: string;
  rawNumber?: number | null;
  formatter?: (n: number) => string;
  delta?: number | null;
  deltaLabel?: string;
  icon?: LucideIcon;
  accent?: "sky" | "emerald" | "violet" | "amber" | "rose" | "indigo";
  subtitle?: string;
  invertDelta?: boolean;
}) {
  const animated = useAnimatedValue(rawNumber);
  const shown =
    rawNumber === null
      ? "Unavailable"
      : rawNumber !== undefined && formatter
      ? formatter(animated)
      : value ?? "—";

  const isPositive = delta !== undefined && delta !== null ? (invertDelta ? delta <= 0 : delta >= 0) : null;
  const accentMap: Record<string, string> = {
    sky: "from-sky-500/20 to-cyan-500/5 text-sky-500 dark:text-sky-400 ring-sky-500/25",
    emerald: "from-emerald-500/20 to-teal-500/5 text-emerald-600 dark:text-emerald-400 ring-emerald-500/25",
    violet: "from-violet-500/20 to-indigo-500/5 text-violet-600 dark:text-violet-400 ring-violet-500/25",
    amber: "from-amber-500/20 to-orange-500/5 text-amber-600 dark:text-amber-400 ring-amber-500/25",
    rose: "from-rose-500/20 to-pink-500/5 text-rose-600 dark:text-rose-400 ring-rose-500/25",
    indigo: "from-indigo-500/20 to-blue-500/5 text-indigo-600 dark:text-indigo-400 ring-indigo-500/25",
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.22 }}
      className="glass-panel glass-hover rounded-2xl p-4 sm:p-5 flex flex-col justify-between min-w-0"
    >
      <div className="flex items-start justify-between gap-3">
        <span className="text-xs font-medium uppercase tracking-wider text-muted-foreground truncate">
          {label}
        </span>
        {Icon && (
          <div className={cn("h-9 w-9 shrink-0 rounded-xl bg-gradient-to-br ring-1 flex items-center justify-center", accentMap[accent])}>
            <Icon className="h-4 w-4" />
          </div>
        )}
      </div>

      <div className="mt-3">
        <div className="text-2xl sm:text-[26px] font-bold tracking-tight tabular-nums text-foreground truncate">
          {shown}
        </div>
        <div className="mt-2 flex flex-wrap items-center gap-2 text-xs">
          {delta !== undefined && delta !== null && (
            <span
              className={cn(
                "inline-flex items-center gap-0.5 rounded-full px-2 py-0.5 font-semibold tabular-nums",
                isPositive
                  ? "bg-emerald-500/15 text-emerald-600 dark:text-emerald-400"
                  : "bg-rose-500/15 text-rose-600 dark:text-rose-400"
              )}
            >
              {delta >= 0 ? <ArrowUpRight className="h-3.5 w-3.5" /> : <ArrowDownRight className="h-3.5 w-3.5" />}
              {Math.abs(delta).toFixed(1)}%
            </span>
          )}
          {(deltaLabel || subtitle) && (
            <span className="text-muted-foreground truncate">{deltaLabel || subtitle}</span>
          )}
        </div>
      </div>
    </motion.div>
  );
}

export function StatusPill({
  status,
  className,
}: {
  status: string;
  className?: string;
}) {
  const s = (status || "").toLowerCase();
  let tone = "bg-slate-500/15 text-slate-600 dark:text-slate-300 ring-slate-500/20";
  if (["completed", "paid", "settled", "active", "resolved", "accepted", "healthy", "strong", "on track", "success", "low", "confirmed", "ready"].includes(s)) {
    tone = "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 ring-emerald-500/25";
  } else if (["critical", "unpaid", "missing", "failed", "negative-margin sale", "action needed"].includes(s)) {
    tone = "bg-rose-500/15 text-rose-700 dark:text-rose-300 ring-rose-500/25";
  } else if (["high", "warning", "mismatch", "discrepancy", "partial_refund", "refunded", "investigating", "watch", "medium"].includes(s)) {
    tone = "bg-amber-500/15 text-amber-700 dark:text-amber-300 ring-amber-500/25";
  } else if (["open", "info", "configured", "reviewed", "suspected", "demo"].includes(s)) {
    tone = "bg-sky-500/15 text-sky-700 dark:text-sky-300 ring-sky-500/25";
  }

  return (
    <span className={cn("inline-flex items-center rounded-full px-2.5 py-0.5 text-[11px] font-semibold capitalize ring-1 whitespace-nowrap", tone, className)}>
      {status.replace(/_/g, " ")}
    </span>
  );
}

export function SectionTitle({
  title,
  subtitle,
  right,
}: {
  title: string;
  subtitle?: string;
  right?: React.ReactNode;
}) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
      <div className="min-w-0">
        <h2 className="text-base font-semibold tracking-tight text-foreground">{title}</h2>
        {subtitle && <p className="text-xs text-muted-foreground mt-0.5">{subtitle}</p>}
      </div>
      {right}
    </div>
  );
}

export function DashboardSkeleton({ rows = 2 }: { rows?: number }) {
  return (
    <div className="space-y-5 animate-pulse">
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {Array.from({ length: 4 }).map((_, i) => (
          <div key={i} className="glass-panel rounded-2xl h-32" />
        ))}
      </div>
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div className="glass-panel rounded-2xl h-72" />
          <div className="glass-panel rounded-2xl h-72" />
        </div>
      ))}
    </div>
  );
}

export function ErrorPanel({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <GlassCard className="flex flex-col items-center justify-center py-12 text-center">
      <div className="h-12 w-12 rounded-2xl bg-rose-500/15 text-rose-500 flex items-center justify-center mb-3">
        <AlertCircle className="h-6 w-6" />
      </div>
      <h3 className="text-base font-semibold">Unable to load data</h3>
      <p className="text-sm text-muted-foreground mt-1 max-w-md">{message}</p>
      {onRetry && (
        <button
          onClick={onRetry}
          className="mt-4 inline-flex items-center gap-2 rounded-xl bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:opacity-90 transition min-h-[44px]"
        >
          <RefreshCw className="h-4 w-4" /> Retry
        </button>
      )}
    </GlassCard>
  );
}

export function EmptyState({
  title,
  description,
  action,
  icon: Icon,
}: {
  title: string;
  description: string;
  action?: React.ReactNode;
  icon?: LucideIcon;
}) {
  return (
    <GlassCard className="flex flex-col items-center justify-center py-14 text-center">
      {Icon && (
        <div className="h-12 w-12 rounded-2xl bg-sky-500/15 text-sky-400 flex items-center justify-center mb-3">
          <Icon className="h-6 w-6" />
        </div>
      )}
      <h3 className="text-base font-semibold">{title}</h3>
      <p className="text-sm text-muted-foreground mt-1 max-w-md">{description}</p>
      {action && <div className="mt-5">{action}</div>}
    </GlassCard>
  );
}
