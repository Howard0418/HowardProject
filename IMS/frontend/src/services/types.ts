/**
 * IMS Frontend Domain & API Types strictly matching docs/api-spec.md.
 * RULE: All financial numbers are canonical decimal strings (never JS number).
 */

export type EnvironmentMode = "mock" | "prod";
export type CostMethod = "WEIGHTED_AVG" | "FIFO";
export type ThemeMode = "dark" | "light";
export type MarketCode = "TWSE" | "TPEX" | "NYSE" | "NASDAQ" | string;
export type ColorConvention = "RED_UP_GREEN_DOWN" | "GREEN_UP_RED_DOWN";

export interface ApiMeta {
  environment: EnvironmentMode;
  request_id: string;
  timestamp_utc: string;
  formula_version?: string;
}

export interface ApiSuccess<T> {
  meta: ApiMeta;
  data: T;
}

export interface ApiErrorPayload {
  code: string;
  message: string;
  details: unknown[];
}

export interface MetricValueData {
  value: string | null;
  status: "ACTUAL" | "ESTIMATED" | "UNKNOWN" | "UNDEFINED_DIV_ZERO";
  reason?: string;
}

export interface AuthStatus {
  initialized: boolean;
  authenticated: boolean;
  username: string | null;
  csrf_token: string | null;
  environment: EnvironmentMode;
}

export interface SystemSettings {
  theme: ThemeMode;
  language: string;
  tw_color_convention: ColorConvention;
  us_color_convention: ColorConvention;
  quote_stale_threshold_seconds: number;
  privacy_mode: boolean;
  default_cost_method: CostMethod;
  display_timezone: string;
  subscription_budget_twd: number;
  real_broker_api_locked: boolean;
}

export interface CostMetricsBlock {
  avg_cost: string;
  total_cost: string;
  total_cost_twd: string | null;
  unrealized_pnl: MetricValueData;
  unrealized_pnl_twd: MetricValueData;
  return_pct: MetricValueData;
}

export interface PositionItem {
  instrument_id: string;
  market_code: MarketCode;
  symbol: string;
  name: string;
  asset_type: "STOCK" | "ETF";
  sector: string;
  currency: "TWD" | "USD";
  quantity: string;
  last_price: string | null;
  market_value: MetricValueData;
  market_value_twd: MetricValueData;
  today_pnl: MetricValueData;
  today_pnl_twd: MetricValueData;
  quote_freshness: string;
  is_stale: boolean;
  wac: CostMetricsBlock;
  fifo: CostMetricsBlock;
  broker_reported: {
    avg_cost: string;
    quantity: string;
    source: string;
    note: string;
  };
}

export interface OrderItem {
  order_id: string;
  account_id: string;
  instrument_id: string;
  market_code: MarketCode;
  symbol: string;
  name: string;
  side: "BUY" | "SELL";
  order_type: string;
  quantity: string;
  filled_quantity: string;
  remaining_quantity: string;
  limit_price: string | null;
  avg_fill_price: string | null;
  status: string;
  source: string;
  environment: EnvironmentMode;
  created_at_utc: string;
  updated_at_utc: string;
}

export interface ExecutionItem {
  execution_id: string;
  order_id: string;
  account_id: string;
  instrument_id: string;
  market_code: MarketCode;
  symbol: string;
  name: string;
  side: "BUY" | "SELL";
  quantity: string;
  price: string;
  gross_amount: string;
  fee: MetricValueData;
  tax: MetricValueData;
  currency: "TWD" | "USD";
  source: string;
  environment: EnvironmentMode;
  executed_at_utc: string;
}

export interface NotificationItem {
  delivery_id: string;
  rule_type: string;
  channel: string;
  priority: "LOW" | "NORMAL" | "HIGH" | "CRITICAL";
  title: string;
  body: string;
  status: string;
  is_read: boolean;
  created_at_utc: string;
}

export interface NotificationQuotaItem {
  channel: string;
  period: string;
  monthly_limit: number | null;
  used_count: number;
  remaining_count: number | null;
  warning_threshold_pct: number | null;
  exhausted_action: "STOP" | "FALLBACK";
  fallback_channel: string;
  hard_stop_paid_overage: boolean;
}

export interface DashboardSummary {
  cost_method: CostMethod;
  base_currency: string;
  fx_usd_twd: string | null;
  total_investment_cost_twd: MetricValueData;
  total_market_value_twd: MetricValueData;
  today_pnl_twd: MetricValueData;
  realized_pnl_twd: MetricValueData;
  unrealized_pnl_twd: MetricValueData;
  cumulative_return_pct: MetricValueData;
  tw_assets_twd: MetricValueData;
  us_assets: {
    market_value_usd: MetricValueData;
    market_value_twd: MetricValueData;
  };
  dividend_income: {
    paid_twd: MetricValueData;
    estimated_twd: MetricValueData;
  };
  positions: PositionItem[];
  latest_executions: ExecutionItem[];
  open_orders: OrderItem[];
  latest_notifications: NotificationItem[];
  asset_history_summary: Array<{ date: string; total_value_twd: string }>;
  historical_cost_summary: Array<{
    instrument_id: string;
    symbol: string;
    name: string;
    market_code: MarketCode;
    currency: string;
    last_price: string | null;
    avg_cost: string;
    return_pct: MetricValueData;
  }>;
  asset_allocation: {
    by_asset_type: Array<{ label: string; value_twd: string; weight_pct: string | null }>;
    by_currency: Array<{ label: string; value_twd: string; weight_pct: string | null }>;
  };
  quote_status: {
    last_quote_time_utc: string | null;
    stale_count: number;
    delayed_count: number;
    total_tracked: number;
  };
  api_connections: Record<
    string,
    {
      status: string;
      source: string;
      last_heartbeat_utc: string;
      read_only?: boolean;
      stale_count?: number;
    }
  >;
  notification_quotas: NotificationQuotaItem[];
}
