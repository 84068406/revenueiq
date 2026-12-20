"use client";

import React, { useState } from "react";
import Link from "next/link";
import { ArrowLeft, CheckCircle2, Mail } from "lucide-react";
import { toast } from "sonner";
import { apiFetch } from "@/lib/api";
import { RevenueIQLogo } from "@/components/logo";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [loading, setLoading] = useState(false);
  const [sentMessage, setSentMessage] = useState("");

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const res = await apiFetch<{ message: string; email_configured: boolean }>("/auth/forgot-password", {
        method: "POST",
        body: JSON.stringify({ email }),
      });
      setSentMessage(res.message);
      toast.success("Password reset request processed");
    } catch (err) {
      toast.error((err as Error).message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="ambient-canvas min-h-screen flex flex-col justify-between p-4 sm:p-8">
      <header className="max-w-5xl w-full mx-auto flex items-center justify-between">
        <RevenueIQLogo />
        <Link href="/login" className="text-xs font-semibold text-sky-500 hover:underline inline-flex items-center gap-1">
          <ArrowLeft className="h-3.5 w-3.5" /> Back to Sign In
        </Link>
      </header>

      <main className="flex-1 flex items-center justify-center py-8">
        <div className="glass-sidebar rounded-2xl p-6 sm:p-8 w-full max-w-md shadow-xl">
          {sentMessage ? (
            <div className="text-center space-y-3 py-4">
              <div className="mx-auto h-12 w-12 rounded-xl bg-emerald-500/15 text-emerald-500 flex items-center justify-center">
                <CheckCircle2 className="h-6 w-6" />
              </div>
              <h1 className="text-xl font-semibold">Check your email</h1>
              <p className="text-xs text-muted-foreground leading-relaxed">{sentMessage}</p>
              <Link href="/login" className="inline-flex items-center justify-center w-full rounded-lg bg-primary py-2.5 text-sm font-semibold text-primary-foreground mt-2">
                Return to Sign In
              </Link>
            </div>
          ) : (
            <>
              <h1 className="text-xl font-semibold tracking-tight">Forgot your password?</h1>
              <p className="text-xs text-muted-foreground mt-1 leading-relaxed">
                Enter your registered work email. We will send a single-use reset link that expires in 20 minutes.
              </p>
              <form onSubmit={submit} className="mt-5 space-y-4">
                <div>
                  <label htmlFor="fp-email" className="text-xs font-medium text-muted-foreground block mb-1.5">Email Address</label>
                  <div className="relative">
                    <Mail className="h-4 w-4 text-muted-foreground absolute left-3 top-1/2 -translate-y-1/2" />
                    <input
                      id="fp-email"
                      type="email"
                      required
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="name@company.com"
                      className="w-full rounded-lg border border-border bg-background/70 pl-9 pr-3 py-2.5 text-sm min-h-[44px] outline-none focus:ring-2 focus:ring-ring"
                    />
                  </div>
                </div>
                <button
                  type="submit"
                  disabled={loading}
                  className="w-full rounded-lg bg-primary py-2.5 text-sm font-semibold text-primary-foreground min-h-[44px] disabled:opacity-60"
                >
                  {loading ? "Sending link…" : "Send Reset Link"}
                </button>
              </form>
            </>
          )}
        </div>
      </main>

      <footer className="text-center text-[11px] text-muted-foreground">Designed &amp; Developed by Shubham Pathak</footer>
    </div>
  );
}
