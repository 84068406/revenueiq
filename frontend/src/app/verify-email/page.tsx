"use client";

import React, { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { CheckCircle2, XCircle } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { RevenueIQLogo } from "@/components/logo";

function VerifyEmailInner() {
  const params = useSearchParams();
  const token = params.get("token") || "";
  const [status, setStatus] = useState<"loading" | "ok" | "error">("loading");
  const [message, setMessage] = useState("Verifying your email address…");

  useEffect(() => {
    if (!token) {
      setStatus("error");
      setMessage("Verification token is missing from this link.");
      return;
    }
    apiFetch<{ message: string }>("/auth/verify-email", {
      method: "POST",
      body: JSON.stringify({ token }),
    })
      .then((res) => {
        setStatus("ok");
        setMessage(res.message);
      })
      .catch((err) => {
        setStatus("error");
        setMessage((err as Error).message);
      });
  }, [token]);

  return (
    <div className="glass-sidebar rounded-2xl p-8 w-full max-w-md text-center space-y-3 shadow-xl">
      {status === "ok" && <CheckCircle2 className="h-10 w-10 text-emerald-500 mx-auto" />}
      {status === "error" && <XCircle className="h-10 w-10 text-rose-500 mx-auto" />}
      <h1 className="text-xl font-semibold">
        {status === "loading" ? "Verifying Email" : status === "ok" ? "Email Verified" : "Verification Failed"}
      </h1>
      <p className="text-xs text-muted-foreground leading-relaxed">{message}</p>
      <Link href="/overview" className="inline-flex items-center justify-center w-full rounded-lg bg-primary py-2.5 text-sm font-semibold text-primary-foreground mt-3">
        Go to Workspace
      </Link>
    </div>
  );
}

export default function VerifyEmailPage() {
  return (
    <div className="ambient-canvas min-h-screen flex flex-col justify-between p-4 sm:p-8">
      <header className="max-w-5xl w-full mx-auto"><RevenueIQLogo /></header>
      <main className="flex-1 flex items-center justify-center py-8">
        <Suspense fallback={<div className="glass-panel rounded-xl p-6 text-xs">Loading…</div>}>
          <VerifyEmailInner />
        </Suspense>
      </main>
      <footer className="text-center text-[11px] text-muted-foreground">Designed &amp; Developed by Shubham Pathak</footer>
    </div>
  );
}
