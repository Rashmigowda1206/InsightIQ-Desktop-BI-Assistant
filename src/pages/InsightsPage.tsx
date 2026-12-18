import React, { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, Lightbulb, Loader2, Sparkles, TrendingUp } from "lucide-react";
import { api } from "@/lib/api";
import { AnomalyItem, DatasetItem, InsightItem, RecommendationItem } from "@/types";

interface InsightsPageProps {
  dataset: DatasetItem | null;
  mode?: "insights" | "recommendations";
}

export const InsightsPage: React.FC<InsightsPageProps> = ({ dataset, mode = "insights" }) => {
  const [insights, setInsights] = useState<InsightItem[]>([]);
  const [anomalies, setAnomalies] = useState<AnomalyItem[]>([]);
  const [recommendations, setRecommendations] = useState<RecommendationItem[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!dataset?.id) return;
    setLoading(true);
    api
      .getInsights(dataset.id)
      .then((res) => {
        setInsights(res.insights || []);
        setAnomalies(res.anomalies || []);
        setRecommendations(res.recommendations || []);
      })
      .finally(() => setLoading(false));
  }, [dataset?.id]);

  if (!dataset) {
    return <div className="p-8 text-center text-sm text-text-secondary">Select a dataset to view AI Insights & Recommendations.</div>;
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20 text-text-secondary gap-2 text-sm">
        <Loader2 className="w-5 h-5 animate-spin text-brand-purple" />
        Running statistical tests & IsolationForest anomaly detection...
      </div>
    );
  }

  const priorityBadge = (p: string) => {
    if (p === "high") return "bg-semantic-danger/15 text-semantic-danger border-semantic-danger/30";
    if (p === "medium") return "bg-semantic-warning/15 text-semantic-warning border-semantic-warning/30";
    return "bg-brand-cyan/15 text-brand-cyan border-brand-cyan/30";
  };

  return (
    <div className="p-6 space-y-6">
      {mode === "insights" && (
        <>
          {/* Anomaly Alerts */}
          <section className="space-y-3">
            <div className="flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 text-semantic-warning" />
              <h2 className="font-heading font-semibold text-base text-text-primary">
                Statistical Anomaly Alerts ({anomalies.length})
              </h2>
            </div>
            {anomalies.length === 0 ? (
              <div className="glass-card rounded-2xl p-4 text-xs text-semantic-success flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4" />
                No extreme statistical anomalies detected across recent trends.
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {anomalies.map((a) => (
                  <div key={a.id} className="glass-card rounded-2xl p-4 border-l-4 border-l-semantic-warning space-y-1.5">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-bold text-text-primary">{a.entity}</span>
                      <span className={`text-[10px] px-2 py-0.5 rounded-full border uppercase font-semibold ${priorityBadge(a.severity)}`}>
                        {a.deviation_pct >= 0 ? "+" : ""}{a.deviation_pct}% deviation
                      </span>
                    </div>
                    <p className="text-xs text-text-secondary">{a.message}</p>
                    <div className="text-[11px] text-text-secondary/80">
                      Observed: <strong className="text-text-primary">{a.observed.toLocaleString()}</strong> • Baseline: {a.expected.toLocaleString()}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>

          {/* Automated Business Insights */}
          <section className="space-y-3">
            <div className="flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-brand-purple" />
              <h2 className="font-heading font-semibold text-base text-text-primary">
                Automated Business Insights ({insights.length})
              </h2>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {insights.map((ins) => (
                <div key={ins.id} className="glass-card rounded-2xl p-5 flex flex-col justify-between gap-3">
                  <div className="space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[11px] font-semibold uppercase tracking-wider text-brand-purple">
                        {ins.category}
                      </span>
                      <span className={`text-[10px] px-2 py-0.5 rounded-full border uppercase font-semibold ${priorityBadge(ins.priority)}`}>
                        {ins.priority}
                      </span>
                    </div>
                    <h3 className="font-heading font-semibold text-sm text-text-primary">{ins.title}</h3>
                    <p className="text-xs text-text-secondary leading-relaxed">{ins.description}</p>
                  </div>
                  <div className="pt-3 border-t border-border-subtle/70 space-y-1.5 text-[11px]">
                    <div className="text-brand-cyan font-medium">Evidence: {ins.analytical_evidence}</div>
                    <div className="text-text-primary">
                      <strong>Action:</strong> {ins.suggested_action}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </section>
        </>
      )}

      {/* Recommendations Engine (always shown on Recommendations page, also previewed below Insights) */}
      <section className="space-y-3">
        <div className="flex items-center gap-2">
          <Lightbulb className="w-4 h-4 text-brand-cyan" />
          <h2 className="font-heading font-semibold text-base text-text-primary">
            AI Recommendation Engine ({recommendations.length})
          </h2>
        </div>
        <div className="space-y-3">
          {recommendations.map((rec) => (
            <div key={rec.id} className="glass-card rounded-2xl p-5 grid grid-cols-1 lg:grid-cols-12 gap-4 items-center">
              <div className="lg:col-span-5 space-y-1">
                <div className="flex items-center gap-2">
                  <span className={`text-[10px] px-2 py-0.5 rounded-full border uppercase font-semibold ${priorityBadge(rec.priority)}`}>
                    {rec.priority} priority
                  </span>
                  <span className="text-[11px] text-text-secondary">Evidence: {rec.evidence}</span>
                </div>
                <div className="text-sm font-semibold text-text-primary">{rec.problem}</div>
              </div>
              <div className="lg:col-span-5 text-xs text-text-primary leading-relaxed bg-bg-primary/60 p-3 rounded-xl border border-border-subtle">
                <strong className="text-brand-cyan block mb-0.5">Recommended Action</strong>
                {rec.recommendation}
              </div>
              <div className="lg:col-span-2 text-xs text-semantic-success font-medium flex items-center gap-1.5">
                <TrendingUp className="w-4 h-4 shrink-0" />
                <span>{rec.expected_impact}</span>
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
};
