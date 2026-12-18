import React, { useEffect, useState } from "react";
import { Activity, DollarSign, Loader2, Package, TrendingUp, Users } from "lucide-react";
import { EChart } from "@/components/EChart";
import { api, formatCurrency, formatNumber } from "@/lib/api";
import { DatasetItem } from "@/types";

export type StudioTab = "sales" | "customers" | "products" | "profit";

interface StudioPageProps {
  dataset: DatasetItem | null;
  currency: string;
  initialTab?: StudioTab;
  hideTabBar?: boolean;
}

export const StudioPage: React.FC<StudioPageProps> = ({
  dataset,
  currency,
  initialTab = "sales",
  hideTabBar = false,
}) => {
  const [tab, setTab] = useState<StudioTab>(initialTab);
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setTab(initialTab);
  }, [initialTab]);

  useEffect(() => {
    if (!dataset?.id) {
      setData(null);
      return;
    }
    setLoading(true);
    setError(null);
    api
      .getStudio(dataset.id, tab)
      .then((res) => setData(res))
      .catch((err) => setError(err?.message || "Failed to load studio analytics."))
      .finally(() => setLoading(false));
  }, [dataset?.id, tab]);

  if (!dataset) {
    return (
      <div className="p-8 text-center text-sm text-text-secondary">
        Load or select a dataset to unlock Analytics Studio.
      </div>
    );
  }

  return (
    <div className="p-6 space-y-5">
      {!hideTabBar && (
        <div className="flex flex-wrap items-center gap-2">
          {[
            { id: "sales", label: "Sales Analytics", icon: TrendingUp },
            { id: "customers", label: "Customer Analytics", icon: Users },
            { id: "products", label: "Product Analytics", icon: Package },
            { id: "profit", label: "Profit Analytics", icon: DollarSign },
          ].map((item) => {
            const Icon = item.icon;
            const active = tab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setTab(item.id as StudioTab)}
                className={`px-4 py-2 rounded-xl text-xs font-semibold flex items-center gap-2 border transition-all ${
                  active
                    ? "bg-gradient-to-r from-[#8B5CF6]/25 to-[#6366F1]/15 border-brand-purple text-white shadow-sm"
                    : "bg-bg-card border-border-subtle text-text-secondary hover:text-text-primary"
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                {item.label}
              </button>
            );
          })}
        </div>
      )}

      {error && (
        <div className="p-3 rounded-xl bg-semantic-danger/10 border border-semantic-danger/30 text-xs text-semantic-danger">
          {error}
        </div>
      )}

      {loading || !data ? (
        <div className="flex items-center justify-center py-20 text-text-secondary gap-2 text-sm">
          <Loader2 className="w-5 h-5 animate-spin text-brand-purple" />
          Running {tab} diagnostics...
        </div>
      ) : tab === "sales" ? (
        <div className="space-y-5">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
            <div className="lg:col-span-7 glass-card rounded-2xl p-5">
              <h3 className="font-heading font-semibold text-sm text-text-primary mb-2">
                Daily Revenue Velocity (Latest 90 Days)
              </h3>
              <EChart
                height={270}
                option={{
                  backgroundColor: "transparent",
                  tooltip: { trigger: "axis", backgroundColor: "#171A26", borderColor: "#292D3D", textStyle: { color: "#F8FAFC" } },
                  grid: { left: 52, right: 16, top: 18, bottom: 28 },
                  xAxis: { type: "category", data: (data.daily_sales || []).map((d: any) => d.date), axisLabel: { color: "#94A3B8", fontSize: 10 } },
                  yAxis: { type: "value", splitLine: { lineStyle: { color: "#292D3D", type: "dashed" } }, axisLabel: { color: "#94A3B8", fontSize: 10 } },
                  series: [
                    {
                      name: "Daily Revenue",
                      type: "line",
                      smooth: true,
                      showSymbol: false,
                      data: (data.daily_sales || []).map((d: any) => d.revenue),
                      lineStyle: { color: "#22D3EE", width: 2.5 },
                      areaStyle: { color: "rgba(34, 211, 238, 0.2)" },
                    },
                  ],
                }}
              />
            </div>

            <div className="lg:col-span-5 glass-card rounded-2xl p-5">
              <h3 className="font-heading font-semibold text-sm text-text-primary mb-2">
                Monthly Sales & Growth (%)
              </h3>
              <EChart
                height={270}
                option={{
                  backgroundColor: "transparent",
                  tooltip: { trigger: "axis", backgroundColor: "#171A26", borderColor: "#292D3D", textStyle: { color: "#F8FAFC" } },
                  grid: { left: 48, right: 44, top: 24, bottom: 28 },
                  xAxis: { type: "category", data: (data.monthly_growth || []).map((m: any) => m.period), axisLabel: { color: "#94A3B8", fontSize: 10 } },
                  yAxis: [
                    { type: "value", splitLine: { lineStyle: { color: "#292D3D", type: "dashed" } }, axisLabel: { color: "#94A3B8", fontSize: 10 } },
                    { type: "value", splitLine: { show: false }, axisLabel: { color: "#34D399", fontSize: 10, formatter: "{value}%" } },
                  ],
                  series: [
                    { name: "Revenue", type: "bar", data: (data.monthly_growth || []).map((m: any) => m.revenue), itemStyle: { color: "#6366F1", borderRadius: [4, 4, 0, 0] } },
                    { name: "MoM Growth %", type: "line", yAxisIndex: 1, smooth: true, data: (data.monthly_growth || []).map((m: any) => m.growth_pct), lineStyle: { color: "#34D399", width: 2 }, itemStyle: { color: "#34D399" } },
                  ],
                }}
              />
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="glass-card rounded-2xl p-5">
              <h3 className="font-heading font-semibold text-sm text-text-primary mb-2">Day-of-Week Revenue Performance</h3>
              <EChart
                height={240}
                option={{
                  backgroundColor: "transparent",
                  tooltip: { trigger: "axis", backgroundColor: "#171A26", borderColor: "#292D3D", textStyle: { color: "#F8FAFC" } },
                  grid: { left: 52, right: 16, top: 18, bottom: 26 },
                  xAxis: { type: "category", data: (data.weekday_performance || []).map((w: any) => w.day), axisLabel: { color: "#F8FAFC", fontSize: 11 } },
                  yAxis: { type: "value", splitLine: { lineStyle: { color: "#292D3D", type: "dashed" } }, axisLabel: { color: "#94A3B8", fontSize: 10 } },
                  series: [
                    {
                      type: "bar",
                      barWidth: 28,
                      data: (data.weekday_performance || []).map((w: any) => ({
                        value: w.revenue,
                        itemStyle: { color: w.day === "Sat" || w.day === "Sun" ? "#8B5CF6" : "#6366F1", borderRadius: [6, 6, 0, 0] },
                      })),
                    },
                  ],
                }}
              />
            </div>

            <div className="glass-card rounded-2xl p-5">
              <h3 className="font-heading font-semibold text-sm text-text-primary mb-2">Payment Method Share</h3>
              <EChart
                height={240}
                option={{
                  backgroundColor: "transparent",
                  tooltip: { trigger: "item", backgroundColor: "#171A26", borderColor: "#292D3D", textStyle: { color: "#F8FAFC" } },
                  legend: { bottom: 0, textStyle: { color: "#94A3B8", fontSize: 10 } },
                  color: ["#8B5CF6", "#22D3EE", "#34D399", "#6366F1", "#F59E0B"],
                  series: [
                    {
                      type: "pie",
                      radius: ["45%", "72%"],
                      center: ["50%", "44%"],
                      label: { show: false },
                      data: (data.payment_mix || []).map((p: any) => ({ name: p.name, value: p.revenue })),
                    },
                  ],
                }}
              />
            </div>
          </div>
        </div>
      ) : tab === "customers" ? (
        !data.supported ? (
          <div className="glass-card rounded-2xl p-8 text-center text-sm text-text-secondary">{data.message}</div>
        ) : (
          <div className="space-y-5">
            <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
              {[
                { label: "Total Customers", value: formatNumber(data.summary.total_customers) },
                { label: "Returning Buyers", value: formatNumber(data.summary.returning_customers) },
                { label: "Retention Rate", value: `${data.summary.retention_rate_pct}%` },
                { label: "Avg Customer LTV", value: formatCurrency(data.summary.avg_customer_ltv, currency) },
                { label: "Avg Orders / Customer", value: data.summary.avg_orders_per_customer },
              ].map((k) => (
                <div key={k.label} className="glass-card rounded-2xl p-4">
                  <div className="text-xs text-text-secondary">{k.label}</div>
                  <div className="font-heading font-bold text-xl text-text-primary mt-1">{k.value}</div>
                </div>
              ))}
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
              <div className="lg:col-span-7 glass-card rounded-2xl p-5">
                <h3 className="font-heading font-semibold text-sm text-text-primary mb-2">New vs Returning Customers</h3>
                <EChart
                  height={265}
                  option={{
                    backgroundColor: "transparent",
                    tooltip: { trigger: "axis", backgroundColor: "#171A26", borderColor: "#292D3D", textStyle: { color: "#F8FAFC" } },
                    legend: { data: ["New", "Returning"], textStyle: { color: "#94A3B8", fontSize: 10 }, top: 0 },
                    grid: { left: 45, right: 16, top: 30, bottom: 26 },
                    xAxis: { type: "category", data: (data.new_vs_returning || []).map((r: any) => r.period), axisLabel: { color: "#94A3B8", fontSize: 10 } },
                    yAxis: { type: "value", splitLine: { lineStyle: { color: "#292D3D", type: "dashed" } }, axisLabel: { color: "#94A3B8", fontSize: 10 } },
                    series: [
                      { name: "New", type: "bar", stack: "cust", data: (data.new_vs_returning || []).map((r: any) => r.new), itemStyle: { color: "#22D3EE" } },
                      { name: "Returning", type: "bar", stack: "cust", data: (data.new_vs_returning || []).map((r: any) => r.returning), itemStyle: { color: "#8B5CF6" } },
                    ],
                  }}
                />
              </div>

              <div className="lg:col-span-5 glass-card rounded-2xl p-5">
                <h3 className="font-heading font-semibold text-sm text-text-primary mb-3">Customer Segmentation</h3>
                <div className="space-y-2.5">
                  {(data.segments || []).map((s: any) => (
                    <div key={s.segment} className="p-3 rounded-xl bg-bg-primary/70 border border-border-subtle flex items-center justify-between text-xs">
                      <div>
                        <div className="font-semibold text-text-primary">{s.segment}</div>
                        <div className="text-text-secondary">{s.customers.toLocaleString()} accounts • avg {formatCurrency(s.avg_spend, currency)}</div>
                      </div>
                      <div className="font-bold text-brand-cyan">{formatCurrency(s.revenue, currency)}</div>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            <div className="glass-card rounded-2xl p-5">
              <h3 className="font-heading font-semibold text-sm text-text-primary mb-3">Top Accounts by Lifetime Spend</h3>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-border-subtle text-text-secondary">
                      <th className="py-2 px-3">Customer ID</th>
                      <th className="py-2 px-3">Orders</th>
                      <th className="py-2 px-3">Total Revenue</th>
                      <th className="py-2 px-3">Total Profit</th>
                      <th className="py-2 px-3">Avg Order Value</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border-subtle/50">
                    {(data.top_customers || []).map((c: any) => (
                      <tr key={c.customer_id} className="hover:bg-bg-secondary/30">
                        <td className="py-2 px-3 font-medium text-text-primary">{c.customer_id}</td>
                        <td className="py-2 px-3 text-text-secondary">{c.orders}</td>
                        <td className="py-2 px-3 text-text-primary font-semibold">{formatCurrency(c.revenue, currency)}</td>
                        <td className="py-2 px-3 text-semantic-success">{formatCurrency(c.profit, currency)}</td>
                        <td className="py-2 px-3 text-text-secondary">{formatCurrency(c.avg_order_value, currency)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )
      ) : tab === "products" ? (
        !data.supported ? (
          <div className="glass-card rounded-2xl p-8 text-center text-sm text-text-secondary">{data.message}</div>
        ) : (
          <div className="space-y-5">
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
              <div className="lg:col-span-7 glass-card rounded-2xl p-5">
                <h3 className="font-heading font-semibold text-sm text-text-primary mb-2">
                  Product Revenue vs Profit Comparison
                </h3>
                <EChart
                  height={320}
                  option={{
                    backgroundColor: "transparent",
                    tooltip: { trigger: "axis", backgroundColor: "#171A26", borderColor: "#292D3D", textStyle: { color: "#F8FAFC" } },
                    legend: { data: ["Revenue", "Profit"], textStyle: { color: "#94A3B8", fontSize: 10 }, top: 0 },
                    grid: { left: 155, right: 20, top: 28, bottom: 24 },
                    xAxis: { type: "value", splitLine: { lineStyle: { color: "#292D3D", type: "dashed" } }, axisLabel: { color: "#94A3B8", fontSize: 10 } },
                    yAxis: { type: "category", inverse: true, data: (data.products || []).slice(0, 10).map((p: any) => p.product), axisLabel: { color: "#F8FAFC", fontSize: 10 } },
                    series: [
                      { name: "Revenue", type: "bar", data: (data.products || []).slice(0, 10).map((p: any) => p.revenue), itemStyle: { color: "#6366F1" } },
                      { name: "Profit", type: "bar", data: (data.products || []).slice(0, 10).map((p: any) => p.profit), itemStyle: { color: "#34D399" } },
                    ],
                  }}
                />
              </div>

              <div className="lg:col-span-5 glass-card rounded-2xl p-5">
                <h3 className="font-heading font-semibold text-sm text-text-primary mb-3">
                  90-Day Product Momentum (Decliners & Gainers)
                </h3>
                <div className="space-y-2 max-h-[300px] overflow-y-auto pr-1">
                  {(data.momentum || []).map((m: any) => {
                    const pos = m.change_pct >= 0;
                    return (
                      <div key={m.product} className="p-2.5 rounded-xl bg-bg-primary/65 border border-border-subtle flex items-center justify-between text-xs">
                        <div className="min-w-0 pr-2">
                          <div className="font-medium text-text-primary truncate">{m.product}</div>
                          <div className="text-[11px] text-text-secondary">
                            {formatCurrency(m.recent_revenue, currency)} vs {formatCurrency(m.prior_revenue, currency)}
                          </div>
                        </div>
                        <span className={`font-bold shrink-0 ${pos ? "text-semantic-success" : "text-semantic-danger"}`}>
                          {pos ? "+" : ""}{m.change_pct}%
                        </span>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>

            <div className="glass-card rounded-2xl p-5 overflow-x-auto">
              <h3 className="font-heading font-semibold text-sm text-text-primary mb-3">Complete Product Matrix</h3>
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-border-subtle text-text-secondary">
                    <th className="py-2 px-3">Product</th>
                    <th className="py-2 px-3">Category</th>
                    <th className="py-2 px-3">Units Sold</th>
                    <th className="py-2 px-3">Revenue</th>
                    <th className="py-2 px-3">Profit</th>
                    <th className="py-2 px-3">Margin %</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border-subtle/50">
                  {(data.products || []).map((p: any) => (
                    <tr key={p.product} className="hover:bg-bg-secondary/30">
                      <td className="py-2 px-3 font-medium text-text-primary">{p.product}</td>
                      <td className="py-2 px-3 text-text-secondary">{p.category}</td>
                      <td className="py-2 px-3 text-text-secondary">{formatNumber(p.units)}</td>
                      <td className="py-2 px-3 font-semibold text-text-primary">{formatCurrency(p.revenue, currency)}</td>
                      <td className="py-2 px-3 text-semantic-success">{formatCurrency(p.profit, currency)}</td>
                      <td className="py-2 px-3 font-medium text-brand-cyan">{p.margin_pct}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )
      ) : (
        /* Profit Analytics */
        <div className="space-y-5">
          <div className="glass-card rounded-2xl p-5">
            <h3 className="font-heading font-semibold text-sm text-text-primary mb-2">
              Monthly Revenue, Cost, Profit & Margin %
            </h3>
            <EChart
              height={290}
              option={{
                backgroundColor: "transparent",
                tooltip: { trigger: "axis", backgroundColor: "#171A26", borderColor: "#292D3D", textStyle: { color: "#F8FAFC" } },
                legend: { data: ["Revenue", "Cost", "Profit", "Margin %"], textStyle: { color: "#94A3B8", fontSize: 10 }, top: 0 },
                grid: { left: 52, right: 44, top: 30, bottom: 26 },
                xAxis: { type: "category", data: (data.monthly_profit || []).map((m: any) => m.period), axisLabel: { color: "#94A3B8", fontSize: 10 } },
                yAxis: [
                  { type: "value", splitLine: { lineStyle: { color: "#292D3D", type: "dashed" } }, axisLabel: { color: "#94A3B8", fontSize: 10 } },
                  { type: "value", splitLine: { show: false }, axisLabel: { color: "#22D3EE", fontSize: 10, formatter: "{value}%" } },
                ],
                series: [
                  { name: "Revenue", type: "bar", data: (data.monthly_profit || []).map((m: any) => m.revenue), itemStyle: { color: "#6366F1" } },
                  { name: "Cost", type: "bar", data: (data.monthly_profit || []).map((m: any) => m.cost), itemStyle: { color: "#475569" } },
                  { name: "Profit", type: "bar", data: (data.monthly_profit || []).map((m: any) => m.profit), itemStyle: { color: "#34D399" } },
                  { name: "Margin %", type: "line", yAxisIndex: 1, smooth: true, data: (data.monthly_profit || []).map((m: any) => m.margin_pct), lineStyle: { color: "#22D3EE", width: 2.5 }, itemStyle: { color: "#22D3EE" } },
                ],
              }}
            />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="glass-card rounded-2xl p-5">
              <h3 className="font-heading font-semibold text-sm text-text-primary mb-3">Category Profitability</h3>
              <div className="space-y-2.5">
                {(data.category_profit || []).map((c: any) => (
                  <div key={c.category} className="p-3 rounded-xl bg-bg-primary/65 border border-border-subtle flex items-center justify-between text-xs">
                    <div>
                      <div className="font-semibold text-text-primary">{c.category}</div>
                      <div className="text-text-secondary">Rev {formatCurrency(c.revenue, currency)} • Cost {formatCurrency(c.cost, currency)}</div>
                    </div>
                    <div className="text-right">
                      <div className="font-bold text-semantic-success">{formatCurrency(c.profit, currency)}</div>
                      <div className="text-[11px] text-brand-cyan">{c.margin_pct}% margin</div>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <div className="glass-card rounded-2xl p-5">
              <h3 className="font-heading font-semibold text-sm text-text-primary mb-3">Regional Margin Performance</h3>
              <div className="space-y-2.5">
                {(data.regional_profit || []).map((r: any) => (
                  <div key={r.region} className="p-3 rounded-xl bg-bg-primary/65 border border-border-subtle flex items-center justify-between text-xs">
                    <div>
                      <div className="font-semibold text-text-primary">{r.region}</div>
                      <div className="text-text-secondary">Revenue {formatCurrency(r.revenue, currency)}</div>
                    </div>
                    <div className="text-right">
                      <div className="font-bold text-semantic-success">{formatCurrency(r.profit, currency)}</div>
                      <div className="text-[11px] text-brand-purple">{r.margin_pct}% margin</div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
