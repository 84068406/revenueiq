"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Building2, Eye, EyeOff, Lock, Mail, User } from "lucide-react";
import { toast } from "sonner";
import { apiFetch } from "@/lib/api";
import { useAppStore, type AuthUser } from "@/lib/store";
import { RevenueIQLogo } from "@/components/logo";
import { evaluatePassword, PasswordChecklist } from "@/components/password-checklist";

export default function RegisterPage() {
  const router = useRouter();
  const setAuth = useAppStore((s) => s.setAuth);
  const [form, setForm] = useState({
    full_name: "",
    workspace_name: "",
    email: "",
    password: "",
    confirm_password: "",
    industry: "Retail & Business",
  });
  const [showPwd, setShowPwd] = useState(false);
  const [loading, setLoading] = useState(false);

  const policy = evaluatePassword(form.password);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!policy.allValid) {
      toast.error("Please meet all password security requirements below.");
      return;
    }
    if (form.password !== form.confirm_password) {
      toast.error("Passwords do not match.");
      return;
    }
    setLoading(true);
    try {
      const res = await apiFetch<{ access_token: string; user: AuthUser }>("/auth/register", {
        method: "POST",
        body: JSON.stringify({
          full_name: form.full_name,
          workspace_name: form.workspace_name,
          email: form.email,
          password: form.password,
          industry: form.industry,
        }),
      });
      setAuth(res.user, res.access_token);
      toast.success("Workspace created! Upload your data to begin.");
      router.replace("/overview");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Registration failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="ambient-canvas min-h-screen flex flex-col justify-between p-4 sm:p-8">
      <header className="max-w-5xl w-full mx-auto flex items-center justify-between">
        <RevenueIQLogo />
        <Link href="/login" className="text-xs font-semibold text-sky-500 hover:underline">Back to Sign In</Link>
      </header>

      <main className="flex-1 flex items-center justify-center py-6">
        <div className="glass-sidebar rounded-2xl p-6 sm:p-8 w-full max-w-md shadow-xl">
          <h1 className="text-xl font-bold tracking-tight">Create Your Business Workspace</h1>
          <p className="text-xs text-muted-foreground mt-1">Private, isolated workspace for your company&apos;s data.</p>

          <form onSubmit={handleSubmit} className="mt-5 space-y-3.5">
            {[
              { key: "full_name", label: "Full Name", icon: User, type: "text", placeholder: "Priya Sharma" },
              { key: "workspace_name", label: "Business / Workspace Name", icon: Building2, type: "text", placeholder: "Sharma Electronics" },
              { key: "email", label: "Work Email", icon: Mail, type: "email", placeholder: "priya@sharmaelectronics.in" },
            ].map((f) => (
              <div key={f.key}>
                <label className="text-xs font-medium text-muted-foreground block mb-1">{f.label}</label>
                <div className="relative">
                  <f.icon className="h-4 w-4 text-muted-foreground absolute left-3 top-1/2 -translate-y-1/2" />
                  <input
                    type={f.type}
                    required
                    placeholder={f.placeholder}
                    value={form[f.key as keyof typeof form]}
                    onChange={(e) => setForm({ ...form, [f.key]: e.target.value })}
                    className="w-full rounded-lg border border-border bg-background/70 pl-9 pr-3 py-2 text-sm min-h-[42px] outline-none focus:ring-2 focus:ring-ring"
                  />
                </div>
              </div>
            ))}

            <div>
              <label className="text-xs font-medium text-muted-foreground block mb-1">Password</label>
              <div className="relative">
                <Lock className="h-4 w-4 text-muted-foreground absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type={showPwd ? "text" : "password"}
                  required
                  autoComplete="new-password"
                  placeholder="Minimum 12 characters"
                  value={form.password}
                  onChange={(e) => setForm({ ...form, password: e.target.value })}
                  className="w-full rounded-lg border border-border bg-background/70 pl-9 pr-10 py-2 text-sm min-h-[42px] outline-none focus:ring-2 focus:ring-ring"
                />
                <button type="button" aria-label={showPwd ? "Hide password" : "Show password"} onClick={() => setShowPwd((v) => !v)} className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground">
                  {showPwd ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            <PasswordChecklist password={form.password} />

            <div>
              <label className="text-xs font-medium text-muted-foreground block mb-1">Confirm Password</label>
              <input
                type={showPwd ? "text" : "password"}
                required
                autoComplete="new-password"
                placeholder="Re-enter your password"
                value={form.confirm_password}
                onChange={(e) => setForm({ ...form, confirm_password: e.target.value })}
                className="w-full rounded-lg border border-border bg-background/70 px-3 py-2 text-sm min-h-[42px] outline-none focus:ring-2 focus:ring-ring"
              />
            </div>

            <button
              type="submit"
              disabled={loading || !policy.allValid}
              className="w-full rounded-lg bg-primary py-2.5 text-sm font-semibold text-primary-foreground hover:opacity-90 transition min-h-[44px] disabled:opacity-50"
            >
              {loading ? "Creating Workspace…" : "Create Account & Workspace"}
            </button>
          </form>
        </div>
      </main>

      <footer className="text-center text-[11px] text-muted-foreground">Designed &amp; Developed by Shubham Pathak</footer>
    </div>
  );
}
