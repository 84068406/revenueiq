"use client";

import React, { useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  Check,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  Info,
  RefreshCw,
  ShieldCheck,
  UploadCloud,
  X,
} from "lucide-react";
import { toast } from "sonner";
import { apiDownload, apiFetch } from "@/lib/api";
import { formatBytes, formatNumber, formatShortDate } from "@/lib/format";
import { useAppStore } from "@/lib/store";
import { GlassCard, PageHeader, SectionTitle, StatusPill } from "@/components/glass-card";
import { PageTransition } from "@/components/page-transition";
import { cn } from "@/lib/utils";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyData = Record<string, any>;

const STEPS = [
  { id: 1, title: "Upload File" },
  { id: 2, title: "Dataset Profile" },
  { id: 3, title: "Column Mapping" },
  { id: 4, title: "Validate & Clean" },
  { id: 5, title: "Review & Confirm" },
  { id: 6, title: "Import Complete" },
];

export default function ImportDatasetWizardPage() {
  const qc = useQueryClient();
  const { setActiveDatasetId, setCurrency: setStoreCurrency, user } = useAppStore();
  const inputRef = useRef<HTMLInputElement>(null);
  const canImport = user && ["admin", "manager", "analyst"].includes(user.role);

  const [step, setStep] = useState(1);
  const [dragActive, setDragActive] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [profile, setProfile] = useState<AnyData | null>(null);
  const [uploadToken, setUploadToken] = useState("");
  const [selectedSheet, setSelectedSheet] = useState("");
  const [headerRow, setHeaderRow] = useState<number>(0);
  const [datasetName, setDatasetName] = useState("");
  const [currency, setCurrency] = useState("USD");
  const [mapping, setMapping] = useState<Record<string, string>>({});
  const [dateOrder, setDateOrder] = useState<"auto" | "DMY" | "MDY">("auto");
  const [validation, setValidation] = useState<AnyData | null>(null);
  const [validating, setValidating] = useState(false);
  const [autoRunning, setAutoRunning] = useState(false);
  const [allowPartial, setAllowPartial] = useState(false);
  const [commitResult, setCommitResult] = useState<AnyData | null>(null);
  const [issueTab, setIssueTab] = useState<"critical" | "warning" | "info">("critical");
  const [historyDetail, setHistoryDetail] = useState<AnyData | null>(null);

  // uploadToken is an intentional dependency: a fresh idempotency key per upload.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const idempotencyKey = useMemo(() => `imp-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`, [uploadToken]);

  const { data: history = [] } = useQuery<AnyData[]>({
    queryKey: ["import-history"],
    queryFn: () => apiFetch("/imports/history"),
  });

  const applyProfile = (res: AnyData) => {
    setProfile(res);
    setUploadToken(res.upload_token);
    setSelectedSheet(res.selected_sheet || "");
    setHeaderRow(res.header_row ?? 0);
    setCurrency(res.detected_currency || "USD");
    const nextMap: Record<string, string> = {};
    Object.entries(res.suggested_mapping || {}).forEach(([k, v]) => {
      if (v) nextMap[k] = String(v);
    });
    setMapping(nextMap);
    setValidation(null);
    setAllowPartial(false);
  };

  const handleFile = async (f: File) => {
    if (!canImport) {
      toast.error("Analyst role or higher required to import datasets.");
      return;
    }
    setUploading(true);
    setDatasetName(f.name.replace(/\.(csv|xlsx|xls|json)$/i, "").replace(/[_-]+/g, " ").trim());
    const fd = new FormData();
    fd.append("file", f);
    try {
      const res = await apiFetch<AnyData>("/imports/stage", { method: "POST", body: fd });
      applyProfile(res);
      setStep(2);
      toast.success(`Profiled ${formatNumber(res.total_rows)} rows across ${res.total_columns} columns`);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setUploading(false);
    }
  };

  const reprofile = async (sheet: string, hRow: number) => {
    if (!uploadToken) return;
    setUploading(true);
    try {
      const res = await apiFetch<AnyData>("/imports/profile", {
        method: "POST",
        body: JSON.stringify({ upload_token: uploadToken, sheet_name: sheet || null, header_row: hRow }),
      });
      applyProfile(res);
      toast.success(`Reloaded with header row ${hRow + 1}`);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setUploading(false);
    }
  };

  const runValidation = async (overrideOrder?: "auto" | "DMY" | "MDY") => {
    if (!uploadToken) return;
    setValidating(true);
    try {
      const cleanMap: Record<string, string | null> = {};
      Object.entries(mapping).forEach(([k, v]) => {
        if (v) cleanMap[k] = v;
      });
      const res = await apiFetch<AnyData>("/imports/validate", {
        method: "POST",
        body: JSON.stringify({
          upload_token: uploadToken,
          sheet_name: selectedSheet || null,
          header_row: headerRow,
          mapping: cleanMap,
          date_order: overrideOrder || dateOrder,
        }),
      });
      setValidation(res);
      setIssueTab(res.critical_errors?.length > 0 ? "critical" : res.warnings?.length > 0 ? "warning" : "info");
      setStep(4);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setValidating(false);
    }
  };

  const commitMutation = useMutation({
    mutationFn: () => {
      const cleanMap: Record<string, string | null> = {};
      Object.entries(mapping).forEach(([k, v]) => {
        if (v) cleanMap[k] = v;
      });
      return apiFetch<AnyData>("/imports/commit", {
        method: "POST",
        body: JSON.stringify({
          upload_token: uploadToken,
          dataset_name: datasetName.trim() || profile?.filename || "Imported Dataset",
          currency,
          sheet_name: selectedSheet || null,
          header_row: headerRow,
          mapping: cleanMap,
          date_order: dateOrder,
          allow_partial: allowPartial,
          idempotency_key: idempotencyKey,
        }),
      });
    },
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ["import-history"] });
      if (res.status === "completed" && res.dataset_id) {
        setCommitResult(res);
        setActiveDatasetId(res.dataset_id);
        setStoreCurrency(currency);
        qc.invalidateQueries();
        setStep(6);
        toast.success(`Imported ${formatNumber(res.imported_rows)} records and activated dataset`);
      } else {
        toast.error(res.message || "Import did not complete. Review validation errors.");
      }
    },
    onError: (e) => toast.error((e as Error).message),
  });

  const handleAutoCleanImport = async () => {
    if (!uploadToken) return;
    setAutoRunning(true);
    try {
      const res = await apiFetch<AnyData>("/cleaning/auto-clean-import", {
        method: "POST",
        body: JSON.stringify({
          upload_token: uploadToken,
          dataset_name: datasetName.trim() || profile?.filename || "Imported Dataset",
          currency,
          sheet_name: selectedSheet || null,
          header_row: headerRow,
          date_order: dateOrder,
          idempotency_key: idempotencyKey,
        }),
      });
      if (res.status === "needs_review") {
        toast.info(res.message);
        if (res.suggested_mapping) {
          const next: Record<string, string> = {};
          Object.entries(res.suggested_mapping).forEach(([k, v]) => {
            if (v) next[k] = String(v);
          });
          setMapping(next);
        }
        setStep(3);
      } else if (res.status === "completed" && res.import?.dataset_id) {
        setCommitResult(res.import);
        setActiveDatasetId(res.import.dataset_id);
        setStoreCurrency(currency);
        qc.invalidateQueries();
        setStep(6);
        toast.success(`Auto Clean & Import finished! ${formatNumber(res.import.imported_rows)} rows live.`);
      } else {
        toast.error(res.import?.message || res.message || "Please review validation results.");
      }
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setAutoRunning(false);
    }
  };

  const resetWizard = () => {
    setStep(1);
    setProfile(null);
    setUploadToken("");
    setValidation(null);
    setCommitResult(null);
    setAllowPartial(false);
    setMapping({});
  };

  // Detect duplicate target column assignments
  const mappedColumnCounts = useMemo(() => {
    const counts: Record<string, number> = {};
    Object.values(mapping).forEach((col) => {
      if (col) counts[col] = (counts[col] || 0) + 1;
    });
    return counts;
  }, [mapping]);

  const unmappedSourceCols: string[] = useMemo(() => {
    if (!profile?.columns) return [];
    const used = new Set(Object.values(mapping).filter(Boolean));
    return (profile.columns as string[]).filter((c) => !used.has(c));
  }, [profile, mapping]);

  const hasMappingConflicts = Object.values(mappedColumnCounts).some((n) => n > 1);
  const canProceedValidation =
    validation &&
    validation.valid_rows > 0 &&
    (validation.invalid_rows === 0 || allowPartial);

  return (
    <PageTransition>
      <PageHeader
        title="Dataset Import Wizard"
        description="Guided 6-step onboarding for CSV, multi-sheet Excel (XLSX), and JSON datasets with intelligent semantic mapping and transparent validation."
        actions={
          <div className="flex flex-wrap gap-2">
            <button
              onClick={() => apiDownload("/imports/template-csv", "revenueiq_schema_template.csv").catch((e) => toast.error(e.message))}
              className="inline-flex items-center gap-1.5 rounded-lg border border-border px-3 py-1.5 text-xs font-medium hover:bg-muted/60 min-h-[36px]"
            >
              <Download className="h-3.5 w-3.5" /> Schema Template
            </button>
            <button
              onClick={() => apiDownload("/imports/sample-csv", "revenueiq_sample_dataset.csv").catch((e) => toast.error(e.message))}
              className="inline-flex items-center gap-1.5 rounded-lg border border-border px-3 py-1.5 text-xs font-medium hover:bg-muted/60 min-h-[36px]"
            >
              <Download className="h-3.5 w-3.5" /> Sample CSV
            </button>
          </div>
        }
      />

      {/* Stepper Bar */}
      <div className="glass-panel rounded-xl p-2.5 mb-5 overflow-x-auto">
        <div className="flex items-center justify-between gap-2 min-w-[600px]">
          {STEPS.map((s, idx) => {
            const done = step > s.id;
            const active = step === s.id;
            return (
              <React.Fragment key={s.id}>
                <button
                  disabled={s.id > step || step === 6}
                  onClick={() => s.id < step && setStep(s.id)}
                  className={cn(
                    "flex items-center gap-2 rounded-lg px-2.5 py-1.5 text-xs font-medium transition whitespace-nowrap",
                    active && "bg-sky-500/12 text-sky-600 dark:text-sky-400 ring-1 ring-sky-500/25",
                    done && "text-emerald-600 dark:text-emerald-400 hover:bg-muted/50 cursor-pointer",
                    !active && !done && "text-muted-foreground opacity-70 cursor-default"
                  )}
                >
                  <span
                    className={cn(
                      "h-5 w-5 rounded-full text-[10.5px] font-bold flex items-center justify-center shrink-0",
                      active && "bg-sky-500 text-white",
                      done && "bg-emerald-500 text-white",
                      !active && !done && "bg-muted text-muted-foreground"
                    )}
                  >
                    {done ? <Check className="h-3 w-3" /> : s.id}
                  </span>
                  <span>{s.title}</span>
                </button>
                {idx < STEPS.length - 1 && <div className="h-px flex-1 bg-border min-w-[12px]" />}
              </React.Fragment>
            );
          })}
        </div>
      </div>

      {/* STEP 1: Upload File */}
      {step === 1 && (
        <GlassCard className="mb-6">
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragActive(true);
            }}
            onDragLeave={() => setDragActive(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragActive(false);
              const f = e.dataTransfer.files?.[0];
              if (f) handleFile(f);
            }}
            onClick={() => canImport && inputRef.current?.click()}
            className={cn(
              "rounded-xl border-2 border-dashed py-14 px-6 text-center transition cursor-pointer",
              dragActive ? "border-sky-500 bg-sky-500/5" : "border-border hover:border-sky-500/50"
            )}
          >
            <input
              ref={inputRef}
              type="file"
              accept=".csv,.xlsx,.xls,.json"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) handleFile(f);
                e.target.value = "";
              }}
            />
            <div className="mx-auto h-12 w-12 rounded-xl bg-sky-500/10 text-sky-500 flex items-center justify-center mb-3">
              {uploading ? <RefreshCw className="h-6 w-6 animate-spin" /> : <UploadCloud className="h-6 w-6" />}
            </div>
            <p className="text-sm font-semibold">
              {uploading
                ? "Analyzing file structure, encoding & header rows…"
                : canImport
                ? "Drop your CSV, XLSX, or JSON file here — or click to browse"
                : "Analyst role or higher is required to upload datasets"}
            </p>
            <p className="text-xs text-muted-foreground mt-1.5">
              Supports multi-sheet Excel, non-row-1 headers, UTF-8 BOM, custom delimiters, ₹/$/€/£ currency strings, and up to 25 MB.
            </p>
          </div>
          <div className="mt-5 grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs text-muted-foreground">
            <div className="rounded-lg border border-border/60 bg-muted/20 p-3">
              <strong className="text-foreground block mb-0.5">Retail &amp; E-Commerce</strong>
              Adidas US Sales, Superstore, UCI Online Retail, Shopify &amp; Amazon exports.
            </div>
            <div className="rounded-lg border border-border/60 bg-muted/20 p-3">
              <strong className="text-foreground block mb-0.5">Finance &amp; Analytics</strong>
              Precomputed revenue tables, COGS/Profit sheets, and regression datasets — even without dates.
            </div>
            <div className="rounded-lg border border-border/60 bg-muted/20 p-3">
              <strong className="text-foreground block mb-0.5">Safe &amp; Transparent</strong>
              Source records are never altered or silently dropped. Every validation warning is shown clearly.
            </div>
          </div>
        </GlassCard>
      )}

      {/* STEP 2: Dataset Profiling */}
      {step === 2 && profile && (
        <GlassCard className="mb-6 space-y-5">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-border/60 pb-4">
            <div>
              <h2 className="text-base font-semibold flex items-center gap-2">
                <FileSpreadsheet className="h-4 w-4 text-sky-500" /> {profile.filename}
              </h2>
              <p className="text-xs text-muted-foreground mt-0.5">
                {profile.parse_note} · {formatBytes(profile.file_size_bytes || 0)}
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {profile.sheets?.length > 0 && (
                <select
                  aria-label="Select worksheet"
                  value={selectedSheet}
                  onChange={(e) => reprofile(e.target.value, headerRow)}
                  className="rounded-lg border border-border bg-background px-2.5 py-1.5 text-xs font-medium min-h-[36px]"
                >
                  {profile.sheets.map((sh: string) => (
                    <option key={sh} value={sh}>Sheet: {sh}</option>
                  ))}
                </select>
              )}
              {profile.file_type !== "json" && (
                <div className="flex items-center gap-1.5 text-xs">
                  <span className="text-muted-foreground">Header row:</span>
                  <input
                    type="number"
                    min={1}
                    max={25}
                    value={headerRow + 1}
                    onChange={(e) => {
                      const nextH = Math.max(0, Number(e.target.value) - 1);
                      setHeaderRow(nextH);
                    }}
                    className="w-16 rounded-lg border border-border bg-background px-2 py-1 text-xs min-h-[34px]"
                  />
                  <button
                    onClick={() => reprofile(selectedSheet, headerRow)}
                    disabled={uploading}
                    className="rounded-lg border border-border px-2.5 py-1.5 text-xs font-medium hover:bg-muted/60 min-h-[34px]"
                  >
                    Apply
                  </button>
                </div>
              )}
            </div>
          </div>

          {/* Quick Stats */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <div className="rounded-lg border border-border/60 bg-muted/20 p-3">
              <div className="text-[11px] text-muted-foreground">Detected Rows</div>
              <div className="text-lg font-bold tabular-nums">{formatNumber(profile.total_rows)}</div>
            </div>
            <div className="rounded-lg border border-border/60 bg-muted/20 p-3">
              <div className="text-[11px] text-muted-foreground">Detected Columns</div>
              <div className="text-lg font-bold tabular-nums">{profile.total_columns}</div>
            </div>
            <div className="rounded-lg border border-border/60 bg-muted/20 p-3">
              <div className="text-[11px] text-muted-foreground">Exact Duplicate Rows</div>
              <div className="text-lg font-bold tabular-nums">{formatNumber(profile.duplicate_exact_rows)}</div>
            </div>
            <div className="rounded-lg border border-border/60 bg-muted/20 p-3">
              <div className="text-[11px] text-muted-foreground">Detected Currency</div>
              <div className="text-lg font-bold">{profile.detected_currency}</div>
            </div>
          </div>

          {/* Column Profiles */}
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground mb-2">Column Profiles</p>
            <div className="overflow-x-auto max-h-64 overflow-y-auto rounded-lg border border-border/60">
              <table className="w-full text-xs">
                <thead className="sticky top-0 bg-muted/80 backdrop-blur text-left text-muted-foreground">
                  <tr>
                    <th className="py-2 px-3">Column</th>
                    <th className="py-2 px-3">Detected Type</th>
                    <th className="py-2 px-3 text-right">Nulls</th>
                    <th className="py-2 px-3 text-right">Unique</th>
                    <th className="py-2 px-3">Sample Values</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border/40">
                  {(profile.column_profiles || []).map((cp: AnyData) => (
                    <tr key={cp.name}>
                      <td className="py-2 px-3 font-medium whitespace-nowrap">{cp.name}</td>
                      <td className="py-2 px-3"><StatusPill status={cp.inferred_type} /></td>
                      <td className="py-2 px-3 text-right tabular-nums text-muted-foreground">{cp.null_count} ({cp.null_pct}%)</td>
                      <td className="py-2 px-3 text-right tabular-nums">{formatNumber(cp.unique_count)}</td>
                      <td className="py-2 px-3 text-muted-foreground truncate max-w-[260px]">{(cp.samples || []).join(", ")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Preview Rows */}
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground mb-2">
              Data Preview (First {Math.min(30, profile.preview_rows?.length || 0)} Rows)
            </p>
            <div className="overflow-x-auto max-h-64 overflow-y-auto rounded-lg border border-border/60">
              <table className="w-full text-[11px]">
                <thead className="sticky top-0 bg-muted/80 backdrop-blur">
                  <tr>
                    {profile.columns.map((c: string) => (
                      <th key={c} className="py-2 px-3 text-left font-semibold whitespace-nowrap">{c}</th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-border/40">
                  {(profile.preview_rows || []).map((row: AnyData, i: number) => (
                    <tr key={i}>
                      {profile.columns.map((c: string) => (
                        <td key={c} className="py-1.5 px-3 whitespace-nowrap text-muted-foreground">{row[c]}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-border/60">
            <button onClick={resetWizard} className="inline-flex items-center gap-1.5 rounded-lg border border-border px-3.5 py-2 text-xs font-medium hover:bg-muted/60 min-h-[38px]">
              <ArrowLeft className="h-3.5 w-3.5" /> Replace File
            </button>
            <div className="flex flex-wrap items-center gap-2">
              <button
                onClick={handleAutoCleanImport}
                disabled={autoRunning}
                className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white px-4 py-2 text-xs font-semibold min-h-[38px] disabled:opacity-60"
              >
                <ShieldCheck className="h-3.5 w-3.5" />
                {autoRunning ? "Cleaning & Importing…" : "AUTO CLEAN & IMPORT"}
              </button>
              <button onClick={() => setStep(3)} className="inline-flex items-center gap-1.5 rounded-lg bg-primary px-4 py-2 text-xs font-semibold text-primary-foreground min-h-[38px]">
                Review Mapping Manually <ArrowRight className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        </GlassCard>
      )}

      {/* STEP 3: Intelligent Column Mapping */}
      {step === 3 && profile && (
        <GlassCard className="mb-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border/60 pb-4">
            <div>
              <h2 className="text-base font-semibold">Intelligent Semantic Column Mapping</h2>
              <p className="text-xs text-muted-foreground mt-0.5">
                Precomputed revenue, unit price, cost, and profit are kept strictly distinct. Adjust any mapping manually.
              </p>
            </div>
            {hasMappingConflicts && (
              <span className="inline-flex items-center gap-1.5 rounded-lg bg-amber-500/15 text-amber-500 px-3 py-1 text-xs font-semibold">
                <AlertTriangle className="h-3.5 w-3.5" /> One column is mapped to multiple fields
              </span>
            )}
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3">
            {(profile.canonical_fields || []).map((field: { key: string; label: string; group: string }) => {
              const detail = profile.mapping_details?.[field.key];
              const mappedCol = mapping[field.key] || "";
              const isAutoMatched = detail && detail.column === mappedCol;
              return (
                <div key={field.key} className="rounded-lg border border-border/60 bg-muted/15 p-3">
                  <div className="flex items-center justify-between gap-2 mb-1.5">
                    <label className="text-xs font-semibold text-foreground truncate">{field.label}</label>
                    <span className="text-[10px] text-muted-foreground shrink-0">{field.group}</span>
                  </div>
                  <select
                    value={mappedCol}
                    onChange={(e) => setMapping({ ...mapping, [field.key]: e.target.value })}
                    className="w-full rounded-lg border border-border bg-background px-2.5 py-2 text-xs min-h-[36px]"
                  >
                    <option value="">— Not Mapped (Optional) —</option>
                    {profile.columns.map((c: string) => (
                      <option key={c} value={c}>{c}</option>
                    ))}
                  </select>
                  {isAutoMatched && (
                    <p className="mt-1 text-[10.5px] text-emerald-600 dark:text-emerald-400">
                      Auto-matched ({Math.round(detail.confidence * 100)}%) · {detail.reason}
                    </p>
                  )}
                </div>
              );
            })}
          </div>

          {unmappedSourceCols.length > 0 && (
            <div className="rounded-lg border border-border/60 bg-muted/20 p-3.5 text-xs">
              <p className="font-semibold text-foreground mb-1">Retained Extra Custom Columns ({unmappedSourceCols.length})</p>
              <p className="text-muted-foreground">
                These columns are preserved inside each order&apos;s custom metadata and are never silently discarded:{" "}
                <span className="text-foreground font-mono">{unmappedSourceCols.join(", ")}</span>
              </p>
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-border/60">
            <button onClick={() => setStep(2)} className="inline-flex items-center gap-1.5 rounded-lg border border-border px-3.5 py-2 text-xs font-medium hover:bg-muted/60 min-h-[38px]">
              <ArrowLeft className="h-3.5 w-3.5" /> Back to Profile
            </button>
            <button
              onClick={() => runValidation()}
              disabled={validating}
              className="inline-flex items-center gap-1.5 rounded-lg bg-primary px-4 py-2 text-xs font-semibold text-primary-foreground min-h-[38px]"
            >
              {validating ? <RefreshCw className="h-3.5 w-3.5 animate-spin" /> : null}
              {validating ? "Validating Rows…" : "Run Validation & Preview"}
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </GlassCard>
      )}

      {/* STEP 4: Validation & Cleaning */}
      {step === 4 && validation && (
        <GlassCard className="mb-6 space-y-5">
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <div className="rounded-lg border border-border/60 bg-muted/20 p-3">
              <div className="text-[11px] text-muted-foreground">Total Source Rows</div>
              <div className="text-xl font-bold tabular-nums">{formatNumber(validation.total_rows)}</div>
            </div>
            <div className="rounded-lg border border-emerald-500/25 bg-emerald-500/5 p-3">
              <div className="text-[11px] text-emerald-600 dark:text-emerald-400">Valid Rows</div>
              <div className="text-xl font-bold tabular-nums text-emerald-600 dark:text-emerald-400">{formatNumber(validation.valid_rows)}</div>
            </div>
            <div className="rounded-lg border border-rose-500/25 bg-rose-500/5 p-3">
              <div className="text-[11px] text-rose-600 dark:text-rose-400">Invalid Rows</div>
              <div className="text-xl font-bold tabular-nums text-rose-600 dark:text-rose-400">{formatNumber(validation.invalid_rows)}</div>
            </div>
            <div className="rounded-lg border border-amber-500/25 bg-amber-500/5 p-3">
              <div className="text-[11px] text-amber-600 dark:text-amber-400">Duplicate Candidates</div>
              <div className="text-xl font-bold tabular-nums text-amber-600 dark:text-amber-400">{formatNumber(validation.duplicate_candidates)}</div>
            </div>
          </div>

          {validation.ambiguous_date && (
            <div className="rounded-lg border border-amber-500/35 bg-amber-500/10 p-3.5 flex flex-wrap items-center justify-between gap-3 text-xs">
              <div>
                <p className="font-semibold text-amber-600 dark:text-amber-400">Ambiguous Date Format Detected</p>
                <p className="text-muted-foreground mt-0.5">Choose how slash-formatted dates (e.g. 03/05/2025) should be interpreted:</p>
              </div>
              <div className="flex items-center gap-1.5">
                {(["auto", "DMY", "MDY"] as const).map((ord) => (
                  <button
                    key={ord}
                    onClick={() => {
                      setDateOrder(ord);
                      runValidation(ord);
                    }}
                    className={cn(
                      "rounded-lg px-3 py-1.5 font-semibold border",
                      dateOrder === ord ? "bg-primary text-primary-foreground border-primary" : "border-border bg-background"
                    )}
                  >
                    {ord === "auto" ? "Auto" : ord === "DMY" ? "DD/MM/YYYY" : "MM/DD/YYYY"}
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Severity tabs */}
          <div className="flex items-center gap-2 border-b border-border/60 pb-2">
            {[
              { id: "critical" as const, label: `Critical Errors (${validation.critical_errors?.length || 0})`, icon: AlertCircle },
              { id: "warning" as const, label: `Warnings (${validation.warnings?.length || 0})`, icon: AlertTriangle },
              { id: "info" as const, label: `Notes (${validation.info?.length || 0})`, icon: Info },
            ].map((t) => (
              <button
                key={t.id}
                onClick={() => setIssueTab(t.id)}
                className={cn(
                  "inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition",
                  issueTab === t.id ? "bg-muted text-foreground" : "text-muted-foreground hover:text-foreground"
                )}
              >
                <t.icon className="h-3.5 w-3.5" /> {t.label}
              </button>
            ))}
          </div>

          <div className="overflow-x-auto max-h-64 overflow-y-auto rounded-lg border border-border/60">
            {((issueTab === "critical" ? validation.critical_errors : issueTab === "warning" ? validation.warnings : validation.info) || []).length === 0 ? (
              <div className="py-8 text-center text-xs text-muted-foreground flex items-center justify-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-emerald-500" /> No {issueTab} findings detected.
              </div>
            ) : (
              <table className="w-full text-xs">
                <thead className="sticky top-0 bg-muted/80 backdrop-blur text-left text-muted-foreground">
                  <tr>
                    <th className="py-2 px-3">Row</th>
                    <th className="py-2 px-3">Column</th>
                    <th className="py-2 px-3">Value</th>
                    <th className="py-2 px-3">Reason</th>
                    <th className="py-2 px-3">Suggested Fix</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border/40">
                  {((issueTab === "critical" ? validation.critical_errors : issueTab === "warning" ? validation.warnings : validation.info) || []).map((err: AnyData, i: number) => (
                    <tr key={i}>
                      <td className="py-2 px-3 font-mono">{err.row === 0 ? "Dataset" : err.row}</td>
                      <td className="py-2 px-3 font-medium">{err.column}</td>
                      <td className="py-2 px-3 text-muted-foreground truncate max-w-[140px]">{err.original_value || "—"}</td>
                      <td className="py-2 px-3">{err.reason}</td>
                      <td className="py-2 px-3 text-sky-600 dark:text-sky-400">{err.suggestion}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>

          {validation.invalid_rows > 0 && validation.valid_rows > 0 && (
            <label className="flex items-start gap-2.5 rounded-lg border border-amber-500/30 bg-amber-500/5 p-3.5 text-xs cursor-pointer">
              <input
                type="checkbox"
                checked={allowPartial}
                onChange={(e) => setAllowPartial(e.target.checked)}
                className="mt-0.5 h-4 w-4 accent-sky-500"
              />
              <span>
                <strong>Approve partial import:</strong> Import the <strong>{formatNumber(validation.valid_rows)}</strong> valid rows and save the{" "}
                <strong>{formatNumber(validation.invalid_rows)}</strong> rejected rows to a downloadable CSV report for review.
              </span>
            </label>
          )}

          <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-border/60">
            <button onClick={() => setStep(3)} className="inline-flex items-center gap-1.5 rounded-lg border border-border px-3.5 py-2 text-xs font-medium hover:bg-muted/60 min-h-[38px]">
              <ArrowLeft className="h-3.5 w-3.5" /> Back to Mapping
            </button>
            <button
              disabled={!canProceedValidation}
              onClick={() => setStep(5)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-primary px-4 py-2 text-xs font-semibold text-primary-foreground disabled:opacity-45 min-h-[38px]"
            >
              Review &amp; Confirm <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </GlassCard>
      )}

      {/* STEP 5: Review & Confirm */}
      {step === 5 && profile && validation && (
        <GlassCard className="mb-6 space-y-5">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="space-y-3">
              <label className="block text-xs font-semibold text-muted-foreground">Dataset Name</label>
              <input
                value={datasetName}
                onChange={(e) => setDatasetName(e.target.value)}
                className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm min-h-[40px]"
              />
              <label className="block text-xs font-semibold text-muted-foreground pt-1">Source Currency</label>
              <select value={currency} onChange={(e) => setCurrency(e.target.value)} className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm min-h-[40px]">
                <option value="USD">USD ($)</option>
                <option value="INR">INR (₹)</option>
                <option value="EUR">EUR (€)</option>
                <option value="GBP">GBP (£)</option>
              </select>
              <div className="rounded-lg border border-border/60 bg-muted/20 p-3 text-xs space-y-1">
                <div className="flex justify-between"><span className="text-muted-foreground">Valid rows to import</span><strong className="text-emerald-500 tabular-nums">{formatNumber(validation.valid_rows)}</strong></div>
                <div className="flex justify-between"><span className="text-muted-foreground">Rejected rows</span><strong className="tabular-nums">{formatNumber(validation.invalid_rows)}</strong></div>
                <div className="flex justify-between"><span className="text-muted-foreground">Date range</span><strong>{validation.date_min ? `${validation.date_min} → ${validation.date_max}` : "No date column"}</strong></div>
                <div className="flex justify-between"><span className="text-muted-foreground">Mapped fields</span><strong>{Object.values(mapping).filter(Boolean).length}</strong></div>
              </div>
            </div>

            <div>
              <p className="text-xs font-semibold text-muted-foreground mb-2">Analytics Module Availability</p>
              <div className="space-y-1.5 max-h-64 overflow-y-auto pr-1">
                {(validation.capabilities?.modules || []).map((m: AnyData) => (
                  <div key={m.id} className="flex items-center justify-between gap-2 rounded-lg border border-border/50 bg-muted/15 px-3 py-2 text-xs">
                    <div>
                      <span className="font-medium text-foreground">{m.label}</span>
                      {!m.enabled && <p className="text-[10.5px] text-muted-foreground">{m.reason}</p>}
                    </div>
                    <StatusPill status={m.enabled ? "ready" : "inactive"} />
                  </div>
                ))}
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-border/60">
            <button onClick={() => setStep(4)} className="inline-flex items-center gap-1.5 rounded-lg border border-border px-3.5 py-2 text-xs font-medium hover:bg-muted/60 min-h-[38px]">
              <ArrowLeft className="h-3.5 w-3.5" /> Back to Validation
            </button>
            <button
              onClick={() => commitMutation.mutate()}
              disabled={commitMutation.isPending}
              className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white px-5 py-2.5 text-xs font-semibold min-h-[42px] disabled:opacity-60"
            >
              {commitMutation.isPending ? <RefreshCw className="h-4 w-4 animate-spin" /> : <ShieldCheck className="h-4 w-4" />}
              {commitMutation.isPending ? "Importing & Activating…" : `Confirm & Import ${formatNumber(validation.valid_rows)} Rows`}
            </button>
          </div>
        </GlassCard>
      )}

      {/* STEP 6: Success Screen */}
      {step === 6 && commitResult && (
        <GlassCard className="mb-6 py-10 px-6 text-center">
          <div className="mx-auto h-12 w-12 rounded-xl bg-emerald-500/15 text-emerald-500 flex items-center justify-center mb-3">
            <CheckCircle2 className="h-6 w-6" />
          </div>
          <h2 className="text-xl font-semibold">Dataset Imported &amp; Activated</h2>
          <p className="text-sm text-muted-foreground mt-1.5">
            <strong>{commitResult.dataset_name || datasetName}</strong> is now live with{" "}
            <strong className="text-emerald-500 tabular-nums">{formatNumber(commitResult.imported_rows)}</strong> persisted records (Quality Score:{" "}
            <strong>{commitResult.quality_score}%</strong>).
          </p>
          <div className="mt-6 flex flex-wrap items-center justify-center gap-2.5">
            <Link href="/overview" className="inline-flex items-center gap-2 rounded-lg bg-primary px-5 py-2.5 text-xs font-semibold text-primary-foreground min-h-[40px]">
              Open Executive Overview <ArrowRight className="h-3.5 w-3.5" />
            </Link>
            {commitResult.has_rejected_csv && (
              <button
                onClick={() => apiDownload(`/imports/jobs/${commitResult.job_id}/rejected-csv`, "rejected_rows.csv").catch((e) => toast.error(e.message))}
                className="inline-flex items-center gap-1.5 rounded-lg border border-border px-4 py-2.5 text-xs font-medium min-h-[40px]"
              >
                <Download className="h-3.5 w-3.5" /> Download Rejected Rows
              </button>
            )}
            <button onClick={resetWizard} className="inline-flex items-center gap-1.5 rounded-lg border border-border px-4 py-2.5 text-xs font-medium min-h-[40px]">
              Import Another File
            </button>
          </div>
        </GlassCard>
      )}

      {/* Import History */}
      <GlassCard>
        <SectionTitle title="Import History" subtitle="Click any import job to inspect validation findings, mappings, or download rejected rows" />
        {history.length === 0 ? (
          <p className="py-6 text-center text-xs text-muted-foreground">No uploads recorded yet in this workspace.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-left text-muted-foreground border-b border-border/60">
                  <th className="py-2">File</th>
                  <th className="py-2">Date</th>
                  <th className="py-2">Status</th>
                  <th className="py-2 text-right">Imported</th>
                  <th className="py-2 text-right">Duplicates</th>
                  <th className="py-2 text-right">Invalid</th>
                  <th className="py-2 text-right">Size</th>
                  <th className="py-2 text-right">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/40">
                {history.map((j) => (
                  <tr key={j.id} className="hover:bg-muted/30">
                    <td className="py-2.5 font-medium pr-2">{j.filename}</td>
                    <td className="py-2.5 text-muted-foreground whitespace-nowrap pr-2">{formatShortDate(j.created_at)}</td>
                    <td className="py-2.5 pr-2"><StatusPill status={j.status} /></td>
                    <td className="py-2.5 text-right tabular-nums text-emerald-500">{formatNumber(j.imported_rows)}</td>
                    <td className="py-2.5 text-right tabular-nums text-amber-500">{formatNumber(j.duplicate_rows)}</td>
                    <td className="py-2.5 text-right tabular-nums text-rose-500">{formatNumber(j.invalid_rows)}</td>
                    <td className="py-2.5 text-right tabular-nums text-muted-foreground whitespace-nowrap">{formatBytes(j.file_size_bytes)}</td>
                    <td className="py-2.5 text-right">
                      <button onClick={() => setHistoryDetail(j)} className="text-sky-500 hover:underline font-medium">
                        Inspect
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </GlassCard>

      {/* Job Details Modal */}
      {historyDetail && (
        <div className="fixed inset-0 z-50 bg-black/55 backdrop-blur-sm flex items-center justify-center p-4" onClick={() => setHistoryDetail(null)}>
          <div className="glass-sidebar rounded-2xl p-6 w-full max-w-2xl max-h-[85vh] overflow-y-auto space-y-4" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-start justify-between gap-3">
              <div>
                <h3 className="text-base font-semibold">{historyDetail.filename}</h3>
                <p className="text-xs text-muted-foreground mt-0.5">
                  {formatShortDate(historyDetail.created_at)} · {formatNumber(historyDetail.imported_rows)} imported · {formatNumber(historyDetail.invalid_rows)} invalid
                </p>
              </div>
              <button onClick={() => setHistoryDetail(null)} className="h-8 w-8 rounded-lg flex items-center justify-center hover:bg-muted/60">
                <X className="h-4 w-4" />
              </button>
            </div>

            {historyDetail.transformations?.length > 0 && (
              <div>
                <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground mb-1.5">Audit Log</p>
                <ul className="space-y-1 text-xs text-muted-foreground">
                  {historyDetail.transformations.map((t: string, i: number) => (
                    <li key={i} className="rounded-lg bg-muted/30 px-3 py-1.5">{t}</li>
                  ))}
                </ul>
              </div>
            )}

            {historyDetail.validation_errors?.length > 0 && (
              <div>
                <p className="text-xs font-semibold uppercase tracking-wider text-rose-500 mb-1.5">
                  Validation Errors (showing first {Math.min(12, historyDetail.validation_errors.length)})
                </p>
                <div className="space-y-1.5 max-h-52 overflow-y-auto">
                  {historyDetail.validation_errors.slice(0, 12).map((e: AnyData, i: number) => (
                    <div key={i} className="rounded-lg border border-rose-500/20 bg-rose-500/5 px-3 py-2 text-xs">
                      <strong>Row {e.row}</strong> · <span className="font-mono">{e.column}</span>: {e.reason}
                      {e.suggestion && <div className="text-muted-foreground mt-0.5">Fix: {e.suggestion}</div>}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {historyDetail.has_rejected_csv && (
              <button
                onClick={() => apiDownload(`/imports/jobs/${historyDetail.id}/rejected-csv`, `rejected_${historyDetail.filename}.csv`).catch((e) => toast.error(e.message))}
                className="inline-flex items-center gap-1.5 rounded-lg bg-primary px-4 py-2 text-xs font-semibold text-primary-foreground"
              >
                <Download className="h-3.5 w-3.5" /> Download Rejected Records CSV
              </button>
            )}
          </div>
        </div>
      )}
    </PageTransition>
  );
}
