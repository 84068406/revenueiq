"use client";

import React from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, CheckCheck } from "lucide-react";
import { toast } from "sonner";
import { apiFetch } from "@/lib/api";
import { formatShortDate } from "@/lib/format";
import { DashboardSkeleton, ErrorPanel, GlassCard, PageHeader, StatusPill } from "@/components/glass-card";
import { PageTransition } from "@/components/page-transition";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyData = Record<string, any>;

export default function NotificationsPage() {
  const qc = useQueryClient();
  const { data = [], isLoading, error, refetch } = useQuery<AnyData[]>({
    queryKey: ["notifications"],
    queryFn: () => apiFetch("/notifications"),
  });

  const markAll = useMutation({
    mutationFn: () => apiFetch("/notifications/read-all", { method: "POST" }),
    onSuccess: () => {
      toast.success("All notifications marked as read");
      qc.invalidateQueries({ queryKey: ["notifications"] });
    },
  });

  const markOne = useMutation({
    mutationFn: (id: string) => apiFetch(`/notifications/${id}/read`, { method: "PATCH" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["notifications"] }),
  });

  if (isLoading) return <DashboardSkeleton rows={1} />;
  if (error) return <ErrorPanel message={(error as Error).message} onRetry={() => refetch()} />;

  return (
    <PageTransition>
      <PageHeader
        title="Notifications"
        description="Alerts from dataset imports, revenue leakage scans, ML forecasts, and report exports."
        actions={
          <button
            onClick={() => markAll.mutate()}
            className="inline-flex items-center gap-2 rounded-xl border border-border px-4 py-2 text-xs font-semibold hover:bg-muted/60 min-h-[40px]"
          >
            <CheckCheck className="h-4 w-4" /> Mark All Read
          </button>
        }
      />

      <GlassCard>
        <div className="space-y-3">
          {data.length === 0 ? (
            <p className="py-10 text-center text-sm text-muted-foreground">You are completely caught up.</p>
          ) : (
            data.map((n) => (
              <div
                key={n.id}
                className={`rounded-2xl border p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 transition ${
                  n.is_read ? "border-border/40 bg-background/25 opacity-75" : "border-sky-400/35 bg-sky-500/5"
                }`}
              >
                <div className="flex items-start gap-3">
                  <div className="h-9 w-9 rounded-xl bg-sky-500/15 text-sky-400 flex items-center justify-center shrink-0">
                    <Bell className="h-4 w-4" />
                  </div>
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-semibold">{n.title}</span>
                      <StatusPill status={n.severity} />
                    </div>
                    <p className="text-xs text-muted-foreground mt-1">{n.message}</p>
                    <p className="text-[11px] text-muted-foreground mt-1">{formatShortDate(n.created_at)}</p>
                  </div>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  {n.link && (
                    <Link href={n.link} className="rounded-lg bg-primary/15 text-sky-400 px-3 py-1.5 text-xs font-semibold">
                      Open →
                    </Link>
                  )}
                  {!n.is_read && (
                    <button onClick={() => markOne.mutate(n.id)} className="rounded-lg border border-border px-2.5 py-1.5 text-xs">
                      Read
                    </button>
                  )}
                </div>
              </div>
            ))
          )}
        </div>
      </GlassCard>
    </PageTransition>
  );
}
