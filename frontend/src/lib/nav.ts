import {
  Activity,
  AlertTriangle,
  BarChart3,
  Bell,
  BookOpen,
  Boxes,
  Database,
  FileBarChart2,
  FileSpreadsheet,
  Gauge,
  Globe2,
  HelpCircle,
  LayoutDashboard,
  Lightbulb,
  LineChart,
  Plug,
  Radar,
  Receipt,
  Scale,
  Settings,
  ShieldAlert,
  SlidersHorizontal,
  Sparkles,
  TrendingUp,
  UploadCloud,
  Users,
  UsersRound,
  Wallet,
  type LucideIcon,
} from "lucide-react";

export interface NavItem {
  label: string;
  href: string;
  icon: LucideIcon;
  badge?: string;
}

export interface NavGroup {
  title: string;
  items: NavItem[];
}

export const NAV_GROUPS: NavGroup[] = [
  {
    title: "Workspace",
    items: [
      { label: "Executive Overview", href: "/overview", icon: LayoutDashboard },
      { label: "Business Performance", href: "/performance", icon: Gauge },
      { label: "Revenue Analytics", href: "/revenue", icon: TrendingUp },
      { label: "Profitability Analysis", href: "/profitability", icon: BarChart3 },
      { label: "Expense Intelligence", href: "/expenses", icon: Wallet },
    ],
  },
  {
    title: "Intelligence",
    items: [
      { label: "Sales Analytics", href: "/sales", icon: LineChart },
      { label: "Customer Intelligence", href: "/customers", icon: Users },
      { label: "Product Intelligence", href: "/products", icon: Boxes },
      { label: "Regional Analytics", href: "/regions", icon: Globe2 },
      { label: "Revenue Leakage", href: "/leakage", icon: ShieldAlert },
      { label: "Anomaly Detection", href: "/anomalies", icon: Radar },
    ],
  },
  {
    title: "Predictive Analytics",
    items: [
      { label: "Revenue Forecasting", href: "/forecasting", icon: Sparkles },
      { label: "Sales Forecasting", href: "/sales-forecasting", icon: Activity },
      { label: "Business Simulator", href: "/simulator", icon: SlidersHorizontal },
      { label: "Scenario Comparison", href: "/scenarios", icon: Scale },
      { label: "Smart Recommendations", href: "/recommendations", icon: Lightbulb },
    ],
  },
  {
    title: "Data Management",
    items: [
      { label: "Import Dataset", href: "/imports", icon: UploadCloud },
      { label: "Dataset Manager", href: "/datasets", icon: Database },
      { label: "Data Quality", href: "/data-quality", icon: AlertTriangle },
      { label: "Transaction Explorer", href: "/transactions", icon: Receipt },
      { label: "Data Sources", href: "/data-sources", icon: Plug },
    ],
  },
  {
    title: "Administration",
    items: [
      { label: "Reports", href: "/reports", icon: FileBarChart2 },
      { label: "Notifications", href: "/notifications", icon: Bell },
      { label: "Activity Logs", href: "/activity-logs", icon: FileSpreadsheet },
      { label: "User Management", href: "/users", icon: UsersRound },
      { label: "Settings", href: "/settings", icon: Settings },
      { label: "Help & Documentation", href: "/help", icon: HelpCircle },
    ],
  },
];

export const ALL_NAV_ITEMS: NavItem[] = NAV_GROUPS.flatMap((g) => g.items);

export const MOBILE_TABS: NavItem[] = [
  { label: "Overview", href: "/overview", icon: LayoutDashboard },
  { label: "Revenue", href: "/revenue", icon: TrendingUp },
  { label: "Forecast", href: "/forecasting", icon: Sparkles },
  { label: "Simulator", href: "/simulator", icon: SlidersHorizontal },
  { label: "Reports", href: "/reports", icon: BookOpen },
];
