"use client";

import React, { Suspense, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Eye, EyeOff, Lock } from "lucide-react";
import { toast } from "sonner";
import { apiFetch } from "@/lib/api";
import { RevenueIQLogo } from "@/components/logo";
import { evaluatePassword, PasswordChecklist } from "@/components/password-checklist";

function ResetPasswordInner() {
  const router = useRouter();
  const params = useSearchParams();
  const token = params.get("token") || "";
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [showPwd, setShowPwd] = useState(false);
  const [loading, setLoading] = useState(false);

  const policy = evaluatePassword(password);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token) {
      toast.error("Reset token is missing from this link.");
      return;
    }
    if (!policy.allValid) {
      toast.error("Please satisfy all password security requirements.");
      return;
    }
    if (password !== confirm) {
      toast.error("Passwords do not match.");
      return;
    }
    setLoading(true);
    try {
      await apiFetch("/auth/reset-password", {
        method: "POST",
        body: JSON.stringify({ token, new_password: password }),
      });
      toast.success("Password updated! Please sign in with your new password.");
      router.replace("/login");
    } catch (err) {
      toast.error((err as Error).message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="glass-sidebar rounded-2xl p-6 sm:p-8 w-full max-w-md shadow-xl">
      <h1 className="text-xl font-semibold tracking-tight">Create a new password</h1>
      <p className="text-xs text-muted-foreground mt-1">All prior sessions will be signed out once saved.</p>

      {!token ? (
        <div className="mt-5 rounded-lg border border-rose-500/30 bg-rose-500/10 p-4 text-xs text-rose-500">
          This reset link is invalid or incomplete. Please request a new password reset link.
          <div className="mt-3">
            <Link href="/forgot-password" className="font-semibold underline">Request new link</Link>
          </div>
        </div>
      ) : (
        <form onSubmit={submit} className="mt-5 space-y-4">
          <div>
            <label className="text-xs font-medium text-muted-foreground block mb-1.5">New Password</label>
            <div className="relative">
              <Lock className="h-4 w-4 text-muted-foreground absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type={showPwd ? "text" : "password"}
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Minimum 12 characters"
                className="w-full rounded-lg border border-border bg-background/70 pl-9 pr-10 py-2.5 text-sm min-h-[44px] outline-none focus:ring-2 focus:ring-ring"
              />
              <button
                type="button"
                aria-label={showPwd ? "Hide password" : "Show password"}
                onClick={() => setShowPwd((v) => !v)}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
              >
                {showPwd ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
          </div>

          <PasswordChecklist password={password} />

          <div>
            <label className="text-xs font-medium text-muted-foreground block mb-1.5">Confirm New Password</label>
            <input
              type={showPwd ? "text" : "password"}
              required
              value={confirm}
              onChange={(e) => setConfirm(e.target.value)}
              placeholder="Re-enter your new password"
              className="w-full rounded-lg border border-border bg-background/70 px-3 py-2.5 text-sm min-h-[44px] outline-none focus:ring-2 focus:ring-ring"
            />
          </div>

          <button
            type="submit"
            disabled={loading || !policy.allValid}
            className="w-full rounded-lg bg-primary py-2.5 text-sm font-semibold text-primary-foreground min-h-[44px] disabled:opacity-50"
          >
            {loading ? "Updating password…" : "Save New Password"}
          </button>
        </form>
      )}
    </div>
  );
}

export default function ResetPasswordPage() {
  return (
    <div className="ambient-canvas min-h-screen flex flex-col justify-between p-4 sm:p-8">
      <header className="max-w-5xl w-full mx-auto flex items-center justify-between">
        <RevenueIQLogo />
        <Link href="/login" className="text-xs font-semibold text-sky-500 hover:underline">Sign In</Link>
      </header>
      <main className="flex-1 flex items-center justify-center py-8">
        <Suspense fallback={<div className="glass-panel rounded-xl p-6 text-xs">Loading…</div>}>
          <ResetPasswordInner />
        </Suspense>
      </main>
      <footer className="text-center text-[11px] text-muted-foreground">Designed &amp; Developed by Shubham Pathak</footer>
    </div>
  );
}
