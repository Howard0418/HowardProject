import type { EnvironmentMode } from "../services/types";

interface MockBannerProps {
  environment: EnvironmentMode;
}

/**
 * Permanent, non-dismissible Mock Environment warning banner (NFR-014 / AGENTS.md).
 */
export function MockBanner({ environment }: MockBannerProps) {
  if (environment !== "mock") {
    return null;
  }
  return (
    <div
      className="ims-mock-banner"
      role="alert"
      data-testid="mock-environment-banner"
    >
      <span className="ims-mock-pill">[MOCK 模擬環境]</span>
      <span>
        目前顯示資料皆為模擬測試資料（非真實券商資料）｜真實券商 API 已鎖定｜禁止自動下單、改單或取消委託
      </span>
    </div>
  );
}
