# IMS API 介面規格文件（REST & WebSocket API Specification）

## 文件資訊

- **專案名稱**：IMS（Investment Monitor System，個人投資即時監控暨智慧通知系統）
- **文件版本**：v1.0（TASK-006 初版）
- **語言**：繁體中文（zh-TW）
- **前置文件**：`AGENTS.md`、`docs/requirements.md`、`docs/architecture.md`、`docs/database.md`、`docs/calculation-rules.md`、`docs/notification-rules.md`
- **對應需求**：`FR-001`–`FR-013`, `NFR-001`, `NFR-002`, `NFR-014`

---

## 1. 全域契約與強制規範（Global API Contracts）

### 1.1 安全與唯讀底線

1. **零交易端點保證**：本 API 規格**嚴格禁止**定義或實作任何下單（Place Order）、改單（Modify Order）或取消委託（Cancel Order）端點。
2. **認證要求**：除 `POST /api/v1/auth/login`、`POST /api/v1/auth/setup`（僅首次無帳號時啟用）與最小健康探針 `GET /api/v1/health/live` 外，所有 REST 與 WebSocket 端點均須驗證有效 Session Cookie。
3. **CSRF 防護**：所有狀態變更請求（`POST`/`PUT`/`PATCH`/`DELETE`）須帶入 `X-CSRF-Token` 標頭，並搭配 `SameSite=Lax` Cookie。
4. **敏感資料不回顯**：任何設定或帳戶端點永不回傳明文密碼、電子憑證、Token 或 API Key，僅回傳 `has_secret: true|false` 與遮罩後識別（如 `****1234`）。

### 1.2 金融數值與時間序列化標準

- **金融數值強制字串化**：所有價格、股數、金額、費用、稅額、匯率、報酬率於 JSON 中一律以 **Canonical Decimal String** 傳輸（例：`"1050.8975"`），嚴禁使用 JSON `number` 避免前端 IEEE 754 浮點精度遺失。
- **三態缺值表示**：衍生金融欄位回傳結構包含 `value: string | null`、`status: "ACTUAL" | "ESTIMATED" | "UNKNOWN" | "UNDEFINED_DIV_ZERO"`、`reason?: string`。
- **時間格式**：所有時間戳記一律採 UTC ISO 8601（`2026-12-03T06:00:00.000000Z`），交易所日期採 `YYYY-MM-DD`。
- **資料來源透明性**：所有回應外層皆附帶 `meta.environment`（`"mock"` 或 `"prod"`），行情與交易項目必帶 `source`、`freshness_status`、`exchange_scope` 與 `received_at_utc`。

### 1.3 標準回應與錯誤格式

```json
{
  "meta": {
    "environment": "mock",
    "request_id": "0193c1f2-...",
    "timestamp_utc": "2026-12-03T06:00:00.000000Z",
    "formula_version": "v1.0"
  },
  "data": {}
}
```

錯誤回應（HTTP `4xx` / `5xx`）：

```json
{
  "meta": { "environment": "mock", "request_id": "0193c1f2-..." },
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "繁體中文使用者可讀錯誤說明",
    "details": []
  }
}
```

標準錯誤碼：`AUTH_REQUIRED` (401)、`AUTH_LOCKED` (429)、`FORBIDDEN_OP` (403)、`NOT_FOUND` (404)、`VALIDATION_ERROR` (422)、`DUPLICATE_RESOURCE` (409)、`ENVIRONMENT_MISMATCH` (409)、`QUOTA_EXHAUSTED` (429)、`BROKER_READONLY_BLOCKED` (403)、`INTERNAL_ERROR` (500)。

---

## 2. REST API 端點規格（`/api/v1`）

### 2.1 認證與 Session（`MOD-04`）

| Method | Path | 說明 | 對應需求 |
| --- | --- | --- | --- |
| `GET` | `/api/v1/auth/status` | 查詢是否已初始化帳號與目前登入狀態 | `FR-013`, `NFR-001` |
| `POST` | `/api/v1/auth/setup` | 首次啟動建立本機擁有者帳號（已存在帳號時回 403） | `FR-013`, `NFR-001` |
| `POST` | `/api/v1/auth/login` | 帳號密碼登入，發放 `HttpOnly` Session Cookie 與 CSRF Token | `FR-013`, `NFR-001` |
| `POST` | `/api/v1/auth/logout` | 撤銷目前 Session | `FR-013`, `NFR-001` |
| `POST` | `/api/v1/auth/password` | 變更密碼並輪換現行 Session | `FR-013`, `NFR-001` |

### 2.2 Dashboard 總覽（`FR-010`）

| Method | Path | 說明 | 對應需求 |
| --- | --- | --- | --- |
| `GET` | `/api/v1/dashboard/summary` | 一次回傳首頁全部 19 項總覽區塊（總投資成本、總市值、今日／已實現／未實現損益、累計報酬率、台美股資產、股息收入、持股明細、最新成交、未成交委託、最新通知、歷史資產變化摘要、歷史成本比較摘要、資產配置、行情更新時間、API 連線狀態、各管道剩餘免費額度），支援 `?cost_method=WEIGHTED_AVG\|FIFO` | `FR-010`, `NFR-014` |

### 2.3 券商與帳戶管理（`MOD-07`, `MOD-08`）

| Method | Path | 說明 | 對應需求 |
| --- | --- | --- | --- |
| `GET` | `/api/v1/brokers` | 列出支援之券商 Adapter 清單與 `read_only_verified` 狀態 | `FR-001` |
| `GET` | `/api/v1/accounts` | 列出所有證券帳戶（含連線狀態、最後同步時間、來源與遮罩帳號） | `FR-001`, `NFR-014` |
| `POST` | `/api/v1/accounts` | 新增帳戶（Mock 環境僅允建立 Mock／手動匯入帳戶；憑證另存 Credential Manager） | `FR-001`, `NFR-001` |
| `PATCH` | `/api/v1/accounts/{account_id}` | 更新帳戶名稱、費率預估參數或啟停狀態 | `FR-001`, `FR-007` |
| `POST` | `/api/v1/accounts/{account_id}/sync` | 觸發唯讀狀態與成交／庫存同步（依游標補回） | `FR-001`, `FR-003` |

### 2.4 委託與成交監控（`MOD-09`, `MOD-10`）

| Method | Path | 說明 | 對應需求 |
| --- | --- | --- | --- |
| `GET` | `/api/v1/orders` | 查詢委託清單（篩選 `account_id`, `status`, `symbol`, `date_from`, `date_to`；唯讀） | `FR-002` |
| `GET` | `/api/v1/orders/{order_id}/history` | 查詢單筆委託完整狀態變更歷史 | `FR-002` |
| `GET` | `/api/v1/executions` | 查詢成交明細（含部分成交關聯 `order_id`、費用與稅額狀態 `ACTUAL`/`ESTIMATED`/`UNKNOWN`） | `FR-003` |
| `GET` | `/api/v1/executions/{execution_id}/corrections` | 查詢成交修正與前後快照紀錄 | `FR-003`, `NFR-008` |

### 2.5 市場行情與標的（`MOD-11`）

| Method | Path | 說明 | 對應需求 |
| --- | --- | --- | --- |
| `GET` | `/api/v1/instruments` | 查詢監控標的清單（台美股個股與 ETF） | `FR-004` |
| `POST` | `/api/v1/instruments` | 新增監控標的（需指定 `market_code` 與 `symbol`） | `FR-004` |
| `GET` | `/api/v1/quotes/latest` | 取得最新報價清單（含 `source`, `freshness_status`, `delay_seconds`, `exchange_scope`, `market_session`, `is_stale`, `quote_time_utc`, `received_at_utc`） | `FR-004`, `NFR-014` |
| `GET` | `/api/v1/quotes/{instrument_id}/history` | 取得歷史 OHLCV 行情（參數：`range=1D\|1W\|1M\|3M\|1Y\|CUSTOM`, `from`, `to`） | `FR-004`, `FR-006` |

### 2.6 持股、對帳與歷史成本比較（`MOD-15`, `MOD-16`）

| Method | Path | 說明 | 對應需求 |
| --- | --- | --- | --- |
| `GET` | `/api/v1/portfolio/positions` | 取得目前持股明細，回傳獨立物件：`wac`（加權平均）、`fifo`（先進先出）與 `broker_reported`（券商成本），嚴格分欄不混用 | `FR-005`, `FR-007` |
| `GET` | `/api/v1/portfolio/positions/{instrument_id}/lots` | 取得單一標的每批買進紀錄（`tax_lots`）與剩餘股數 | `FR-005`, `FR-006` |
| `POST` | `/api/v1/portfolio/reconcile` | 觸發券商庫存與 IMS 持股差異核對並回傳差異報告 | `FR-005`, `NFR-003` |
| `GET` | `/api/v1/portfolio/reconciliations` | 查詢歷史庫存差異核對紀錄 | `FR-005` |
| `GET` | `/api/v1/portfolio/historical-cost/{instrument_id}` | 取得單一標的逐批 9 項歷史成本比較與 ECharts 時間序列（含歷史股價、批次成本線與買賣時間標記；支援日／週／月／季／年及自訂區間） | `FR-006` |

### 2.7 交易總帳、匯入與匯出（`MOD-12`, `MOD-08`）

| Method | Path | 說明 | 對應需求 |
| --- | --- | --- | --- |
| `GET` | `/api/v1/transactions` | 查詢帳務總帳流水（成交、定期定額、DRIP、股票移轉） | `FR-005`, `FR-013` |
| `POST` | `/api/v1/imports/manual` | 手動新增交易、定期定額或股票移轉紀錄 | `FR-003`, `FR-005` |
| `POST` | `/api/v1/imports/file` | 上傳 CSV 或 Excel（`.xlsx`）並回傳預覽／匯入結果與去重統計 | `FR-003`, `FR-013` |
| `POST` | `/api/v1/imports/email-preview` | 貼上或匯入成交 Email 樣本進行解析預覽與確認入帳 | `FR-003` |
| `GET` | `/api/v1/imports/batches` | 查詢資料匯入批次紀錄 | `FR-013`, `NFR-008` |
| `GET` | `/api/v1/exports/transactions` | 匯出交易與持股報表（`format=csv\|json`） | `FR-013` |

### 2.8 股息、公司行動、匯率與績效分析（`MOD-06`, `MOD-13`, `MOD-14`, `MOD-17`）

| Method | Path | 說明 | 對應需求 |
| --- | --- | --- | --- |
| `GET` / `POST` / `PATCH` | `/api/v1/dividends` | 查詢、新增與確認入帳股息（區分預估與實際入帳、支援 DRIP 與年度統計 `GET /api/v1/dividends/annual`） | `FR-011` |
| `GET` / `POST` | `/api/v1/corporate-actions` | 查詢與登錄股票分割、反向分割、減資等公司行動並觸發批次重算 | `FR-005`, `FR-011` |
| `GET` / `POST` | `/api/v1/fx/rates` | 查詢最新／歷史匯率與手動登錄參考匯率 | `FR-007` |
| `GET` | `/api/v1/performance/metrics` | 查詢日／週／月／季／年報酬、個股／ETF／台美股績效、含息總報酬、匯率損益、XIRR、TWR 與最大回撤 | `FR-007`, `FR-012` |
| `GET` | `/api/v1/performance/allocation` | 查詢幣別配置、產業配置、資產類型配置與持股集中度（HHI） | `FR-012` |

### 2.9 通知系統（`MOD-18`）

| Method | Path | 說明 | 對應需求 |
| --- | --- | --- | --- |
| `GET` / `POST` / `PATCH` / `DELETE` | `/api/v1/notifications/rules` | 管理 20 類智慧通知規則（門檻、冷卻、勿擾、優先級、備援與隱私遮罩） | `FR-008` |
| `GET` / `PATCH` | `/api/v1/notifications/channels` | 查詢與更新六種管道設定（機密寫入 Credential Manager，不回顯） | `FR-009`, `NFR-001` |
| `GET` / `PATCH` | `/api/v1/notifications/quotas` | 查詢各管道剩餘免費額度與設定上限（如 LINE 可配置額度與耗盡動作 `STOP`/`FALLBACK`） | `FR-009`, `NFR-012` |
| `GET` | `/api/v1/notifications/history` | 查詢通知發送歷史與網站通知中心清單（含送達狀態與抑制原因） | `FR-008`, `FR-009` |
| `POST` | `/api/v1/notifications/{delivery_id}/read` | 標記網站通知中心訊息已讀 | `FR-009` |
| `POST` | `/api/v1/notifications/web-push/subscribe` | 註冊／更新瀏覽器或行動 PWA Web Push 訂閱資訊 | `FR-009`, `NFR-010` |
| `POST` | `/api/v1/notifications/test` | 觸發測試通知（Mock 環境僅走 Mock Adapter，不發真實外送） | `FR-009` |

### 2.10 系統管理、健康、Audit Log 與備份（`MOD-03`, `MOD-19`, `MOD-21`）

| Method | Path | 說明 | 對應需求 |
| --- | --- | --- | --- |
| `GET` | `/api/v1/health/live` | 最小存活探針（免認證，僅回傳 `{"status": "ok"}` 不洩漏內部資訊） | `FR-013`, `NFR-005` |
| `GET` | `/api/v1/health/details` | 完整系統健康狀態（DB WAL、排程、Outbox 積壓、各 Adapter 連線、過期行情數） | `FR-010`, `FR-013` |
| `GET` / `PATCH` | `/api/v1/settings` | 讀寫非機密設定（深淺色模式、台美股漲跌色、行情過期門檻、隱私模式） | `FR-013`, `NFR-009` |
| `GET` | `/api/v1/audit-logs` | 分頁查詢遮罩後之稽核紀錄 | `FR-013`, `NFR-008` |
| `GET` / `POST` | `/api/v1/backups` | 列出備份紀錄與執行 SQLite WAL 安全線上備份 | `FR-013`, `NFR-011` |
| `POST` | `/api/v1/backups/{backup_id}/restore` | 驗證校驗碼、建立安全回滾快照並執行受控還原（需二次密碼驗證） | `FR-013`, `NFR-011` |

### 2.11 Mock 模擬控制端點（僅於 `IMS_ENV=mock` 掛載）

| Method | Path | 說明 | 安全保護 |
| --- | --- | --- | --- |
| `POST` | `/api/v1/mock/simulate/execution` | 注入合成成交／部分成交／重複成交事件供開發與測試驗證 | `IMS_ENV=prod` 時路由不註冊（404） |
| `POST` | `/api/v1/mock/simulate/quote` | 注入合成即時／延遲／過期報價事件 | `IMS_ENV=prod` 時路由不註冊（404） |
| `POST` | `/api/v1/mock/simulate/disconnect` | 模擬券商或行情斷線與恢復補回情境 | `IMS_ENV=prod` 時路由不註冊（404） |

---

## 3. WebSocket 即時通訊規格

### 3.1 前端即時資料流（`/ws/v1/stream`）

- **認證**：透過握手階段同源 Session Cookie 驗證（未認證直接以 Close Code `4401` 拒絕）。
- **心跳與重連**：每 30 秒雙向 `ping`/`pong`；前端斷線後採指數退避重連，重連成功後立即呼叫 `GET /api/v1/dashboard/summary` 補齊快照避免漏狀態。
- **推送節流**：高頻報價與損益事件以 250ms–500ms 視窗批次合併為 `quote.batch` / `pnl.batch` 推送。

| Event Type | 方向 | 說明與關鍵欄位 |
| --- | --- | --- |
| `subscribe` / `unsubscribe` | Client -> Server | 訂閱頻道：`quotes`, `orders`, `executions`, `portfolio`, `notifications`, `health` |
| `quote.batch` | Server -> Client | 批次最新報價（含 `source`, `freshness_status`, `is_stale`, `last_price` 字串） |
| `order.updated` | Server -> Client | 委託狀態變更通知 |
| `execution.received` | Server -> Client | 新成交通知（含部分成交累計） |
| `pnl.batch` | Server -> Client | 持股與投資組合即時損益更新（分離 `wac` 與 `fifo`） |
| `notification.center` | Server -> Client | 網站通知中心即時新訊息與剩餘免費額度更新 |
| `health.connection` | Server -> Client | Adapter 斷線／重連與行情過期即時狀態 |

### 3.2 Windows 桌面通知代理專屬通道（`/ws/v1/desktop-agent`）

- **綁定限制**：僅接受來自本機 `127.0.0.1` 且持有 Windows Credential Manager 內部共享金鑰之 User-Session Desktop Agent 連線。
- **訊息方向**：Server 推送 `desktop.toast`（含遮罩後之 `title`, `body`, `delivery_id`, `priority`），Agent 顯示成功後回傳 `desktop.toast.ack` 使 Delivery Tracker 更新狀態為 `DELIVERED_CONFIRMED`。
