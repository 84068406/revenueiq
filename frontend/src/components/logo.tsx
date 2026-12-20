"use client";

import React from "react";
import { cn } from "@/lib/utils";

interface LogoProps {
  compact?: boolean;
  className?: string;
}

export function RevenueIQLogo({ compact = false, className }: LogoProps) {
  return (
    <div className={cn("flex items-center gap-2.5 select-none", className)}>
      <div className="relative flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-sky-500/20 via-indigo-500/20 to-emerald-500/20 ring-1 ring-sky-400/40 shadow-glow">
        <svg width="24" height="24" viewBox="0 0 32 32" fill="none" aria-hidden="true">
          <defs>
            <linearGradient id="rq-grad" x1="4" y1="24" x2="28" y2="6" gradientUnits="userSpaceOnUse">
              <stop stopColor="#38BDF8" />
              <stop offset="0.55" stopColor="#818CF8" />
              <stop offset="1" stopColor="#34D399" />
            </linearGradient>
          </defs>
          <path
            d="M5 23L12.5 15.5L18 19.5L27 9"
            stroke="url(#rq-grad)"
            strokeWidth="2.8"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <path
            d="M21 9H27V15"
            stroke="#22D3EE"
            strokeWidth="2.8"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <circle cx="5" cy="23" r="2.2" fill="#38BDF8" />
          <circle cx="12.5" cy="15.5" r="2.2" fill="#818CF8" />
          <circle cx="18" cy="19.5" r="2.2" fill="#34D399" />
        </svg>
      </div>
      {!compact && (
        <div className="flex flex-col leading-none min-w-0">
          <span className="text-[15px] font-bold tracking-tight bg-gradient-to-r from-sky-500 via-indigo-400 to-emerald-400 bg-clip-text text-transparent">
            RevenueIQ
          </span>
          <span className="text-[10px] font-medium tracking-[0.14em] uppercase text-muted-foreground mt-0.5 truncate">
            Enterprise BI
          </span>
        </div>
      )}
    </div>
  );
}
