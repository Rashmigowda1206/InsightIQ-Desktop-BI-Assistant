import React, { useEffect, useMemo, useState } from "react";
import {
  Activity,
  ArrowDownRight,
  ArrowUpRight,
  Database,
  DollarSign,
  Filter,
  Loader2,
  RotateCcw,
  ShoppingCart,
  Sparkles,
  TrendingUp,
  Upload,
  Users,
} from "lucide-react";
import { EChart } from "@/components/EChart";
import { api, formatCurrency, formatNumber } from "@/lib/api";
import { AnomalyItem, DatasetItem, InsightItem, NavPage, OverviewResponse } from "@/types";

interface OverviewPageProps {
  dataset: DatasetItem | null;
  currency: string;
  onLoadSample: () => Promise<void>;
  onNavigate: (page: NavPage) => void;
}

export const OverviewPage: React.FC<OverviewPageProps> = ({
  dataset,
  currency,
  onLoadSample,
  onNavigate,
}) => {
  const [data, setData] = useState<OverviewResponse | null>(null);
  const [insights, setInsights] = useState<InsightItem[]>([]);
  const [anomalies, setAnomalies] = useState<AnomalyItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [sampleLoading, setSampleLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [category, setCategory] = useState("All");
  const [region, setRegion] = useState("All");

  const fetchOverview = async (dsId: string) => {
    setLoading(true);
    setError(null);
    try {
      const [ov, ins] = await Promise.all([
        api.getOverview(dsId, { date_from: dateFrom || undefined, date_to: dateTo || undefined, category, region }),
        api.getInsights(dsId),
      ]);
      setData(ov);
      setInsights(ins.insights || []);
      setAnomalies(ins.anomalies || []);
    } catch (err: any) {
      setError(err?.message || "Failed to load dashboard overview.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    setDateFrom("");
    setDateTo("");
    setCategory("All");
    setRegion("All");
  }, [dataset?.id]);

  useEffect(() => {
    if (dataset?.id) {
      fetchOverview(dataset.id);
    } else {
      setData(null);
    }
  }, [dataset?.id, dateFrom, dateTo, category, region]);

  const kpiCards = useMemo(() => {
    if (!data) return [];
    const k = data.kpis;
    return [
      {
        title: "Total Revenue",
        value: formatCurrency(k.total_revenue.value, currency),
        change: k.total_revenue.change_pct,
        comp: k.total_revenue.comparison,
        sparkline: k.total_revenue.sparkline,
        color: "#8B5CF6",
        icon: DollarSign,
      },
      {
        title: "Total Profit",
        value: formatCurrency(k.total_profit.value, currency),
        change: k.total_profit.change_pct,
        comp: k.total_profit.comparison,
        sparkline: k.total_profit.sparkline,
        color: "#34D399",
        icon: TrendingUp,
      },
      {
        title: "Total Orders",
        value: formatNumber(k.total_orders.value),
        change: k.total_orders.change_pct,
        comp: k.total_orders.comparison,
        sparkline: k.total_orders.sparkline,
        color: "#6366F1",
        icon: ShoppingCart,
      },
      {
        title: "Active Customers",
        value: formatNumber(k.active_customers.value),
        change: k.active_customers.change_pct,
        comp: k.active_customers.comparison,
        sparkline: k.active_customers.sparkline,
        color: "#22D3EE",
        icon: Users,
      },
      {
        title: "Avg Order Value",
        value: formatCurrency(k.avg_order_value.value, currency),
        change: k.avg_order_value.change_pct,
        comp: k.avg_order_value.comparison,
        sparkline: k.avg_order_value.sparkline,
        color: "#A78BFA",
        icon: Activity,
      },
      {
        title: "Revenue Growth",
        value: `${k.revenue_growth.value >= 0 ? "+" : ""}${k.revenue_growth.value}%`,
        change: k.revenue_growth.change_pct,
        comp: k.revenue_growth.comparison,
        sparkline: k.revenue_growth.sparkline,
        color: "#38BDF8",
        icon: Sparkles,
      },
    ];
  }, [data, currency]);

  if (!dataset) {
    return (
      <div className="flex-1 flex items-center justify-center p-8">
        <div className="glass-card rounded-3xl p-8 max-w-xl w-full text-center space-y-5">
          <div className="w-14 h-14 mx-auto rounded-2xl bg-gradient-to-br from-[#8B5CF6] to-[#22D3EE] flex items-center justify-center shadow-glow">
            <Database className="w-7 h-7 text-white" />
          </div>
          <div>
            <h2 className="font-heading font-bold text-2xl text-text-primary">No Dataset Active Yet</h2>
            <p className="mt-2 text-sm text-text-secondary">
              Import a CSV, Excel, or Parquet file from your computer, or generate our 10,000-record retail analytics dataset to explore InsightIQ immediately.
            </p>
          </div>
          <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
            <button
              disabled={sampleLoading}
              onClick={async () => {
                setSampleLoading(true);
                try {
                  await onLoadSample();
                } finally {
                  setSampleLoading(false);
                }
              }}
              className="px-5 py-2.5 rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6366F1] text-white text-sm font-semibold flex items-center gap-2 shadow-glow disabled:opacity-50"
            >
              {sampleLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
              Load 10,000-Row Sample Data
            </button>
            <button
              onClick={() => onNavigate("data")}
              className="px-5 py-2.5 rounded-xl bg-bg-secondary border border-border-subtle text-text-primary text-sm font-semibold flex items-center gap-2 hover:border-brand-purple"
            >
              <Upload className="w-4 h-4" />
              Import Business File
            </button>
          </div>
        </div>
      </div>
    );
  }

  const revenueLineOption = data
    ? {
        backgroundColor: "transparent",
        tooltip: { trigger: "axis", backgroundColor: "#171A26", borderColor: "#292D3D", textStyle: { color: "#F8FAFC" } },
        legend: { data: ["Revenue", "Profit"], textStyle: { color: "#94A3B8", fontSize: 11 }, top: 0, right: 8 },
        grid: { left: 48, right: 18, top: 32, bottom: 28 },
        xAxis: {
          type: "category",
          data: data.charts.revenue_overview.map((d) => d.period),
          axisLine: { lineStyle: { color: "#292D3D" } },
          axisLabel: { color: "#94A3B8", fontSize: 10 },
        },
        yAxis: {
          type: "value",
          splitLine: { lineStyle: { color: "#292D3D", type: "dashed" } },
          axisLabel: { color: "#94A3B8", fontSize: 10 },
        },
        series: [
          {
            name: "Revenue",
            type: "line",
            smooth: true,
            symbol: "circle",
            symbolSize: 6,
            data: data.charts.revenue_overview.map((d) => d.revenue),
            lineStyle: { color: "#8B5CF6", width: 3 },
            itemStyle: { color: "#8B5CF6" },
            areaStyle: {
              color: {
                type: "linear",
                x: 0,
                y: 0,
                x2: 0,
                y2: 1,
                colorStops: [
                  { offset: 0, color: "rgba(139, 92, 246, 0.35)" },
                  { offset: 1, color: "rgba(139, 92, 246, 0.0)" },
                ],
              },
            },
          },
          {
            name: "Profit",
            type: "line",
            smooth: true,
            symbol: "none",
            data: data.charts.revenue_overview.map((d) => d.profit),
            lineStyle: { color: "#22D3EE", width: 2.2 },
            itemStyle: { color: "#22D3EE" },
          },
        ],
      }
    : {};

  const categoryDonutOption = data
    ? {
        backgroundColor: "transparent",
        tooltip: { trigger: "item", backgroundColor: "#171A26", borderColor: "#292D3D", textStyle: { color: "#F8FAFC" } },
        legend: { bottom: 0, textStyle: { color: "#94A3B8", fontSize: 10 } },
        color: ["#8B5CF6", "#6366F1", "#22D3EE", "#34D399", "#F59E0B", "#F87171"],
        series: [
          {
            name: "Category Revenue",
            type: "pie",
            radius: ["48%", "74%"],
            center: ["50%", "44%"],
            itemStyle: { borderRadius: 6, borderColor: "#171A26", borderWidth: 2 },
            label: { show: false },
            data: data.charts.category_breakdown.map((c) => ({ name: c.name, value: c.revenue })),
          },
        ],
      }
    : {};

  const regionalBarOption = data
    ? {
        backgroundColor: "transparent",
        tooltip: { trigger: "axis", backgroundColor: "#171A26", borderColor: "#292D3D", textStyle: { color: "#F8FAFC" } },
        grid: { left: 74, right: 20, top: 12, bottom: 22 },
        xAxis: {
          type: "value",
          splitLine: { lineStyle: { color: "#292D3D", type: "dashed" } },
          axisLabel: { color: "#94A3B8", fontSize: 10 },
        },
        yAxis: {
          type: "category",
          inverse: true,
          data: data.charts.regional_sales.map((r) => r.name),
          axisLine: { lineStyle: { color: "#292D3D" } },
          axisLabel: { color: "#F8FAFC", fontSize: 11 },
        },
        series: [
          {
            name: "Revenue",
            type: "bar",
            barWidth: 16,
            data: data.charts.regional_sales.map((r) => ({
              value: r.revenue,
              itemStyle: {
                borderRadius: [0, 6, 6, 0],
                color: r.name === region ? "#22D3EE" : "#6366F1",
              },
            })),
          },
        ],
      }
    : {};

  const ordersAreaOption = data
    ? {
        backgroundColor: "transparent",
        tooltip: { trigger: "axis", backgroundColor: "#171A26", borderColor: "#292D3D", textStyle: { color: "#F8FAFC" } },
        grid: { left: 42, right: 16, top: 16, bottom: 26 },
        xAxis: {
          type: "category",
          data: data.charts.monthly_orders.map((m) => m.period),
          axisLine: { lineStyle: { color: "#292D3D" } },
          axisLabel: { color: "#94A3B8", fontSize: 10 },
        },
        yAxis: {
          type: "value",
          splitLine: { lineStyle: { color: "#292D3D", type: "dashed" } },
          axisLabel: { color: "#94A3B8", fontSize: 10 },
        },
        series: [
          {
            name: "Orders",
            type: "line",
            smooth: true,
            data: data.charts.monthly_orders.map((m) => m.orders),
            lineStyle: { color: "#22D3EE", width: 2.5 },
            itemStyle: { color: "#22D3EE" },
            areaStyle: {
              color: {
                type: "linear",
                x: 0,
                y: 0,
                x2: 0,
                y2: 1,
                colorStops: [
                  { offset: 0, color: "rgba(34, 211, 238, 0.30)" },
                  { offset: 1, color: "rgba(34, 211, 238, 0.0)" },
                ],
              },
            },
          },
        ],
      }
    : {};

  return (
    <div className="p-6 space-y-5">
      {/* Interactive Filter Strip */}
      <div className="glass-card rounded-2xl p-3.5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="flex items-center gap-1.5 text-xs font-medium text-text-secondary pr-1">
            <Filter className="w-3.5 h-3.5 text-brand-purple" />
            <span>Interactive Filters:</span>
          </div>

          {data?.filter_options?.min_date && (
            <>
              <input
                type="date"
                value={dateFrom}
                min={data.filter_options.min_date || undefined}
                max={data.filter_options.max_date || undefined}
                onChange={(e) => setDateFrom(e.target.value)}
                className="px-2.5 py-1.5 rounded-xl bg-bg-primary border border-border-subtle text-xs text-text-primary focus:outline-none focus:border-brand-purple"
              />
              <span className="text-xs text-text-secondary">to</span>
              <input
                type="date"
                value={dateTo}
                min={data.filter_options.min_date || undefined}
                max={data.filter_options.max_date || undefined}
                onChange={(e) => setDateTo(e.target.value)}
                className="px-2.5 py-1.5 rounded-xl bg-bg-primary border border-border-subtle text-xs text-text-primary focus:outline-none focus:border-brand-purple"
              />
            </>
          )}

          {data && data.filter_options.categories.length > 0 && (
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="px-3 py-1.5 rounded-xl bg-bg-primary border border-border-subtle text-xs text-text-primary focus:outline-none focus:border-brand-purple"
            >
              <option value="All">All Categories</option>
              {data.filter_options.categories.map((c) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>
          )}

          {data && data.filter_options.regions.length > 0 && (
            <select
              value={region}
              onChange={(e) => setRegion(e.target.value)}
              className="px-3 py-1.5 rounded-xl bg-bg-primary border border-border-subtle text-xs text-text-primary focus:outline-none focus:border-brand-purple"
            >
              <option value="All">All Regions</option>
              {data.filter_options.regions.map((r) => (
                <option key={r} value={r}>{r}</option>
              ))}
            </select>
          )}
        </div>

        <div className="flex items-center gap-2">
          {(dateFrom || dateTo || category !== "All" || region !== "All") && (
            <button
              onClick={() => {
                setDateFrom("");
                setDateTo("");
                setCategory("All");
                setRegion("All");
              }}
              className="px-3 py-1.5 rounded-xl bg-bg-secondary text-xs text-brand-cyan hover:bg-bg-secondary/80 flex items-center gap-1.5"
            >
              <RotateCcw className="w-3.5 h-3.5" />
              Reset Filters
            </button>
          )}
          <span className="text-[11px] text-text-secondary">
            Tip: Click any Category or Region chart item to cross-filter
          </span>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-xl bg-semantic-danger/10 border border-semantic-danger/30 text-xs text-semantic-danger">
          {error}
        </div>
      )}

      {loading && !data ? (
        <div className="flex items-center justify-center py-20 text-text-secondary gap-2 text-sm">
          <Loader2 className="w-5 h-5 animate-spin text-brand-purple" />
          Computing DuckDB aggregations...
        </div>
      ) : data ? (
        <>
          {/* 6 KPI Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
            {kpiCards.map((card) => {
              const Icon = card.icon;
              const positive = card.change >= 0;
              return (
                <div key={card.title} className="glass-card rounded-2xl p-4 flex flex-col justify-between gap-3">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-medium text-text-secondary">{card.title}</span>
                    <div className="w-7 h-7 rounded-lg bg-bg-secondary flex items-center justify-center">
                      <Icon className="w-3.5 h-3.5" style={{ color: card.color }} />
                    </div>
                  </div>
                  <div>
                    <div className="font-heading font-bold text-xl text-text-primary tracking-tight">
                      {card.value}
                    </div>
                    <div className="mt-1 flex items-center gap-1.5 text-[11px]">
                      <span
                        className={`inline-flex items-center gap-0.5 font-semibold ${
                          positive ? "text-semantic-success" : "text-semantic-danger"
                        }`}
                      >
                        {positive ? <ArrowUpRight className="w-3 h-3" /> : <ArrowDownRight className="w-3 h-3" />}
                        {positive ? "+" : ""}
                        {card.change}%
                      </span>
                      <span className="text-text-secondary truncate">{card.comp}</span>
                    </div>
                  </div>
                  {card.sparkline.length >= 2 && (
                    <EChart
                      height={36}
                      option={{
                        grid: { left: 0, right: 0, top: 2, bottom: 2 },
                        xAxis: { type: "category", show: false, data: card.sparkline.map((_, i) => i) },
                        yAxis: { type: "value", show: false },
                        series: [
                          {
                            type: "line",
                            smooth: true,
                            showSymbol: false,
                            data: card.sparkline,
                            lineStyle: { color: card.color, width: 2 },
                          },
                        ],
                      }}
                    />
                  )}
                </div>
              );
            })}
          </div>

          {/* Primary Charts Row */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
            <div className="lg:col-span-8 glass-card rounded-2xl p-5">
              <div className="flex items-center justify-between mb-3">
                <div>
                  <h3 className="font-heading font-semibold text-sm text-text-primary">Revenue & Profit Overview</h3>
                  <p className="text-xs text-text-secondary">Monthly trajectory across {data.health_indicators.total_records_in_view.toLocaleString()} records</p>
                </div>
              </div>
              <EChart option={revenueLineOption} height={275} />
            </div>

            <div className="lg:col-span-4 glass-card rounded-2xl p-5">
              <div className="flex items-center justify-between mb-3">
                <div>
                  <h3 className="font-heading font-semibold text-sm text-text-primary">Revenue by Category</h3>
                  <p className="text-xs text-text-secondary">Click slice to filter dashboard</p>
                </div>
              </div>
              <EChart
                option={categoryDonutOption}
                height={275}
                onItemClick={(p) => setCategory((prev) => (prev === p.name ? "All" : p.name))}
              />
            </div>
          </div>

          {/* Secondary Charts Row */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
            <div className="lg:col-span-6 glass-card rounded-2xl p-5">
              <div className="flex items-center justify-between mb-2">
                <div>
                  <h3 className="font-heading font-semibold text-sm text-text-primary">Regional Sales Performance</h3>
                  <p className="text-xs text-text-secondary">Click any region bar to filter</p>
                </div>
              </div>
              <EChart
                option={regionalBarOption}
                height={240}
                onItemClick={(p) => setRegion((prev) => (prev === p.name ? "All" : p.name))}
              />
            </div>

            <div className="lg:col-span-6 glass-card rounded-2xl p-5">
              <div className="flex items-center justify-between mb-2">
                <div>
                  <h3 className="font-heading font-semibold text-sm text-text-primary">Monthly Orders Trend</h3>
                  <p className="text-xs text-text-secondary">Order volume across active timeline</p>
                </div>
              </div>
              <EChart option={ordersAreaOption} height={240} />
            </div>
          </div>

          {/* Top Products, Health Indicators, and AI Insights */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
            <div className="lg:col-span-5 glass-card rounded-2xl p-5">
              <div className="flex items-center justify-between mb-3">
                <h3 className="font-heading font-semibold text-sm text-text-primary">Top Performing Products</h3>
                <button onClick={() => onNavigate("products")} className="text-xs text-brand-cyan hover:underline">
                  Full Analysis
                </button>
              </div>
              <div className="space-y-3">
                {data.top_products.slice(0, 6).map((prod, idx) => {
                  const maxRev = data.top_products[0]?.revenue || 1;
                  const widthPct = Math.max(8, Math.round((prod.revenue / maxRev) * 100));
                  return (
                    <div key={prod.name} className="space-y-1">
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-medium text-text-primary truncate max-w-[60%]">
                          {idx + 1}. {prod.name}
                        </span>
                        <span className="text-text-secondary">
                          <strong className="text-text-primary">{formatCurrency(prod.revenue, currency)}</strong> • {prod.margin_pct}% margin
                        </span>
                      </div>
                      <div className="h-1.5 rounded-full bg-bg-primary overflow-hidden">
                        <div
                          className="h-full rounded-full bg-gradient-to-r from-[#8B5CF6] to-[#22D3EE]"
                          style={{ width: `${widthPct}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            <div className="lg:col-span-4 glass-card rounded-2xl p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="font-heading font-semibold text-sm text-text-primary">AI Business Insights</h3>
                <button onClick={() => onNavigate("insights")} className="text-xs text-brand-cyan hover:underline">
                  Explore
                </button>
              </div>
              <div className="space-y-2.5">
                {insights.slice(0, 3).map((ins) => (
                  <div key={ins.id} className="p-3 rounded-xl bg-bg-primary/60 border border-border-subtle/70">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[10px] uppercase tracking-wider font-semibold text-brand-purple">
                        {ins.category}
                      </span>
                      <span className="text-[11px] font-semibold text-brand-cyan">{ins.supporting_metric}</span>
                    </div>
                    <div className="text-xs font-semibold text-text-primary mt-1">{ins.title}</div>
                    <p className="text-[11px] text-text-secondary mt-0.5 line-clamp-2">{ins.description}</p>
                  </div>
                ))}
                {anomalies.length > 0 && (
                  <div className="p-2.5 rounded-xl bg-semantic-warning/10 border border-semantic-warning/30 text-xs text-semantic-warning">
                    <strong>Anomaly Alert:</strong> {anomalies[0].message}
                  </div>
                )}
              </div>
            </div>

            <div className="lg:col-span-3 glass-card rounded-2xl p-5 flex flex-col justify-between space-y-3">
              <h3 className="font-heading font-semibold text-sm text-text-primary">Business Health</h3>
              <div className="space-y-3">
                {[
                  { label: "Gross Profit Margin", value: `${data.health_indicators.profit_margin_pct}%`, pct: Math.min(100, Math.max(0, data.health_indicators.profit_margin_pct)), color: "bg-semantic-success" },
                  { label: "Repeat Customer Rate", value: `${data.health_indicators.repeat_customer_rate_pct}%`, pct: Math.min(100, data.health_indicators.repeat_customer_rate_pct), color: "bg-brand-cyan" },
                  { label: "Dataset Quality Score", value: `${data.health_indicators.data_quality_score}%`, pct: data.health_indicators.data_quality_score, color: "bg-brand-purple" },
                ].map((ind) => (
                  <div key={ind.label} className="space-y-1">
                    <div className="flex items-center justify-between text-xs">
                      <span className="text-text-secondary">{ind.label}</span>
                      <span className="font-semibold text-text-primary">{ind.value}</span>
                    </div>
                    <div className="h-2 rounded-full bg-bg-primary overflow-hidden">
                      <div className={`h-full rounded-full ${ind.color}`} style={{ width: `${ind.pct}%` }} />
                    </div>
                  </div>
                ))}
              </div>
              <div className="p-3 rounded-xl bg-bg-secondary/60 border border-border-subtle/70 text-xs flex items-center justify-between">
                <span className="text-text-secondary">Avg Units / Order</span>
                <span className="font-bold text-text-primary">{data.health_indicators.avg_units_per_order}</span>
              </div>
            </div>
          </div>

          {/* Recent Transactions Table */}
          <div className="glass-card rounded-2xl p-5">
            <div className="flex items-center justify-between mb-3">
              <h3 className="font-heading font-semibold text-sm text-text-primary">Recent Transactions</h3>
              <button onClick={() => onNavigate("data")} className="text-xs text-brand-cyan hover:underline">
                Inspect Full Dataset
              </button>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-border-subtle text-text-secondary">
                    {data.recent_transactions.columns.slice(0, 9).map((col) => (
                      <th key={col} className="py-2 px-3 font-semibold whitespace-nowrap">{col}</th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-border-subtle/50">
                  {data.recent_transactions.rows.map((row, idx) => (
                    <tr key={idx} className="hover:bg-bg-secondary/40 transition-colors">
                      {data.recent_transactions.columns.slice(0, 9).map((col) => (
                        <td key={col} className="py-2 px-3 text-text-primary whitespace-nowrap">
                          {row[col] === null || row[col] === undefined ? "—" : String(row[col])}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      ) : null}
    </div>
  );
};
