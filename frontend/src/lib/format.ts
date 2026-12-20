const CURRENCY_RATES: Record<string, { symbol: string; rate: number }> = {
  USD: { symbol: "$", rate: 1 },
  EUR: { symbol: "€", rate: 0.92 },
  GBP: { symbol: "£", rate: 0.79 },
  INR: { symbol: "₹", rate: 84.0 },
};

export function formatCurrency(
  value: number | null | undefined,
  currency = "USD",
  compact = false
): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "N/A";
  const cfg = CURRENCY_RATES[currency] ?? CURRENCY_RATES.USD;
  const converted = value * cfg.rate;
  const abs = Math.abs(converted);
  const sign = converted < 0 ? "-" : "";

  if (currency === "INR") {
    if (compact) {
      if (abs >= 10_000_000) return `${sign}₹${(abs / 10_000_000).toFixed(2)} Cr`;
      if (abs >= 100_000) return `${sign}₹${(abs / 100_000).toFixed(2)} L`;
      if (abs >= 1_000) return `${sign}₹${(abs / 1_000).toFixed(1)}K`;
    }
    return `${sign}₹${abs.toLocaleString("en-IN", {
      maximumFractionDigits: abs >= 100 ? 0 : 2,
      minimumFractionDigits: 0,
    })}`;
  }

  if (compact) {
    if (abs >= 1_000_000_000) return `${sign}${cfg.symbol}${(abs / 1_000_000_000).toFixed(2)}B`;
    if (abs >= 1_000_000) return `${sign}${cfg.symbol}${(abs / 1_000_000).toFixed(2)}M`;
    if (abs >= 1_000) return `${sign}${cfg.symbol}${(abs / 1_000).toFixed(1)}K`;
  }
  return `${sign}${cfg.symbol}${abs.toLocaleString("en-US", {
    maximumFractionDigits: abs >= 100 ? 0 : 2,
    minimumFractionDigits: 0,
  })}`;
}

export function formatNumber(value: number | null | undefined, decimals = 0): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "N/A";
  return value.toLocaleString("en-US", {
    maximumFractionDigits: decimals,
    minimumFractionDigits: decimals,
  });
}

export function formatPct(value: number | null | undefined, showSign = false): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "N/A";
  const sign = showSign && value > 0 ? "+" : "";
  return `${sign}${value.toFixed(1)}%`;
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function formatShortDate(iso: string | null | undefined, dateFormat = "DD/MM/YYYY"): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  if (dateFormat === "DD/MM/YYYY") {
    return d.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
  }
  return d.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
}
