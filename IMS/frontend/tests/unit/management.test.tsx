import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ImportsPage } from "../../src/features/imports/ImportsPage";
import { ALL_20_RULE_TYPES, NotificationsPage } from "../../src/features/notifications/NotificationsPage";

describe("TASK-038 Notifications, Quotas, Secrets & Imports UI", () => {
  it("supports all 20 rule types, LINE free quota limit, and never echoes channel secrets", async () => {
    expect(ALL_20_RULE_TYPES.length).toBe(20);

    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        text: async () =>
          JSON.stringify({
            meta: { environment: "mock", request_id: "r1", timestamp_utc: "2026-12-03T08:00:00Z" },
            data: { channel: "LINE", display_name: "LINE Messaging API", enabled: true, has_secret: true, mode: "MOCK_ONLY" }
          })
      })
    );

    render(
      <NotificationsPage
        initialRules={[]}
        initialQuotas={[
          {
            channel: "LINE",
            period: "MONTHLY",
            monthly_limit: 200,
            used_count: 10,
            remaining_count: 190,
            warning_threshold_pct: 80,
            exhausted_action: "FALLBACK",
            fallback_channel: "TELEGRAM",
            hard_stop_paid_overage: true
          }
        ]}
        initialChannels={[
          { channel: "LINE", display_name: "LINE Messaging API", enabled: true, has_secret: false, mode: "MOCK_ONLY" }
        ]}
        initialHistory={[]}
      />
    );

    // All 20 options present in select
    const ruleSelect = screen.getByLabelText("規則類型") as HTMLSelectElement;
    expect(ruleSelect.options.length).toBe(20);

    // LINE free limit input present
    const quotaInput = screen.getByLabelText("LINE 免費額度上限") as HTMLInputElement;
    expect(quotaInput.value).toBe("200");

    // Enter secret and save -> input cleared and plaintext NEVER echoed in DOM
    const secretInput = screen.getByLabelText("LINE 憑證輸入") as HTMLInputElement;
    fireEvent.change(secretInput, { target: { value: "SUPER_SECRET_LINE_TOKEN_999" } });
    fireEvent.click(screen.getByText("安全儲存"));

    await waitFor(() => {
      expect(secretInput.value).toBe("");
      expect(screen.getByText("已設定憑證（不回顯）")).toBeTruthy();
    });
    expect(document.body.textContent).not.toContain("SUPER_SECRET_LINE_TOKEN_999");
  });

  it("renders manual trade entry and CSV/Excel file upload controls", () => {
    render(<ImportsPage initialBatches={[]} />);
    expect(screen.getByText("送出手動交易紀錄")).toBeTruthy();
    expect(screen.getByLabelText("上傳交易檔案")).toBeTruthy();
    expect(screen.getByText("匯出 CSV")).toBeTruthy();
    expect(screen.getByText("匯出 JSON")).toBeTruthy();
  });
});
