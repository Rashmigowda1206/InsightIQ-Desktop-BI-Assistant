import React, { useEffect, useState } from "react";
import { AlertTriangle, Info, LineChart, Loader2, Play, Sparkles } from "lucide-react";
import { EChart } from "@/components/EChart";
import { api, formatCurrency, formatNumber } from "@/lib/api";
import { DatasetItem, ForecastResponse } from "@/types";

interface ForecastingPageProps {
  dataset: DatasetItem | null;
  currency: string;
}

export const ForecastingPage: React.FC<ForecastingPageProps> = ({ dataset, currency }) => {
  const [target, setTarget] = useState<"revenue" | "profit" | "quantity" | "orders" | "customers">("revenue");
  const [horizon, setHorizon] = useState<7 | 30 | 90>(30);
  const [modelType, setModelType] = useState<"auto" | "linear" | "ridge_trend" | "random_forest">("auto");
  const [result, setResult] = useState<ForecastResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const executeForecast = async () => {
    if (!dataset?.id) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.runForecast({
        dataset_id: dataset.id,
        target,
        horizon_days: horizon,
        model_type: modelType,
      });
      setResult(res);
    } catch (err: any) {
      setError(err?.message || "Forecast computation failed.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (dataset?.id) {
      executeForecast();
    } else {
      setResult(null);
    }
  }, [dataset?.id, target, horizon, modelType]);

  if (!dataset) {
    return (
      <div className="p-8 text-center text-sm text-text-secondary">
        Select or load a dataset to run ML forecasting.
      </div>
    );
  }

  const isCurrencyTarget = target === "revenue" || target === "profit";
  const formatVal = (v: number) => (isCurrencyTarget ? formatCurrency(v, currency) : formatNumber(v));

  const chartOption =
    result && result.sufficient_data && result.historical && result.forecast
      ? (() => {
          const hist = result.historical;
          const fc = result.forecast;
          const allDates = [...hist.map((h) => h.date), ...fc.map((f) => f.date)];
          const actualSeries = [...hist.map((h) => h.actual), ...fc.map(() => null)];
          const fittedSeries = [...hist.map((h) => h.predicted), ...fc.map(() => null)];
          const forecastSeries = [...hist.map((_, i) => (i === hist.length - 1 ? hist[i].actual : null)), ...fc.map((f) => f.predicted)];
          const upperSeries = [...hist.map(() => null), ...fc.map((f) => f.upper_bound)];
          const lowerSeries = [...hist.map(() => null), ...fc.map((f) => f.lower_bound)];

          return {
            backgroundColor: "transparent",
            tooltip: { trigger: "axis", backgroundColor: "#171A26", borderColor: "#292D3D", textStyle: { color: "#F8FAFC" } },
            legend: {
              data: ["Actual", "Model Fit", "Forecast", "95% Upper", "95% Lower"],
              textStyle: { color: "#94A3B8", fontSize: 10 },
              top: 0,
            },
            grid: { left: 58, right: 20, top: 34, bottom: 28 },
            xAxis: { type: "category", data: allDates, axisLabel: { color: "#94A3B8", fontSize: 10 } },
            yAxis: { type: "value", splitLine: { lineStyle: { color: "#292D3D", type: "dashed" } }, axisLabel: { color: "#94A3B8", fontSize: 10 } },
            series: [
              { name: "Actual", type: "line", showSymbol: false, data: actualSeries, lineStyle: { color: "#6366F1", width: 2 } },
              { name: "Model Fit", type: "line", showSymbol: false, data: fittedSeries, lineStyle: { color: "#94A3B8", width: 1.5, type: "dotted" } },
              { name: "Forecast", type: "line", showSymbol: false, data: forecastSeries, lineStyle: { color: "#22D3EE", width: 3 } },
              { name: "95% Upper", type: "line", showSymbol: false, data: upperSeries, lineStyle: { color: "rgba(34,211,238,0.45)", width: 1, type: "dashed" } },
              { name: "95% Lower", type: "line", showSymbol: false, data: lowerSeries, lineStyle: { color: "rgba(139,92,246,0.45)", width: 1, type: "dashed" } },
            ],
          };
        })()
      : {};

  return (
    <div className="p-6 space-y-5">
      {/* Controls */}
      <div className="glass-card rounded-2xl p-4 flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-3">
          <div>
            <label className="block text-[11px] text-text-secondary mb-1">Prediction Target</label>
            <select
              value={target}
              onChange={(e) => setTarget(e.target.value as any)}
              className="px-3 py-1.5 rounded-xl bg-bg-primary border border-border-subtle text-xs text-text-primary focus:outline-none focus:border-brand-purple"
            >
              <option value="revenue">Revenue</option>
              <option value="profit">Profit</option>
              <option value="orders">Order Volume</option>
              <option value="quantity">Product Demand (Units)</option>
              <option value="customers">Active Customers</option>
            </select>
          </div>

          <div>
            <label className="block text-[11px] text-text-secondary mb-1">Forecast Horizon</label>
            <div className="flex items-center gap-1 bg-bg-primary p-1 rounded-xl border border-border-subtle">
              {([7, 30, 90] as const).map((d) => (
                <button
                  key={d}
                  onClick={() => setHorizon(d)}
                  className={`px-3 py-1 rounded-lg text-xs font-medium transition-colors ${
                    horizon === d ? "bg-brand-purple text-white" : "text-text-secondary hover:text-white"
                  }`}
                >
                  {d} Days
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="block text-[11px] text-text-secondary mb-1">ML Algorithm</label>
            <select
              value={modelType}
              onChange={(e) => setModelType(e.target.value as any)}
              className="px-3 py-1.5 rounded-xl bg-bg-primary border border-border-subtle text-xs text-text-primary focus:outline-none focus:border-brand-purple"
            >
              <option value="auto">Auto-Select Best (RMSE)</option>
              <option value="linear">Linear Regression</option>
              <option value="ridge_trend">Ridge Seasonal Trend</option>
              <option value="random_forest">Random Forest Regressor</option>
            </select>
          </div>
        </div>

        <button
          disabled={loading}
          onClick={executeForecast}
          className="px-4 py-2 rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6366F1] text-white text-xs font-semibold flex items-center gap-2 shadow-glow disabled:opacity-50"
        >
          {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Play className="w-3.5 h-3.5" />}
          Recompute Forecast
        </button>
      </div>

      {error && (
        <div className="p-3 rounded-xl bg-semantic-danger/10 border border-semantic-danger/30 text-xs text-semantic-danger">
          {error}
        </div>
      )}

      {loading && !result ? (
        <div className="flex items-center justify-center py-20 text-text-secondary gap-2 text-sm">
          <Loader2 className="w-5 h-5 animate-spin text-brand-purple" />
          Training Scikit-learn models on historical series...
        </div>
      ) : result && !result.sufficient_data ? (
        <div className="glass-card rounded-2xl p-6 flex items-start gap-3 border border-semantic-warning/40">
          <AlertTriangle className="w-5 h-5 text-semantic-warning shrink-0 mt-0.5" />
          <div>
            <h3 className="font-heading font-semibold text-sm text-text-primary">Insufficient Data for Reliable Forecast</h3>
            <p className="text-xs text-text-secondary mt-1">{result.reason}</p>
          </div>
        </div>
      ) : result && result.summary ? (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="glass-card rounded-2xl p-4">
              <div className="text-xs text-text-secondary">Projected {horizon}-Day Total</div>
              <div className="font-heading font-bold text-2xl text-text-primary mt-1">
                {formatVal(result.summary.projected_total)}
              </div>
              <div className="text-[11px] text-brand-cyan mt-1">
                {result.summary.projected_change_pct >= 0 ? "+" : ""}
                {result.summary.projected_change_pct}% vs recent daily pace
              </div>
            </div>
            <div className="glass-card rounded-2xl p-4">
              <div className="text-xs text-text-secondary">Projected Daily Avg</div>
              <div className="font-heading font-bold text-2xl text-text-primary mt-1">
                {formatVal(result.summary.projected_daily_avg)}
              </div>
              <div className="text-[11px] text-text-secondary mt-1">
                Recent avg: {formatVal(result.summary.recent_daily_avg)}
              </div>
            </div>
            <div className="glass-card rounded-2xl p-4">
              <div className="text-xs text-text-secondary">Winning Algorithm</div>
              <div className="font-heading font-bold text-xl text-brand-purple mt-1 uppercase">
                {result.selected_model?.replace("_", " ")}
              </div>
              <div className="text-[11px] text-text-secondary mt-1">
                Trained on {result.observations_days} daily periods
              </div>
            </div>
            <div className="glass-card rounded-2xl p-4">
              <div className="text-xs text-text-secondary">Backtest Accuracy (MAPE / RMSE)</div>
              <div className="font-heading font-bold text-xl text-semantic-success mt-1">
                {result.model_metrics?.mape_pct}% MAPE
              </div>
              <div className="text-[11px] text-text-secondary mt-1">
                RMSE: {result.model_metrics?.rmse.toLocaleString()} • R²: {result.model_metrics?.r2}
              </div>
            </div>
          </div>

          {/* Forecast Chart */}
          <div className="glass-card rounded-2xl p-5 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="font-heading font-semibold text-sm text-text-primary flex items-center gap-2">
                  <LineChart className="w-4 h-4 text-brand-cyan" />
                  Actual vs Predicted & {horizon}-Day Horizon
                </h3>
                <p className="text-xs text-text-secondary">{result.summary.confidence_level}</p>
              </div>
            </div>
            <EChart option={chartOption} height={330} />
            <div className="p-3 rounded-xl bg-bg-primary/70 border border-border-subtle flex items-start gap-2 text-xs text-text-secondary">
              <Info className="w-4 h-4 text-brand-cyan shrink-0 mt-0.5" />
              <span>{result.summary.uncertainty_note}</span>
            </div>
          </div>

          {/* Model Comparison & Forecast Values Table */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
            <div className="lg:col-span-5 glass-card rounded-2xl p-5">
              <h3 className="font-heading font-semibold text-sm text-text-primary mb-3 flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-brand-purple" />
                Holdout Model Benchmarks
              </h3>
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-border-subtle text-text-secondary">
                    <th className="py-2">Model</th>
                    <th className="py-2">RMSE</th>
                    <th className="py-2">MAE</th>
                    <th className="py-2">MAPE %</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border-subtle/50">
                  {result.model_comparison?.map((m) => (
                    <tr key={m.model} className={m.model === result.selected_model ? "text-brand-cyan font-semibold" : "text-text-primary"}>
                      <td className="py-2">{m.model}</td>
                      <td className="py-2">{m.rmse.toLocaleString()}</td>
                      <td className="py-2">{m.mae.toLocaleString()}</td>
                      <td className="py-2">{m.mape_pct}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="lg:col-span-7 glass-card rounded-2xl p-5">
              <h3 className="font-heading font-semibold text-sm text-text-primary mb-3">
                Daily Forecast Schedule (With 95% Interval)
              </h3>
              <div className="max-h-64 overflow-y-auto">
                <table className="w-full text-left text-xs">
                  <thead className="sticky top-0 bg-bg-card text-text-secondary border-b border-border-subtle">
                    <tr>
                      <th className="py-2 px-2">Date</th>
                      <th className="py-2 px-2">Predicted</th>
                      <th className="py-2 px-2">Lower 95%</th>
                      <th className="py-2 px-2">Upper 95%</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border-subtle/50">
                    {result.forecast?.map((f) => (
                      <tr key={f.date}>
                        <td className="py-1.5 px-2 text-text-primary">{f.date}</td>
                        <td className="py-1.5 px-2 font-semibold text-brand-cyan">{formatVal(f.predicted)}</td>
                        <td className="py-1.5 px-2 text-text-secondary">{formatVal(f.lower_bound)}</td>
                        <td className="py-1.5 px-2 text-text-secondary">{formatVal(f.upper_bound)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </>
      ) : null}
    </div>
  );
};
