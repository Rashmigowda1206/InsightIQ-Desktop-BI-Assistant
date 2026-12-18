import React, { useState } from "react";
import { motion } from "framer-motion";
import {
  ArrowRight,
  BarChart3,
  Bot,
  Cloud,
  Database,
  Laptop,
  LineChart,
  Lock,
  Mail,
  ShieldCheck,
  Sparkles,
  User,
} from "lucide-react";
import { api, setAuthToken } from "@/lib/api";
import { UserProfile } from "@/types";

interface WelcomeAuthProps {
  backendOnline: boolean;
  onAuthenticated: (user: UserProfile, loadSample?: boolean) => void;
}

export const WelcomeAuth: React.FC<WelcomeAuthProps> = ({ backendOnline, onAuthenticated }) => {
  const [view, setView] = useState<"welcome" | "signin" | "register">("welcome");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [workspaceName, setWorkspaceName] = useState("Executive Analytics");
  const [mode, setMode] = useState<"local" | "cloud">("local");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleLocalStart = async () => {
    setError(null);
    setLoading(true);
    try {
      const res = await api.enterLocalMode();
      setAuthToken(res.access_token);
      onAuthenticated(res.user, true);
    } catch (err: any) {
      setError(err?.message || "Failed to initialize local workspace.");
    } finally {
      setLoading(false);
    }
  };

  const handleSignIn = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await api.login(email, password);
      setAuthToken(res.access_token);
      onAuthenticated(res.user);
    } catch (err: any) {
      setError(err?.message || "Invalid credentials.");
    } finally {
      setLoading(false);
    }
  };

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await api.register({
        email,
        password,
        full_name: fullName || "Analyst",
        workspace_name: workspaceName || "Business Workspace",
        mode,
      });
      setAuthToken(res.access_token);
      onAuthenticated(res.user, true);
    } catch (err: any) {
      setError(err?.message || "Registration failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex-1 overflow-y-auto bg-[#0B0D14] relative flex items-center justify-center p-6 lg:p-10">
      {/* Subtle architectural background ambient mesh */}
      <div className="pointer-events-none absolute inset-0 overflow-hidden">
        <div className="absolute -top-32 -left-24 w-[480px] h-[480px] rounded-full bg-[#8B5CF6]/12 blur-[120px]" />
        <div className="absolute -bottom-32 -right-24 w-[520px] h-[520px] rounded-full bg-[#22D3EE]/10 blur-[130px]" />
      </div>

      <div className="relative z-10 w-full max-w-6xl grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
        {/* Left Hero / Auth Panel */}
        <motion.div
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.35 }}
          className="lg:col-span-6 space-y-6"
        >
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-[#171A26] border border-border-subtle text-xs text-brand-cyan">
            <Sparkles className="w-3.5 h-3.5" />
            <span>AI-Powered Business Intelligence Desktop Suite</span>
          </div>

          <div>
            <h1 className="font-heading font-bold text-4xl sm:text-5xl tracking-tight text-white">
              INSIGHT<span className="text-transparent bg-clip-text bg-gradient-to-r from-[#8B5CF6] via-[#6366F1] to-[#22D3EE]">IQ</span>
            </h1>
            <p className="mt-3 text-lg sm:text-xl text-text-secondary font-medium">
              "Your Business Data. One Intelligent Assistant."
            </p>
            <p className="mt-2 text-sm text-text-secondary/85 max-w-xl leading-relaxed">
              Analyze datasets with DuckDB, ask questions in plain English, discover anomalies, forecast future sales, and generate executive PDF & Excel reports — directly on Windows.
            </p>
          </div>

          {!backendOnline && (
            <div className="p-3 rounded-xl bg-semantic-warning/10 border border-semantic-warning/30 text-xs text-semantic-warning">
              Waiting for local Python analytical engine to finish starting...
            </div>
          )}

          {error && (
            <div className="p-3 rounded-xl bg-semantic-danger/10 border border-semantic-danger/30 text-xs text-semantic-danger">
              {error}
            </div>
          )}

          {view === "welcome" && (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center gap-3">
                <button
                  disabled={!backendOnline || loading}
                  onClick={handleLocalStart}
                  className="px-6 py-3 rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6366F1] hover:opacity-95 text-white font-semibold text-sm flex items-center gap-2 shadow-glow disabled:opacity-50 transition-all"
                >
                  <Laptop className="w-4 h-4" />
                  {loading ? "Launching Workspace..." : "Get Started (Local Mode)"}
                  <ArrowRight className="w-4 h-4" />
                </button>
                <button
                  disabled={!backendOnline}
                  onClick={() => setView("signin")}
                  className="px-6 py-3 rounded-xl bg-[#171A26] hover:bg-[#1D2130] border border-border-subtle text-text-primary font-semibold text-sm transition-all disabled:opacity-50"
                >
                  Sign In
                </button>
                <button
                  disabled={!backendOnline}
                  onClick={() => setView("register")}
                  className="px-4 py-3 rounded-xl text-text-secondary hover:text-white text-sm font-medium transition-colors"
                >
                  Create Account
                </button>
              </div>

              <div className="grid grid-cols-2 gap-3 pt-2">
                <div className="p-3.5 rounded-2xl bg-[#171A26]/80 border border-border-subtle">
                  <div className="flex items-center gap-2 text-xs font-semibold text-white">
                    <Laptop className="w-4 h-4 text-brand-cyan" />
                    Local Mode
                  </div>
                  <p className="mt-1 text-[11px] text-text-secondary leading-relaxed">
                    Zero cloud lock-in. Process CSV, Excel & Parquet locally via embedded DuckDB.
                  </p>
                </div>
                <div className="p-3.5 rounded-2xl bg-[#171A26]/80 border border-border-subtle">
                  <div className="flex items-center gap-2 text-xs font-semibold text-white">
                    <Cloud className="w-4 h-4 text-brand-purple" />
                    Cloud Mode
                  </div>
                  <p className="mt-1 text-[11px] text-text-secondary leading-relaxed">
                    Connect remote PostgreSQL, ClickHouse, Qdrant, and Redis infrastructure.
                  </p>
                </div>
              </div>
            </div>
          )}

          {view === "signin" && (
            <form onSubmit={handleSignIn} className="glass-card rounded-2xl p-5 space-y-4 max-w-md">
              <div className="flex items-center justify-between">
                <h2 className="font-heading font-semibold text-base text-white">Sign In to InsightIQ</h2>
                <button type="button" onClick={() => setView("welcome")} className="text-xs text-text-secondary hover:text-white">
                  Back
                </button>
              </div>
              <div className="space-y-3">
                <div>
                  <label className="block text-xs text-text-secondary mb-1">Email</label>
                  <div className="relative">
                    <Mail className="w-4 h-4 text-text-secondary absolute left-3 top-1/2 -translate-y-1/2" />
                    <input
                      type="email"
                      required
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="analyst@company.com"
                      className="w-full pl-9 pr-3 py-2 text-sm rounded-xl bg-[#0B0D14] border border-border-subtle text-white focus:outline-none focus:border-brand-purple"
                    />
                  </div>
                </div>
                <div>
                  <label className="block text-xs text-text-secondary mb-1">Password</label>
                  <div className="relative">
                    <Lock className="w-4 h-4 text-text-secondary absolute left-3 top-1/2 -translate-y-1/2" />
                    <input
                      type="password"
                      required
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="••••••••"
                      className="w-full pl-9 pr-3 py-2 text-sm rounded-xl bg-[#0B0D14] border border-border-subtle text-white focus:outline-none focus:border-brand-purple"
                    />
                  </div>
                </div>
              </div>
              <div className="flex items-center justify-between pt-1">
                <button
                  type="button"
                  onClick={() => setView("register")}
                  className="text-xs text-brand-cyan hover:underline"
                >
                  Need an account? Register
                </button>
                <button
                  type="submit"
                  disabled={loading || !backendOnline}
                  className="px-5 py-2 rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6366F1] text-white text-sm font-semibold disabled:opacity-50"
                >
                  {loading ? "Signing In..." : "Sign In"}
                </button>
              </div>
            </form>
          )}

          {view === "register" && (
            <form onSubmit={handleRegister} className="glass-card rounded-2xl p-5 space-y-3.5 max-w-md">
              <div className="flex items-center justify-between">
                <h2 className="font-heading font-semibold text-base text-white">Create Workspace Account</h2>
                <button type="button" onClick={() => setView("welcome")} className="text-xs text-text-secondary hover:text-white">
                  Back
                </button>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={() => setMode("local")}
                  className={`py-2 px-3 rounded-xl text-xs font-medium border flex items-center justify-center gap-1.5 ${
                    mode === "local"
                      ? "border-brand-purple bg-brand-purple/20 text-white"
                      : "border-border-subtle bg-[#0B0D14] text-text-secondary"
                  }`}
                >
                  <Laptop className="w-3.5 h-3.5" /> Local Mode
                </button>
                <button
                  type="button"
                  onClick={() => setMode("cloud")}
                  className={`py-2 px-3 rounded-xl text-xs font-medium border flex items-center justify-center gap-1.5 ${
                    mode === "cloud"
                      ? "border-brand-purple bg-brand-purple/20 text-white"
                      : "border-border-subtle bg-[#0B0D14] text-text-secondary"
                  }`}
                >
                  <Cloud className="w-3.5 h-3.5" /> Cloud Mode
                </button>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs text-text-secondary mb-1">Full Name</label>
                  <div className="relative">
                    <User className="w-3.5 h-3.5 text-text-secondary absolute left-3 top-1/2 -translate-y-1/2" />
                    <input
                      required
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      placeholder="Alex Mercer"
                      className="w-full pl-8 pr-3 py-2 text-xs rounded-xl bg-[#0B0D14] border border-border-subtle text-white focus:outline-none focus:border-brand-purple"
                    />
                  </div>
                </div>
                <div>
                  <label className="block text-xs text-text-secondary mb-1">Workspace</label>
                  <input
                    required
                    value={workspaceName}
                    onChange={(e) => setWorkspaceName(e.target.value)}
                    placeholder="Acme BI"
                    className="w-full px-3 py-2 text-xs rounded-xl bg-[#0B0D14] border border-border-subtle text-white focus:outline-none focus:border-brand-purple"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs text-text-secondary mb-1">Email</label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="analyst@company.com"
                  className="w-full px-3 py-2 text-xs rounded-xl bg-[#0B0D14] border border-border-subtle text-white focus:outline-none focus:border-brand-purple"
                />
              </div>
              <div>
                <label className="block text-xs text-text-secondary mb-1">Password (min 6 chars)</label>
                <input
                  type="password"
                  required
                  minLength={6}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full px-3 py-2 text-xs rounded-xl bg-[#0B0D14] border border-border-subtle text-white focus:outline-none focus:border-brand-purple"
                />
              </div>
              <div className="flex items-center justify-between pt-1">
                <button type="button" onClick={() => setView("signin")} className="text-xs text-brand-cyan hover:underline">
                  Already registered?
                </button>
                <button
                  type="submit"
                  disabled={loading || !backendOnline}
                  className="px-5 py-2 rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6366F1] text-white text-xs font-semibold disabled:opacity-50"
                >
                  {loading ? "Creating..." : "Create & Launch"}
                </button>
              </div>
            </form>
          )}
        </motion.div>

        {/* Right Preview Card */}
        <motion.div
          initial={{ opacity: 0, scale: 0.97 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.45, delay: 0.1 }}
          className="lg:col-span-6 glass-card rounded-3xl p-6 space-y-5 relative overflow-hidden"
        >
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <div className="w-2.5 h-2.5 rounded-full bg-[#F87171]" />
              <div className="w-2.5 h-2.5 rounded-full bg-[#F59E0B]" />
              <div className="w-2.5 h-2.5 rounded-full bg-[#34D399]" />
            </div>
            <span className="text-[11px] font-medium text-brand-cyan px-2.5 py-0.5 rounded-full bg-brand-cyan/10 border border-brand-cyan/20">
              DuckDB + Scikit-Learn + LLM Engine
            </span>
          </div>

          <div className="grid grid-cols-3 gap-3">
            {[
              { label: "Analytical Engine", val: "DuckDB OLAP", icon: Database, color: "text-brand-cyan" },
              { label: "Natural Language", val: "Safe Text-to-SQL", icon: Bot, color: "text-brand-purple" },
              { label: "ML Forecasting", val: "95% CI Bands", icon: LineChart, color: "text-semantic-success" },
            ].map((item) => {
              const Icon = item.icon;
              return (
                <div key={item.label} className="p-3.5 rounded-2xl bg-[#0B0D14]/70 border border-border-subtle">
                  <Icon className={`w-4 h-4 ${item.color} mb-2`} />
                  <div className="text-[11px] text-text-secondary">{item.label}</div>
                  <div className="text-xs font-semibold text-white mt-0.5">{item.val}</div>
                </div>
              );
            })}
          </div>

          <div className="p-4 rounded-2xl bg-[#0B0D14]/80 border border-border-subtle space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-xs font-semibold text-white">
                <BarChart3 className="w-4 h-4 text-brand-purple" />
                Included Interactive Capabilities
              </div>
              <ShieldCheck className="w-4 h-4 text-semantic-success" />
            </div>
            <ul className="grid grid-cols-2 gap-2 text-xs text-text-secondary">
              <li className="flex items-center gap-1.5"><span className="w-1.5 h-1.5 rounded-full bg-brand-purple" />10,000-Row Sample Dataset</li>
              <li className="flex items-center gap-1.5"><span className="w-1.5 h-1.5 rounded-full bg-brand-cyan" />Read-Only SQL Sandbox</li>
              <li className="flex items-center gap-1.5"><span className="w-1.5 h-1.5 rounded-full bg-semantic-success" />CSV / XLSX / Parquet</li>
              <li className="flex items-center gap-1.5"><span className="w-1.5 h-1.5 rounded-full bg-brand-blue" />PDF & Excel Exports</li>
              <li className="flex items-center gap-1.5"><span className="w-1.5 h-1.5 rounded-full bg-semantic-warning" />IsolationForest Anomalies</li>
              <li className="flex items-center gap-1.5"><span className="w-1.5 h-1.5 rounded-full bg-brand-purple" />Multi-DB Connectors</li>
            </ul>
          </div>
        </motion.div>
      </div>
    </div>
  );
};
