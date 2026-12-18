import React from "react";
import { Minus, Square, X, Cpu } from "lucide-react";
import { isTauriRuntime, windowClose, windowMinimize, windowToggleMaximize } from "@/lib/tauri";

interface TitleBarProps {
  backendOnline: boolean;
  backendVersion?: string;
  workspaceName?: string;
}

export const TitleBar: React.FC<TitleBarProps> = ({
  backendOnline,
  backendVersion = "1.0.0",
  workspaceName,
}) => {
  return (
    <header
      data-tauri-drag-region
      className="h-9 shrink-0 flex items-center justify-between px-3 bg-[#090B10] border-b border-border-subtle select-none z-50"
    >
      <div data-tauri-drag-region className="flex items-center gap-2.5 pointer-events-none">
        <div className="w-5 h-5 rounded-md bg-gradient-to-br from-[#8B5CF6] via-[#6366F1] to-[#22D3EE] flex items-center justify-center shadow-sm">
          <svg viewBox="0 0 24 24" className="w-3.5 h-3.5 text-white" fill="none" stroke="currentColor" strokeWidth="2.3">
            <path d="M4 17l5-5 4 3 7-8" strokeLinecap="round" strokeLinejoin="round" />
            <circle cx="20" cy="7" r="1.5" fill="currentColor" />
          </svg>
        </div>
        <span className="font-heading font-semibold text-xs tracking-wider text-text-primary">
          INSIGHTIQ
        </span>
        <span className="text-[11px] text-text-secondary/70 hidden sm:inline">
          {isTauriRuntime() ? "Desktop BI" : "Web Studio"} • v{backendVersion}
        </span>
        {workspaceName && (
          <span className="text-[11px] px-2 py-0.5 rounded-full bg-[#171A26] border border-border-subtle text-text-secondary hidden md:inline">
            {workspaceName}
          </span>
        )}
      </div>

      <div className="flex items-center gap-3 no-drag">
        <div className="flex items-center gap-1.5 text-[11px] px-2 py-0.5 rounded-full bg-[#171A26] border border-border-subtle">
          <Cpu className="w-3 h-3 text-brand-cyan" />
          <span className={`w-1.5 h-1.5 rounded-full ${backendOnline ? "bg-semantic-success" : "bg-semantic-warning animate-pulse"}`} />
          <span className="text-text-secondary">
            {backendOnline ? "Engine Connected" : "Starting Engine..."}
          </span>
        </div>

        {isTauriRuntime() && (
          <div className="flex items-center">
            <button
              onClick={() => windowMinimize()}
              title="Minimize"
              className="w-8 h-7 flex items-center justify-center rounded hover:bg-[#1D2130] text-text-secondary hover:text-text-primary transition-colors"
            >
              <Minus className="w-3.5 h-3.5" />
            </button>
            <button
              onClick={() => windowToggleMaximize()}
              title="Maximize / Restore"
              className="w-8 h-7 flex items-center justify-center rounded hover:bg-[#1D2130] text-text-secondary hover:text-text-primary transition-colors"
            >
              <Square className="w-3 h-3" />
            </button>
            <button
              onClick={() => windowClose()}
              title="Close InsightIQ"
              className="w-8 h-7 flex items-center justify-center rounded hover:bg-semantic-danger/20 text-text-secondary hover:text-semantic-danger transition-colors"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        )}
      </div>
    </header>
  );
};
