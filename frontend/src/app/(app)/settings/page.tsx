"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useTheme } from "next-themes";
import { Building2, LogOut, MailCheck, Moon, Plus, Shield, Sun, Trash2, Zap } from "lucide-react";
import { toast } from "sonner";
import { apiFetch } from "@/lib/api";
import type { Lang, UiMode } from "@/lib/i18n";
import { useAppStore, type AuthUser } from "@/lib/store";
import { GlassCard, PageHeader, SectionTitle } from "@/components/glass-card";
import { evaluatePassword, PasswordChecklist } from "@/components/password-checklist";
import { PageTransition } from "@/components/page-transition";

interface WsItem {
  id: string;
  name: string;
  role: string;
  base_currency: string;
  is_current: boolean;
  is_demo: boolean;
}

export default function SettingsPage() {
  const router = useRouter();
  const qc = useQueryClient();
  const { theme, setTheme } = useTheme();
  const {
    user,
    setAuth,
    logoutLocal,
    currency,
    setCurrency,
    uiMode,
    setUiMode,
    language,
    setLanguage,
    dateFormat,
    setDateFormat,
    lowEffects,
    setLowEffects,
  } = useAppStore();

  const [passwords, setPasswords] = useState({ current_password: "", new_password: "" });
  const [newWsName, setNewWsName] = useState("");
  const [deleteForm, setDeleteForm] = useState({ password: "", confirm_text: "" });
  const policy = evaluatePassword(passwords.new_password);

  const { data: workspaces = [] } = useQuery<WsItem[]>({
    queryKey: ["my-workspaces"],
    queryFn: () => apiFetch("/auth/workspaces"),
  });

  const savePrefs = async (patch: Record<string, unknown>) => {
    try {
      await apiFetch("/settings/preferences", { method: "PATCH", body: JSON.stringify(patch) });
      toast.success("Preferences saved");
    } catch (e) {
      toast.error((e as Error).message);
    }
  };

  const handleCreateWs = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newWsName.trim()) return;
    try {
      const res = await apiFetch<{ access_token: string; user: AuthUser }>("/auth/workspaces", {
        method: "POST",
        body: JSON.stringify({ name: newWsName.trim(), base_currency: currency }),
      });
      setAuth(res.user, res.access_token);
      useAppStore.getState().setActiveDatasetId(null);
      setNewWsName("");
      qc.clear();
      toast.success(`Created & switched to "${res.user.workspace_name}"`);
    } catch (err) {
      toast.error((err as Error).message);
    }
  };

  const handleSwitchWs = async (id: string) => {
    try {
      const res = await apiFetch<{ access_token: string; user: AuthUser }>(`/auth/workspaces/${id}/switch`, {
        method: "POST",
      });
      setAuth(res.user, res.access_token);
      useAppStore.getState().setActiveDatasetId(null);
      qc.clear();
      toast.success(`Switched to "${res.user.workspace_name}"`);
    } catch (err) {
      toast.error((err as Error).message);
    }
  };

  const changePwd = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!policy.allValid) {
      toast.error("Please meet all password requirements.");
      return;
    }
    try {
      await apiFetch("/auth/change-password", { method: "POST", body: JSON.stringify(passwords) });
      toast.success("Password updated. Other devices were signed out.");
      setPasswords({ current_password: "", new_password: "" });
    } catch (err) {
      toast.error((err as Error).message);
    }
  };

  const logoutAll = async () => {
    try {
      await apiFetch("/auth/logout-all-devices", { method: "POST" });
      logoutLocal();
      toast.success("Signed out from all devices");
      router.replace("/login");
    } catch (err) {
      toast.error((err as Error).message);
    }
  };

  const deleteAccount = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiFetch("/auth/account", { method: "DELETE", body: JSON.stringify(deleteForm) });
      logoutLocal();
      toast.success("Account deleted permanently.");
      router.replace("/login");
    } catch (err) {
      toast.error((err as Error).message);
    }
  };

  return (
    <PageTransition>
      <PageHeader title="Settings" description="Language, Simple/Advanced mode, Indian formatting, workspaces, and account security." />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5 mb-5">
        <GlassCard>
          <SectionTitle title="Experience & Regional Preferences" subtitle="Tailor RevenueIQ for your team and business location" />
          <div className="space-y-4 text-xs">
            <div className="flex items-center justify-between gap-3 py-2 border-b border-border/50">
              <div>
                <p className="font-semibold text-sm">Interface Mode</p>
                <p className="text-muted-foreground">Simple uses plain business language; Advanced shows technical metrics</p>
              </div>
              <select
                value={uiMode}
                onChange={(e) => {
                  const m = e.target.value as UiMode;
                  setUiMode(m);
                  savePrefs({ ui_mode: m });
                }}
                className="rounded-lg border border-border bg-background px-3 py-2 font-semibold"
              >
                <option value="simple">Simple Mode</option>
                <option value="advanced">Advanced Mode</option>
              </select>
            </div>

            <div className="flex items-center justify-between gap-3 py-2 border-b border-border/50">
              <div>
                <p className="font-semibold text-sm">Language</p>
                <p className="text-muted-foreground">Switch interface language without affecting your data</p>
              </div>
              <select
                value={language}
                onChange={(e) => {
                  const l = e.target.value as Lang;
                  setLanguage(l);
                  savePrefs({ language: l });
                }}
                className="rounded-lg border border-border bg-background px-3 py-2 font-semibold"
              >
                <option value="en">English</option>
                <option value="hi">हिन्दी (Hindi)</option>
                <option value="mr">मराठी (Marathi)</option>
              </select>
            </div>

            <div className="flex items-center justify-between gap-3 py-2 border-b border-border/50">
              <div>
                <p className="font-semibold text-sm">Currency &amp; Number Format</p>
                <p className="text-muted-foreground">INR formats in Lakhs (L) and Crores (Cr)</p>
              </div>
              <select
                value={currency}
                onChange={(e) => {
                  setCurrency(e.target.value);
                  savePrefs({ currency: e.target.value });
                }}
                className="rounded-lg border border-border bg-background px-3 py-2 font-semibold"
              >
                <option value="INR">INR (₹ Lakhs/Cr)</option>
                <option value="USD">USD ($)</option>
                <option value="EUR">EUR (€)</option>
                <option value="GBP">GBP (£)</option>
              </select>
            </div>

            <div className="flex items-center justify-between gap-3 py-2 border-b border-border/50">
              <div>
                <p className="font-semibold text-sm">Date Format</p>
                <p className="text-muted-foreground">Preferred display format for dates</p>
              </div>
              <select
                value={dateFormat}
                onChange={(e) => {
                  setDateFormat(e.target.value);
                  savePrefs({ date_format: e.target.value });
                }}
                className="rounded-lg border border-border bg-background px-3 py-2 font-semibold"
              >
                <option value="DD/MM/YYYY">DD/MM/YYYY (India)</option>
                <option value="MM/DD/YYYY">MM/DD/YYYY (US)</option>
                <option value="YYYY-MM-DD">YYYY-MM-DD (ISO)</option>
              </select>
            </div>

            <div className="flex items-center justify-between gap-3 py-2 border-b border-border/50">
              <div>
                <p className="font-semibold text-sm">Color Theme</p>
                <p className="text-muted-foreground">Dark or Light enterprise workspace</p>
              </div>
              <button
                onClick={() => {
                  const next = theme === "dark" ? "light" : "dark";
                  setTheme(next);
                  savePrefs({ theme: next });
                }}
                className="inline-flex items-center gap-2 rounded-lg border border-border px-3 py-2 font-semibold"
              >
                {theme === "dark" ? <Sun className="h-4 w-4 text-amber-400" /> : <Moon className="h-4 w-4 text-sky-500" />}
                {theme === "dark" ? "Light" : "Dark"}
              </button>
            </div>

            <label className="flex items-center justify-between gap-3 py-1 cursor-pointer">
              <div>
                <p className="font-semibold text-sm flex items-center gap-1.5"><Zap className="h-3.5 w-3.5 text-sky-500" /> Low-Effects Performance Mode</p>
                <p className="text-muted-foreground">Disable blur filters on older devices</p>
              </div>
              <input
                type="checkbox"
                checked={lowEffects}
                onChange={(e) => {
                  setLowEffects(e.target.checked);
                  savePrefs({ low_effects: e.target.checked });
                }}
                className="h-4 w-4 accent-sky-500"
              />
            </label>
          </div>
        </GlassCard>

        <GlassCard>
          <SectionTitle title="Security & Sessions" subtitle="Argon2id hashing, email verification & active session revocation" />
          <div className="rounded-xl bg-muted/35 p-3.5 flex flex-wrap items-center justify-between gap-3 mb-4">
            <div>
              <p className="text-sm font-semibold">{user?.full_name}</p>
              <p className="text-xs text-muted-foreground">{user?.email} · <span className="capitalize">{user?.role}</span></p>
            </div>
            {!user?.email_verified && !user?.is_demo && (
              <button
                onClick={() => apiFetch<{ message: string }>("/auth/resend-verification", { method: "POST" }).then((r) => toast.success(r.message)).catch((e) => toast.error(e.message))}
                className="inline-flex items-center gap-1.5 rounded-lg bg-amber-500/15 text-amber-500 px-3 py-1.5 text-xs font-semibold"
              >
                <MailCheck className="h-3.5 w-3.5" /> Resend Verification
              </button>
            )}
          </div>

          <form onSubmit={changePwd} className="space-y-3 mb-4">
            <p className="text-xs font-semibold flex items-center gap-1.5"><Shield className="h-3.5 w-3.5 text-sky-500" /> Change Password</p>
            <input type="password" required placeholder="Current password" value={passwords.current_password} onChange={(e) => setPasswords({ ...passwords, current_password: e.target.value })} className="w-full rounded-lg border border-border bg-background px-3 py-2 text-xs min-h-[40px]" />
            <input type="password" required placeholder="New password (min 12 chars)" value={passwords.new_password} onChange={(e) => setPasswords({ ...passwords, new_password: e.target.value })} className="w-full rounded-lg border border-border bg-background px-3 py-2 text-xs min-h-[40px]" />
            {passwords.new_password && <PasswordChecklist password={passwords.new_password} />}
            <button type="submit" disabled={user?.is_demo} className="rounded-lg bg-primary px-4 py-2 text-xs font-semibold text-primary-foreground disabled:opacity-50 min-h-[38px]">
              {user?.is_demo ? "Disabled for Demo Account" : "Update Password"}
            </button>
          </form>

          <button onClick={logoutAll} className="inline-flex items-center gap-1.5 rounded-lg border border-border px-3.5 py-2 text-xs font-medium hover:bg-muted/60">
            <LogOut className="h-3.5 w-3.5" /> Sign Out From All Devices
          </button>
        </GlassCard>
      </div>

      {/* Workspaces & Danger Zone */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <GlassCard>
          <SectionTitle title="Your Workspaces" subtitle="Create or switch between isolated business organizations" />
          <div className="space-y-2 mb-4">
            {workspaces.map((w) => (
              <div key={w.id} className="flex items-center justify-between gap-2 rounded-lg border border-border/60 bg-muted/20 px-3 py-2.5 text-xs">
                <div className="flex items-center gap-2 min-w-0">
                  <Building2 className="h-4 w-4 text-sky-500 shrink-0" />
                  <div className="min-w-0">
                    <div className="font-semibold truncate">{w.name}</div>
                    <div className="text-[11px] text-muted-foreground capitalize">{w.role} · {w.base_currency}</div>
                  </div>
                </div>
                {w.is_current ? (
                  <span className="text-[11px] font-semibold text-emerald-500">Active</span>
                ) : (
                  <button onClick={() => handleSwitchWs(w.id)} className="rounded-md border border-border px-2.5 py-1 text-[11px] font-medium hover:bg-muted">
                    Switch
                  </button>
                )}
              </div>
            ))}
          </div>
          <form onSubmit={handleCreateWs} className="flex gap-2">
            <input value={newWsName} onChange={(e) => setNewWsName(e.target.value)} placeholder="New workspace name…" className="flex-1 rounded-lg border border-border bg-background px-3 py-2 text-xs min-h-[38px]" />
            <button type="submit" className="inline-flex items-center gap-1 rounded-lg bg-primary px-3.5 py-2 text-xs font-semibold text-primary-foreground min-h-[38px]">
              <Plus className="h-3.5 w-3.5" /> Create
            </button>
          </form>
        </GlassCard>

        <GlassCard className="border-rose-500/25">
          <SectionTitle title="Delete Account" subtitle="Permanent, irreversible removal of your user account" />
          <form onSubmit={deleteAccount} className="space-y-3 text-xs">
            <input type="password" required placeholder="Confirm password" value={deleteForm.password} onChange={(e) => setDeleteForm({ ...deleteForm, password: e.target.value })} className="w-full rounded-lg border border-border bg-background px-3 py-2 min-h-[38px]" />
            <input type="text" required placeholder="Type DELETE to confirm" value={deleteForm.confirm_text} onChange={(e) => setDeleteForm({ ...deleteForm, confirm_text: e.target.value })} className="w-full rounded-lg border border-border bg-background px-3 py-2 min-h-[38px]" />
            <button type="submit" disabled={user?.is_demo} className="inline-flex items-center gap-1.5 rounded-lg bg-rose-600 text-white px-4 py-2 font-semibold disabled:opacity-45 min-h-[38px]">
              <Trash2 className="h-3.5 w-3.5" /> {user?.is_demo ? "Disabled for Demo Account" : "Delete My Account"}
            </button>
          </form>
        </GlassCard>
      </div>
    </PageTransition>
  );
}
