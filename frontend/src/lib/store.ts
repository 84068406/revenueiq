"use client";

import { create } from "zustand";
import type { Lang, UiMode } from "./i18n";

export interface AuthUser {
  id: string;
  email: string;
  full_name: string;
  job_title: string;
  avatar_initials: string;
  is_demo: boolean;
  email_verified?: boolean;
  role: string;
  workspace_id: string;
  workspace_name: string;
  currency: string;
  ui_mode?: UiMode;
  language?: Lang;
  date_format?: string;
  financial_year_mode?: string;
  onboarding_completed?: boolean;
}

export interface GlobalFilters {
  start_date: string;
  end_date: string;
  region: string;
  category: string;
  channel: string;
  preset: string;
}

interface AppState {
  user: AuthUser | null;
  token: string | null;
  authChecked: boolean;
  currency: string;
  uiMode: UiMode;
  language: Lang;
  dateFormat: string;
  sidebarCollapsed: boolean;
  mobileDrawerOpen: boolean;
  lowEffects: boolean;
  filters: GlobalFilters;
  activeDatasetId: string | null;
  setAuth: (user: AuthUser | null, token: string | null) => void;
  setAuthChecked: (v: boolean) => void;
  setCurrency: (c: string) => void;
  setUiMode: (m: UiMode) => void;
  setLanguage: (l: Lang) => void;
  setDateFormat: (f: string) => void;
  setSidebarCollapsed: (v: boolean) => void;
  setMobileDrawerOpen: (v: boolean) => void;
  setLowEffects: (v: boolean) => void;
  setFilters: (partial: Partial<GlobalFilters>) => void;
  resetFilters: () => void;
  setActiveDatasetId: (id: string | null) => void;
  logoutLocal: () => void;
}

const DEFAULT_FILTERS: GlobalFilters = {
  start_date: "",
  end_date: "",
  region: "All",
  category: "All",
  channel: "All",
  preset: "all",
};

export const useAppStore = create<AppState>((set) => ({
  user: null,
  token: typeof window !== "undefined" ? localStorage.getItem("revenueiq_token") : null,
  authChecked: false,
  currency: "USD",
  uiMode: "simple",
  language: "en",
  dateFormat: "DD/MM/YYYY",
  sidebarCollapsed: false,
  mobileDrawerOpen: false,
  lowEffects: false,
  filters: DEFAULT_FILTERS,
  activeDatasetId: null,
  setAuth: (user, token) => {
    if (typeof window !== "undefined") {
      if (token) localStorage.setItem("revenueiq_token", token);
      else localStorage.removeItem("revenueiq_token");
    }
    set({
      user,
      token,
      authChecked: true,
      currency: user?.currency || "USD",
      uiMode: user?.ui_mode || "simple",
      language: user?.language || "en",
      dateFormat: user?.date_format || "DD/MM/YYYY",
    });
  },
  setAuthChecked: (v) => set({ authChecked: v }),
  setCurrency: (currency) => set({ currency }),
  setUiMode: (uiMode) => set({ uiMode }),
  setLanguage: (language) => set({ language }),
  setDateFormat: (dateFormat) => set({ dateFormat }),
  setSidebarCollapsed: (sidebarCollapsed) => set({ sidebarCollapsed }),
  setMobileDrawerOpen: (mobileDrawerOpen) => set({ mobileDrawerOpen }),
  setLowEffects: (lowEffects) => {
    if (typeof document !== "undefined") {
      document.documentElement.classList.toggle("low-effects", lowEffects);
    }
    set({ lowEffects });
  },
  setFilters: (partial) => set((s) => ({ filters: { ...s.filters, ...partial } })),
  resetFilters: () => set({ filters: DEFAULT_FILTERS }),
  setActiveDatasetId: (activeDatasetId) => set({ activeDatasetId }),
  logoutLocal: () => {
    if (typeof window !== "undefined") {
      localStorage.removeItem("revenueiq_token");
    }
    set({ user: null, token: null, authChecked: true, activeDatasetId: null });
  },
}));
