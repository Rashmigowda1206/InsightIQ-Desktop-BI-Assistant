import React, { useEffect, useState } from "react";
import { Sidebar } from "@/components/Sidebar";
import { TitleBar } from "@/components/TitleBar";
import { TopBar } from "@/components/TopBar";
import { WelcomeAuth } from "@/components/WelcomeAuth";
import { AssistantPage } from "@/pages/AssistantPage";
import { ConnectionsPage } from "@/pages/ConnectionsPage";
import { DataManagementPage } from "@/pages/DataManagementPage";
import { ForecastingPage } from "@/pages/ForecastingPage";
import { InsightsPage } from "@/pages/InsightsPage";
import { OverviewPage } from "@/pages/OverviewPage";
import { ReportsPage } from "@/pages/ReportsPage";
import { SettingsPage } from "@/pages/SettingsPage";
import { StudioPage } from "@/pages/StudioPage";
import { api, getAuthToken, initApiBaseUrl, setAuthToken } from "@/lib/api";
import { AnomalyItem, AppSettingsItem, DatasetItem, NavPage, UserProfile } from "@/types";

export function App() {
  const [backendOnline, setBackendOnline] = useState(false);
  const [backendVersion, setBackendVersion] = useState("1.0.0");
  const [user, setUser] = useState<UserProfile | null>(null);
  const [booting, setBooting] = useState(true);

  const [activePage, setActivePage] = useState<NavPage>("overview");
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);

  const [datasets, setDatasets] = useState<DatasetItem[]>([]);
  const [activeDatasetId, setActiveDatasetId] = useState<string | null>(null);
  const [settings, setSettings] = useState<AppSettingsItem | null>(null);
  const [connectedDbCount, setConnectedDbCount] = useState(2);
  const [alerts, setAlerts] = useState<AnomalyItem[]>([]);

  const applyTheme = (s: AppSettingsItem | null) => {
    const html = document.documentElement;
    if (s?.theme === "light") {
      html.classList.remove("dark");
      html.classList.add("light");
    } else {
      html.classList.remove("light");
      html.classList.add("dark");
    }
  };

  useEffect(() => {
    let active = true;
    let timer: number | undefined;

    const pollHealth = async () => {
      await initApiBaseUrl();
      const attempt = async () => {
        try {
          const h = await api.health();
          if (!active) return;
          setBackendOnline(true);
          setBackendVersion(h.version || "1.0.0");

          const token = getAuthToken();
          if (token) {
            try {
              const me = await api.me();
              if (active) {
                setUser(me.user);
                await hydrateWorkspace(me.user);
              }
            } catch {
              setAuthToken(null);
            }
          }
          if (active) setBooting(false);
        } catch {
          if (active) {
            setBackendOnline(false);
            timer = window.setTimeout(attempt, 700);
          }
        }
      };
      attempt();
    };

    pollHealth();
    return () => {
      active = false;
      if (timer) window.clearTimeout(timer);
    };
  }, []);

  const refreshDatasets = async (preferredId?: string) => {
    const res = await api.listDatasets();
    const list: DatasetItem[] = res.datasets || [];
    setDatasets(list);
    if (preferredId && list.some((d) => d.id === preferredId)) {
      setActiveDatasetId(preferredId);
      return preferredId;
    }
    if (list.length > 0 && (!activeDatasetId || !list.some((d) => d.id === activeDatasetId))) {
      setActiveDatasetId(list[0].id);
      return list[0].id;
    }
    if (list.length === 0) {
      setActiveDatasetId(null);
    }
    return activeDatasetId;
  };

  const refreshConnectionsCount = async () => {
    try {
      const res = await api.listConnections();
      const cnt = (res.connections || []).filter((c: any) => c.status === "connected").length;
      setConnectedDbCount(cnt);
    } catch {
      // ignore
    }
  };

  const hydrateWorkspace = async (authenticatedUser: UserProfile, autoLoadSampleIfEmpty = false) => {
    const [dsRes, setRes] = await Promise.all([api.listDatasets(), api.getSettings()]);
    let list: DatasetItem[] = dsRes.datasets || [];
    if (list.length === 0 && autoLoadSampleIfEmpty) {
      const sampleRes = await api.loadSampleDataset();
      list = [sampleRes.dataset];
    }
    setDatasets(list);
    const chosenId = list[0]?.id || null;
    setActiveDatasetId(chosenId);
    setSettings(setRes.settings);
    applyTheme(setRes.settings);
    refreshConnectionsCount();
    if (chosenId) {
      api
        .getInsights(chosenId)
        .then((r) => setAlerts(r.anomalies || []))
        .catch(() => {});
    }
  };

  const handleLoadSample = async () => {
    const res = await api.loadSampleDataset();
    await refreshDatasets(res.dataset.id);
    api
      .getInsights(res.dataset.id)
      .then((r) => setAlerts(r.anomalies || []))
      .catch(() => {});
  };

  const activeDataset = datasets.find((d) => d.id === activeDatasetId) || null;

  useEffect(() => {
    if (activeDatasetId && user) {
      api
        .getInsights(activeDatasetId)
        .then((r) => setAlerts(r.anomalies || []))
        .catch(() => {});
    } else {
      setAlerts([]);
    }
  }, [activeDatasetId]);

  const currency = settings?.currency || "USD";

  return (
    <div className="h-screen w-screen flex flex-col bg-bg-primary text-text-primary border border-border-subtle/80 overflow-hidden">
      <TitleBar
        backendOnline={backendOnline}
        backendVersion={backendVersion}
        workspaceName={user?.workspace_name}
      />

      {!user ? (
        <WelcomeAuth
          backendOnline={backendOnline && !booting}
          onAuthenticated={async (authUser, loadSample) => {
            setUser(authUser);
            await hydrateWorkspace(authUser, Boolean(loadSample));
          }}
        />
      ) : (
        <div className="flex-1 flex overflow-hidden">
          <Sidebar
            activePage={activePage}
            onSelect={setActivePage}
            collapsed={sidebarCollapsed}
            onToggleCollapse={() => setSidebarCollapsed((c) => !c)}
            user={user}
          />

          <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
            <TopBar
              activePage={activePage}
              onNavigate={setActivePage}
              datasets={datasets}
              activeDatasetId={activeDatasetId}
              onSelectDataset={setActiveDatasetId}
              settings={settings}
              connectedDbCount={connectedDbCount}
              alerts={alerts}
              user={user}
              onLogout={() => {
                setAuthToken(null);
                setUser(null);
                setDatasets([]);
                setActiveDatasetId(null);
              }}
            />

            <main className="flex-1 overflow-y-auto bg-bg-primary">
              {activePage === "overview" && (
                <OverviewPage
                  dataset={activeDataset}
                  currency={currency}
                  onLoadSample={handleLoadSample}
                  onNavigate={setActivePage}
                />
              )}
              {activePage === "assistant" && (
                <AssistantPage dataset={activeDataset} onLoadSample={handleLoadSample} />
              )}
              {activePage === "data" && (
                <DataManagementPage
                  datasets={datasets}
                  activeDatasetId={activeDatasetId}
                  onSelectDataset={setActiveDatasetId}
                  onDatasetsChanged={async (id) => {
                    await refreshDatasets(id);
                  }}
                  onLoadSample={handleLoadSample}
                />
              )}
              {activePage === "studio" && <StudioPage dataset={activeDataset} currency={currency} initialTab="sales" />}
              {activePage === "sales" && <StudioPage dataset={activeDataset} currency={currency} initialTab="sales" hideTabBar />}
              {activePage === "customers" && <StudioPage dataset={activeDataset} currency={currency} initialTab="customers" hideTabBar />}
              {activePage === "products" && <StudioPage dataset={activeDataset} currency={currency} initialTab="products" hideTabBar />}
              {activePage === "forecasting" && <ForecastingPage dataset={activeDataset} currency={currency} />}
              {activePage === "insights" && <InsightsPage dataset={activeDataset} mode="insights" />}
              {activePage === "recommendations" && <InsightsPage dataset={activeDataset} mode="recommendations" />}
              {activePage === "reports" && <ReportsPage dataset={activeDataset} currency={currency} />}
              {activePage === "connections" && (
                <ConnectionsPage
                  onConnectionsChanged={refreshConnectionsCount}
                  onDatasetImported={async (id) => {
                    await refreshDatasets(id);
                    setActivePage("overview");
                  }}
                />
              )}
              {activePage === "settings" && (
                <SettingsPage
                  user={user}
                  settings={settings}
                  onUserUpdated={setUser}
                  onSettingsUpdated={(s) => {
                    setSettings(s);
                    applyTheme(s);
                  }}
                  onDataCleared={async () => {
                    await refreshDatasets();
                  }}
                />
              )}
            </main>
          </div>
        </div>
      )}
    </div>
  );
}

export default App;
