# IMS 智慧通知規則規格文件（Notification Rules Specification）

## 文件資訊

- **專案名稱**：IMS（Investment Monitor System，個人投資即時監控暨智慧通知系統）
- **文件版本**：v1.0（TASK-005 初版）
- **語言**：繁體中文（zh-TW）
- **前置文件**：`AGENTS.md`、`docs/requirements.md`、`docs/architecture.md`、`docs/database.md`、`docs/calculation-rules.md`
- **對應模組**：`MOD-18 Notification Engine`
- **對應需求**：`FR-008`, `FR-009`, `FR-010`, `NFR-012`, `NFR-013`, `NFR-016`

---

## 1. 二十類智慧通知事件目錄（Event Rule Catalog）

所有條件均可由使用者自訂啟用／停用、門檻參數（一律以十進位字串儲存）、冷卻時間、優先級與通知管道。

| # | Event Type Enum | 規則名稱 | 類別 | 預設觸發模式 | 受過期行情阻擋 | 預設優先級 | `condition_json` 關鍵欄位 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `BUY_FILLED` | 買進成交 | 交易委託 | `IMMEDIATE` | 否 | `CRITICAL` | `{"min_amount": "0"}` |
| 2 | `SELL_FILLED` | 賣出成交 | 交易委託 | `IMMEDIATE` | 否 | `CRITICAL` | `{"min_amount": "0"}` |
| 3 | `PARTIAL_FILLED` | 部分成交 | 交易委託 | `IMMEDIATE` | 否 | `HIGH` | `{"notify_each_fill": true}` |
| 4 | `ORDER_CANCELLED` | 委託取消 | 交易委託 | `IMMEDIATE` | 否 | `NORMAL` | `{}` |
| 5 | `ORDER_REJECTED` | 委託拒絕 | 交易委託 | `IMMEDIATE` | 否 | `HIGH` | `{}` |
| 6 | `PRICE_ABOVE` | 股價高於指定價格 | 價格成本 | `EDGE_CROSS` | **是** | `NORMAL` | `{"target_price": "1000.00"}` |
| 7 | `PRICE_BELOW` | 股價低於指定價格 | 價格成本 | `EDGE_CROSS` | **是** | `NORMAL` | `{"target_price": "900.00"}` |
| 8 | `PRICE_CROSS_ABOVE_AVG_COST` | 股價突破平均成本 | 價格成本 | `EDGE_CROSS` | **是** | `NORMAL` | `{"cost_method": "WEIGHTED_AVG", "buffer_pct": "0"}` |
| 9 | `PRICE_CROSS_BELOW_AVG_COST` | 股價跌破平均成本 | 價格成本 | `EDGE_CROSS` | **是** | `HIGH` | `{"cost_method": "WEIGHTED_AVG", "buffer_pct": "0"}` |
| 10 | `PROFIT_PCT_REACHED` | 獲利達指定百分比 | 損益 | `EDGE_CROSS` | **是** | `NORMAL` | `{"target_return_pct": "15.00", "cost_method": "WEIGHTED_AVG"}` |
| 11 | `LOSS_PCT_REACHED` | 虧損達指定百分比 | 損益 | `EDGE_CROSS` | **是** | `HIGH` | `{"target_return_pct": "-10.00", "cost_method": "WEIGHTED_AVG"}` |
| 12 | `DAILY_CHANGE_ANOMALY` | 單日漲跌幅異常 | 價格成本 | `EDGE_CROSS` | **是** | `HIGH` | `{"abs_change_pct": "5.00", "direction": "BOTH"}` |
| 13 | `PORTFOLIO_PNL_AMOUNT_REACHED` | 投資組合損益達指定金額 | 損益 | `EDGE_CROSS` | **是** | `NORMAL` | `{"metric": "UNREALIZED_PNL", "currency": "TWD", "threshold": "100000", "direction": "ABOVE"}` |
| 14 | `EX_DIVIDEND_REMINDER` | 除息提醒 | 股息 | `SCHEDULED` | 否 | `NORMAL` | `{"days_before": [3, 1]}` |
| 15 | `DIVIDEND_PAYMENT_REMINDER` | 股息發放提醒 | 股息 | `SCHEDULED` | 否 | `LOW` | `{"days_before": [0]}` |
| 16 | `API_CONNECTION_LOST` | API 連線異常 | 系統健康 | `EDGE_CROSS` | 否 | `HIGH` | `{"grace_seconds": 30}` |
| 17 | `QUOTE_STALE` | 行情過期 | 系統健康 | `EDGE_CROSS` | 否（本規則專屬） | `HIGH` | `{"stale_seconds": 180}` |
| 18 | `DATA_SYNC_FAILED` | 資料同步異常 | 系統健康 | `IMMEDIATE` | 否 | `HIGH` | `{"consecutive_failures": 2}` |
| 19 | `DAILY_SUMMARY` | 每日投資摘要 | 定期摘要 | `SCHEDULED` | 否（附過期標註） | `LOW` | `{"run_time_local": "14:00", "timezone": "Asia/Taipei"}` |
| 20 | `WEEKLY_SUMMARY` | 每週投資摘要 | 定期摘要 | `SCHEDULED` | 否（附過期標註） | `LOW` | `{"day_of_week": "SAT", "run_time_local": "09:00", "timezone": "Asia/Taipei"}` |

> 若損益或平均成本計算結果為 `UNKNOWN` 或 `UNDEFINED_DIV_ZERO`，規則 8–13 一律略過評估並記錄於偵錯日誌，不得誤觸發通知。

---

## 2. 門檻穿越（Edge Trigger）與條件重新觸發狀態機

為避免股價或損益停留在門檻上方時連續發送重複通知，規則 6–13 及 16–17 預設採用門檻穿越狀態機（持久化於 `notification_rules.last_eval_state`）：

```mermaid
stateDiagram-v2
    [*] --> UNINITIALIZED
    UNINITIALIZED --> ARMED : 初始評估未達門檻
    UNINITIALIZED --> DISARMED : 初始評估已處於門檻外且設定僅穿越觸發
    ARMED --> TRIGGERED : 數值穿越門檻且通過冷卻檢查
    TRIGGERED --> DISARMED : 已寫入通知佇列
    DISARMED --> ARMED : 滿足重新觸發條件 (回落緩衝區 / 隔日重置 / 手動重設)
```

### 重新觸發（Re-arm）策略選項（`rearm_condition_json`）

1. **`HYSTERESIS_PCT` / `HYSTERESIS_ABS`**（預設）：數值回落至門檻反側超過指定緩衝值（如價格回落 0.5% 或 1 元）後重新進入 `ARMED`。
2. **`DAILY_RESET`**：於交易所下一個交易日開盤前自動重設為 `ARMED`（適用於 `DAILY_CHANGE_ANOMALY`）。
3. **`COOLDOWN_ONLY`**：達冷卻時間結束後若仍處於門檻外即可再次觸發（由使用者顯式選擇）。
4. **`ONCE`**：觸發一次後自動停用規則（`is_enabled = 0`），須使用者手動重新啟用。

---

## 3. 去重、冷卻、優先級、勿擾與過期行情阻擋規則

### 3.1 重複通知去重（Deduplication）

每筆排程通知寫入 `notification_queue_deliveries` 前計算決定性 `dedup_key`，配合唯一約束 `UQ_notify_dedup (environment, dedup_key, channel_id)` 硬性阻擋重複發送：

- **成交／委託事件**：`{event_type}:{account_id}:{external_execution_id_or_order_seq}`（確保同一筆成交永不重複推播）。
- **門檻穿越事件**：`{event_type}:{rule_id}:{crossing_epoch_window}`（以穿越時間桶與觸發序號綁定）。
- **定期提醒／摘要**：`{event_type}:{rule_id}:{target_trade_date}`。

### 3.2 冷卻時間（Cooldown）

- 若 `now_utc - last_triggered_at_utc < cooldown_seconds`：抑制此次通知，記錄 `status = SUPPRESSED, suppression_reason = COOLDOWN`。
- 成交與委託類事件（規則 1–5）預設 `cooldown_seconds = 0`（不因冷卻漏掉不同筆成交，重複事件由 `dedup_key` 擋除）。

### 3.3 優先級與勿擾時間（Quiet Hours）

| 優先級 | 適用場景 | 預設勿擾穿透（`bypass_quiet_hours`） |
| --- | --- | --- |
| `CRITICAL` | 買進／賣出成交 | 預設 `true`（可由使用者關閉） |
| `HIGH` | 部分成交、委託拒絕、跌破成本／停損、系統異常 | 預設 `false`（可由使用者開啟） |
| `NORMAL` | 目標價到達、獲利達標、除息提醒 | `false` |
| `LOW` | 股息發放提醒、每日／每週摘要 | `false` |

- 勿擾時段統一以使用者設定時區（預設 `Asia/Taipei`）判定；支援跨午夜區間（如 `23:00` 至 `07:00`）。
- 處於勿擾時段且未穿透之通知：依規則設為 `SUPPRESSED (QUIET_HOURS)` 或延後至勿擾結束時間排程（僅對定期摘要建議延後，即時行情門檻預設抑制並寫入網站通知中心）。

### 3.4 過期行情阻擋規則（對齊 AC-07）

- 評估規則 6–13 前強制檢查標的最新報價 `latest_quotes.is_stale`：
  - 若 `is_stale == 1` 或報價超過設定過期門檻，**嚴格禁止觸發規則 6–13**，寫入 `SUPPRESSED (STALE_QUOTE)`（或僅於除錯日誌計數避免洗版），並僅允許觸發 `QUOTE_STALE` 系統異常通知。

---

## 4. 六種通知管道規格與免費額度控管（NT$0 強制機制）

### 4.1 六管道特性與送達狀態能力

| Channel Code | 名稱 | 免費機制 | 是否具終端送達確認（`DELIVERED_CONFIRMED`） | 備註與測試限制 |
| --- | --- | --- | --- | --- |
| `WEB_CENTER` | 網站通知中心 | 本機資料庫免費（無限） | **是**（寫入成功即確認，並追蹤 `read_at_utc`） | 永遠作為最終保底紀錄管道 |
| `WINDOWS_TOAST` | Windows 桌面通知 | 本機免費（無限） | **是**（由 User-Session Agent 回報顯示結果） | 使用者未登入桌面時回報 `FAILED/NO_SESSION` 不中斷其他管道 |
| `WEB_PUSH` | PWA 手機 Web Push | 免費 VAPID 標準 | 否（Push Service 201 僅代表 `SENT`） | 需 HTTPS、Service Worker；iOS 須加入主畫面 |
| `TELEGRAM` | Telegram Bot | 官方 Bot API 免費（遵守速率上限） | 否（API 200 代表 `SENT`） | 跨平台推薦主要免費備援管道 |
| `EMAIL` | Email（SMTP） | 免費個人信箱 SMTP（遵守每日寄信上限） | 否（SMTP 250 代表 `SENT`） | 建議設定每日安全上限防誤鎖信箱 |
| `LINE` | LINE Messaging API | 官方免費方案有每月推播額度上限（具體專案值標記 `UNKNOWN`，由使用者查核官方文件後配置） | 否（API 200 代表 `SENT`） | **必須啟用 Quota Manager 硬性上限保護** |

> 測試與開發期強制約束：在未取得使用者明確授權前，所有外部通知管道（`WEB_PUSH`, `LINE`, `TELEGRAM`, `EMAIL`）僅允許透過 Mock HTTP / 測試替身驗證，**嚴禁發送真實外部通知**。

### 4.2 免費額度控管與備援切換流程（Quota Manager）

1. **原子額度扣減檢查**：發送前於資料庫交易內檢查 `notification_quotas`：
   - 若 `configured_limit is not None` 且 `used_count >= configured_limit`：
     - **硬性阻擋**：絕不呼叫外部 API，絕不觸發自動加購或超額付費。
     - 將原任務標記 `status = SUPPRESSED, suppression_reason = QUOTA_EXHAUSTED`，並寫入 `Audit Log`。
     - 若 `exhausted_action == 'FALLBACK'` 且規則 `allow_free_fallback == 1`：依 `notification_channels.fallback_priority` 尋找下一個「已啟用、已授權且尚有免費額度（或無限免費）」之管道，建立新通知任務並以 `fallback_from_delivery_id` 關聯原紀錄。
     - 若無可用備援管道（除站內通知中心外）：停止外送並於站內通知中心與 Dashboard 顯示配額耗盡警示。
2. **預警通知**：當 `used_count / configured_limit >= warn_threshold_pct`（預設 80%）時，僅發送一次系統預警通知提醒使用者留意免費額度。

---

## 5. 重試策略與送達狀態機（Retry & Delivery Tracker）

### 5.1 狀態定義

- `SCHEDULED`：已寫入持久化佇列待派送。
- `SENT`：外部管道 API 已受理（如 HTTP 200/201 或 SMTP 250），但不代表終端使用者已讀。
- `DELIVERED_CONFIRMED`：僅於管道明確回傳終端確認時使用（如 `WEB_CENTER`、`WINDOWS_TOAST`）。
- `FAILED`：不可恢復錯誤或重試耗盡。
- `SUPPRESSED`：因去重、冷卻、勿擾、過期行情或免費額度耗盡而抑制。

### 5.2 重試退避規則

- 可重試錯誤（網路逾時、連線中斷、HTTP `429`、`5xx`）：依指數退避重試，預設最多 `max_attempts = 3`（延遲 `15s -> 60s -> 300s`，遇 `429 Retry-After` 優先遵守官方秒數）。
- 不可重試錯誤（HTTP `400`/`401`/`403`、無效訂閱端點 `410 Gone`）：立即標記 `FAILED`、記錄遮罩後錯誤碼於 `Audit Log`，若為過期 Web Push 訂閱則標記訂閱失效。

---

## 6. 隱私保護通知範本（Privacy Masking Templates）

支援系統全域 `notify.privacy_mode` 與單一規則 `privacy_mask_override`。啟用隱私模式時，**嚴格隱藏帳戶名稱／帳號、成交與損益金額、持股與成交數量**：

| 事件範例 | 一般模式（Privacy = OFF） | 隱私模式（Privacy = ON） |
| --- | --- | --- |
| 買進成交 | `[IMS] 買進成交 2330 台積電 1,000 股 @ 1,000 TWD，金額 1,000,000 TWD（帳戶：台新台股）` | `[IMS] 委託已成交：2330 台積電（買進），詳情請登入 IMS 查看` |
| 獲利達標 | `[IMS] 2330 報酬率達 +15.20%，未實現損益 +152,000 TWD（持有 1,000 股）` | `[IMS] 2330 已觸發自訂獲利條件，詳情請登入 IMS 查看` |
| 投資組合損益達標 | `[IMS] 投資組合未實現損益達 +105,000 TWD（總市值 2,500,000 TWD）` | `[IMS] 投資組合已觸發自訂損益條件，詳情請登入 IMS 查看` |
| Mock 環境標示 | 所有模擬環境通知標題強制加上 `[MOCK]` 前綴，絕不得省略。 | 同左（強制保留 `[MOCK]` 前綴） |
