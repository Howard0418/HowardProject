import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ThemeProvider } from "../../src/app/ThemeContext";
import {
  buildHistoricalCostOption,
  HistoricalCostPage,
  type HistoricalCostPayload
} from "../../src/features/historical-cost/HistoricalCostPage";
import { OrdersExecutionsPage } from "../../src/features/orders/OrdersExecutionsPage";
import { PortfolioPage } from "../../src/features/portfolio/PortfolioPage";
import type { ExecutionItem, OrderItem, PositionItem } from "../../src/services/types";

const SAMPLE_POS: PositionItem = {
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
  quote_freshness: "REALTIME_MOCK",
  is_stale: false,
  wac: {
    avg_cost: "1012.4030",
    total_cost: "1012403.00",
    total_cost_twd: "1012403.00",
    unrealized_pnl: { value: "52597.00", status: "ACTUAL" },
    unrealized_pnl_twd: { value: "52597.00", status: "ACTUAL" },
    return_pct: { value: "5.20", status: "ACTUAL" }
  },
  fifo: {
    avg_cost: "1015.0000",
    total_cost: "1015000.00",
    total_cost_twd: "1015000.00",
    unrealized_pnl: { value: "50000.00", status: "ACTUAL" },
    unrealized_pnl_twd: { value: "50000.00", status: "ACTUAL" },
    return_pct: { value: "4.93", status: "ACTUAL" }
  },
  broker_reported: {
    avg_cost: "1012.0000",
    quantity: "1000",
    source: "MOCK_API",
    note: "券商參考成本"
  }
};

const SAMPLE_HIST: HistoricalCostPayload = {
  instrument: { instrument_id: "inst-tw-2330", market_code: "TWSE", symbol: "2330", name: "台積電", currency: "TWD" },
  current_price: "1065.00",
  freshness_status: "REALTIME_MOCK",
  range: "3M",
  lots: [
    {
      lot_id: "lot-1",
      trade_date: "2026-06-15",
      remaining_quantity: "600",
      buy_price: "980.00",
      current_price: "1065.00",
      price_diff_per_share: "85.00",
      price_diff_pct: "8.67",
      lot_total_cost: "588234.00",
      lot_market_value: "639000.00",
      lot_unrealized_pnl: "50766.00"
    }
  ],
  series: [
    { date: "2026-06-15", open: "975.00", high: "985.00", low: "972.00", close: "980.00", volume: "1000000" },
    { date: "2026-12-03", open: "1055.00", high: "1070.00", low: "1050.00", close: "1065.00", volume: "2000000" }
  ],
  trade_markers: [{ date: "2026-06-15", side: "BUY", price: "980.00", quantity: "600", label: "買進 600 @ 980.00" }]
};

describe("TASK-037 Portfolio, Orders & ECharts Historical Cost", () => {
  it("displays WAC, FIFO, and Broker costs separately without mixing", () => {
    render(
      <ThemeProvider>
        <PortfolioPage initialPositions={[SAMPLE_POS]} />
      </ThemeProvider>
    );
    expect(screen.getByText("1012.4030")).toBeTruthy();
    expect(screen.getByText("1015.0000")).toBeTruthy();
    expect(screen.getByText("1012.0000")).toBeTruthy();
  });

  it("renders Orders & Executions strictly read-only with zero trading buttons", () => {
    const orders: OrderItem[] = [
      {
        order_id: "ord-1",
        account_id: "acc-1",
        instrument_id: "inst-tw-2330",
        market_code: "TWSE",
        symbol: "2330",
        name: "台積電",
        side: "BUY",
        order_type: "LIMIT",
        quantity: "1000",
        filled_quantity: "400",
        remaining_quantity: "600",
        limit_price: "1060.00",
        avg_fill_price: "1060.00",
        status: "PARTIALLY_FILLED",
        source: "MOCK_API",
        environment: "mock",
        created_at_utc: "2026-12-03T01:00:00Z",
        updated_at_utc: "2026-12-03T01:05:00Z"
      }
    ];
    const execs: ExecutionItem[] = [];
    const { container } = render(
      <ThemeProvider>
        <OrdersExecutionsPage initialOrders={orders} initialExecutions={execs} />
      </ThemeProvider>
    );
    const btnLabels = Array.from(container.querySelectorAll("button")).map((b) => b.textContent || "");
    expect(btnLabels.some((t) => /下單|改單|刪單|取消委託/.test(t))).toBe(false);
    expect(screen.getByText("PARTIALLY_FILLED")).toBeTruthy();
  });

  it("builds valid ECharts option with buy markers and range buttons", () => {
    const option = buildHistoricalCostOption(SAMPLE_HIST, "dark");
    const seriesList = option.series as Array<{ markLine: { data: unknown[] }; markPoint: { data: unknown[] } }>;
    expect(seriesList[0].markLine.data.length).toBe(1);
    expect(seriesList[0].markPoint.data.length).toBe(1);

    render(
      <ThemeProvider>
        <HistoricalCostPage initialData={SAMPLE_HIST} />
      </ThemeProvider>
    );
    expect(screen.getByTestId("historical-cost-chart")).toBeTruthy();
    expect(screen.getByText("1D")).toBeTruthy();
    expect(screen.getByText("1Y")).toBeTruthy();
    expect(screen.getByText("CUSTOM")).toBeTruthy();
  });
});
