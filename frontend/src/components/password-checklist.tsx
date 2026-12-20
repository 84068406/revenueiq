"use client";

import React from "react";
import { Check, Circle } from "lucide-react";

export function evaluatePassword(pwd: string) {
  const checks = [
    { id: "len", label: "At least 12 characters", pass: pwd.length >= 12 && pwd.length <= 128 },
    { id: "upper", label: "One uppercase letter (A–Z)", pass: /[A-Z]/.test(pwd) },
    { id: "lower", label: "One lowercase letter (a–z)", pass: /[a-z]/.test(pwd) },
    { id: "num", label: "One number (0–9)", pass: /\d/.test(pwd) },
    { id: "spec", label: "One special character (!@#$%…)", pass: /[^A-Za-z0-9]/.test(pwd) },
  ];
  const passed = checks.filter((c) => c.pass).length;
  const strength = passed <= 2 ? "Weak" : passed <= 4 ? "Fair" : "Strong";
  const color = passed <= 2 ? "bg-rose-500" : passed <= 4 ? "bg-amber-500" : "bg-emerald-500";
  return { checks, passed, allValid: passed === checks.length, strength, color };
}

export function PasswordChecklist({ password }: { password: string }) {
  const res = evaluatePassword(password);
  return (
    <div className="rounded-xl border border-border/70 bg-muted/20 p-3 space-y-2.5 text-xs">
      <div className="flex items-center justify-between">
        <span className="text-muted-foreground font-medium">Password strength</span>
        <span className="font-semibold">{password ? res.strength : "Enter password"}</span>
      </div>
      <div className="h-1.5 w-full rounded-full bg-muted overflow-hidden">
        <div
          className={`h-full transition-all duration-200 ${res.color}`}
          style={{ width: `${(res.passed / 5) * 100}%` }}
        />
      </div>
      <ul className="grid grid-cols-1 sm:grid-cols-2 gap-1.5 pt-0.5">
        {res.checks.map((c) => (
          <li key={c.id} className={`flex items-center gap-1.5 text-[11px] ${c.pass ? "text-emerald-600 dark:text-emerald-400" : "text-muted-foreground"}`}>
            {c.pass ? <Check className="h-3.5 w-3.5 shrink-0" /> : <Circle className="h-3 w-3 shrink-0 opacity-50" />}
            <span>{c.label}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
