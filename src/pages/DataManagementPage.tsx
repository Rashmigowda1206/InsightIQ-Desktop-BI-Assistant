import React, { useEffect, useRef, useState } from "react";
import {
  CheckCircle2,
  Database,
  Edit3,
  FileSpreadsheet,
  FolderOpen,
  Loader2,
  Sparkles,
  Trash2,
  Upload,
  Wand2,
} from "lucide-react";
import { api } from "@/lib/api";
import { isTauriRuntime, notifyDesktop, pickDatasetFile } from "@/lib/tauri";
import { DatasetItem } from "@/types";

interface DataManagementPageProps {
  datasets: DatasetItem[];
  activeDatasetId: string | null;
  onSelectDataset: (id: string) => void;
  onDatasetsChanged: (selectId?: string) => Promise<void>;
  onLoadSample: () => Promise<void>;
}

export const DataManagementPage: React.FC<DataManagementPageProps> = ({
  datasets,
  activeDatasetId,
  onSelectDataset,
  onDatasetsChanged,
  onLoadSample,
}) => {
  const [detail, setDetail] = useState<DatasetItem | null>(null);
  const [preview, setPreview] = useState<{ columns: string[]; rows: unknown[][] } | null>(null);
  const [offset, setOffset] = useState(0);
  const [uploading, setUploading] = useState(false);
  const [cleaning, setCleaning] = useState(false);
  const [dragActive, setDragActive] = useState(false);
  const [renamingId, setRenamingId] = useState<string | null>(null);
  const [renameText, setRenameText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const loadDetailAndPreview = async (id: string, pageOffset = 0) => {
    try {
      const [dRes, pRes] = await Promise.all([api.getDataset(id), api.previewDataset(id, 50, pageOffset)]);
      setDetail(dRes.dataset);
      setPreview(pRes);
    } catch (err: any) {
      setError(err?.message || "Failed to load dataset profile.");
    }
  };

  useEffect(() => {
    setOffset(0);
    if (activeDatasetId) {
      loadDetailAndPreview(activeDatasetId, 0);
    } else {
      setDetail(null);
      setPreview(null);
    }
  }, [activeDatasetId]);

  const handleBrowserUpload = async (files: FileList | null) => {
    if (!files || files.length === 0) return;
    setUploading(true);
    setError(null);
    try {
      const res = await api.uploadDataset(files[0]);
      await onDatasetsChanged(res.dataset.id);
      await notifyDesktop("Dataset Imported", `${res.dataset.name} (${res.dataset.row_count.toLocaleString()} rows) ready.`);
    } catch (err: any) {
      setError(err?.message || "Dataset import failed.");
    } finally {
      setUploading(false);
    }
  };

  const handleNativeBrowse = async () => {
    if (!isTauriRuntime()) {
      fileInputRef.current?.click();
      return;
    }
    const chosen = await pickDatasetFile();
    if (!chosen) return;
    setUploading(true);
    setError(null);
    try {
      const res = await api.importDatasetPath(chosen);
      await onDatasetsChanged(res.dataset.id);
      await notifyDesktop("Dataset Imported", `${res.dataset.name} (${res.dataset.row_count.toLocaleString()} rows) ready.`);
    } catch (err: any) {
      setError(err?.message || "Failed to import selected file.");
    } finally {
      setUploading(false);
    }
  };

  const handleClean = async () => {
    if (!detail) return;
    setCleaning(true);
    try {
      const res = await api.cleanDataset(detail.id, {
        drop_duplicates: true,
        fill_numeric_missing: "median",
        fill_categorical_missing: "unknown",
      });
      setDetail(res.dataset);
      await onDatasetsChanged(detail.id);
      await loadDetailAndPreview(detail.id, 0);
    } catch (err: any) {
      setError(err?.message || "Cleaning failed.");
    } finally {
      setCleaning(false);
    }
  };

  return (
    <div className="p-6 space-y-5">
      {/* Upload Dropzone & Actions */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragActive(true);
        }}
        onDragLeave={() => setDragActive(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragActive(false);
          handleBrowserUpload(e.dataTransfer.files);
        }}
        className={`glass-card rounded-2xl p-6 border-2 border-dashed transition-all flex flex-col md:flex-row items-center justify-between gap-4 ${
          dragActive ? "border-brand-cyan bg-brand-cyan/5" : "border-border-subtle"
        }`}
      >
        <div className="flex items-center gap-4">
          <div className="w-12 h-12 rounded-2xl bg-brand-purple/20 border border-brand-purple/40 flex items-center justify-center shrink-0">
            {uploading ? <Loader2 className="w-6 h-6 text-brand-purple animate-spin" /> : <Upload className="w-6 h-6 text-brand-purple" />}
          </div>
          <div>
            <h2 className="font-heading font-semibold text-base text-text-primary">
              Smart Data Upload & DuckDB Ingestion
            </h2>
            <p className="text-xs text-text-secondary mt-0.5">
              Drag & drop CSV, Excel (.xlsx, .xls), or Parquet files here. Files are converted locally to ZSTD Parquet for instant analytics.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 shrink-0">
          <input
            ref={fileInputRef}
            type="file"
            accept=".csv,.xlsx,.xls,.parquet"
            className="hidden"
            onChange={(e) => handleBrowserUpload(e.target.files)}
          />
          <button
            disabled={uploading}
            onClick={handleNativeBrowse}
            className="px-4 py-2 rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6366F1] text-white text-xs font-semibold flex items-center gap-1.5 shadow-glow disabled:opacity-50"
          >
            <FolderOpen className="w-4 h-4" />
            Browse Desktop File
          </button>
          <button
            disabled={uploading}
            onClick={() => fileInputRef.current?.click()}
            className="px-4 py-2 rounded-xl bg-bg-secondary border border-border-subtle text-text-primary text-xs font-semibold hover:border-brand-purple"
          >
            Choose File
          </button>
          <button
            disabled={uploading}
            onClick={onLoadSample}
            className="px-4 py-2 rounded-xl bg-bg-primary border border-border-subtle text-brand-cyan text-xs font-semibold flex items-center gap-1.5 hover:border-brand-cyan"
          >
            <Sparkles className="w-3.5 h-3.5" />
            Load 10K Sample Data
          </button>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-xl bg-semantic-danger/10 border border-semantic-danger/30 text-xs text-semantic-danger">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Saved Datasets List */}
        <div className="lg:col-span-4 glass-card rounded-2xl p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="font-heading font-semibold text-sm text-text-primary">Workspace Datasets ({datasets.length})</h3>
          </div>
          {datasets.length === 0 ? (
            <p className="text-xs text-text-secondary py-6 text-center">No datasets uploaded yet.</p>
          ) : (
            <div className="space-y-2 max-h-[540px] overflow-y-auto pr-1">
              {datasets.map((ds) => {
                const active = ds.id === activeDatasetId;
                return (
                  <div
                    key={ds.id}
                    onClick={() => onSelectDataset(ds.id)}
                    className={`p-3 rounded-xl border cursor-pointer transition-all ${
                      active
                        ? "bg-brand-purple/15 border-brand-purple/60"
                        : "bg-bg-primary/60 border-border-subtle/70 hover:border-brand-purple/40"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0 flex-1">
                        {renamingId === ds.id ? (
                          <form
                            onSubmit={async (e) => {
                              e.preventDefault();
                              if (renameText.trim()) {
                                await api.renameDataset(ds.id, renameText.trim());
                                await onDatasetsChanged(ds.id);
                              }
                              setRenamingId(null);
                            }}
                            onClick={(e) => e.stopPropagation()}
                          >
                            <input
                              autoFocus
                              value={renameText}
                              onChange={(e) => setRenameText(e.target.value)}
                              onBlur={() => setRenamingId(null)}
                              className="w-full px-2 py-1 rounded bg-bg-card border border-brand-purple text-xs text-white"
                            />
                          </form>
                        ) : (
                          <div className="text-xs font-semibold text-text-primary truncate flex items-center gap-1.5">
                            <FileSpreadsheet className="w-3.5 h-3.5 text-brand-cyan shrink-0" />
                            <span className="truncate">{ds.name}</span>
                          </div>
                        )}
                        <div className="mt-1 text-[11px] text-text-secondary">
                          {ds.row_count.toLocaleString()} rows • {ds.column_count} cols • {ds.file_format.toUpperCase()}
                        </div>
                      </div>
                      <div className="flex items-center gap-1" onClick={(e) => e.stopPropagation()}>
                        <button
                          onClick={() => {
                            setRenamingId(ds.id);
                            setRenameText(ds.name);
                          }}
                          title="Rename dataset"
                          className="p-1 text-text-secondary hover:text-white"
                        >
                          <Edit3 className="w-3.5 h-3.5" />
                        </button>
                        <button
                          onClick={async () => {
                            await api.deleteDataset(ds.id);
                            await onDatasetsChanged();
                          }}
                          title="Delete dataset"
                          className="p-1 text-text-secondary hover:text-semantic-danger"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </div>
                    <div className="mt-2 flex items-center justify-between text-[11px]">
                      <span className="text-semantic-success font-medium">Quality: {ds.quality_score}%</span>
                      <span className="text-text-secondary">{ds.missing_count} missing • {ds.duplicate_count} dupes</span>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Active Dataset Quality Profile & Preview */}
        <div className="lg:col-span-8 space-y-5">
          {!detail ? (
            <div className="glass-card rounded-2xl p-10 text-center text-sm text-text-secondary">
              Select a dataset to view column detection, quality diagnostics, and live preview.
            </div>
          ) : (
            <>
              {/* Quality Summary */}
              <div className="glass-card rounded-2xl p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h3 className="font-heading font-semibold text-base text-text-primary">{detail.name}</h3>
                    <p className="text-xs text-text-secondary">
                      Source: {detail.original_filename} • DuckDB Table: <code className="text-brand-cyan">{detail.table_name}</code>
                    </p>
                  </div>
                  <button
                    disabled={cleaning}
                    onClick={handleClean}
                    className="px-4 py-2 rounded-xl bg-bg-secondary border border-brand-purple/40 hover:bg-brand-purple/20 text-xs font-semibold text-white flex items-center gap-1.5"
                  >
                    {cleaning ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Wand2 className="w-3.5 h-3.5 text-brand-purple" />}
                    AI Clean & Deduplicate
                  </button>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
                  {[
                    { label: "Total Records", value: detail.row_count.toLocaleString() },
                    { label: "Columns", value: detail.column_count },
                    { label: "Missing Cells", value: detail.missing_count.toLocaleString() },
                    { label: "Duplicates", value: detail.duplicate_count.toLocaleString() },
                    { label: "Quality Score", value: `${detail.quality_score}%`, highlight: true },
                  ].map((stat) => (
                    <div key={stat.label} className="p-3 rounded-xl bg-bg-primary/70 border border-border-subtle">
                      <div className="text-[11px] text-text-secondary">{stat.label}</div>
                      <div className={`text-base font-bold mt-0.5 ${stat.highlight ? "text-semantic-success" : "text-text-primary"}`}>
                        {stat.value}
                      </div>
                    </div>
                  ))}
                </div>

                {/* Schema Breakdown */}
                <div className="overflow-x-auto max-h-64 overflow-y-auto rounded-xl border border-border-subtle">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-bg-primary text-text-secondary sticky top-0">
                      <tr>
                        <th className="py-2 px-3">Column</th>
                        <th className="py-2 px-3">Detected Type</th>
                        <th className="py-2 px-3">Missing</th>
                        <th className="py-2 px-3">Unique</th>
                        <th className="py-2 px-3">Summary / Samples</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border-subtle/50">
                      {detail.schema?.map((col) => (
                        <tr key={col.name} className="hover:bg-bg-secondary/30">
                          <td className="py-2 px-3 font-medium text-text-primary">{col.name}</td>
                          <td className="py-2 px-3">
                            <span className="px-2 py-0.5 rounded-full bg-brand-purple/15 text-brand-purple text-[11px] font-medium">
                              {col.semantic_type}
                            </span>
                          </td>
                          <td className="py-2 px-3 text-text-secondary">{col.missing} ({col.missing_pct}%)</td>
                          <td className="py-2 px-3 text-text-secondary">{col.unique_count.toLocaleString()}</td>
                          <td className="py-2 px-3 text-text-secondary truncate max-w-[260px]">
                            {col.stats?.mean !== undefined && col.stats?.mean !== null
                              ? `min ${col.stats.min} • max ${col.stats.max} • avg ${col.stats.mean}`
                              : col.samples.slice(0, 3).join(", ") || "—"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Paginated Dataset Preview */}
              {preview && (
                <div className="glass-card rounded-2xl p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2 text-sm font-heading font-semibold text-text-primary">
                      <Database className="w-4 h-4 text-brand-cyan" />
                      Live Parquet Preview (Rows {offset + 1}–{Math.min(offset + preview.rows.length, detail.row_count)})
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        disabled={offset === 0}
                        onClick={() => {
                          const next = Math.max(0, offset - 50);
                          setOffset(next);
                          loadDetailAndPreview(detail.id, next);
                        }}
                        className="px-3 py-1 rounded-lg bg-bg-secondary text-xs text-text-primary disabled:opacity-40"
                      >
                        Prev 50
                      </button>
                      <button
                        disabled={offset + 50 >= detail.row_count}
                        onClick={() => {
                          const next = offset + 50;
                          setOffset(next);
                          loadDetailAndPreview(detail.id, next);
                        }}
                        className="px-3 py-1 rounded-lg bg-bg-secondary text-xs text-text-primary disabled:opacity-40"
                      >
                        Next 50
                      </button>
                    </div>
                  </div>

                  <div className="overflow-x-auto max-h-72 overflow-y-auto rounded-xl border border-border-subtle">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-bg-primary text-text-secondary sticky top-0">
                        <tr>
                          {preview.columns.map((c) => (
                            <th key={c} className="py-2 px-3 font-semibold whitespace-nowrap">{c}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-border-subtle/50">
                        {preview.rows.map((r, rIdx) => (
                          <tr key={rIdx} className="hover:bg-bg-secondary/30">
                            {r.map((cell, cIdx) => (
                              <td key={cIdx} className="py-1.5 px-3 text-text-primary whitespace-nowrap">
                                {cell === null || cell === "" ? <span className="text-text-secondary/50 italic">null</span> : String(cell)}
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
};
