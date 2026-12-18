import React, { useState } from "react";
import {
  Bell,
  Bot,
  ChevronDown,
  Database,
  LogOut,
  Search,
  Sparkles,
} from "lucide-react";
import { AnomalyItem, AppSettingsItem, DatasetItem, NavPage, UserProfile } from "@/types";
import { NAV_ITEMS } from "./Sidebar";

const PAGE_TITLES: Record<NavPage, { title: string; subtitle: string }> = {
  overview: { title: "Business Overview", subtitle: "Your business performance at a glance." },
  assistant: { title: "Ask InsightIQ", subtitle: "Conversational natural-language analytics powered by safe SQL." },
  data: { title: "Data Management", subtitle: "Upload CSV, Excel, Parquet files and inspect dataset quality." },
  studio: { title: "Analytics Studio", subtitle: "Interactive cross-domain business diagnostics." },
  sales: { title: "Sales Intelligence", subtitle: "Revenue cadence, weekday lift, and payment mix." },
  customers: { title: "Customer Insights", subtitle: "Retention cohorts, lifetime value, and segmentation." },
  products: { title: "Product Analytics", subtitle: "Product ranking, margins, and momentum shifts." },
  forecasting: { title: "Forecasting", subtitle: "Machine learning time-series projections with confidence bands." },
  insights: { title: "AI Insights", subtitle: "Automated pattern discovery and anomaly alerts." },
  recommendations: { title: "Recommendations", subtitle: "Evidence-backed strategic actions to boost growth and margin." },
  reports: { title: "Reports", subtitle: "Generate executive PDF, Excel, and CSV reports." },
  connections: { title: "Database Connections", subtitle: "Configure PostgreSQL, ClickHouse, Qdrant, DuckDB, and Redis." },
  settings: { title: "Settings", subtitle: "Workspace preferences, AI providers, appearance, and security." },
};

interface TopBarProps {
  activePage: NavPage;
  onNavigate: (page: NavPage) => void;
  datasets: DatasetItem[];
  activeDatasetId: string | null;
  onSelectDataset: (id: string) => void;
  settings: AppSettingsItem | null;
  connectedDbCount: number;
  alerts: AnomalyItem[];
  user: UserProfile;
  onLogout: () => void;
}

export const TopBar: React.FC<TopBarProps> = ({
  activePage,
  onNavigate,
  datasets,
  activeDatasetId,
  onSelectDataset,
  settings,
  connectedDbCount,
  alerts,
  user,
  onLogout,
}) => {
  const [searchQuery, setSearchQuery] = useState("");
  const [showNotifs, setShowNotifs] = useState(false);
  const [showUserMenu, setShowUserMenu] = useState(false);

  const meta = PAGE_TITLES[activePage];
  const filteredNav = searchQuery.trim()
    ? NAV_ITEMS.filter((n) => n.label.toLowerCase().includes(searchQuery.toLowerCase()))
    : [];

  const aiLabel =
    settings?.ai_provider && settings.ai_provider !== "local" && (settings.has_api_key || settings.ai_provider === "ollama")
      ? `${settings.ai_provider.toUpperCase()} Ready`
      : "Local SQL Engine";

  return (
    <header className="h-16 shrink-0 px-6 flex items-center justify-between border-b border-border-subtle bg-bg-primary/90 backdrop-blur-md z-30">
      <div className="min-w-0">
        <h1 className="font-heading font-semibold text-lg text-text-primary truncate">{meta.title}</h1>
        <p className="text-xs text-text-secondary truncate">{meta.subtitle}</p>
      </div>

      <div className="flex items-center gap-3">
        {/* Global search */}
        <div className="relative hidden xl:block w-64">
          <Search className="w-3.5 h-3.5 text-text-secondary absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Jump to module or view..."
            className="w-full pl-8 pr-3 py-1.5 text-xs rounded-xl bg-bg-card border border-border-subtle text-text-primary placeholder:text-text-secondary/60 focus:outline-none focus:border-brand-purple"
          />
          {filteredNav.length > 0 && (
            <div className="absolute left-0 right-0 mt-1.5 rounded-xl bg-bg-card border border-border-subtle shadow-card py-1 z-50">
              {filteredNav.slice(0, 6).map((item) => (
                <button
                  key={item.id}
                  onClick={() => {
                    onNavigate(item.id);
                    setSearchQuery("");
                  }}
                  className="w-full px-3 py-1.5 text-left text-xs text-text-primary hover:bg-bg-secondary flex items-center gap-2"
                >
                  <Sparkles className="w-3 h-3 text-brand-purple" />
                  {item.label}
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Active Dataset selector */}
        {datasets.length > 0 && (
          <div className="relative">
            <select
              value={activeDatasetId || ""}
              onChange={(e) => onSelectDataset(e.target.value)}
              className="appearance-none pl-3 pr-8 py-1.5 text-xs font-medium rounded-xl bg-bg-card border border-border-subtle text-text-primary focus:outline-none focus:border-brand-purple max-w-[210px] truncate cursor-pointer"
            >
              {datasets.map((ds) => (
                <option key={ds.id} value={ds.id} className="bg-[#171A26] text-white">
                  {ds.name} ({ds.row_count.toLocaleString()} rows)
                </option>
              ))}
            </select>
            <ChevronDown className="w-3.5 h-3.5 text-text-secondary pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2" />
          </div>
        )}

        {/* DB Status */}
        <button
          onClick={() => onNavigate("connections")}
          className="hidden md:flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl bg-bg-card border border-border-subtle hover:border-brand-purple/50 text-xs transition-colors"
          title="Database Connections"
        >
          <Database className="w-3.5 h-3.5 text-semantic-success" />
          <span className="text-text-secondary">{connectedDbCount} DB Active</span>
        </button>

        {/* AI Status */}
        <button
          onClick={() => onNavigate("settings")}
          className="hidden lg:flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl bg-bg-card border border-border-subtle hover:border-brand-purple/50 text-xs transition-colors"
          title="AI Provider Configuration"
        >
          <Bot className="w-3.5 h-3.5 text-brand-purple" />
          <span className="text-text-secondary">{aiLabel}</span>
        </button>

        {/* Notifications */}
        <div className="relative">
          <button
            onClick={() => {
              setShowNotifs((v) => !v);
              setShowUserMenu(false);
            }}
            className="relative p-2 rounded-xl bg-bg-card border border-border-subtle hover:border-brand-purple/50 text-text-secondary hover:text-text-primary transition-colors"
          >
            <Bell className="w-4 h-4" />
            {alerts.length > 0 && (
              <span className="absolute top-1.5 right-1.5 w-2 h-2 rounded-full bg-semantic-warning" />
            )}
          </button>
          {showNotifs && (
            <div className="absolute right-0 mt-2 w-80 rounded-2xl bg-bg-card border border-border-subtle shadow-card p-3 z-50">
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs font-semibold text-text-primary">Automated Alerts</span>
                <button
                  onClick={() => {
                    onNavigate("insights");
                    setShowNotifs(false);
                  }}
                  className="text-[11px] text-brand-cyan hover:underline"
                >
                  View all
                </button>
              </div>
              {alerts.length === 0 ? (
                <p className="text-xs text-text-secondary py-4 text-center">No active anomalies detected.</p>
              ) : (
                <div className="space-y-2 max-h-64 overflow-y-auto">
                  {alerts.slice(0, 4).map((a) => (
                    <div key={a.id} className="p-2.5 rounded-xl bg-bg-secondary/70 border border-border-subtle/70 text-xs">
                      <div className="font-medium text-text-primary">{a.entity}</div>
                      <div className="text-text-secondary mt-0.5 line-clamp-2">{a.message}</div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>

        {/* User profile */}
        <div className="relative">
          <button
            onClick={() => {
              setShowUserMenu((v) => !v);
              setShowNotifs(false);
            }}
            className="flex items-center gap-2 pl-2 pr-2.5 py-1 rounded-xl bg-bg-card border border-border-subtle hover:border-brand-purple/50 transition-colors"
          >
            <div className="w-6 h-6 rounded-full bg-gradient-to-br from-[#8B5CF6] to-[#6366F1] flex items-center justify-center text-[11px] font-bold text-white">
              {user.full_name.slice(0, 2).toUpperCase()}
            </div>
            <span className="text-xs font-medium text-text-primary hidden sm:inline max-w-[110px] truncate">
              {user.full_name}
            </span>
          </button>
          {showUserMenu && (
            <div className="absolute right-0 mt-2 w-56 rounded-2xl bg-bg-card border border-border-subtle shadow-card p-2 z-50">
              <div className="px-2.5 py-2 border-b border-border-subtle/70 mb-1">
                <div className="text-xs font-semibold text-text-primary truncate">{user.full_name}</div>
                <div className="text-[11px] text-text-secondary truncate">{user.email}</div>
                <div className="mt-1 inline-block text-[10px] px-2 py-0.5 rounded-full bg-brand-purple/20 text-brand-purple font-medium uppercase">
                  {user.mode} Mode
                </div>
              </div>
              <button
                onClick={() => {
                  onNavigate("settings");
                  setShowUserMenu(false);
                }}
                className="w-full px-2.5 py-1.5 text-left text-xs text-text-primary hover:bg-bg-secondary rounded-lg"
              >
                Workspace Settings
              </button>
              <button
                onClick={() => {
                  setShowUserMenu(false);
                  onLogout();
                }}
                className="w-full px-2.5 py-1.5 text-left text-xs text-semantic-danger hover:bg-semantic-danger/10 rounded-lg flex items-center gap-2 mt-0.5"
              >
                <LogOut className="w-3.5 h-3.5" />
                Sign Out / Switch Mode
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
};
