"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { motion } from "framer-motion";
import { ArrowRight, Eye, EyeOff, Lock, Mail, ShieldCheck, Sparkles, TrendingUp, Zap } from "lucide-react";
import { toast } from "sonner";
import { apiFetch } from "@/lib/api";
import { useAppStore, type AuthUser } from "@/lib/store";
import { RevenueIQLogo } from "@/components/logo";

export default function LoginPage() {
  const router = useRouter();
  const setAuth = useAppStore((s) => s.setAuth);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPwd, setShowPwd] = useState(false);
  const [rememberMe, setRememberMe] = useState(true);
  const [loading, setLoading] = useState(false);
  const [demoLoading, setDemoLoading] = useState(false);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const res = await apiFetch<{ access_token: string; user: AuthUser }>("/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password, remember_me: rememberMe }),
      });
      setAuth(res.user, res.access_token);
      toast.success(`Welcome back, ${res.user.full_name}`);
      router.replace("/overview");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Sign in failed");
    } finally {
      setLoading(false);
    }
  };

  const handleDemo = async () => {
    setDemoLoading(true);
    try {
      const res = await apiFetch<{ access_token: string; user: AuthUser }>("/auth/demo", {
        method: "POST",
      });
      setAuth(res.user, res.access_token);
      toast.success("Entered RevenueIQ Demo Enterprise Workspace");
      router.replace("/overview");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Could not launch demo workspace");
    } finally {
      setDemoLoading(false);
    }
  };

  return (
    <div className="ambient-canvas min-h-screen flex flex-col justify-between p-4 sm:p-8">
      <header className="flex items-center justify-between max-w-6xl w-full mx-auto">
        <RevenueIQLogo />
        <Link href="/register" className="text-xs font-semibold text-foreground hover:text-sky-500 transition px-3 py-2 rounded-lg border border-border">
          Create Workspace
        </Link>
      </header>

      <main className="max-w-6xl w-full mx-auto my-8 grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
        <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }} className="lg:col-span-7 space-y-5">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-sky-500/10 px-3 py-1 text-xs font-semibold text-sky-600 dark:text-sky-400 ring-1 ring-sky-500/20">
            Enterprise Business Intelligence
          </span>
          <h1 className="text-3xl sm:text-5xl font-bold tracking-tight leading-[1.12]">
            Transform Data. Discover Intelligence. Drive Growth.
          </h1>
          <p className="text-sm sm:text-base text-muted-foreground max-w-xl leading-relaxed">
            Upload your business files, clean messy records automatically, understand your sales and profit in plain language, and predict future revenue with zero technical background required.
          </p>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-1">
            {[
              { icon: Sparkles, title: "Auto Clean & Import", desc: "One-click preprocessing for CSV, Excel & JSON" },
              { icon: TrendingUp, title: "Clear Predictions", desc: "Plain-English sales forecasts with model reliability" },
              { icon: ShieldCheck, title: "Argon2id Security", desc: "Workspace isolation, RBAC & recovery tokens" },
            ].map((f) => (
              <div key={f.title} className="glass-panel rounded-xl p-4">
                <f.icon className="h-4 w-4 text-sky-500 mb-2" />
                <p className="text-xs font-semibold">{f.title}</p>
                <p className="text-[11px] text-muted-foreground mt-0.5">{f.desc}</p>
              </div>
            ))}
          </div>
        </motion.div>

        <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25, delay: 0.05 }} className="lg:col-span-5">
          <div className="glass-sidebar rounded-2xl p-6 sm:p-8 shadow-xl">
            <h2 className="text-xl font-semibold tracking-tight">Sign in to RevenueIQ</h2>
            <p className="text-xs text-muted-foreground mt-1">Access your business workspace or explore the demo.</p>

            <button
              onClick={handleDemo}
              disabled={demoLoading}
              className="mt-5 w-full flex items-center justify-center gap-2 rounded-lg bg-primary px-4 py-2.5 text-sm font-semibold text-primary-foreground hover:opacity-90 transition min-h-[44px] disabled:opacity-60"
            >
              <Zap className="h-4 w-4" />
              {demoLoading ? "Launching Demo…" : "Explore Live Demo Workspace"}
              <ArrowRight className="h-4 w-4" />
            </button>

            <div className="my-5 flex items-center gap-3 text-[11px] uppercase tracking-wider text-muted-foreground">
              <div className="h-px flex-1 bg-border" />
              <span>or with email</span>
              <div className="h-px flex-1 bg-border" />
            </div>

            <form onSubmit={handleLogin} className="space-y-4">
              <div>
                <label className="text-xs font-medium text-muted-foreground block mb-1.5" htmlFor="email">Work Email</label>
                <div className="relative">
                  <Mail className="h-4 w-4 text-muted-foreground absolute left-3 top-1/2 -translate-y-1/2" />
                  <input id="email" type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="name@company.com" className="w-full rounded-lg border border-border bg-background/70 pl-9 pr-3 py-2.5 text-sm outline-none focus:ring-2 focus:ring-ring min-h-[44px]" />
                </div>
              </div>

              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label className="text-xs font-medium text-muted-foreground" htmlFor="password">Password</label>
                  <Link href="/forgot-password" className="text-xs font-medium text-sky-500 hover:underline">Forgot password?</Link>
                </div>
                <div className="relative">
                  <Lock className="h-4 w-4 text-muted-foreground absolute left-3 top-1/2 -translate-y-1/2" />
                  <input id="password" type={showPwd ? "text" : "password"} required autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Enter your password" className="w-full rounded-lg border border-border bg-background/70 pl-9 pr-10 py-2.5 text-sm outline-none focus:ring-2 focus:ring-ring min-h-[44px]" />
                  <button type="button" aria-label={showPwd ? "Hide password" : "Show password"} onClick={() => setShowPwd((v) => !v)} className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground">
                    {showPwd ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
              </div>

              <label className="flex items-center gap-2 text-xs text-muted-foreground cursor-pointer">
                <input type="checkbox" checked={rememberMe} onChange={(e) => setRememberMe(e.target.checked)} className="h-4 w-4 accent-sky-500" />
                Keep me signed in for 30 days
              </label>

              <button type="submit" disabled={loading} className="w-full rounded-lg border border-border bg-secondary hover:bg-secondary/80 py-2.5 text-sm font-semibold transition min-h-[44px] disabled:opacity-60">
                {loading ? "Signing in…" : "Sign In"}
              </button>
            </form>

            <p className="mt-5 text-center text-xs text-muted-foreground">
              New organization?{" "}
              <Link href="/register" className="text-sky-500 font-semibold hover:underline">Create an account</Link>
            </p>
          </div>
        </motion.div>
      </main>

      <footer className="max-w-6xl w-full mx-auto flex flex-col sm:flex-row items-center justify-between gap-2 text-[11px] text-muted-foreground">
        <span>RevenueIQ Enterprise BI · Protected with Argon2id &amp; RBAC</span>
        <span>Designed &amp; Developed by Shubham Pathak</span>
      </footer>
    </div>
  );
}
