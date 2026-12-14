# IMS Mock 環境最終驗收報告（Final Mock-Environment Acceptance Report）

## 1. 驗收總覽

- **專案名稱**：IMS（Investment Monitor System，個人投資即時監控暨智慧通知系統）
- **驗收日期**：`2026-12-03`
- **驗收範圍**：`PHASE-01` 至 `PHASE-11`（`TASK-000` ～ `TASK-049` + `TASK-AUTO-001`，共 51 項已完成任務）
- **執行環境**：`IMS_ENV=mock`、`REAL_BROKER_API=LOCKED`、`AUTO_TRADING=OFF`、`SUBSCRIPTION_BUDGET_TWD=0`
- **整體結論**：**Mock 階段全數驗收項目達標（PASS）**；系統已就緒供使用者本機體驗與資料匯入，並依安全紅線於 `PHASE-12` 人工授權閘門前停止。

---

## 2. 全量自動化實測彙整（零虛構、誠實標註）

| 測試套件 | 實測結果 | 涵蓋範圍 | 備註 |
| :--- | :--- | :--- | :--- |
| 後端全量回歸（`pytest backend/tests desktop_agent/test_agent.py` 同步集） | **`76 passed` (10.42s)** | Unit 56 + Integration 17 + Performance 2 + Desktop Agent 1 | 0 failed, 0 skipped |
| 後端 Async Core Infra（`test_core_infra.py`） | **`6 passed` (1.17s)** | `/api/v1/health/live`、安全標頭、遮罩日誌、統一錯誤處理 | 於 `TASK-013` 實測通過 |
| 前端單元與應用互動流程（`vitest`） | **`13 passed` (7 files)** | Mock 橫幅、台美股配色、Dashboard 19 區塊、雙成本、唯讀委託、ECharts、20 類通知、機密不回顯、RWD/PWA、全流程登入登出 | 0 errors |
| 前端建置與 PWA 產物（`tsc -b && vite build`） | **`PASS` (exit 0)** | TypeScript 零錯誤、`dist/manifest.webmanifest`、`dist/sw.js`、`dist/icon.svg` | 產物實測存在 |
| Windows 部署腳本語法（`scripts/*`） | **`PASS`** | WinSW XML 解析、3 支 PowerShell 腳本 AST 驗證 0 錯誤 | 未安裝實際 Windows Service |
| Playwright 實體無頭瀏覽器 E2E | **`NOT_RECORDED`** | — | 依 Token/套件精簡原則未額外下載外部瀏覽器引擎，改由 Vitest 完整應用互動測試實測覆蓋 |

---

## 3. 驗收準則（AC-01 ～ AC-14）追溯矩陣

| AC ID | 驗收項目 | 狀態 | 實測證據 |
| :--- | :--- | :--- | :--- |
| `AC-01` | 成交事件內部處理與通知排程 <= 3 秒 | `PASS`（本機內部實測） | `test_local_benchmarks.py`：`n=50, p50=0.031ms, p95=0.071ms, p99=0.126ms`（不代表外部券商網路保證） |
| `AC-02` | 有效行情更新持股損益 <= 1 秒 | `PASS`（本機內部實測） | `test_local_benchmarks.py`：`n=50, p50=0.193ms, p95=0.289ms, p99=0.618ms`；`BoundedQuoteCache` 上限穩定 |
| `AC-03` | FIFO 與加權平均嚴格分離且與黃金驗算一致 | `PASS` | `test_calculation_core.py`、`test_cost_methods.py`（黃金案例 1/2/3、總成本 `343579` 守恆、零浮點） |
| `AC-04` | 零股／碎股精度與缺值 `UNKNOWN` 傳播（不以 0 替代） | `PASS` | `test_exact_decimal.py`、`test_calculation_core.py`、`core.test.tsx` |
| `AC-05` | 部分成交累計、重複成交去重與修正快照追溯 | `PASS` | `test_execution_flow.py` |
| `AC-06` | 股票分割總成本守恆與非破壞性券商庫存核對 | `PASS` | `test_portfolio_reconcile.py`、`analytics.test.tsx` |
| `AC-07` | 歷史買進成本 9 項比較與 ECharts 買賣標記圖表 | `PASS` | `test_historical_cost_dividends.py`、`analytics.test.tsx` |
| `AC-08` | 20 類智慧通知規則、回落重觸發、勿擾與過期阻擋 | `PASS` | `test_notification_rules.py`、`management.test.tsx` |
| `AC-09` | 免費配額硬停（NT$0 零超額）與自動免費備援切換 | `PASS` | `test_notification_pipeline.py`、`test_notification_adapters.py` |
| `AC-10` | 系統崩潰重啟後 Outbox 租約回收與佇列續發 | `PASS` | `test_outbox_events.py`、`test_notification_pipeline.py` |
| `AC-11` | 斷線警示、指數退避重連與游標補回（零漏單） | `PASS` | `test_broker_orders.py`、`test_e2e_mock_api_flow.py` |
| `AC-12` | Mock／Prod 實體分檔、跨環境攔截與不可隱藏警示橫幅 | `PASS` | `test_uow.py`、`test_audit_and_security_guard.py`（`SEC-CHK-06`）、`core.test.tsx` |
| `AC-13` | 零交易下單端點／介面、認證鎖定與零明文機密外洩 | `PASS` | `test_auth_security.py`、`test_audit_and_security_guard.py`（`SEC-CHK-01`–`05`）、`app_flow.test.tsx` |
| `AC-14` | SQLite WAL 線上熱備份、SHA-256 防篡改與乾淨還原 | `PASS` | `test_backup_restore.py` |

---

## 4. 安全底線檢核（`SEC-CHK-01` ～ `SEC-CHK-06`）

- **`SEC-CHK-01`**：AST 與 OpenAPI 掃描確認零下單／改單／刪單方法與端點 — **`PASS`**
- **`SEC-CHK-02`**：`.gitignore` 排除 `.env` / `*.db` / `*.sqlite` / 憑證金鑰，原始碼零硬編碼機密 — **`PASS`**
- **`SEC-CHK-03`**：`AuditLogService` 追加式寫入且全數敏感鍵字與帳號遮罩為 `[REDACTED]` / `****1234` — **`PASS`**
- **`SEC-CHK-04`**：全部 45+ 受保護 API 強制驗證 Session / CSRF，未認證回傳 `401` — **`PASS`**
- **`SEC-CHK-05`**：資料庫約束 `CHECK (contains_secrets = 0)` 與篡改備份檔拒絕還原 — **`PASS`**
- **`SEC-CHK-06`**：`IMS_ENV=prod` 完全不掛載 `/api/v1/mock/simulate/*`（52 mock paths -> 49 prod paths）與 Swagger Docs — **`PASS`**

---

## 5. `PHASE-12` 進入條件與待決策項目（Human Approval Gates）

目前系統已安全停止於 `PHASE-12`（`TASK-050` ～ `TASK-052` 保持 **`BLOCKED`**）。進入真實券商與外部通知啟用前，須滿足以下人工授權條件：

1. **台新證券營業員回覆（`DEC-04` / `TASK-050`）**：確認 Core / Nova / 美股複委託 API 之申請資格、是否 NT$0 免費、行情費用、憑證相容性、PhoneEZ 成交同步能力，以及**是否提供嚴格唯讀權限（Read-Only Scope）**（若無唯讀權限將依 `docs/security.md §3.3` 觸發 Security Blocker，改採 CSV / Excel / Email 匯入模式）。
2. **外部免費服務金鑰與測試授權（`TASK-052`）**：由使用者自行申請免費 LINE / Telegram / SMTP 或行情帳號並透過 Windows Credential Manager 寫入，且明確授權單筆測試通知發送。
3. **遠端存取與 Windows Service 安裝決定（`DEC-03` / `TASK-047`）**：由使用者決定僅本機、Tailscale、Cloudflare Tunnel 或區網 HTTPS，並自行以系統管理員身分決定是否安裝 WinSW 背景服務。
