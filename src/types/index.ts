export type NavPage =
  | "overview"
  | "assistant"
  | "data"
  | "studio"
  | "sales"
  | "customers"
  | "products"
  | "forecasting"
  | "insights"
  | "recommendations"
  | "reports"
  | "connections"
  | "settings";

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  workspace_name: string;
  mode: "local" | "cloud";
  role: string;
  created_at?: string;
}

export interface ColumnSchema {
  name: string;
  duckdb_type: string;
  semantic_type: "integer" | "float" | "date" | "boolean" | "string";
  missing: number;
  missing_pct: number;
  unique_count: number;
  samples: string[];
  stats?: {
    min?: number | string | null;
    max?: number | string | null;
    mean?: number | null;
    std?: number | null;
    sum?: number | null;
  };
  top_values?: Array<{ value: string; count: number }>;
}

export interface DatasetItem {
  id: string;
  name: string;
  original_filename: string;
  file_format: string;
  table_name: string;
  row_count: number;
  column_count: number;
  missing_count: number;
  duplicate_count: number;
  quality_score: number;
  file_size_bytes: number;
  is_sample: boolean;
  created_at?: string;
  updated_at?: string;
  schema?: ColumnSchema[];
  profile?: { roles: Record<string, string | null> };
}

export interface KpiMetric {
  value: number;
  change_pct: number;
  comparison: string;
  sparkline: number[];
}

export interface OverviewResponse {
  filter_options: {
    min_date: string | null;
    max_date: string | null;
    categories: string[];
    regions: string[];
  };
  kpis: {
    total_revenue: KpiMetric;
    total_profit: KpiMetric;
    total_orders: KpiMetric;
    active_customers: KpiMetric;
    avg_order_value: KpiMetric;
    revenue_growth: KpiMetric;
  };
  charts: {
    revenue_overview: Array<{
      period: string;
      revenue: number;
      profit: number;
      orders: number;
      customers: number;
      units: number;
      aov: number;
    }>;
    category_breakdown: Array<{
      name: string;
      revenue: number;
      profit: number;
      orders: number;
      share_pct: number;
    }>;
    regional_sales: Array<{
      name: string;
      revenue: number;
      profit: number;
      orders: number;
      margin_pct: number;
    }>;
    monthly_orders: Array<{
      period: string;
      orders: number;
      units: number;
    }>;
  };
  top_products: Array<{
    name: string;
    revenue: number;
    profit: number;
    quantity: number;
    orders: number;
    margin_pct: number;
  }>;
  recent_transactions: {
    columns: string[];
    rows: Array<Record<string, unknown>>;
  };
  health_indicators: {
    profit_margin_pct: number;
    repeat_customer_rate_pct: number;
    data_quality_score: number;
    avg_units_per_order: number;
    total_records_in_view: number;
  };
}

export interface ChartSpec {
  type: "bar" | "horizontal_bar" | "line" | "area" | "pie";
  title: string;
  x_key: string;
  y_keys: string[];
  y_key: string;
  data: Array<Record<string, unknown>>;
}

export interface ChatMessageItem {
  id: string;
  role: "user" | "assistant";
  content: string;
  sql_query?: string | null;
  chart?: ChartSpec | null;
  rows?: Array<Record<string, unknown>>;
  insights?: string[];
  error_text?: string | null;
  created_at?: string;
}

export interface ConversationItem {
  id: string;
  dataset_id?: string | null;
  title: string;
  created_at?: string;
  updated_at?: string;
}

export interface SavedQueryItem {
  id: string;
  dataset_id?: string | null;
  title: string;
  question: string;
  sql_query?: string | null;
  created_at?: string;
}

export interface ForecastResponse {
  sufficient_data: boolean;
  reason?: string;
  observations?: number;
  target?: string;
  horizon_days?: number;
  selected_model?: string;
  observations_days?: number;
  model_metrics?: {
    model: string;
    rmse: number;
    mae: number;
    mape_pct: number;
    r2: number;
  };
  model_comparison?: Array<{
    model: string;
    rmse: number;
    mae: number;
    mape_pct: number;
    r2: number;
  }>;
  summary?: {
    projected_total: number;
    projected_daily_avg: number;
    recent_daily_avg: number;
    projected_change_pct: number;
    confidence_level: string;
    uncertainty_note: string;
  };
  historical?: Array<{
    date: string;
    actual: number;
    predicted: number;
    is_validation: boolean;
  }>;
  forecast?: Array<{
    date: string;
    predicted: number;
    lower_bound: number;
    upper_bound: number;
  }>;
}

export interface InsightItem {
  id: string;
  category: string;
  title: string;
  description: string;
  supporting_metric: string;
  analytical_evidence: string;
  priority: "high" | "medium" | "low";
  suggested_action: string;
}

export interface AnomalyItem {
  id: string;
  severity: "high" | "medium" | "low";
  entity: string;
  metric: string;
  observed: number;
  expected: number;
  deviation_pct: number;
  message: string;
}

export interface RecommendationItem {
  id: string;
  problem: string;
  recommendation: string;
  expected_impact: string;
  priority: "high" | "medium" | "low";
  evidence: string;
}

export interface DatabaseConnectionItem {
  id: string;
  name: string;
  db_type: "postgresql" | "clickhouse" | "qdrant" | "duckdb" | "redis";
  host: string;
  port: number;
  database_name: string;
  username: string;
  has_password: boolean;
  extra: Record<string, unknown>;
  status: "connected" | "disconnected" | "error" | "unconfigured";
  last_tested_at?: string | null;
  last_message?: string | null;
  latency_ms?: number | null;
}

export interface ReportItem {
  id: string;
  dataset_id?: string | null;
  title: string;
  report_format: "pdf" | "xlsx" | "csv";
  file_path: string;
  file_size_bytes: number;
  sections: string[];
  created_at?: string;
}

export interface AppSettingsItem {
  theme: "dark" | "light";
  accent_color: string;
  font_preference: string;
  language: string;
  currency: string;
  ai_provider: "gemini" | "openai" | "ollama" | "local";
  ai_model: string;
  has_api_key: boolean;
  api_key_masked: string;
  ai_endpoint: string;
  ai_detail_level: "concise" | "executive" | "technical";
  local_only_privacy: boolean;
  notifications_enabled: boolean;
  default_import_dir: string;
  app_version: string;
  data_dir: string;
}
