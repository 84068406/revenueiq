"use client";

import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Shield } from "lucide-react";
import { toast } from "sonner";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/lib/store";
import { ErrorPanel, GlassCard, PageHeader, SectionTitle, StatusPill } from "@/components/glass-card";
import { PageTransition } from "@/components/page-transition";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyData = Record<string, any>;

export default function UsersPage() {
  const qc = useQueryClient();
  const { user } = useAppStore();
  const isAdmin = user?.role === "admin";
  const [showInvite, setShowInvite] = useState(false);
  const [form, setForm] = useState({ full_name: "", email: "", password: "", role_name: "analyst", job_title: "Data Analyst" });

  const { data = [], error, refetch, isLoading } = useQuery<AnyData[]>({
    queryKey: ["users"],
    queryFn: () => apiFetch("/users"),
  });

  const invite = useMutation({
    mutationFn: () => apiFetch("/users", { method: "POST", body: JSON.stringify(form) }),
    onSuccess: () => {
      toast.success("Member added to workspace");
      setShowInvite(false);
      setForm({ full_name: "", email: "", password: "", role_name: "analyst", job_title: "Data Analyst" });
      qc.invalidateQueries({ queryKey: ["users"] });
    },
    onError: (err) => toast.error((err as Error).message),
  });

  const updateRole = useMutation({
    mutationFn: ({ id, role_name }: { id: string; role_name: string }) =>
      apiFetch(`/users/${id}`, { method: "PATCH", body: JSON.stringify({ role_name }) }),
    onSuccess: () => {
      toast.success("Member role updated");
      qc.invalidateQueries({ queryKey: ["users"] });
    },
    onError: (err) => toast.error((err as Error).message),
  });

  if (error) return <ErrorPanel message={(error as Error).message} onRetry={() => refetch()} />;

  return (
    <PageTransition>
      <PageHeader
        title="User Management & RBAC"
        description="Server-enforced role-based access control across Administrator, Business Manager, Data Analyst, and Viewer roles."
        actions={
          isAdmin && (
            <button onClick={() => setShowInvite((v) => !v)} className="inline-flex items-center gap-2 rounded-xl bg-primary px-4 py-2 text-xs font-semibold text-primary-foreground min-h-[40px]">
              <Plus className="h-4 w-4" /> Add Member
            </button>
          )
        }
      />

      {showInvite && (
        <GlassCard className="mb-5">
          <SectionTitle title="Provision Workspace Member" />
          <form onSubmit={(e) => { e.preventDefault(); invite.mutate(); }} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
            <input required placeholder="Full Name" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} className="rounded-xl border border-border bg-background/60 px-3 py-2 text-xs min-h-[42px]" />
            <input required type="email" placeholder="Work Email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className="rounded-xl border border-border bg-background/60 px-3 py-2 text-xs min-h-[42px]" />
            <input required minLength={8} type="password" placeholder="Temp Password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} className="rounded-xl border border-border bg-background/60 px-3 py-2 text-xs min-h-[42px]" />
            <select value={form.role_name} onChange={(e) => setForm({ ...form, role_name: e.target.value })} className="rounded-xl border border-border bg-background/60 px-3 py-2 text-xs min-h-[42px]">
              <option value="admin">Administrator</option>
              <option value="manager">Business Manager</option>
              <option value="analyst">Data Analyst</option>
              <option value="viewer">Viewer</option>
            </select>
            <button type="submit" disabled={invite.isPending} className="rounded-xl bg-emerald-500 text-white text-xs font-semibold min-h-[42px]">
              Add Member
            </button>
          </form>
        </GlassCard>
      )}

      <GlassCard>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="text-left text-muted-foreground border-b border-border/60">
                <th className="py-2">Member</th>
                <th className="py-2">Title</th>
                <th className="py-2">Role</th>
                <th className="py-2">Status</th>
                {isAdmin && <th className="py-2 text-right">Change Role</th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-border/40">
              {isLoading ? (
                <tr><td colSpan={5} className="py-8 text-center text-muted-foreground">Loading members…</td></tr>
              ) : (
                data.map((m) => (
                  <tr key={m.member_id} className="hover:bg-muted/30">
                    <td className="py-2.5 flex items-center gap-2.5">
                      <div className="h-8 w-8 rounded-full bg-gradient-to-br from-sky-500 to-indigo-600 text-white text-[11px] font-bold flex items-center justify-center shrink-0">
                        {m.avatar_initials}
                      </div>
                      <div>
                        <div className="font-medium">{m.full_name}</div>
                        <div className="text-[11px] text-muted-foreground">{m.email}</div>
                      </div>
                    </td>
                    <td className="py-2.5 text-muted-foreground">{m.job_title}</td>
                    <td className="py-2.5"><span className="inline-flex items-center gap-1 rounded-full bg-indigo-500/15 text-indigo-300 px-2.5 py-0.5 font-semibold capitalize"><Shield className="h-3 w-3" /> {m.role_name}</span></td>
                    <td className="py-2.5"><StatusPill status={m.is_active ? "active" : "inactive"} /></td>
                    {isAdmin && (
                      <td className="py-2.5 text-right">
                        <select
                          value={m.role_name}
                          onChange={(e) => updateRole.mutate({ id: m.member_id, role_name: e.target.value })}
                          className="rounded-lg border border-border bg-background/60 px-2 py-1 text-[11px]"
                        >
                          <option value="admin">admin</option>
                          <option value="manager">manager</option>
                          <option value="analyst">analyst</option>
                          <option value="viewer">viewer</option>
                        </select>
                      </td>
                    )}
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </GlassCard>
    </PageTransition>
  );
}
