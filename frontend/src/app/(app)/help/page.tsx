"use client";

import React, { useState } from "react";
import { BookOpen, Search } from "lucide-react";
import { GlassCard, PageHeader, SectionTitle } from "@/components/glass-card";
import { PageTransition } from "@/components/page-transition";

const GUIDES = [
  {
    q: "How do I upload my business Excel or CSV file?",
    a: "Go to Import Your Data, drop your CSV, TSV, XLSX, or JSON file, and click AUTO CLEAN & IMPORT. RevenueIQ automatically detects the worksheet, header row (even if row 1 is a title banner like Adidas US Sales), currency format, and column names.",
  },
  {
    q: "What does Smart Clean Dataset do? Will it delete my data?",
    a: "No — Smart Cleaning is non-destructive. It trims whitespace, normalizes Indian (₹1,25,000) and international numbers, flags exact duplicates and unusual outliers WITHOUT deleting them, and lets you undo or download the cleaned file anytime.",
  },
  {
    q: "Why does Profitability say Unavailable for my dataset?",
    a: "If your uploaded file does not contain a Cost, COGS, or Profit column, RevenueIQ never invents fake profit numbers. Map a cost or profit column during import to enable margin analysis.",
  },
  {
    q: "Why are Future Sales Predictions disabled on my file?",
    a: "Reliable predictions require at least 35 days of dated sales history. Cross-sectional datasets without a date column still unlock Business Summary, Product, and Location insights.",
  },
  {
    q: "What is the difference between Simple Mode and Advanced Mode?",
    a: "Simple Mode (default) uses everyday business language and clear summaries. Advanced Mode reveals technical model names, evaluation scores (MAE, RMSE, WAPE, R²), and transformation logs. Both use the exact same calculations.",
  },
  {
    q: "How do I reset a forgotten password?",
    a: "Click Forgot Password on the sign-in screen and enter your email. RevenueIQ creates a single-use encrypted reset link expiring in 20 minutes. After resetting, all prior sessions are signed out automatically.",
  },
  {
    q: "Can I use RevenueIQ in Hindi or Marathi, or view ₹ Lakhs and Crores?",
    a: "Yes! Open Settings to switch Language (English, हिन्दी, मराठी), Currency (INR with Lakhs/Crores, USD, EUR, GBP), and DD/MM/YYYY date format.",
  },
];

export default function HelpCentrePage() {
  const [q, setQ] = useState("");
  const filtered = GUIDES.filter(
    (g) => g.q.toLowerCase().includes(q.toLowerCase()) || g.a.toLowerCase().includes(q.toLowerCase())
  );

  return (
    <PageTransition>
      <PageHeader
        title="Help Centre"
        description="Plain-language guides, frequently asked questions, and financial metric explanations."
      />

      <GlassCard className="mb-5 p-3">
        <div className="relative max-w-lg">
          <Search className="h-4 w-4 text-muted-foreground absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search help topics (e.g. upload, password, profit, Hindi)…"
            className="w-full rounded-lg border border-border bg-background pl-9 pr-3 py-2 text-xs min-h-[40px]"
          />
        </div>
      </GlassCard>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <GlassCard className="lg:col-span-8">
          <SectionTitle title="Frequently Asked Questions" />
          <div className="space-y-3">
            {filtered.map((item) => (
              <div key={item.q} className="rounded-xl border border-border/60 bg-muted/20 p-4">
                <p className="text-sm font-semibold text-foreground">{item.q}</p>
                <p className="text-xs text-muted-foreground mt-1.5 leading-relaxed">{item.a}</p>
              </div>
            ))}
            {filtered.length === 0 && (
              <p className="py-6 text-center text-xs text-muted-foreground">No matching help topics.</p>
            )}
          </div>
        </GlassCard>

        <GlassCard className="lg:col-span-4 h-fit">
          <SectionTitle title="Key Terms Explained" />
          <div className="space-y-3 text-xs">
            {[
              { term: "Revenue (Sales)", def: "Total money earned from sales after discounts and returns (excluding tax)." },
              { term: "Gross Profit", def: "Money left after subtracting direct product cost (COGS) from revenue." },
              { term: "Net Profit", def: "Final earnings left after also subtracting operating expenses and shipping." },
              { term: "Data Quality Score", def: "60% Completeness + 40% Uniqueness calculated from actual file records." },
            ].map((t) => (
              <div key={t.term} className="rounded-lg border border-border/50 bg-muted/15 p-3">
                <div className="flex items-center gap-1.5 font-semibold text-sky-500">
                  <BookOpen className="h-3.5 w-3.5" /> {t.term}
                </div>
                <p className="text-muted-foreground mt-1">{t.def}</p>
              </div>
            ))}
          </div>
          <p className="mt-5 pt-3 border-t border-border/50 text-[11px] text-muted-foreground">
            RevenueIQ — Transform Data. Discover Intelligence. Drive Growth.<br />
            Designed &amp; Developed by Shubham Pathak
          </p>
        </GlassCard>
      </div>
    </PageTransition>
  );
}
