"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import { useTheme } from "next-themes";
import {
  Bell,
  ChevronLeft,
  ChevronRight,
  Database,
  LogOut,
  Menu,
  Moon,
  Search,
  Sun,
  User,
  X,
} from "lucide-react";
import { toast } from "sonner";
import { apiFetch } from "@/lib/api";
import { getNavLabel, t, type Lang, type UiMode } from "@/lib/i18n";
import { ALL_NAV_ITEMS, MOBILE_TABS, NAV_GROUPS } from "@/lib/nav";
import { useAppStore, type AuthUser } from "@/lib/store";
import { cn } from "@/lib/utils";
import { RevenueIQLogo } from "./logo";

interface DatasetSummary {
  id: string;
  name: string;
  is_demo: boolean;
  row_count: number;
  currency: string;
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const qc = useQueryClient();
  const { theme, setTheme } = useTheme();
  const {
    user,
    authChecked,
    setAuth,
    setAuthChecked,
    logoutLocal,
    sidebarCollapsed,
    setSidebarCollapsed,
    mobileDrawerOpen,
    setMobileDrawerOpen,
    activeDatasetId,
    setActiveDatasetId,
    setCurrency,
    uiMode,
    setUiMode,
    language,
    setLanguage,
  } = useAppStore();

  const [mounted, setMounted] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [unreadCount, setUnreadCount] = useState(0);
  const [isOffline, setIsOffline] = useState(false);

  useEffect(() => {
    setMounted(true);
    setIsOffline(typeof navigator !== "undefined" ? !navigator.onLine : false);
    const onOnline = () => setIsOffline(false);
    const onOffline = () => setIsOffline(true);
    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js").catch(() => {});
    }
    return () => {
      window.removeEventListener("online", onOnline);
      window.removeEventListener("offline", onOffline);
    };
  }, []);

  useEffect(() => {
    const verify = async () => {
      try {
        const me = await apiFetch<AuthUser>("/auth/me");
        setAuth(me, useAppStore.getState().token);
        try {
          const notifs = await apiFetch<{ is_read: boolean }[]>("/notifications");
          setUnreadCount(notifs.filter((n) => !n.is_read).length);
        } catch {
          // ignore non-critical badge error
        }
      } catch {
        setAuthChecked(true);
        router.replace("/login");
      }
    };
    if (!user) {
      if (!useAppStore.getState().token) {
        setAuthChecked(true);
        router.replace("/login");
        return;
      }
      verify();
    } else if (!authChecked) {
      setAuthChecked(true);
    }
  }, [user, authChecked, router, setAuth, setAuthChecked]);

  const { data: datasets = [] } = useQuery<DatasetSummary[]>({
    queryKey: ["datasets", user?.workspace_id],
    enabled: Boolean(user),
    queryFn: () => apiFetch<DatasetSummary[]>("/datasets"),
  });

  useEffect(() => {
    if (datasets.length > 0 && (!activeDatasetId || !datasets.some((d) => d.id === activeDatasetId))) {
      setActiveDatasetId(datasets[0].id);
    }
  }, [datasets, activeDatasetId, setActiveDatasetId]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setSearchOpen((v) => !v);
      }
      if (e.key === "Escape") {
        setSearchOpen(false);
        setMobileDrawerOpen(false);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [setMobileDrawerOpen]);

  const handleDatasetSwitch = async (datasetId: string) => {
    if (!datasetId || datasetId === activeDatasetId) return;
    try {
      await apiFetch(`/datasets/${datasetId}/activate`, { method: "POST" });
      const ds = datasets.find((d) => d.id === datasetId);
      setActiveDatasetId(datasetId);
      if (ds?.currency) setCurrency(ds.currency);
      qc.invalidateQueries();
      toast.success(`Active dataset: ${ds?.name || "Switched"}`);
    } catch (e) {
      toast.error((e as Error).message);
    }
  };

  const handleLogout = async () => {
    try {
      await apiFetch("/auth/logout", { method: "POST" });
    } catch {
      // clear local state regardless
    }
    logoutLocal();
    qc.clear();
    toast.success("Signed out safely");
    router.replace("/login");
  };

  const currentPageLabel = ALL_NAV_ITEMS.find((i) => i.href === pathname)?.label || "Workspace";
  const filteredNav = ALL_NAV_ITEMS.filter((item) =>
    item.label.toLowerCase().includes(searchQuery.toLowerCase())
  );

  if (!user) {
    return (
      <div className="ambient-canvas min-h-screen flex items-center justify-center p-6">
        <div className="glass-panel rounded-xl p-6 flex flex-col items-center gap-3">
          <RevenueIQLogo />
          <p className="text-xs text-muted-foreground">Loading workspace…</p>
        </div>
      </div>
    );
  }

  return (
    <div className="ambient-canvas min-h-screen flex flex-col">
      <div className="flex flex-1 min-w-0">
        {/* Desktop Collapsible Sidebar */}
        <aside
          className={cn(
            "hidden lg:flex flex-col fixed top-2.5 bottom-2.5 left-2.5 z-40 glass-sidebar rounded-2xl transition-all duration-200 ease-out overflow-hidden",
            sidebarCollapsed ? "w-[70px]" : "w-[248px]"
          )}
        >
          <div className="flex items-center justify-between px-3.5 h-14 shrink-0 border-b border-border/60">
            <Link href="/overview" className="min-w-0">
              <RevenueIQLogo compact={sidebarCollapsed} />
            </Link>
            {!sidebarCollapsed && (
              <button
                onClick={() => setSidebarCollapsed(true)}
                aria-label="Collapse sidebar"
                className="h-7 w-7 rounded-lg flex items-center justify-center text-muted-foreground hover:text-foreground hover:bg-muted/70 transition"
              >
                <ChevronLeft className="h-4 w-4" />
              </button>
            )}
          </div>

          {sidebarCollapsed && (
            <div className="flex justify-center py-1.5 border-b border-border/50">
              <button
                onClick={() => setSidebarCollapsed(false)}
                aria-label="Expand sidebar"
                className="h-7 w-7 rounded-lg flex items-center justify-center text-muted-foreground hover:text-foreground hover:bg-muted/70 transition"
              >
                <ChevronRight className="h-4 w-4" />
              </button>
            </div>
          )}

          <nav className="flex-1 overflow-y-auto px-2 py-2.5 space-y-4" aria-label="Primary navigation">
            {NAV_GROUPS.map((group) => (
              <div key={group.title}>
                {!sidebarCollapsed && (
                  <p className="px-2.5 mb-1 text-[10px] font-semibold uppercase tracking-[0.12em] text-muted-foreground/75">
                    {group.title}
                  </p>
                )}
                <ul className="space-y-0.5">
                  {group.items.map((item) => {
                    const active = pathname === item.href;
                    const Icon = item.icon;
                    return (
                      <li key={item.href}>
                        <Link
                          href={item.href}
                          title={sidebarCollapsed ? item.label : undefined}
                          className={cn(
                            "flex items-center gap-2.5 rounded-lg px-2.5 py-1.5 text-[12.5px] font-medium transition min-h-[34px]",
                            sidebarCollapsed && "justify-center px-0",
                            active
                              ? "text-sky-600 dark:text-sky-400 bg-sky-500/10 ring-1 ring-sky-500/20"
                              : "text-muted-foreground hover:text-foreground hover:bg-muted/60"
                          )}
                        >
                          <Icon className={cn("h-[15px] w-[15px] shrink-0", active && "text-sky-500")} />
                          {!sidebarCollapsed && <span className="truncate">{getNavLabel(item.href, item.label, uiMode, language)}</span>}
                        </Link>
                      </li>
                    );
                  })}
                </ul>
              </div>
            ))}
          </nav>

          {/* Profile footer */}
          <div className="p-2 border-t border-border/60 shrink-0">
            <div className={cn("flex items-center gap-2 rounded-lg p-1.5", sidebarCollapsed && "justify-center")}>
              <div className="h-7 w-7 rounded-full bg-sky-600 text-white text-[11px] font-semibold flex items-center justify-center shrink-0">
                {user.avatar_initials}
              </div>
              {!sidebarCollapsed && (
                <div className="min-w-0 flex-1">
                  <p className="text-xs font-semibold truncate">{user.full_name}</p>
                  <p className="text-[10.5px] text-muted-foreground capitalize truncate">{user.role} · {user.workspace_name}</p>
                </div>
              )}
              {!sidebarCollapsed && (
                <button
                  onClick={handleLogout}
                  aria-label="Sign out"
                  title="Sign out"
                  className="h-7 w-7 rounded-md flex items-center justify-center text-muted-foreground hover:text-rose-500 hover:bg-rose-500/10 transition"
                >
                  <LogOut className="h-3.5 w-3.5" />
                </button>
              )}
            </div>
          </div>
        </aside>

        {/* Main Content Column */}
        <div
          className={cn(
            "flex-1 flex flex-col min-w-0 transition-all duration-200 ease-out",
            sidebarCollapsed ? "lg:pl-[90px]" : "lg:pl-[268px]"
          )}
        >
          {/* Compact Top Header */}
          <header className="sticky top-0 z-30 px-3 sm:px-5 pt-2.5 pb-2">
            <div className="glass-sidebar rounded-xl h-12 px-3 sm:px-4 flex items-center justify-between gap-2.5">
              <div className="flex items-center gap-2.5 min-w-0">
                <button
                  onClick={() => setMobileDrawerOpen(true)}
                  aria-label="Open navigation menu"
                  className="lg:hidden h-9 w-9 rounded-lg flex items-center justify-center text-foreground hover:bg-muted/60 transition"
                >
                  <Menu className="h-4.5 w-4.5" />
                </button>
                <div className="lg:hidden">
                  <RevenueIQLogo compact />
                </div>

                {/* Breadcrumb (Desktop) */}
                <div className="hidden lg:flex items-center gap-1.5 text-xs text-muted-foreground shrink-0">
                  <span className="truncate max-w-[140px]">{user.workspace_name}</span>
                  <span>/</span>
                  <span className="font-medium text-foreground truncate">{currentPageLabel}</span>
                </div>

                <button
                  onClick={() => setSearchOpen(true)}
                  className="hidden sm:flex items-center gap-2 rounded-lg border border-border bg-background/60 px-2.5 h-8 text-xs text-muted-foreground hover:text-foreground transition w-44 xl:w-60 ml-2"
                >
                  <Search className="h-3.5 w-3.5 shrink-0" />
                  <span className="truncate flex-1 text-left">Search…</span>
                  <kbd className="rounded bg-muted px-1 py-0.5 text-[9.5px] font-medium">⌘K</kbd>
                </button>
              </div>

              <div className="flex items-center gap-1.5 sm:gap-2">
                {/* Global Active Dataset Selector */}
                {datasets.length > 0 && (
                  <div className="hidden md:flex items-center gap-1.5 rounded-lg border border-border bg-background/60 px-2 h-8 max-w-[210px]">
                    <Database className="h-3.5 w-3.5 text-sky-500 shrink-0" />
                    <select
                      aria-label="Select active dataset"
                      value={activeDatasetId || datasets[0]?.id || ""}
                      onChange={(e) => handleDatasetSwitch(e.target.value)}
                      className="bg-transparent text-xs font-medium text-foreground outline-none truncate cursor-pointer pr-1"
                    >
                      {datasets.map((d) => (
                        <option key={d.id} value={d.id} className="bg-popover text-popover-foreground">
                          {d.is_demo ? "[Demo] " : ""}{d.name}
                        </option>
                      ))}
                    </select>
                  </div>
                )}

                {user.is_demo && (
                  <span className="hidden xl:inline-flex items-center rounded-md bg-sky-500/10 px-2 py-0.5 text-[10.5px] font-semibold text-sky-600 dark:text-sky-400 ring-1 ring-sky-500/20">
                    Demo
                  </span>
                )}

                <button
                  onClick={() => setSearchOpen(true)}
                  aria-label="Search"
                  className="sm:hidden h-9 w-9 rounded-lg flex items-center justify-center text-muted-foreground hover:text-foreground hover:bg-muted/60"
                >
                  <Search className="h-4 w-4" />
                </button>

                {/* Simple / Advanced Mode Toggle */}
                <button
                  onClick={() => {
                    const next: UiMode = uiMode === "simple" ? "advanced" : "simple";
                    setUiMode(next);
                    apiFetch("/settings/preferences", { method: "PATCH", body: JSON.stringify({ ui_mode: next }) }).catch(() => {});
                  }}
                  title="Switch between Simple business language and Advanced technical mode"
                  className="hidden md:inline-flex items-center rounded-lg border border-border bg-background/60 px-2.5 h-8 text-[11px] font-semibold hover:bg-muted/60 transition whitespace-nowrap"
                >
                  {uiMode === "simple" ? t("simple_mode", language) : t("advanced_mode", language)}
                </button>

                {/* Language Switcher (EN / HI / MR) */}
                <select
                  aria-label="Language"
                  value={language}
                  onChange={(e) => {
                    const next = e.target.value as Lang;
                    setLanguage(next);
                    apiFetch("/settings/preferences", { method: "PATCH", body: JSON.stringify({ language: next }) }).catch(() => {});
                  }}
                  className="hidden sm:block rounded-lg border border-border bg-background/60 px-1.5 h-8 text-[11px] font-semibold outline-none cursor-pointer"
                >
                  <option value="en">EN</option>
                  <option value="hi">हिं</option>
                  <option value="mr">मर</option>
                </select>

                <button
                  onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
                  aria-label="Toggle theme"
                  className="h-8 w-8 rounded-lg flex items-center justify-center text-muted-foreground hover:text-foreground hover:bg-muted/60 transition"
                >
                  {mounted && theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
                </button>

                <Link
                  href="/notifications"
                  aria-label="Notifications"
                  className="relative h-8 w-8 rounded-lg flex items-center justify-center text-muted-foreground hover:text-foreground hover:bg-muted/60 transition"
                >
                  <Bell className="h-4 w-4" />
                  {unreadCount > 0 && (
                    <span className="absolute top-1.5 right-1.5 h-1.5 w-1.5 rounded-full bg-sky-500" />
                  )}
                </Link>

                <Link
                  href="/settings"
                  aria-label="Settings"
                  className="h-8 w-8 rounded-full bg-sky-600 text-white text-[11px] font-semibold flex items-center justify-center"
                >
                  {user.avatar_initials}
                </Link>
              </div>
            </div>
          </header>

          {/* Offline Banner */}
          {isOffline && (
            <div className="mx-3 sm:mx-5 mb-2 rounded-lg border border-amber-500/35 bg-amber-500/10 px-3.5 py-2 text-xs text-amber-600 dark:text-amber-300">
              {t("offline_banner", language)}
            </div>
          )}

          {/* Main Content Area */}
          <main className="flex-1 px-3 sm:px-5 pt-2 pb-24 lg:pb-8 min-w-0 max-w-[1600px] w-full mx-auto">
            {children}
          </main>

          {/* Clean Non-Overlapping Footer */}
          <footer className="hidden lg:flex items-center justify-between px-6 py-3.5 text-[11px] text-muted-foreground border-t border-border/50 mt-auto">
            <span>RevenueIQ — Enterprise Business Intelligence Platform</span>
            <span>Designed &amp; Developed by Shubham Pathak</span>
          </footer>
        </div>
      </div>

      {/* Mobile Bottom Navigation */}
      <nav
        aria-label="Mobile bottom navigation"
        className="lg:hidden fixed bottom-0 inset-x-0 z-40 glass-sidebar border-t border-border/60 pb-safe rounded-t-xl"
      >
        <div className="grid grid-cols-5 h-14 px-1">
          {MOBILE_TABS.map((tab) => {
            const active = pathname === tab.href;
            const Icon = tab.icon;
            return (
              <Link
                key={tab.href}
                href={tab.href}
                className={cn(
                  "flex flex-col items-center justify-center gap-0.5 rounded-lg text-[10px] font-medium transition min-h-[44px]",
                  active ? "text-sky-500" : "text-muted-foreground"
                )}
              >
                <Icon className="h-[18px] w-[18px]" />
                <span>{tab.label}</span>
              </Link>
            );
          })}
        </div>
      </nav>

      {/* Mobile Slide-Out Drawer */}
      <AnimatePresence>
        {mobileDrawerOpen && (
          <>
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setMobileDrawerOpen(false)}
              className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm lg:hidden"
            />
            <motion.aside
              initial={{ x: "-100%" }}
              animate={{ x: 0 }}
              exit={{ x: "-100%" }}
              transition={{ duration: 0.2 }}
              className="fixed inset-y-0 left-0 z-50 w-[280px] max-w-[85vw] glass-sidebar flex flex-col lg:hidden"
            >
              <div className="flex items-center justify-between px-4 h-14 border-b border-border/60">
                <RevenueIQLogo />
                <button
                  onClick={() => setMobileDrawerOpen(false)}
                  aria-label="Close navigation"
                  className="h-9 w-9 rounded-lg flex items-center justify-center hover:bg-muted/60"
                >
                  <X className="h-4.5 w-4.5" />
                </button>
              </div>
              {datasets.length > 0 && (
                <div className="px-3 pt-3">
                  <select
                    value={activeDatasetId || datasets[0]?.id || ""}
                    onChange={(e) => handleDatasetSwitch(e.target.value)}
                    className="w-full rounded-lg border border-border bg-background px-2.5 py-2 text-xs font-medium"
                  >
                    {datasets.map((d) => (
                      <option key={d.id} value={d.id}>{d.name}</option>
                    ))}
                  </select>
                </div>
              )}
              <nav className="flex-1 overflow-y-auto px-3 py-3 space-y-4">
                {NAV_GROUPS.map((group) => (
                  <div key={group.title}>
                    <p className="px-2.5 mb-1 text-[10px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                      {group.title}
                    </p>
                    <ul className="space-y-0.5">
                      {group.items.map((item) => {
                        const active = pathname === item.href;
                        const Icon = item.icon;
                        return (
                          <li key={item.href}>
                            <Link
                              href={item.href}
                              onClick={() => setMobileDrawerOpen(false)}
                              className={cn(
                                "flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-sm font-medium min-h-[42px]",
                                active ? "bg-sky-500/12 text-sky-500" : "text-muted-foreground hover:text-foreground hover:bg-muted/50"
                              )}
                            >
                              <Icon className="h-4 w-4 shrink-0" />
                              <span>{item.label}</span>
                            </Link>
                          </li>
                        );
                      })}
                    </ul>
                  </div>
                ))}
              </nav>
              <div className="p-3 border-t border-border/60 space-y-2">
                <div className="flex items-center gap-2 px-1">
                  <User className="h-4 w-4 text-muted-foreground" />
                  <div className="min-w-0">
                    <p className="text-xs font-semibold truncate">{user.full_name}</p>
                    <p className="text-[11px] text-muted-foreground capitalize">{user.role}</p>
                  </div>
                </div>
                <button
                  onClick={handleLogout}
                  className="w-full flex items-center justify-center gap-2 rounded-lg border border-rose-500/30 text-rose-500 py-2 text-xs font-semibold min-h-[40px]"
                >
                  <LogOut className="h-3.5 w-3.5" /> Sign Out
                </button>
              </div>
            </motion.aside>
          </>
        )}
      </AnimatePresence>

      {/* Global Search Command Palette */}
      <AnimatePresence>
        {searchOpen && (
          <>
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setSearchOpen(false)}
              className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm"
            />
            <motion.div
              initial={{ opacity: 0, scale: 0.97, y: -8 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.97, y: -8 }}
              transition={{ duration: 0.14 }}
              className="fixed left-1/2 top-[14vh] -translate-x-1/2 z-50 w-[92vw] max-w-lg glass-sidebar rounded-xl overflow-hidden shadow-2xl"
            >
              <div className="flex items-center gap-2.5 px-3.5 h-12 border-b border-border/60">
                <Search className="h-4 w-4 text-muted-foreground shrink-0" />
                <input
                  autoFocus
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Jump to any page or module…"
                  className="flex-1 bg-transparent text-sm outline-none placeholder:text-muted-foreground"
                />
                <button onClick={() => setSearchOpen(false)} className="text-[11px] text-muted-foreground hover:text-foreground">ESC</button>
              </div>
              <div className="max-h-72 overflow-y-auto p-1.5">
                {filteredNav.length === 0 ? (
                  <p className="py-6 text-center text-xs text-muted-foreground">No matching pages.</p>
                ) : (
                  filteredNav.map((item) => {
                    const Icon = item.icon;
                    return (
                      <Link
                        key={item.href}
                        href={item.href}
                        onClick={() => {
                          setSearchOpen(false);
                          setSearchQuery("");
                        }}
                        className="flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm hover:bg-muted/70 transition"
                      >
                        <Icon className="h-4 w-4 text-muted-foreground shrink-0" />
                        <span>{item.label}</span>
                      </Link>
                    );
                  })
                )}
              </div>
            </motion.div>
          </>
        )}
      </AnimatePresence>
    </div>
  );
}
