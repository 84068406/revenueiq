"use client";

import React, { useState } from "react";
import { Info, X } from "lucide-react";

export function MetricInfoButton({
  title,
  meaning,
  formula,
  whyItMatters,
}: {
  title: string;
  meaning: string;
  formula?: string;
  whyItMatters: string;
}) {
  const [open, setOpen] = useState(false);

  return (
    <span className="relative inline-flex items-center">
      <button
        type="button"
        onClick={(e) => {
          e.stopPropagation();
          setOpen((v) => !v);
        }}
        aria-label={`About ${title}`}
        className="text-muted-foreground/70 hover:text-sky-500 transition p-0.5 rounded"
      >
        <Info className="h-3.5 w-3.5" />
      </button>
      {open && (
        <div
          onClick={(e) => e.stopPropagation()}
          className="fixed sm:absolute left-4 right-4 sm:left-0 sm:right-auto top-auto sm:top-6 bottom-20 sm:bottom-auto z-50 sm:w-72 rounded-xl border border-border bg-popover p-3.5 text-xs shadow-2xl text-left normal-case tracking-normal"
        >
          <div className="flex items-start justify-between gap-2 mb-1.5">
            <strong className="text-foreground text-[12.5px]">{title}</strong>
            <button type="button" onClick={() => setOpen(false)} aria-label="Close help">
              <X className="h-3.5 w-3.5 text-muted-foreground" />
            </button>
          </div>
          <p className="text-muted-foreground leading-relaxed">{meaning}</p>
          {formula && (
            <p className="mt-2 rounded-lg bg-muted/50 px-2 py-1 font-mono text-[10.5px] text-foreground">
              {formula}
            </p>
          )}
          <p className="mt-2 text-[11px] text-sky-600 dark:text-sky-400">
            <strong>Why it matters:</strong> {whyItMatters}
          </p>
        </div>
      )}
    </span>
  );
}
