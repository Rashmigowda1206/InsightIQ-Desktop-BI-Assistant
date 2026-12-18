import React, { useEffect, useState } from "react";
import {
  Activity,
  CheckCircle2,
  Database,
  Edit3,
  Loader2,
  Plug,
  Plus,
  RefreshCw,
  Server,
  Table,
  Trash2,
  X,
  XCircle,
} from "lucide-react";
import { api } from "@/lib/api";
import { DatabaseConnectionItem } from "@/types";

interface ConnectionsPageProps {
  onConnectionsChanged: () => Promise<void>;
  onDatasetImported: (datasetId: string) => Promise<void>;
}

const DEFAULT_PORTS: Record<string, number> = {
  postgresql: 5432,
  clickhouse: 8123,
  qdrant: 6333,
  duckdb: 0,
  redis: 6379,
};

export const ConnectionsPage: React.FC<ConnectionsPageProps> = ({
  onConnectionsChanged,
  onDatasetImported,
}) => {
  const [connections, setConnections] = useState<DatabaseConnectionItem[]>([]);
  const [logs, setLogs] = useState<Array<{ id: string; level: string; message: string; created_at: string }>>([]);
  const [testingId, setTestingId] = useState<string | null>(null);
  const [showModal, setShowModal] = useState(false);
  const [editingConn, setEditingConn] = useState<DatabaseConnectionItem | null>(null);
  const [remoteTablesModal, setRemoteTablesModal] = useState<{ conn: DatabaseConnectionItem; tables: string[] } | null>(null);
  const [importingTable, setImportingTable] = useState<string | null>(null);

  const [form, setForm] = useState({
    name: "",
    db_type: "postgresql" as DatabaseConnectionItem["db_type"],
    host: "localhost",
    port: 5432,
    database_name: "insightiq",
    username: "postgres",
    password: "",
  });

  const loadAll = async () => {
    const [cRes, lRes] = await Promise.all([api.listConnections(), api.listConnectionLogs()]);
    setConnections(cRes.connections || []);
    setLogs(lRes.logs || []);
  };

  useEffect(() => {
    loadAll();
  }, []);

  const openAdd = () => {
    setEditingConn(null);
    setForm({
      name: "Production PostgreSQL",
      db_type: "postgresql",
      host: "localhost",
      port: 5432,
      database_name: "insightiq",
      username: "postgres",
      password: "",
    });
    setShowModal(true);
  };

  const openEdit = (c: DatabaseConnectionItem) => {
    setEditingConn(c);
    setForm({
      name: c.name,
      db_type: c.db_type,
      host: c.host,
      port: c.port,
      database_name: c.database_name,
      username: c.username,
      password: "",
    });
    setShowModal(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (editingConn) {
      await api.updateConnection(editingConn.id, {
        name: form.name,
        host: form.host,
        port: Number(form.port),
        database_name: form.database_name,
        username: form.username,
        password: form.password || undefined,
      });
    } else {
      await api.createConnection({
        ...form,
        port: Number(form.port),
        password: form.password || null,
      });
    }
    setShowModal(false);
    await loadAll();
    await onConnectionsChanged();
  };

  const handleTest = async (id: string) => {
    setTestingId(id);
    try {
      await api.testConnection(id);
      await loadAll();
      await onConnectionsChanged();
    } finally {
      setTestingId(null);
    }
  };

  const handleBrowseTables = async (c: DatabaseConnectionItem) => {
    try {
      const res = await api.listRemoteTables(c.id);
      setRemoteTablesModal({ conn: c, tables: res.tables || [] });
    } catch (err: any) {
      alert(err?.message || "Failed to list tables. Ensure database is running and Test Connection succeeds.");
    }
  };

  const statusPill = (st: string) => {
    if (st === "connected") {
      return (
        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-semantic-success/15 text-semantic-success text-[11px] font-semibold">
          <CheckCircle2 className="w-3 h-3" /> Connected
        </span>
      );
    }
    if (st === "error") {
      return (
        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-semantic-danger/15 text-semantic-danger text-[11px] font-semibold">
          <XCircle className="w-3 h-3" /> Error
        </span>
      );
    }
    return (
      <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-bg-secondary text-text-secondary text-[11px] font-semibold">
        <Activity className="w-3 h-3" /> {st === "unconfigured" ? "Optional / Unconfigured" : st}
      </span>
    );
  };

  return (
    <div className="p-6 space-y-5">
      <div className="glass-card rounded-2xl p-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="font-heading font-semibold text-base text-text-primary">
            Multi-Database Infrastructure
          </h2>
          <p className="text-xs text-text-secondary">
            DuckDB & embedded Qdrant run automatically locally. PostgreSQL, ClickHouse, and Redis connect on demand with Fernet-encrypted credentials.
          </p>
        </div>
        <button
          onClick={openAdd}
          className="px-4 py-2 rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6366F1] text-white text-xs font-semibold flex items-center gap-1.5 shadow-glow"
        >
          <Plus className="w-4 h-4" />
          Add Connection
        </button>
      </div>

      {/* Connection Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {connections.map((c) => (
          <div key={c.id} className="glass-card rounded-2xl p-5 flex flex-col justify-between space-y-4">
            <div className="space-y-2.5">
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2.5 min-w-0">
                  <div className="w-9 h-9 rounded-xl bg-brand-purple/15 border border-brand-purple/30 flex items-center justify-center shrink-0">
                    <Database className="w-4 h-4 text-brand-purple" />
                  </div>
                  <div className="min-w-0">
                    <div className="text-sm font-semibold text-text-primary truncate">{c.name}</div>
                    <div className="text-[11px] uppercase tracking-wider text-brand-cyan font-semibold">{c.db_type}</div>
                  </div>
                </div>
                {statusPill(c.status)}
              </div>

              <div className="p-3 rounded-xl bg-bg-primary/70 border border-border-subtle text-xs space-y-1">
                <div className="flex justify-between">
                  <span className="text-text-secondary">Host / Mode</span>
                  <span className="text-text-primary font-medium">{c.host}{c.port ? `:${c.port}` : ""}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-text-secondary">Database / Store</span>
                  <span className="text-text-primary font-medium">{c.database_name || "default"}</span>
                </div>
                {c.latency_ms !== null && c.latency_ms !== undefined && (
                  <div className="flex justify-between">
                    <span className="text-text-secondary">Latency</span>
                    <span className="text-semantic-success font-medium">{c.latency_ms} ms</span>
                  </div>
                )}
              </div>

              {c.last_message && (
                <p className="text-[11px] text-text-secondary line-clamp-2">{c.last_message}</p>
              )}
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-border-subtle/60">
              <div className="flex items-center gap-2">
                <button
                  disabled={testingId === c.id}
                  onClick={() => handleTest(c.id)}
                  className="px-3 py-1.5 rounded-lg bg-bg-secondary hover:bg-brand-purple/20 border border-border-subtle text-xs font-medium text-white flex items-center gap-1.5"
                >
                  {testingId === c.id ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5 text-brand-cyan" />}
                  Test
                </button>
                {(c.db_type === "postgresql" || c.db_type === "clickhouse") && c.status === "connected" && (
                  <button
                    onClick={() => handleBrowseTables(c)}
                    className="px-3 py-1.5 rounded-lg bg-brand-cyan/15 border border-brand-cyan/40 text-xs font-medium text-brand-cyan flex items-center gap-1"
                  >
                    <Table className="w-3.5 h-3.5" />
                    Import SQL Table
                  </button>
                )}
              </div>

              <div className="flex items-center gap-1">
                <button onClick={() => openEdit(c)} className="p-1.5 text-text-secondary hover:text-white" title="Edit connection">
                  <Edit3 className="w-3.5 h-3.5" />
                </button>
                {c.host !== "embedded" && (
                  <button
                    onClick={async () => {
                      await api.deleteConnection(c.id);
                      await loadAll();
                      await onConnectionsChanged();
                    }}
                    className="p-1.5 text-text-secondary hover:text-semantic-danger"
                    title="Delete connection"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                )}
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Setup Guide & Connection Logs */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div className="lg:col-span-5 glass-card rounded-2xl p-5 space-y-2.5 text-xs">
          <div className="flex items-center gap-2 font-heading font-semibold text-sm text-text-primary">
            <Server className="w-4 h-4 text-brand-cyan" />
            External Database Setup Guide
          </div>
          <p className="text-text-secondary leading-relaxed">
            InsightIQ works 100% standalone using embedded DuckDB + local Qdrant. To connect enterprise services on Windows or Docker:
          </p>
          <ul className="space-y-1.5 text-text-secondary">
            <li><strong className="text-text-primary">PostgreSQL:</strong> Port <code className="text-brand-cyan">5432</code> — ideal for remote multi-user metadata & transactional imports.</li>
            <li><strong className="text-text-primary">ClickHouse:</strong> HTTP Port <code className="text-brand-cyan">8123</code> — ideal for multi-million-row OLAP queries.</li>
            <li><strong className="text-text-primary">Qdrant Server:</strong> Port <code className="text-brand-cyan">6333</code> — remote semantic vector collections.</li>
            <li><strong className="text-text-primary">Redis:</strong> Port <code className="text-brand-cyan">6379</code> — optional low-latency query cache.</li>
          </ul>
        </div>

        <div className="lg:col-span-7 glass-card rounded-2xl p-5 space-y-3">
          <div className="flex items-center gap-2 font-heading font-semibold text-sm text-text-primary">
            <Plug className="w-4 h-4 text-brand-purple" />
            Connection Diagnostic Logs
          </div>
          <div className="max-h-48 overflow-y-auto space-y-1.5 text-xs">
            {logs.length === 0 ? (
              <p className="text-text-secondary">No connection tests executed yet.</p>
            ) : (
              logs.map((l) => (
                <div key={l.id} className="p-2 rounded-lg bg-bg-primary/70 border border-border-subtle/50 flex items-start justify-between gap-3">
                  <span className={l.level === "error" ? "text-semantic-danger" : "text-text-primary"}>
                    {l.message}
                  </span>
                  <span className="text-[10px] text-text-secondary whitespace-nowrap">
                    {l.created_at ? new Date(l.created_at).toLocaleTimeString() : ""}
                  </span>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Add/Edit Modal */}
      {showModal && (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <form onSubmit={handleSave} className="glass-card rounded-2xl p-5 max-w-md w-full space-y-3.5">
            <div className="flex items-center justify-between">
              <h3 className="font-heading font-semibold text-sm text-white">
                {editingConn ? "Edit Database Connection" : "New Database Connection"}
              </h3>
              <button type="button" onClick={() => setShowModal(false)} className="text-text-secondary hover:text-white">
                <X className="w-4 h-4" />
              </button>
            </div>
            <div>
              <label className="block text-xs text-text-secondary mb-1">Connection Name</label>
              <input
                required
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                className="w-full px-3 py-2 rounded-xl bg-bg-primary border border-border-subtle text-xs text-white"
              />
            </div>
            {!editingConn && (
              <div>
                <label className="block text-xs text-text-secondary mb-1">Database Engine</label>
                <select
                  value={form.db_type}
                  onChange={(e) => {
                    const t = e.target.value as DatabaseConnectionItem["db_type"];
                    setForm({ ...form, db_type: t, port: DEFAULT_PORTS[t] ?? 5432 });
                  }}
                  className="w-full px-3 py-2 rounded-xl bg-bg-primary border border-border-subtle text-xs text-white"
                >
                  <option value="postgresql">PostgreSQL</option>
                  <option value="clickhouse">ClickHouse</option>
                  <option value="qdrant">Qdrant</option>
                  <option value="redis">Redis</option>
                  <option value="duckdb">DuckDB File</option>
                </select>
              </div>
            )}
            <div className="grid grid-cols-3 gap-2">
              <div className="col-span-2">
                <label className="block text-xs text-text-secondary mb-1">Host / Path</label>
                <input
                  required
                  value={form.host}
                  onChange={(e) => setForm({ ...form, host: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl bg-bg-primary border border-border-subtle text-xs text-white"
                />
              </div>
              <div>
                <label className="block text-xs text-text-secondary mb-1">Port</label>
                <input
                  type="number"
                  value={form.port}
                  onChange={(e) => setForm({ ...form, port: Number(e.target.value) })}
                  className="w-full px-3 py-2 rounded-xl bg-bg-primary border border-border-subtle text-xs text-white"
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-xs text-text-secondary mb-1">Database / Index</label>
                <input
                  value={form.database_name}
                  onChange={(e) => setForm({ ...form, database_name: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl bg-bg-primary border border-border-subtle text-xs text-white"
                />
              </div>
              <div>
                <label className="block text-xs text-text-secondary mb-1">Username</label>
                <input
                  value={form.username}
                  onChange={(e) => setForm({ ...form, username: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl bg-bg-primary border border-border-subtle text-xs text-white"
                />
              </div>
            </div>
            <div>
              <label className="block text-xs text-text-secondary mb-1">
                Password / API Key {editingConn?.has_password ? "(leave blank to keep existing)" : ""}
              </label>
              <input
                type="password"
                value={form.password}
                onChange={(e) => setForm({ ...form, password: e.target.value })}
                placeholder="Stored encrypted on disk"
                className="w-full px-3 py-2 rounded-xl bg-bg-primary border border-border-subtle text-xs text-white"
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setShowModal(false)} className="px-4 py-2 rounded-xl text-xs text-text-secondary">
                Cancel
              </button>
              <button type="submit" className="px-5 py-2 rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6366F1] text-white text-xs font-semibold">
                Save Encrypted
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Remote Table Import Modal */}
      {remoteTablesModal && (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="glass-card rounded-2xl p-5 max-w-md w-full space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="font-heading font-semibold text-sm text-white">
                Import Table from {remoteTablesModal.conn.name}
              </h3>
              <button onClick={() => setRemoteTablesModal(null)} className="text-text-secondary hover:text-white">
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="max-h-64 overflow-y-auto space-y-1.5">
              {remoteTablesModal.tables.length === 0 ? (
                <p className="text-xs text-text-secondary py-4 text-center">No tables found.</p>
              ) : (
                remoteTablesModal.tables.map((tbl) => (
                  <div key={tbl} className="p-2.5 rounded-xl bg-bg-primary border border-border-subtle flex items-center justify-between text-xs">
                    <span className="text-text-primary font-medium">{tbl}</span>
                    <button
                      disabled={importingTable === tbl}
                      onClick={async () => {
                        setImportingTable(tbl);
                        try {
                          const res = await api.importRemoteTable(remoteTablesModal.conn.id, tbl);
                          setRemoteTablesModal(null);
                          await onDatasetImported(res.dataset.id);
                        } finally {
                          setImportingTable(null);
                        }
                      }}
                      className="px-3 py-1 rounded-lg bg-brand-purple text-white text-[11px] font-semibold"
                    >
                      {importingTable === tbl ? "Importing..." : "Import"}
                    </button>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
