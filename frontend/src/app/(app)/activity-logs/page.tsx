"use client";

import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { formatShortDate } from "@/lib/format";
import { ErrorPanel, GlassCard, PageHeader, StatusPill } from "@/components/glass-card";
import { PageTransition } from "@/components/page-transition";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyData = Record<string, any>;

export default function ActivityLogsPage() {
  const [search, setSearch] = useState("");
  const { data = [], error, refetch, isLoading } = useQuery<AnyData[]>({
    queryKey: ["audit-logs", search],
    queryFn: () => apiFetch(`/audit-logs?search=${encodeURIComponent(search)}`),
  });

  if (error) return <ErrorPanel message={(error as Error).message} onRetry={() => refetch()} />;

  return (
    <PageTransition>
      <PageHeader
        title="Activity & Audit Logs"
        description="Immutable security and governance ledger capturing logins, imports, ML runs, status changes, and exports."
      />

      <GlassCard className="mb-4 p-3">
        <div className="relative max-w-md">
          <Search className="h-3.5 w-3.5 text-muted-foreground absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter by action, user email, resource…"
            className="w-full rounded-xl border border-border bg-background/60 pl-9 pr-3 py-2 text-xs min-h-[38px]"
          />
        </div>
      </GlassCard>

      <GlassCard>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="text-left text-muted-foreground border-b border-border/60">
                <th className="py-2">Timestamp</th>
                <th className="py-2">Actor</th>
                <th className="py-2">Action</th>
                <th className="py-2">Resource</th>
                <th className="py-2">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border/40">
              {isLoading ? (
                <tr><td colSpan={5} className="py-8 text-center text-muted-foreground">Loading audit trail…</td></tr>
              ) : (
                data.map((log) => (
                  <tr key={log.id} className="hover:bg-muted/30">
                    <td className="py-2.5 text-muted-foreground whitespace-nowrap">{formatShortDate(log.created_at)}</td>
                    <td className="py-2.5 font-medium">{log.user_email}</td>
                    <td className="py-2.5"><StatusPill status={log.action} /></td>
                    <td className="py-2.5 text-muted-foreground font-mono text-[11px]">{log.resource_type}</td>
                    <td className="py-2.5 text-muted-foreground font-mono text-[11px] max-w-xs truncate">{JSON.stringify(log.details)}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </GlassCard>
    </PageTransition>
  );
}
