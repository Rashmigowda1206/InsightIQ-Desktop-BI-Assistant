import React, { useEffect, useState } from "react";
import { Download, Edit3, Eye, FileBarChart2, FileSpreadsheet, FileText, Loader2, Plus, Trash2, X } from "lucide-react";
import { api, formatCurrency } from "@/lib/api";
import { notifyDesktop, saveBinaryReport } from "@/lib/tauri";
import { DatasetItem, ReportItem } from "@/types";

const ALL_SECTIONS = [
  "Business Overview",
  "Dataset Summary",
  "Revenue Analysis",
  "Sales Performance",
  "Customer Analysis",
  "Product Performance",
  "Regional Analysis",
  "AI Insights",
  "Recommendations",
  "Charts and Graphs",
];

interface ReportsPageProps {
  dataset: DatasetItem | null;
  currency: string;
}

export const ReportsPage: React.FC<ReportsPageProps> = ({ dataset, currency }) => {
  const [reports, setReports] = useState<ReportItem[]>([]);
  const [title, setTitle] = useState("");
  const [format, setFormat] = useState<"pdf" | "xlsx" | "csv">("pdf");
  const [selectedSections, setSelectedSections] = useState<string[]>(ALL_SECTIONS);
  const [generating, setGenerating] = useState(false);
  const [previewData, setPreviewData] = useState<any>(null);
  const [renamingId, setRenamingId] = useState<string | null>(null);
  const [renameVal, setRenameVal] = useState("");
  const [message, setMessage] = useState<string | null>(null);

  const loadReports = async () => {
    const res = await api.listReports();
    setReports(res.reports || []);
  };

  useEffect(() => {
    loadReports();
  }, []);

  useEffect(() => {
    if (dataset) {
      setTitle(`${dataset.name} — Executive BI Report`);
    }
  }, [dataset?.id]);

  const handleGenerate = async () => {
    if (!dataset) return;
    setGenerating(true);
    setMessage(null);
    try {
      const res = await api.generateReport({
        dataset_id: dataset.id,
        title: title.trim() || undefined,
        report_format: format,
        sections: selectedSections,
      });
      await loadReports();
      setMessage(`Report "${res.report.title}" generated successfully (${format.toUpperCase()}).`);
      await notifyDesktop("Report Generated", `${res.report.title} (${format.toUpperCase()}) is ready for export.`);
    } catch (err: any) {
      setMessage(`Error: ${err?.message || "Failed to generate report."}`);
    } finally {
      setGenerating(false);
    }
  };

  const handleDownload = async (rep: ReportItem) => {
    const bytes = await api.downloadReportBytes(rep.id);
    const clean = rep.title.replace(/[^a-zA-Z0-9 _-]/g, "_").trim() || "InsightIQ_Report";
    const saved = await saveBinaryReport(`${clean}.${rep.report_format}`, bytes, rep.report_format);
    if (saved) {
      setMessage(`Saved ${clean}.${rep.report_format}.`);
    }
  };

  const handlePreview = async (rep: ReportItem) => {
    const res = await api.previewReport(rep.id);
    setPreviewData(res);
  };

  return (
    <div className="p-6 space-y-5">
      {/* Builder */}
      <div className="glass-card rounded-2xl p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-heading font-semibold text-base text-text-primary">Automated Report Builder</h2>
            <p className="text-xs text-text-secondary">
              Export executive PDFs (with embedded charts), formatted multi-sheet Excel workbooks, or raw CSV extracts.
            </p>
          </div>
          <button
            disabled={!dataset || generating}
            onClick={handleGenerate}
            className="px-5 py-2.5 rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6366F1] text-white text-xs font-semibold flex items-center gap-2 shadow-glow disabled:opacity-50"
          >
            {generating ? <Loader2 className="w-4 h-4 animate-spin" /> : <Plus className="w-4 h-4" />}
            Generate Report
          </button>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-12 gap-4">
          <div className="md:col-span-7">
            <label className="block text-xs text-text-secondary mb-1">Report Title</label>
            <input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Executive Business Intelligence Report"
              className="w-full px-3.5 py-2 rounded-xl bg-bg-primary border border-border-subtle text-xs text-text-primary focus:outline-none focus:border-brand-purple"
            />
          </div>
          <div className="md:col-span-5">
            <label className="block text-xs text-text-secondary mb-1">Export Format</label>
            <div className="grid grid-cols-3 gap-2">
              {(["pdf", "xlsx", "csv"] as const).map((fmt) => (
                <button
                  key={fmt}
                  type="button"
                  onClick={() => setFormat(fmt)}
                  className={`py-2 rounded-xl border text-xs font-semibold uppercase flex items-center justify-center gap-1.5 ${
                    format === fmt
                      ? "bg-brand-purple/20 border-brand-purple text-white"
                      : "bg-bg-primary border-border-subtle text-text-secondary"
                  }`}
                >
                  {fmt === "pdf" ? <FileText className="w-3.5 h-3.5" /> : <FileSpreadsheet className="w-3.5 h-3.5" />}
                  {fmt}
                </button>
              ))}
            </div>
          </div>
        </div>

        <div>
          <label className="block text-xs text-text-secondary mb-2">Included Report Sections</label>
          <div className="flex flex-wrap gap-2">
            {ALL_SECTIONS.map((sec) => {
              const checked = selectedSections.includes(sec);
              return (
                <button
                  key={sec}
                  type="button"
                  onClick={() =>
                    setSelectedSections((prev) =>
                      prev.includes(sec) ? prev.filter((s) => s !== sec) : [...prev, sec]
                    )
                  }
                  className={`px-3 py-1 rounded-full text-[11px] border transition-colors ${
                    checked
                      ? "bg-brand-cyan/15 border-brand-cyan/50 text-brand-cyan font-medium"
                      : "bg-bg-primary border-border-subtle text-text-secondary"
                  }`}
                >
                  {sec}
                </button>
              );
            })}
          </div>
        </div>

        {message && (
          <div className="p-2.5 rounded-xl bg-brand-purple/10 border border-brand-purple/30 text-xs text-text-primary">
            {message}
          </div>
        )}
      </div>

      {/* History */}
      <div className="glass-card rounded-2xl p-5 space-y-3">
        <h3 className="font-heading font-semibold text-sm text-text-primary">
          Report History ({reports.length})
        </h3>
        {reports.length === 0 ? (
          <p className="text-xs text-text-secondary py-8 text-center">No generated reports yet.</p>
        ) : (
          <div className="space-y-2.5">
            {reports.map((rep) => (
              <div
                key={rep.id}
                className="p-3.5 rounded-xl bg-bg-primary/65 border border-border-subtle flex flex-wrap items-center justify-between gap-3"
              >
                <div className="flex items-center gap-3 min-w-0 flex-1">
                  <div className="w-9 h-9 rounded-xl bg-brand-purple/15 flex items-center justify-center shrink-0">
                    <FileBarChart2 className="w-4 h-4 text-brand-purple" />
                  </div>
                  <div className="min-w-0 flex-1">
                    {renamingId === rep.id ? (
                      <form
                        onSubmit={async (e) => {
                          e.preventDefault();
                          if (renameVal.trim()) {
                            await api.renameReport(rep.id, renameVal.trim());
                            await loadReports();
                          }
                          setRenamingId(null);
                        }}
                      >
                        <input
                          autoFocus
                          value={renameVal}
                          onChange={(e) => setRenameVal(e.target.value)}
                          onBlur={() => setRenamingId(null)}
                          className="px-2 py-1 rounded bg-bg-card border border-brand-purple text-xs text-white w-72"
                        />
                      </form>
                    ) : (
                      <div className="text-xs font-semibold text-text-primary truncate">{rep.title}</div>
                    )}
                    <div className="text-[11px] text-text-secondary">
                      {rep.report_format.toUpperCase()} • {(rep.file_size_bytes / 1024).toFixed(1)} KB •{" "}
                      {rep.created_at ? new Date(rep.created_at).toLocaleString() : ""}
                    </div>
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  <button
                    onClick={() => handlePreview(rep)}
                    className="px-3 py-1.5 rounded-lg bg-bg-secondary text-xs text-text-primary hover:text-brand-cyan flex items-center gap-1"
                  >
                    <Eye className="w-3.5 h-3.5" />
                    Preview
                  </button>
                  <button
                    onClick={() => handleDownload(rep)}
                    className="px-3 py-1.5 rounded-lg bg-brand-purple/20 border border-brand-purple/40 text-xs text-white font-semibold flex items-center gap-1"
                  >
                    <Download className="w-3.5 h-3.5" />
                    Download Report
                  </button>
                  <button
                    onClick={() => {
                      setRenamingId(rep.id);
                      setRenameVal(rep.title);
                    }}
                    className="p-1.5 text-text-secondary hover:text-white"
                    title="Rename"
                  >
                    <Edit3 className="w-3.5 h-3.5" />
                  </button>
                  <button
                    onClick={async () => {
                      await api.deleteReport(rep.id);
                      await loadReports();
                    }}
                    className="p-1.5 text-text-secondary hover:text-semantic-danger"
                    title="Delete"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Preview Modal */}
      {previewData && (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-sm z-50 flex items-center justify-center p-6">
          <div className="glass-card rounded-3xl max-w-3xl w-full max-h-[82vh] flex flex-col overflow-hidden">
            <div className="p-4 border-b border-border-subtle flex items-center justify-between">
              <div>
                <h3 className="font-heading font-semibold text-base text-text-primary">{previewData.report.title}</h3>
                <p className="text-xs text-text-secondary">
                  Format: {previewData.report.report_format.toUpperCase()} • Saved at {previewData.report.file_path}
                </p>
              </div>
              <button onClick={() => setPreviewData(null)} className="p-1.5 rounded-lg hover:bg-bg-secondary text-text-secondary">
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="p-5 overflow-y-auto space-y-4 text-xs">
              {previewData.overview && (
                <div className="grid grid-cols-3 gap-3">
                  <div className="p-3 rounded-xl bg-bg-primary border border-border-subtle">
                    <div className="text-text-secondary">Total Revenue</div>
                    <div className="text-base font-bold text-white mt-0.5">
                      {formatCurrency(previewData.overview.kpis.total_revenue.value, currency)}
                    </div>
                  </div>
                  <div className="p-3 rounded-xl bg-bg-primary border border-border-subtle">
                    <div className="text-text-secondary">Total Profit</div>
                    <div className="text-base font-bold text-semantic-success mt-0.5">
                      {formatCurrency(previewData.overview.kpis.total_profit.value, currency)}
                    </div>
                  </div>
                  <div className="p-3 rounded-xl bg-bg-primary border border-border-subtle">
                    <div className="text-text-secondary">Total Orders</div>
                    <div className="text-base font-bold text-brand-cyan mt-0.5">
                      {previewData.overview.kpis.total_orders.value.toLocaleString()}
                    </div>
                  </div>
                </div>
              )}

              {previewData.insights?.insights?.length > 0 && (
                <div className="space-y-2">
                  <div className="font-semibold text-text-primary">Key Executive Insights</div>
                  {previewData.insights.insights.map((ins: any) => (
                    <div key={ins.id} className="p-3 rounded-xl bg-bg-primary/70 border border-border-subtle">
                      <div className="font-semibold text-brand-cyan">{ins.title}</div>
                      <div className="text-text-secondary mt-0.5">{ins.description}</div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
