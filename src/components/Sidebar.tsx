import React from "react";
import {
  Activity,
  BarChart3,
  Bot,
  ChevronLeft,
  ChevronRight,
  Database,
  FileBarChart2,
  FolderKanban,
  Lightbulb,
  LineChart,
  Package,
  Plug,
  Settings,
  Sparkles,
  TrendingUp,
  Users,
} from "lucide-react";
import { NavPage, UserProfile } from "@/types";

export const NAV_ITEMS: Array<{ id: NavPage; label: string; icon: React.ComponentType<{ className?: string }> }> = [
  { id: "overview", label: "Overview", icon: BarChart3 },
  { id: "assistant", label: "AI Assistant", icon: Bot },
  { id: "data", label: "Data Management", icon: Database },
  { id: "studio", label: "Analytics Studio", icon: Activity },
  { id: "sales", label: "Sales Intelligence", icon: TrendingUp },
  { id: "customers", label: "Customer Insights", icon: Users },
  { id: "products", label: "Product Analytics", icon: Package },
  { id: "forecasting", label: "Forecasting", icon: LineChart },
  { id: "insights", label: "AI Insights", icon: Sparkles },
  { id: "recommendations", label: "Recommendations", icon: Lightbulb },
  { id: "reports", label: "Reports", icon: FileBarChart2 },
  { id: "connections", label: "Database Connections", icon: Plug },
  { id: "settings", label: "Settings", icon: Settings },
];

interface SidebarProps {
  activePage: NavPage;
  onSelect: (page: NavPage) => void;
  collapsed: boolean;
  onToggleCollapse: () => void;
  user: UserProfile;
}

export const Sidebar: React.FC<SidebarProps> = ({
  activePage,
  onSelect,
  collapsed,
  onToggleCollapse,
  user,
}) => {
  const initials = user.full_name
    .split(" ")
    .map((p) => p[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

  return (
    <aside
      className={`shrink-0 h-full bg-bg-sidebar border-r border-border-subtle flex flex-col transition-all duration-200 ${
        collapsed ? "w-[70px]" : "w-[238px]"
      }`}
    >
      {/* Brand header */}
      <div className="h-14 px-3.5 flex items-center justify-between border-b border-border-subtle/70">
        {!collapsed && (
          <div className="flex items-center gap-2.5 overflow-hidden">
            <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-[#8B5CF6] to-[#6366F1] flex items-center justify-center shadow-glow shrink-0">
              <FolderKanban className="w-4 h-4 text-white" />
            </div>
            <div className="min-w-0">
              <div className="font-heading font-bold text-sm tracking-wide text-text-primary truncate">
                InsightIQ
              </div>
              <div className="text-[10px] text-brand-cyan font-medium uppercase tracking-wider">
                {user.mode === "local" ? "Local Studio" : "Cloud Suite"}
              </div>
            </div>
          </div>
        )}
        <button
          onClick={onToggleCollapse}
          title={collapsed ? "Expand Sidebar" : "Collapse Sidebar"}
          className={`p-1.5 rounded-lg border border-border-subtle/80 bg-bg-card hover:border-brand-purple/50 text-text-secondary hover:text-text-primary transition-colors ${
            collapsed ? "mx-auto" : ""
          }`}
        >
          {collapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
        </button>
      </div>

      {/* Navigation items */}
      <nav className="flex-1 overflow-y-auto py-3 px-2 space-y-1">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active = activePage === item.id;
          return (
            <button
              key={item.id}
              onClick={() => onSelect(item.id)}
              title={collapsed ? item.label : undefined}
              className={`group relative w-full flex items-center gap-3 px-3 py-2 rounded-xl text-[13px] font-medium transition-all duration-150 ${
                active
                  ? "bg-gradient-to-r from-[#8B5CF6]/20 via-[#6366F1]/15 to-transparent text-white border border-[#8B5CF6]/40 shadow-sm"
                  : "text-text-secondary hover:text-text-primary hover:bg-bg-card/70 border border-transparent"
              }`}
            >
              {active && (
                <span className="absolute left-0 top-2 bottom-2 w-1 rounded-r-full bg-brand-purple" />
              )}
              <Icon
                className={`w-4 h-4 shrink-0 transition-colors ${
                  active ? "text-brand-purple" : "text-text-secondary group-hover:text-brand-cyan"
                }`}
              />
              {!collapsed && <span className="truncate">{item.label}</span>}
            </button>
          );
        })}
      </nav>

      {/* Footer Profile & Version */}
      <div className="p-3 border-t border-border-subtle/70">
        <div
          onClick={() => onSelect("settings")}
          className={`flex items-center gap-2.5 p-2 rounded-xl bg-bg-card/70 border border-border-subtle/60 hover:border-brand-purple/40 cursor-pointer transition-colors ${
            collapsed ? "justify-center" : ""
          }`}
        >
          <div className="w-8 h-8 rounded-full bg-gradient-to-br from-[#8B5CF6] to-[#22D3EE] flex items-center justify-center text-xs font-bold text-white shrink-0">
            {initials || "IQ"}
          </div>
          {!collapsed && (
            <div className="min-w-0 flex-1">
              <div className="text-xs font-semibold text-text-primary truncate">{user.full_name}</div>
              <div className="text-[11px] text-text-secondary truncate">{user.workspace_name}</div>
            </div>
          )}
        </div>
        {!collapsed && (
          <div className="mt-2 px-1 flex items-center justify-between text-[10px] text-text-secondary/70">
            <span>InsightIQ Desktop</span>
            <span>v1.0.0</span>
          </div>
        )}
      </div>
    </aside>
  );
};
