import React, { useEffect, useState } from "react";
import { Bot, Database, Info, KeyRound, Moon, Palette, Save, Shield, Sun, Trash2, User } from "lucide-react";
import { api } from "@/lib/api";
import { AppSettingsItem, UserProfile } from "@/types";

interface SettingsPageProps {
  user: UserProfile;
  settings: AppSettingsItem | null;
  onUserUpdated: (user: UserProfile) => void;
  onSettingsUpdated: (settings: AppSettingsItem) => void;
  onDataCleared: () => Promise<void>;
}

export const SettingsPage: React.FC<SettingsPageProps> = ({
  user,
  settings,
  onUserUpdated,
  onSettingsUpdated,
  onDataCleared,
}) => {
  const [section, setSection] = useState<"general" | "appearance" | "ai" | "data" | "privacy" | "about">("general");
  const [fullName, setFullName] = useState(user.full_name);
  const [workspaceName, setWorkspaceName] = useState(user.workspace_name);
  const [mode, setMode] = useState<"local" | "cloud">(user.mode);

  const [currPwd, setCurrPwd] = useState("");
  const [newPwd, setNewPwd] = useState("");

  const [theme, setTheme] = useState<"dark" | "light">(settings?.theme || "dark");
  const [accent, setAccent] = useState(settings?.accent_color || "#8B5CF6");
  const [currency, setCurrency] = useState(settings?.currency || "USD");
  const [language, setLanguage] = useState(settings?.language || "English");

  const [aiProvider, setAiProvider] = useState<AppSettingsItem["ai_provider"]>(settings?.ai_provider || "gemini");
  const [aiModel, setAiModel] = useState(settings?.ai_model || "gemini-2.5-flash");
  const [apiKeyInput, setApiKeyInput] = useState("");
  const [aiEndpoint, setAiEndpoint] = useState(settings?.ai_endpoint || "");
  const [aiDetail, setAiDetail] = useState<AppSettingsItem["ai_detail_level"]>(settings?.ai_detail_level || "executive");

  const [localPrivacy, setLocalPrivacy] = useState(settings?.local_only_privacy ?? true);
  const [notifsEnabled, setNotifsEnabled] = useState(settings?.notifications_enabled ?? true);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  useEffect(() => {
    if (settings) {
      setTheme(settings.theme);
      setAccent(settings.accent_color);
      setCurrency(settings.currency);
      setLanguage(settings.language);
      setAiProvider(settings.ai_provider);
      setAiModel(settings.ai_model);
      setAiEndpoint(settings.ai_endpoint);
      setAiDetail(settings.ai_detail_level);
      setLocalPrivacy(settings.local_only_privacy);
      setNotifsEnabled(settings.notifications_enabled);
    }
  }, [settings]);

  const saveAllSettings = async (extra: Record<string, unknown> = {}) => {
    const res = await api.updateSettings({
      theme,
      accent_color: accent,
      currency,
      language,
      ai_provider: aiProvider,
      ai_model: aiModel,
      ai_endpoint: aiEndpoint,
      ai_detail_level: aiDetail,
      local_only_privacy: localPrivacy,
      notifications_enabled: notifsEnabled,
      ...(apiKeyInput.trim() ? { api_key: apiKeyInput.trim() } : {}),
      ...extra,
    });
    setApiKeyInput("");
    onSettingsUpdated(res.settings);
    setStatusMsg("Settings saved securely.");
  };

  return (
    <div className="p-6 grid grid-cols-1 lg:grid-cols-12 gap-5">
      {/* Settings Nav */}
      <div className="lg:col-span-3 glass-card rounded-2xl p-3 space-y-1 h-fit">
        {[
          { id: "general", label: "General & Profile", icon: User },
          { id: "appearance", label: "Appearance", icon: Palette },
          { id: "ai", label: "AI Providers & Keys", icon: Bot },
          { id: "data", label: "Database & Storage", icon: Database },
          { id: "privacy", label: "Privacy & Security", icon: Shield },
          { id: "about", label: "About InsightIQ", icon: Info },
        ].map((item) => {
          const Icon = item.icon;
          const active = section === item.id;
          return (
            <button
              key={item.id}
              onClick={() => {
                setSection(item.id as any);
                setStatusMsg(null);
              }}
              className={`w-full px-3 py-2.5 rounded-xl text-xs font-medium flex items-center gap-2.5 transition-colors ${
                active ? "bg-brand-purple/20 text-white border border-brand-purple/40" : "text-text-secondary hover:bg-bg-secondary/60 hover:text-text-primary"
              }`}
            >
              <Icon className="w-4 h-4 text-brand-purple" />
              {item.label}
            </button>
          );
        })}
      </div>

      {/* Settings Content */}
      <div className="lg:col-span-9 glass-card rounded-2xl p-6 space-y-5">
        {statusMsg && (
          <div className="p-3 rounded-xl bg-semantic-success/10 border border-semantic-success/30 text-xs text-semantic-success">
            {statusMsg}
          </div>
        )}

        {section === "general" && (
          <div className="space-y-5">
            <div>
              <h3 className="font-heading font-semibold text-base text-text-primary">Profile & Workspace</h3>
              <p className="text-xs text-text-secondary">Configure identity, currency format, and operating mode.</p>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
              <div>
                <label className="block text-text-secondary mb-1">Full Name</label>
                <input
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-bg-primary border border-border-subtle text-text-primary"
                />
              </div>
              <div>
                <label className="block text-text-secondary mb-1">Workspace Name</label>
                <input
                  value={workspaceName}
                  onChange={(e) => setWorkspaceName(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-bg-primary border border-border-subtle text-text-primary"
                />
              </div>
              <div>
                <label className="block text-text-secondary mb-1">Operating Mode</label>
                <select
                  value={mode}
                  onChange={(e) => setMode(e.target.value as any)}
                  className="w-full px-3 py-2 rounded-xl bg-bg-primary border border-border-subtle text-text-primary"
                >
                  <option value="local">Local Mode (Standalone DuckDB)</option>
                  <option value="cloud">Cloud Mode (External DB Suite)</option>
                </select>
              </div>
              <div>
                <label className="block text-text-secondary mb-1">Display Currency</label>
                <select
                  value={currency}
                  onChange={(e) => setCurrency(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-bg-primary border border-border-subtle text-text-primary"
                >
                  <option value="USD">USD ($)</option>
                  <option value="INR">INR (₹)</option>
                  <option value="EUR">EUR (€)</option>
                  <option value="GBP">GBP (£)</option>
                </select>
              </div>
            </div>
            <button
              onClick={async () => {
                const uRes = await api.updateProfile({ full_name: fullName, workspace_name: workspaceName, mode });
                onUserUpdated(uRes.user);
                await saveAllSettings();
              }}
              className="px-5 py-2 rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6366F1] text-white text-xs font-semibold flex items-center gap-1.5"
            >
              <Save className="w-3.5 h-3.5" />
              Save Profile & Preferences
            </button>

            <div className="pt-4 border-t border-border-subtle/70 space-y-3">
              <div className="text-xs font-semibold text-text-primary flex items-center gap-1.5">
                <KeyRound className="w-4 h-4 text-brand-cyan" />
                Password Management
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                <input
                  type="password"
                  value={currPwd}
                  onChange={(e) => setCurrPwd(e.target.value)}
                  placeholder="Current password (not needed for default local profile)"
                  className="px-3 py-2 rounded-xl bg-bg-primary border border-border-subtle text-text-primary"
                />
                <input
                  type="password"
                  value={newPwd}
                  onChange={(e) => setNewPwd(e.target.value)}
                  placeholder="New password (min 6 chars)"
                  className="px-3 py-2 rounded-xl bg-bg-primary border border-border-subtle text-text-primary"
                />
              </div>
              <button
                disabled={newPwd.length < 6}
                onClick={async () => {
                  const r = await api.changePassword(currPwd || "local-desktop-mode", newPwd);
                  setCurrPwd("");
                  setNewPwd("");
                  setStatusMsg(r.message);
                }}
                className="px-4 py-2 rounded-xl bg-bg-secondary border border-border-subtle text-xs text-text-primary disabled:opacity-40"
              >
                Update Password
              </button>
            </div>
          </div>
        )}

        {section === "appearance" && (
          <div className="space-y-5 text-xs">
            <div>
              <h3 className="font-heading font-semibold text-base text-text-primary">Appearance & Theme</h3>
              <p className="text-text-secondary">Customize desktop dark/light mode and accent palette.</p>
            </div>
            <div className="flex gap-3">
              <button
                onClick={() => setTheme("dark")}
                className={`px-4 py-3 rounded-xl border flex items-center gap-2 font-semibold ${
                  theme === "dark" ? "border-brand-purple bg-brand-purple/20 text-white" : "border-border-subtle bg-bg-primary text-text-secondary"
                }`}
              >
                <Moon className="w-4 h-4" /> Dark Premium SaaS
              </button>
              <button
                onClick={() => setTheme("light")}
                className={`px-4 py-3 rounded-xl border flex items-center gap-2 font-semibold ${
                  theme === "light" ? "border-brand-purple bg-brand-purple/20 text-brand-purple" : "border-border-subtle bg-bg-primary text-text-secondary"
                }`}
              >
                <Sun className="w-4 h-4" /> Light Workspace
              </button>
            </div>
            <div>
              <label className="block text-text-secondary mb-2">Primary Accent</label>
              <div className="flex gap-2.5">
                {["#8B5CF6", "#6366F1", "#22D3EE", "#34D399"].map((c) => (
                  <button
                    key={c}
                    onClick={() => setAccent(c)}
                    className={`w-8 h-8 rounded-full border-2 ${accent === c ? "border-white scale-110" : "border-transparent"}`}
                    style={{ backgroundColor: c }}
                  />
                ))}
              </div>
            </div>
            <button
              onClick={() => saveAllSettings()}
              className="px-5 py-2 rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6366F1] text-white font-semibold"
            >
              Apply Appearance
            </button>
          </div>
        )}

        {section === "ai" && (
          <div className="space-y-4 text-xs">
            <div>
              <h3 className="font-heading font-semibold text-base text-text-primary">AI Provider Configuration</h3>
              <p className="text-text-secondary">
                Configure Gemini API, OpenAI-compatible, or local Ollama models. API keys are Fernet-encrypted on disk and never exposed.
              </p>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-text-secondary mb-1">Provider</label>
                <select
                  value={aiProvider}
                  onChange={(e) => {
                    const p = e.target.value as AppSettingsItem["ai_provider"];
                    setAiProvider(p);
                    if (p === "gemini") setAiModel("gemini-2.5-flash");
                    if (p === "openai") setAiModel("gpt-4o-mini");
                    if (p === "ollama") setAiModel("llama3.1");
                  }}
                  className="w-full px-3 py-2 rounded-xl bg-bg-primary border border-border-subtle text-text-primary"
                >
                  <option value="gemini">Google Gemini API</option>
                  <option value="openai">OpenAI-Compatible API</option>
                  <option value="ollama">Local Ollama Server</option>
                  <option value="local">Offline Local SQL Engine Only</option>
                </select>
              </div>
              <div>
                <label className="block text-text-secondary mb-1">Model Name</label>
                <input
                  value={aiModel}
                  onChange={(e) => setAiModel(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-bg-primary border border-border-subtle text-text-primary"
                />
              </div>
              <div>
                <label className="block text-text-secondary mb-1">
                  API Key {settings?.has_api_key ? `(Saved: ${settings.api_key_masked})` : ""}
                </label>
                <input
                  type="password"
                  value={apiKeyInput}
                  onChange={(e) => setApiKeyInput(e.target.value)}
                  placeholder="Enter API key to save encrypted"
                  className="w-full px-3 py-2 rounded-xl bg-bg-primary border border-border-subtle text-text-primary"
                />
              </div>
              <div>
                <label className="block text-text-secondary mb-1">Custom Endpoint (Optional)</label>
                <input
                  value={aiEndpoint}
                  onChange={(e) => setAiEndpoint(e.target.value)}
                  placeholder="e.g. http://127.0.0.1:11434"
                  className="w-full px-3 py-2 rounded-xl bg-bg-primary border border-border-subtle text-text-primary"
                />
              </div>
            </div>
            <div className="flex items-center gap-3 pt-1">
              <button
                onClick={() => saveAllSettings()}
                className="px-5 py-2 rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6366F1] text-white font-semibold"
              >
                Save AI Configuration
              </button>
              {settings?.has_api_key && (
                <button
                  onClick={() => saveAllSettings({ clear_api_key: true })}
                  className="px-4 py-2 rounded-xl bg-bg-secondary text-semantic-danger border border-semantic-danger/30"
                >
                  Remove Stored Key
                </button>
              )}
            </div>
          </div>
        )}

        {section === "data" && (
          <div className="space-y-4 text-xs">
            <h3 className="font-heading font-semibold text-base text-text-primary">Local Storage & Data</h3>
            <div className="p-3.5 rounded-xl bg-bg-primary border border-border-subtle space-y-1">
              <div className="text-text-secondary">Application Data Directory (Preserved Across Updates)</div>
              <div className="font-mono text-brand-cyan break-all">{settings?.data_dir}</div>
            </div>
            <div className="pt-2">
              <button
                onClick={async () => {
                  if (confirm("Clear all datasets, generated reports, and chat history in this workspace?")) {
                    await api.clearWorkspaceData();
                    await onDataCleared();
                    setStatusMsg("Workspace data cleared.");
                  }
                }}
                className="px-4 py-2 rounded-xl bg-semantic-danger/15 border border-semantic-danger/40 text-semantic-danger font-semibold flex items-center gap-2"
              >
                <Trash2 className="w-4 h-4" />
                Clear Workspace Datasets & Reports
              </button>
            </div>
          </div>
        )}

        {section === "privacy" && (
          <div className="space-y-4 text-xs">
            <h3 className="font-heading font-semibold text-base text-text-primary">Privacy & Desktop Notifications</h3>
            <label className="flex items-center justify-between p-3.5 rounded-xl bg-bg-primary border border-border-subtle cursor-pointer">
              <div>
                <div className="font-semibold text-text-primary">Local-First Processing</div>
                <div className="text-text-secondary">Keep raw row records inside local DuckDB; send only schema metadata to configured LLM APIs.</div>
              </div>
              <input
                type="checkbox"
                checked={localPrivacy}
                onChange={(e) => setLocalPrivacy(e.target.checked)}
                className="w-4 h-4 accent-[#8B5CF6]"
              />
            </label>
            <label className="flex items-center justify-between p-3.5 rounded-xl bg-bg-primary border border-border-subtle cursor-pointer">
              <div>
                <div className="font-semibold text-text-primary">Desktop Notifications</div>
                <div className="text-text-secondary">Show native Windows notifications when datasets finish importing or reports finish generating.</div>
              </div>
              <input
                type="checkbox"
                checked={notifsEnabled}
                onChange={(e) => setNotifsEnabled(e.target.checked)}
                className="w-4 h-4 accent-[#8B5CF6]"
              />
            </label>
            <button onClick={() => saveAllSettings()} className="px-5 py-2 rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6366F1] text-white font-semibold">
              Save Privacy Preferences
            </button>
          </div>
        )}

        {section === "about" && (
          <div className="space-y-3 text-xs">
            <h3 className="font-heading font-semibold text-lg text-text-primary">InsightIQ Desktop v{settings?.app_version || "1.0.0"}</h3>
            <p className="text-text-secondary leading-relaxed">
              Turn Your Data Into Intelligent Decisions. Built with Tauri 2 + Rust, React + TypeScript + Apache ECharts, and a self-contained Python FastAPI + DuckDB + Scikit-learn analytical sidecar.
            </p>
            <div className="grid grid-cols-2 gap-3 pt-2">
              <div className="p-3 rounded-xl bg-bg-primary border border-border-subtle">
                <div className="text-text-secondary">Desktop Shell</div>
                <div className="font-semibold text-text-primary mt-0.5">Tauri 2 (WebView2)</div>
              </div>
              <div className="p-3 rounded-xl bg-bg-primary border border-border-subtle">
                <div className="text-text-secondary">Local OLAP Engine</div>
                <div className="font-semibold text-text-primary mt-0.5">DuckDB + ZSTD Parquet</div>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
