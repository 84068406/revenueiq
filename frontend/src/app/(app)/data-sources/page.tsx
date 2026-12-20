"use client";

import React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Database, Plug, UploadCloud, Webhook } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { DashboardSkeleton, ErrorPanel, GlassCard, PageHeader, StatusPill } from "@/components/glass-card";
import { PageTransition } from "@/components/page-transition";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyData = Record<string, any>;

export default function DataSourcesPage() {
  const { data = [], isLoading, error, refetch } = useQuery<AnyData[]>({
    queryKey: ["data-sources"],
    queryFn: () => apiFetch("/data-sources"),
  });

  if (isLoading) return <DashboardSkeleton rows={1} />;
  if (error) return <ErrorPanel message={(error as Error).message} onRetry={() => refetch()} />;

  const iconMap: Record<string, typeof Database> = {
    demo_seed: Database,
    csv_upload: UploadCloud,
    supabase: Plug,
    postgresql: Database,
    rest_webhook: Webhook,
  };

  return (
    <PageTransition>
      <PageHeader
        title="Data Sources"
        description="Manage connected ingestion pipelines, database providers, file uploaders, and REST webhook endpoints."
        actions={
          <Link href="/imports" className="inline-flex items-center gap-2 rounded-xl bg-primary px-4 py-2 text-xs font-semibold text-primary-foreground min-h-[40px]">
            <UploadCloud className="h-4 w-4" /> Upload File
          </Link>
        }
      />

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {data.map((src) => {
          const Icon = iconMap[src.connector_type] || Plug;
          return (
            <GlassCard key={src.id} hover>
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-3">
                  <div className="h-10 w-10 rounded-xl bg-indigo-500/15 text-indigo-400 flex items-center justify-center">
                    <Icon className="h-5 w-5" />
                  </div>
                  <div>
                    <h3 className="text-sm font-semibold">{src.name}</h3>
                    <p className="text-[11px] text-muted-foreground uppercase tracking-wider">{src.connector_type.replace("_", " ")}</p>
                  </div>
                </div>
                <StatusPill status={src.status} />
              </div>
              <p className="text-xs text-muted-foreground mt-3">
                Configuration mode: <span className="font-mono text-foreground">{JSON.stringify(src.config_meta)}</span>
              </p>
            </GlassCard>
          );
        })}
      </div>
    </PageTransition>
  );
}
