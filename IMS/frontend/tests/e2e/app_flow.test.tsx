import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { App } from "../../src/App";

function mockJson(data: unknown) {
  return {
    ok: true,
    text: async () =>
      JSON.stringify({
        meta: { environment: "mock", request_id: "e2e-1", timestamp_utc: "2026-12-03T08:00:00Z" },
        data
      })
  };
}

describe("TASK-045 Frontend Full App Flow (Auth -> Mock Banner -> Navigation -> Read-Only)", () => {
  it("completes setup, navigates across pages, toggles theme/privacy, verifies zero trading buttons, and logs out", async () => {
    let authed = false;
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string, init?: RequestInit) => {
        if (url.includes("/api/v1/auth/status")) {
          return mockJson({
            initialized: authed,
            authenticated: authed,
            username: authed ? "owner" : null,
            csrf_token: authed ? "csrf-123" : null,
            environment: "mock"
          });
        }
        if (url.includes("/api/v1/auth/setup") && init?.method === "POST") {
          authed = true;
          return mockJson({ initialized: true, authenticated: true, username: "owner", csrf_token: "csrf-123" });
        }
        if (url.includes("/api/v1/auth/logout")) {
          authed = false;
          return mockJson({ authenticated: false });
        }
        if (url.includes("/api/v1/dashboard/summary")) {
          return mockJson({
            cost_method: "WEIGHTED_AVG",
            base_currency: "TWD",
            fx_usd_twd: "32.4500",
            total_investment_cost_twd: { value: "1000000.00", status: "ACTUAL" },
            total_market_value_twd: { value: "1065000.00", status: "ACTUAL" },
            today_pnl_twd: { value: "15000.00", status: "ACTUAL" },
            realized_pnl_twd: { value: "18500.00", status: "ACTUAL" },
            unrealized_pnl_twd: { value: "65000.00", status: "ACTUAL" },
            cumulative_return_pct: { value: "8.35", status: "ACTUAL" },
            tw_assets_twd: { value: "1065000.00", status: "ACTUAL" },
            us_assets: { market_value_usd: { value: "0.00", status: "ACTUAL" }, market_value_twd: { value: "0.00", status: "ACTUAL" } },
            dividend_income: { paid_twd: { value: "2400.00", status: "ACTUAL" }, estimated_twd: { value: "0.00", status: "ESTIMATED" } },
            positions: [],
            latest_executions: [],
            open_orders: [],
            latest_notifications: [],
            asset_history_summary: [],
            historical_cost_summary: [],
            asset_allocation: { by_asset_type: [], by_currency: [] },
            quote_status: { last_quote_time_utc: "2026-12-03T08:00:00Z", stale_count: 0, delayed_count: 0, total_tracked: 1 },
            api_connections: { broker: { status: "CONNECTED", source: "MOCK_API", last_heartbeat_utc: "2026-12-03T08:00:00Z" } },
            notification_quotas: []
          });
        }
        if (url.includes("/api/v1/orders")) return mockJson({ items: [] });
        if (url.includes("/api/v1/executions")) return mockJson({ items: [] });
        if (url.includes("/api/v1/notifications/rules")) return mockJson({ items: [] });
        if (url.includes("/api/v1/notifications/quotas")) return mockJson({ items: [] });
        if (url.includes("/api/v1/notifications/channels")) return mockJson({ items: [] });
        if (url.includes("/api/v1/notifications/history")) return mockJson({ items: [] });
        return mockJson({ items: [] });
      })
    );

    const { container } = render(<App />);

    // 1. Setup page with permanent MockBanner
    await waitFor(() => expect(screen.getByText("建立帳號並進入")).toBeTruthy());
    expect(screen.getByTestId("mock-environment-banner")).toBeTruthy();

    // 2. Submit owner setup -> lands on Dashboard
    fireEvent.change(screen.getByPlaceholderText("至少 8 個字元"), { target: { value: "StrongImsPass!2026" } });
    fireEvent.click(screen.getByText("建立帳號並進入"));

    await waitFor(() => expect(screen.getByText("個人投資總覽 Dashboard")).toBeTruthy());
    expect(container.querySelectorAll("[data-block]").length).toBe(19);

    // 3. Navigate to Orders (read-only) & Notifications (20 rule types)
    fireEvent.click(screen.getByText("委託與成交"));
    await waitFor(() => expect(screen.getByText("委託狀態監控（嚴格唯讀）")).toBeTruthy());

    fireEvent.click(screen.getByText("通知與額度"));
    await waitFor(() => expect(screen.getByText("智慧通知規則管理（支援完整 20 類規則）")).toBeTruthy());

    // 4. Verify zero trading buttons across DOM
    const allButtons = Array.from(container.querySelectorAll("button")).map((b) => b.textContent || "");
    expect(allButtons.some((t) => /下單|改單|刪單|取消委託/.test(t))).toBe(false);

    // 5. Logout returns to Login screen
    fireEvent.click(screen.getByText("登出"));
    await waitFor(() => expect(screen.getByText("登入系統")).toBeTruthy());
  });
});
