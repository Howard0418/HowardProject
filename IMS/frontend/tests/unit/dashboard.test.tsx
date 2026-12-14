import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../../src/app/AuthContext";
import { ThemeProvider } from "../../src/app/ThemeContext";
import { DashboardPage } from "../../src/features/dashboard/DashboardPage";
import type { DashboardSummary } from "../../src/services/types";

const MOCK_SUMMARY: DashboardSummary = {
  cost_method: "WEIGHTED_AVG",
  base_currency: "TWD",
  fx_usd_twd: "32.4500",
  total_investment_cost_twd: { value: "1560000.00", status: "ACTUAL" },
  total_market_value_twd: { value: "1645000.00", status: "ACTUAL" },
  today_pnl_twd: { value: "12500.00", status: "ACTUAL" },
  realized_pnl_twd: { value: "18500.00", status: "ACTUAL" },
  unrealized_pnl_twd: { value: "85000.00", status: "ACTUAL" },
  cumulative_return_pct: { value: null, status: "UNKNOWN", reason: "missing fx" },
  tw_assets_twd: { value: "1261500.00", status: "ACTUAL" },
  us_assets: {
    market_value_usd: { value: "11818.00", status: "ACTUAL" },
    market_value_twd: { value: "383500.00", status: "ACTUAL" }
  },
  dividend_income: {
    paid_twd: { value: "2772.53", status: "ACTUAL" },
    estimated_twd: { value: "2700.00", status: "ESTIMATED" }
  },
  positions: [
    {
      instrument_id: "inst-tw-2330",
      market_code: "TWSE",
      symbol: "2330",
      name: "台積電",
      asset_type: "STOCK",
      sector: "半導體",
      currency: "TWD",
      quantity: "1000",
      last_price: "1065.00",
      market_value: { value: "1065000.00", status: "ACTUAL" },
      market_value_twd: { value: "1065000.00", status: "ACTUAL" },
      today_pnl: { value: "15000.00", status: "ACTUAL" },
      today_pnl_twd: { value: "15000.00", status: "ACTUAL" },
      quote_freshness: "STALE",
      is_stale: true,
      wac: {
        avg_cost: "1012.4030",
        total_cost: "1012403.00",
        total_cost_twd: "1012403.00",
        unrealized_pnl: { value: "52597.00", status: "ACTUAL" },
        unrealized_pnl_twd: { value: "52597.00", status: "ACTUAL" },
        return_pct: { value: "5.20", status: "ACTUAL" }
      },
      fifo: {
        avg_cost: "1012.4030",
        total_cost: "1012403.00",
        total_cost_twd: "1012403.00",
        unrealized_pnl: { value: "52597.00", status: "ACTUAL" },
        unrealized_pnl_twd: { value: "52597.00", status: "ACTUAL" },
        return_pct: { value: "5.20", status: "ACTUAL" }
      },
      broker_reported: {
        avg_cost: "1012.0000",
        quantity: "1000",
        source: "MOCK_API",
        note: "券商參考成本"
      }
    },
    {
      instrument_id: "inst-us-aapl",
      market_code: "NASDAQ",
      symbol: "AAPL",
      name: "Apple Inc.",
      asset_type: "STOCK",
      sector: "科技硬體",
      currency: "USD",
      quantity: "25.5000",
      last_price: "242.80",
      market_value: { value: "6191.40", status: "ACTUAL" },
      market_value_twd: { value: "200910.93", status: "ACTUAL" },
      today_pnl: { value: "91.80", status: "ACTUAL" },
      today_pnl_twd: { value: "2978.91", status: "ACTUAL" },
      quote_freshness: "DELAYED",
      is_stale: false,
      wac: {
        avg_cost: "224.1176",
        total_cost: "5715.00",
        total_cost_twd: "185451.75",
        unrealized_pnl: { value: "476.40", status: "ACTUAL" },
        unrealized_pnl_twd: { value: "15459.18", status: "ACTUAL" },
        return_pct: { value: "8.34", status: "ACTUAL" }
      },
      fifo: {
        avg_cost: "224.1176",
        total_cost: "5715.00",
        total_cost_twd: "185451.75",
        unrealized_pnl: { value: "476.40", status: "ACTUAL" },
        unrealized_pnl_twd: { value: "15459.18", status: "ACTUAL" },
        return_pct: { value: "8.34", status: "ACTUAL" }
      },
      broker_reported: {
        avg_cost: "224.0000",
        quantity: "25.5000",
        source: "MOCK_API",
        note: "券商參考成本"
      }
    }
  ],
  latest_executions: [],
  open_orders: [],
  latest_notifications: [],
  asset_history_summary: [{ date: "2026-12-03", total_value_twd: "1645000.00" }],
  historical_cost_summary: [
    {
      instrument_id: "inst-tw-2330",
      symbol: "2330",
      name: "台積電",
      market_code: "TWSE",
      currency: "TWD",
      last_price: "1065.00",
      avg_cost: "1012.4030",
      return_pct: { value: "5.20", status: "ACTUAL" }
    }
  ],
  asset_allocation: {
    by_asset_type: [{ label: "STOCK", value_twd: "1645000.00", weight_pct: "100.00" }],
    by_currency: [{ label: "TWD", value_twd: "1261500.00", weight_pct: "76.69" }]
  },
  quote_status: {
    last_quote_time_utc: "2026-12-03T08:00:00Z",
    stale_count: 1,
    delayed_count: 1,
    total_tracked: 2
  },
  api_connections: {
    broker: { status: "CONNECTED", source: "MOCK_API", last_heartbeat_utc: "2026-12-03T08:00:00Z", read_only: true }
  },
  notification_quotas: [
    {
      channel: "LINE",
      period: "MONTHLY",
      monthly_limit: 200,
      used_count: 12,
      remaining_count: 188,
      warning_threshold_pct: 80,
      exhausted_action: "FALLBACK",
      fallback_channel: "TELEGRAM",
      hard_stop_paid_overage: true
    }
  ]
};

describe("TASK-036 DashboardPage (19 blocks)", () => {
  it("renders all 19 blocks, UNKNOWN status, stale/delayed quote tags, and zero trading buttons", () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        text: async () =>
          JSON.stringify({
            meta: { environment: "mock", request_id: "r1", timestamp_utc: "2026-12-03T08:00:00Z" },
            data: { initialized: true, authenticated: true, username: "owner", csrf_token: "t", environment: "mock" }
          })
      })
    );

    const { container } = render(
      <ThemeProvider>
        <AuthProvider>
          <DashboardPage initialData={MOCK_SUMMARY} disableLiveSocket />
        </AuthProvider>
      </ThemeProvider>
    );

    // Verify all 19 blocks present
    const blocks = container.querySelectorAll("[data-block]");
    expect(blocks.length).toBe(19);

    // Verify UNKNOWN shown (never 0) and stale/delayed quote badges visible
    expect(screen.getByText("UNKNOWN")).toBeTruthy();
    expect(screen.getByText("行情過期")).toBeTruthy();
    expect(screen.getByText("延遲報價")).toBeTruthy();
    expect(screen.getByText(/188 \/ 200/)).toBeTruthy();

    // Verify strictly read-only: no place-order/cancel-order buttons
    const buttons = Array.from(container.querySelectorAll("button")).map((b) => b.textContent || "");
    expect(buttons.some((t) => /下單|送出委託|刪單|改單/.test(t))).toBe(false);
  });
});
