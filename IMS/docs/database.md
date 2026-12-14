# IMS 資料庫設計規格文件（Database Design Specification）

## 文件資訊

- **專案名稱**：IMS（Investment Monitor System，個人投資即時監控暨智慧通知系統）
- **文件版本**：v1.0（TASK-003 初版）
- **語言**：繁體中文（zh-TW）
- **前置文件**：`AGENTS.md`、`docs/requirements.md`、`docs/architecture.md`
- **目標資料庫**：Phase 1 採用 SQLite（WAL Mode），保留未來遷移至 PostgreSQL 之能力
- **範圍聲明**：本文件僅定義邏輯與實體資料庫規格，不建立實體資料庫檔案、不執行 SQL DDL、不建立 ORM Model；詳細金融計算公式規則留待 **TASK-004**。

---

## 1. Database Overview（資料庫架構總覽）

IMS 資料庫以 **SQLite WAL Mode** 作為第一階段零月費（NT$0）、單機本機背景服務的持久化引擎，並以 **SQLAlchemy 2.x + Alembic** 作為抽象與遷移層，確保未來可平滑遷移至 PostgreSQL。

### 1.1 SQLite 核心運行組態

每個 SQLite 連線建立時必須強制套用以下 PRAGMA：

| PRAGMA 設定 | 建議值 | 目的 |
| --- | --- | --- |
| `PRAGMA journal_mode` | `WAL` | 啟用 Write-Ahead Logging，支援多讀取者與單寫入者並行，降低查詢阻塞。 |
| `PRAGMA synchronous` | `NORMAL` | 於 WAL 模式下兼顧斷電持久性與寫入效能（關鍵備份前自動觸發 checkpoint）。 |
| `PRAGMA foreign_keys` | `ON` | SQLite 預設關閉外鍵檢查，必須於每次連線顯式開啟以保證參照完整性。 |
| `PRAGMA busy_timeout` | `5000` | 寫入鎖競爭時最多等待 5,000 ms，避免短暫鎖衝突立即失敗。 |
| `PRAGMA temp_store` | `MEMORY` | 暫存排序表放於記憶體，減少磁碟 I/O。 |
| `PRAGMA cache_size` | `-16000` | 配置約 16 MB 頁面快取，控制長期 24/7 背景運行記憶體上限。 |

### 1.2 Mock 與 Production 嚴格隔離

1. **實體分檔隔離**：模擬環境使用 `ims_mock.db`，正式環境使用 `ims_prod.db`，由啟動環境變數（`IMS_ENV`）嚴格綁定。
2. **資料列層級標記**：所有核心業務表皆包含 `environment` 欄位（`CHECK (environment IN ('mock', 'prod'))`），禁止 `mock` 資料進入 `ims_prod.db`。
3. **只讀安全底線**：本資料庫結構**不包含**任何下單指令佇列、改單或刪單請求資料表，從資料模型層杜絕真實交易呼叫。

### 1.3 PostgreSQL 未來遷移能力設計

- **主鍵策略**：業務主鍵採用標準字串型 `UUID`（建議應用層生成時間有序之 UUIDv7 存為 36 字元 `TEXT`，遷移 PostgreSQL 時對應 `UUID` 或 `VARCHAR(36)`）；高頻事件與稽核表另設遞增整數序號（`INTEGER PRIMARY KEY AUTOINCREMENT` / PostgreSQL `BIGSERIAL`）確保嚴格順序。
- **時間型別**：一律以 UTC ISO 8601 字串（含 `Z` 後綴，精確至微秒）儲存，遷移 PostgreSQL 時對應 `TIMESTAMPTZ`。
- **金融數值型別**：透過 SQLAlchemy 自訂 `ExactDecimal` TypeDecorator，於 SQLite 對應 `TEXT`（Canonical Decimal Text），於 PostgreSQL 對應 `NUMERIC(28, 10)`。
- **JSON 欄位**：於 SQLite 存為驗證過之 `TEXT`，遷移 PostgreSQL 時對應 `JSONB`。
- **Alembic 遷移規範**：所有 Schema 異動強制透過 Alembic 管理，針對 SQLite 啟用 `render_as_batch=True` 解決 `ALTER TABLE` 限制，並禁止在應用查詢中使用 SQLite 專屬函式。

---

## 2. ER Diagram（實體關聯圖）

### 2.1 核心交易、持股、成本與損益 ER Diagram

```mermaid
erDiagram
    brokers ||--o{ broker_accounts : owns
    markets ||--o{ market_calendar_days : defines
    markets ||--o{ instruments : lists
    broker_accounts ||--o{ import_batches : imports
    broker_accounts ||--o{ orders : monitors
    instruments ||--o{ orders : referenced_by
    orders ||--o{ order_status_history : tracks
    broker_accounts ||--o{ executions : records
    orders ||--o{ executions : fills
    instruments ||--o{ executions : traded_in
    import_batches ||--o{ executions : sourced_from
    executions ||--o{ execution_corrections : amended_by
    broker_accounts ||--o{ transactions : posts
    instruments ||--o{ transactions : affects
    executions ||--o| transactions : generates
    dividends ||--o| transactions : drip_generates
    corporate_actions ||--o{ transactions : adjusts
    broker_accounts ||--o{ tax_lots : holds
    instruments ||--o{ tax_lots : lot_of
    transactions ||--o| tax_lots : creates
    tax_lots ||--o{ fifo_allocations : consumed_by
    transactions ||--o{ fifo_allocations : sells_via
    broker_accounts ||--o{ weighted_avg_cost_ledger : tracks
    instruments ||--o{ weighted_avg_cost_ledger : avg_of
    transactions ||--o| weighted_avg_cost_ledger : updates
    broker_accounts ||--o{ positions : summarizes
    instruments ||--o{ positions : held_as
    broker_accounts ||--o{ position_snapshots : snapshots
    instruments ||--o{ position_snapshots : snapshot_of
    broker_accounts ||--o{ broker_reconciliations : reconciles
    instruments ||--o{ broker_reconciliations : checks
```

### 2.2 行情、匯率、股息、通知、事件與系統維運 ER Diagram

```mermaid
erDiagram
    instruments ||--o| latest_quotes : quoted_by
    instruments ||--o{ historical_quotes : history_of
    broker_accounts ||--o{ dividends : receives
    instruments ||--o{ dividends : distributes
    instruments ||--o{ corporate_actions : undergoes
    broker_accounts ||--o{ portfolio_performance_metrics : measures
    instruments ||--o{ portfolio_performance_metrics : asset_metric
    users ||--o{ user_sessions : authenticates
    users ||--o{ notification_rules : configures
    broker_accounts ||--o{ notification_rules : scoped_to
    instruments ||--o{ notification_rules : watches
    notification_channels ||--o{ notification_quotas : limits
    notification_rules ||--o{ notification_queue_deliveries : triggers
    notification_channels ||--o{ notification_queue_deliveries : dispatches
    outbox_events ||--o{ outbox_processed_consumers : consumed_by
    broker_accounts ||--o{ api_sync_checkpoints : checkpoints
    brokers ||--o{ api_connection_states : health_of
    users ||--o{ audit_logs : actor
    users ||--o{ backup_records : initiates
```

---

## 3. Financial Precision Strategy（金融數值精度策略）

### 3.1 SQLite 原生 `DECIMAL` 風險警告

SQLite 採用動態型別親和性（Type Affinity）。即使宣告欄位為 `DECIMAL(18, 8)`，SQLite 仍會將非整數數值轉為 **64-bit IEEE 754 `REAL`（二進位浮點數）**，導致如 `0.1 + 0.2 = 0.30000000000000004` 之精確度污染。**嚴禁假設 SQLite `DECIMAL` 欄位能原生保證十進位精度，亦嚴禁使用 `REAL`/`FLOAT` 儲存任何金融數值。**

### 3.2 Scaled Integer vs Canonical Decimal Text 比較評估

| 評估維度 | Scaled Integer（例如 `INTEGER` × 10^8） | Canonical Decimal Text（標準十進位 `TEXT`） |
| --- | --- | --- |
| 精確度 | 固定小數位（如 8 位），極細碎股或多次乘除／分割反推可能產生截斷風險。 | **任意精確十進位**，完整保留台股零股、美股碎股（8–10 位）、匯率與費率原始精度。 |
| 數值範圍與溢位 | SQLite `INTEGER` 上限 ±9.22×10^18；採 10^8 縮放時單欄上限約 922 億，但 SQL 內執行乘法（價×量×匯率）極易發生 64-bit 溢位並靜默轉 `REAL`。 | **無溢位風險**，大額資產與高精小數皆無損保存。 |
| 排序與範圍查詢 | 原生 SQL 數值排序與 `<` / `>` 比較準確且高效。 | 原生字串字典序不等於數值序（`"100" < "20"`）；需於應用層（Python `Decimal`）排序，或對少數需區間過濾之非計算欄位注意轉換。 |
| SQL 聚合（SUM/AVG） | 支援簡單 `SUM()`，但累積和仍須防範溢位且跨幣別不可直接加總。 | 禁止在 SQLite 直接呼叫 `SUM()/AVG()`（會隱式轉 `REAL`）；所有聚合必須交由獨立 `MOD-02 Calculation Engine` 以 `Decimal` 運算。 |
| 跨幣別與動態精度 | 不同市場／欄位（TWD、USD、碎股、匯率、百分比）需管理不同 Scale 常數，容易誤乘誤除。 | 欄位皆採標準十進位表示並搭配顯式 `currency` 欄位，語意一致、不易誤算。 |
| PostgreSQL 遷移 | 需於遷移時轉換整數除以 Scale 至 `NUMERIC`，易出錯。 | SQLAlchemy `ExactDecimal` TypeDecorator 在 SQLite 存 `TEXT`、在 PostgreSQL 存 `NUMERIC(28, 10)`，**無縫遷移**。 |

### 3.3 IMS 採用方案與驗證機制

- **採用方案**：全系統金融欄位一律採用 **Canonical Decimal Text**（SQLite 欄位型別 `TEXT`，透過 SQLAlchemy 自訂 `ExactDecimal` TypeDecorator 與 Python `decimal.Decimal` 雙向轉換）。
- **標準化格式規則**：
  - 寫入前去除前後空白、去除千分位逗號、禁止科學記號（例如 `1E-7` 必須格式化為 `0.0000001`）、禁止 `NaN` / `Infinity` / `-0`。
  - 所有金融計算（加總、均價、FIFO、損益、報酬率）一律在 `MOD-02 Calculation Engine` 使用 Python `Decimal` 執行，**禁止在 SQLite SQL 語句中對金融欄位進行算術或聚合運算**。
- **未知值（UNKNOWN）強制規則**：
  - 未知的買進成本、手續費、交易稅、匯率或股息金額，資料庫數值欄必須儲存 **`NULL`**，並搭配明確狀態欄（例如 `fee_status IN ('ACTUAL', 'ESTIMATED', 'UNKNOWN')`）。
  - **嚴禁將未知成本、費用或匯率以 `'0'` 寫入資料庫**。
- **計算版本追溯**：所有衍生計算表（`tax_lots`, `fifo_allocations`, `weighted_avg_cost_ledger`, `positions`, `portfolio_performance_metrics`）均記錄 `formula_version`（如 `v1.0`），供日後規則調整時完整重算與稽核。
- **驗證方式**：
  1. SQLite `CHECK` 約束檢查非空金融字串不得含 `E`/`e`/`NaN`/`Inf`/空白。
  2. Pytest ORM Round-trip 測試覆蓋 0.00000001 碎股、大額 TWD、負損益與 `NULL`/`UNKNOWN` 狀態。
  3. 靜態審查確保查詢層不使用 SQLite `SUM()`/`AVG()` 計算正式金融金額。

---

## 4. Data Dictionary（完整資料表規格）

> 通用慣例：
> - 所有時間戳記欄位均為 **UTC ISO 8601 字串**（`YYYY-MM-DDTHH:MM:SS.ffffffZ`），以 `_utc` 結尾。
> - 所有市場交易日期欄位以交易所當地日期 `YYYY-MM-DD` 儲存，以 `_date` 結尾。
> - 標記 `DEC_TEXT` 者代表 SQLite `TEXT`（Canonical Decimal Text）/ PostgreSQL `NUMERIC(28, 10)`。
> - 標記 `UNKNOWN` 之台新專屬外部欄位不予虛構，僅以可擴充之 `external_payload_json` 或標準化外部鍵保留擴充性。

### 4.1 使用者與系統設定

#### 1. `users`
- **Purpose**：儲存本機系統擁有者登入帳號與安全雜湊密碼。
- **Primary Key**：`id`
- **Foreign Keys**：None
- **Unique Constraints**：`UQ_users_username (username)`
- **Indexes**：`IX_users_username (username)`
- **Related Requirement IDs**：`FR-013`, `NFR-001`, `NFR-013`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `id` | `TEXT` (UUID) | NO | - | PK |
| `username` | `TEXT` | NO | - | 3–64 字元，唯一 |
| `password_hash` | `TEXT` | NO | - | 僅存 Argon2id/bcrypt 雜湊，禁止明文 |
| `is_active` | `INTEGER` (0/1) | NO | `1` | `CHECK (is_active IN (0,1))` |
| `failed_login_attempts` | `INTEGER` | NO | `0` | `>= 0` |
| `locked_until_utc` | `TEXT` | YES | `NULL` | 連續失敗鎖定截止時間 |
| `last_login_at_utc` | `TEXT` | YES | `NULL` | 最後登入時間 |
| `created_at_utc` | `TEXT` | NO | - | UTC 時間戳 |
| `updated_at_utc` | `TEXT` | NO | - | UTC 時間戳 |

#### 2. `user_sessions`
- **Purpose**：管理使用者登入 Session 生命週期、閒置逾時與撤銷紀錄。
- **Primary Key**：`id`
- **Foreign Keys**：`user_id -> users.id (ON DELETE CASCADE)`
- **Unique Constraints**：`UQ_user_sessions_token_hash (session_token_hash)`
- **Indexes**：`IX_user_sessions_user_active (user_id, revoked_at_utc, expires_at_utc)`
- **Related Requirement IDs**：`FR-013`, `NFR-001`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `id` | `TEXT` (UUID) | NO | - | PK |
| `user_id` | `TEXT` (UUID) | NO | - | FK -> `users.id` |
| `session_token_hash` | `TEXT` | NO | - | 僅存 SHA-256 雜湊，不存明文 Token |
| `client_label` | `TEXT` | YES | `NULL` | 裝置／瀏覽器識別摘要 |
| `ip_address` | `TEXT` | YES | `NULL` | 來源位址 |
| `last_seen_at_utc` | `TEXT` | NO | - | 閒置逾時判定基準 |
| `expires_at_utc` | `TEXT` | NO | - | 絕對過期時間 |
| `revoked_at_utc` | `TEXT` | YES | `NULL` | 登出或強制撤銷時間 |
| `created_at_utc` | `TEXT` | NO | - | 建立時間 |

#### 3. `system_settings`
- **Purpose**：儲存非機密系統與個人化設定（深淺模式、台美股漲跌色、行情過期門檻、通知隱私模式、顯示時區等）。
- **Primary Key**：`setting_key`
- **Foreign Keys**：`updated_by -> users.id (ON DELETE SET NULL)`
- **Unique Constraints**：PK
- **Indexes**：`IX_system_settings_category (category)`
- **Related Requirement IDs**：`FR-004`, `FR-009`, `FR-013`, `NFR-009`, `NFR-013`, `NFR-016`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `setting_key` | `TEXT` | NO | - | PK（如 `ui.theme`, `ui.tw_color_scheme`, `quote.stale_threshold_sec`, `notify.privacy_mode`） |
| `category` | `TEXT` | NO | - | `UI`/`MARKET`/`NOTIFICATION`/`SYSTEM`/`BACKUP` |
| `value_json` | `TEXT` | NO | - | JSON 值；嚴禁存放任何帳密、憑證或 API Key |
| `description` | `TEXT` | YES | `NULL` | 繁體中文說明 |
| `updated_by` | `TEXT` (UUID) | YES | `NULL` | FK -> `users.id` |
| `updated_at_utc` | `TEXT` | NO | - | 最後修改時間 |

---

### 4.2 券商、帳戶、市場與商品

#### 4. `brokers`
- **Purpose**：定義支援的券商與唯讀 Adapter 類型（含 Mock、手動／匯入及未來台新與其他券商）。
- **Primary Key**：`id`
- **Foreign Keys**：None
- **Unique Constraints**：`UQ_brokers_code (broker_code)`
- **Indexes**：`IX_brokers_adapter_type (adapter_type)`
- **Related Requirement IDs**：`FR-001`, `NFR-007`, `NFR-014`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `id` | `TEXT` (UUID) | NO | - | PK |
| `broker_code` | `TEXT` | NO | - | 如 `MOCK`, `TAISHIN_CORE`, `TAISHIN_NOVA`, `TAISHIN_OVERSEAS`, `MANUAL_IMPORT` |
| `display_name` | `TEXT` | NO | - | 繁體中文名稱 |
| `adapter_type` | `TEXT` | NO | - | 對應實作 Adapter 類別識別 |
| `read_only_verified` | `TEXT` | NO | `'UNKNOWN'` | `CHECK (read_only_verified IN ('CONFIRMED','UNKNOWN','BLOCKED'))` |
| `capabilities_json` | `TEXT` | NO | `'{}'` | 能力宣告（未確認項標 `UNKNOWN`） |
| `is_enabled` | `INTEGER` | NO | `0` | `CHECK (is_enabled IN (0,1))`（目前僅 Mock/Manual 啟用） |
| `created_at_utc` | `TEXT` | NO | - | 建立時間 |
| `updated_at_utc` | `TEXT` | NO | - | 更新時間 |

#### 5. `broker_accounts`
- **Purpose**：管理多個券商帳戶（台股、美股複委託、Mock），追蹤來源、環境隔離與憑證參考鍵。
- **Primary Key**：`id`
- **Foreign Keys**：`broker_id -> brokers.id (ON DELETE RESTRICT)`
- **Unique Constraints**：`UQ_broker_accounts_env_code (environment, broker_id, account_alias)`
- **Indexes**：`IX_broker_accounts_env_active (environment, is_active)`, `IX_broker_accounts_type (account_type)`
- **Related Requirement IDs**：`FR-001`, `NFR-001`, `NFR-003`, `NFR-013`, `NFR-014`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `id` | `TEXT` (UUID) | NO | - | PK |
| `broker_id` | `TEXT` (UUID) | NO | - | FK -> `brokers.id` |
| `environment` | `TEXT` | NO | - | `CHECK (environment IN ('mock','prod'))` |
| `account_alias` | `TEXT` | NO | - | 使用者自訂顯示名稱 |
| `masked_account_no` | `TEXT` | YES | `NULL` | 僅存遮罩後帳號（如 `****1234`），禁存完整帳號明文 |
| `account_type` | `TEXT` | NO | - | `CHECK (account_type IN ('TW_STOCK','US_SUB_BROKERAGE','OVERSEAS','MOCK'))` |
| `base_currency` | `TEXT` | NO | - | ISO 4217（`TWD`, `USD` 等） |
| `data_source_type` | `TEXT` | NO | - | `MOCK_API`/`BROKER_API`/`CSV`/`EXCEL`/`EMAIL`/`MANUAL` |
| `secret_ref_key` | `TEXT` | YES | `NULL` | 指向 Windows Credential Manager 的鍵名，絕不存機密本身 |
| `connection_status` | `TEXT` | NO | `'DISCONNECTED'` | `CONNECTED`/`DEGRADED`/`DISCONNECTED`/`UNKNOWN` |
| `last_synced_at_utc` | `TEXT` | YES | `NULL` | 最後成功同步時間 |
| `is_active` | `INTEGER` | NO | `1` | `CHECK (is_active IN (0,1))`（軟停用保留歷史） |
| `created_at_utc` | `TEXT` | NO | - | 建立時間 |
| `updated_at_utc` | `TEXT` | NO | - | 更新時間 |

#### 6. `markets`
- **Purpose**：定義市場與交易所時區、幣別、漲跌慣例與預設交易時段。
- **Primary Key**：`market_code`
- **Foreign Keys**：None
- **Unique Constraints**：PK
- **Indexes**：`IX_markets_country (country_code)`
- **Related Requirement IDs**：`FR-004`, `FR-013`, `NFR-007`, `NFR-016`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `market_code` | `TEXT` | NO | - | PK（如 `TWSE`, `TPEX`, `NYSE`, `NASDAQ`） |
| `display_name` | `TEXT` | NO | - | 繁體中文名稱 |
| `country_code` | `TEXT` | NO | - | `TW`, `US` 等 |
| `timezone` | `TEXT` | NO | - | IANA 時區（`Asia/Taipei`, `America/New_York`） |
| `default_currency` | `TEXT` | NO | - | `TWD`, `USD` |
| `color_convention` | `TEXT` | NO | - | `RED_UP_GREEN_DOWN`（台股）/ `GREEN_UP_RED_DOWN`（美股） |
| `regular_open_local` | `TEXT` | NO | - | 當地開盤時間（如 `09:00`, `09:30`） |
| `regular_close_local` | `TEXT` | NO | - | 當地收盤時間（如 `13:30`, `16:00`） |
| `supports_extended_hours` | `INTEGER` | NO | `0` | 美股盤前／盤後標記（`0`/`1`） |

#### 7. `market_calendar_days`
- **Purpose**：儲存台股及美股交易日曆與每日實際開收盤 UTC 邊界（完整處理美國夏令／冬令時間與休市日）。
- **Primary Key**：`id`
- **Foreign Keys**：`market_code -> markets.market_code (ON DELETE CASCADE)`
- **Unique Constraints**：`UQ_market_calendar_day (market_code, trade_date)`
- **Indexes**：`IX_market_calendar_date (market_code, trade_date, is_trading_day)`
- **Related Requirement IDs**：`FR-004`, `FR-008`, `NFR-016`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `id` | `TEXT` (UUID) | NO | - | PK |
| `market_code` | `TEXT` | NO | - | FK -> `markets.market_code` |
| `trade_date` | `TEXT` | NO | - | 交易所當地日期 `YYYY-MM-DD` |
| `is_trading_day` | `INTEGER` | NO | `1` | `CHECK (is_trading_day IN (0,1))` |
| `is_dst_active` | `INTEGER` | NO | `0` | 該日是否處於日光節約時間（夏令） |
| `pre_market_open_utc` | `TEXT` | YES | `NULL` | 盤前開始 UTC |
| `regular_open_utc` | `TEXT` | YES | `NULL` | 盤中開盤 UTC |
| `regular_close_utc` | `TEXT` | YES | `NULL` | 盤中收盤 UTC |
| `post_market_close_utc` | `TEXT` | YES | `NULL` | 盤後結束 UTC |
| `holiday_name` | `TEXT` | YES | `NULL` | 休市或半日市說明 |

#### 8. `instruments`
- **Purpose**：管理台股、美股之個股與 ETF 基本資料，確保跨市場代碼唯一識別（避免台美股代碼碰撞）。
- **Primary Key**：`id`
- **Foreign Keys**：`market_code -> markets.market_code (ON DELETE RESTRICT)`
- **Unique Constraints**：`UQ_instruments_market_symbol (market_code, symbol)`
- **Indexes**：`IX_instruments_symbol (symbol)`, `IX_instruments_asset_type (asset_type)`
- **Related Requirement IDs**：`FR-004`, `FR-005`, `FR-012`, `NFR-007`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `id` | `TEXT` (UUID) | NO | - | PK |
| `market_code` | `TEXT` | NO | - | FK -> `markets.market_code` |
| `symbol` | `TEXT` | NO | - | 標準代碼（如 `2330`, `0050`, `AAPL`, `VOO`） |
| `name_zh` | `TEXT` | YES | `NULL` | 中文名稱 |
| `name_en` | `TEXT` | YES | `NULL` | 英文名稱 |
| `asset_type` | `TEXT` | NO | - | `CHECK (asset_type IN ('STOCK','ETF'))` |
| `currency` | `TEXT` | NO | - | 報價與交易幣別（`TWD`, `USD`） |
| `sector` | `TEXT` | YES | `NULL` | 產業分類（缺失時顯示未分類/`UNKNOWN`） |
| `lot_size` | `DEC_TEXT` | NO | `'1'` | 整張股數參考（台股 1000、美股 1） |
| `supports_fractional` | `INTEGER` | NO | `1` | 支援零股／碎股（`0`/`1`） |
| `is_watched` | `INTEGER` | NO | `1` | 是否納入行情監控清單 |
| `created_at_utc` | `TEXT` | NO | - | 建立時間 |
| `updated_at_utc` | `TEXT` | NO | - | 更新時間 |

---

### 4.3 資料匯入、委託與成交紀錄

#### 9. `import_batches`
- **Purpose**：記錄 CSV、Excel、成交 Email 與手動批次匯入歷程，防止重複匯入並提供稽核追溯。
- **Primary Key**：`id`
- **Foreign Keys**：`account_id -> broker_accounts.id (ON DELETE RESTRICT)`, `imported_by -> users.id (ON DELETE SET NULL)`
- **Unique Constraints**：`UQ_import_batches_hash (environment, account_id, source_type, content_sha256)`（允許重匯標記覆寫時由版本區分，預設防重複檔案）
- **Indexes**：`IX_import_batches_account_time (account_id, created_at_utc)`
- **Related Requirement IDs**：`FR-003`, `FR-013`, `NFR-003`, `NFR-008`, `NFR-014`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `id` | `TEXT` (UUID) | NO | - | PK |
| `environment` | `TEXT` | NO | - | `mock`/`prod` |
| `account_id` | `TEXT` (UUID) | NO | - | FK -> `broker_accounts.id` |
| `source_type` | `TEXT` | NO | - | `CSV`/`EXCEL`/`EMAIL`/`MANUAL` |
| `source_name` | `TEXT` | NO | - | 檔名或信件主旨摘要（遮罩個資） |
| `content_sha256` | `TEXT` | NO | - | 原始內容雜湊，用於偵測重複匯入 |
| `status` | `TEXT` | NO | - | `PENDING`/`COMPLETED`/`PARTIAL`/`FAILED` |
| `total_rows` | `INTEGER` | NO | `0` | `>= 0` |
| `inserted_rows` | `INTEGER` | NO | `0` | `>= 0` |
| `duplicate_rows` | `INTEGER` | NO | `0` | `>= 0` |
| `error_rows` | `INTEGER` | NO | `0` | `>= 0` |
| `error_summary_json` | `TEXT` | YES | `NULL` | 失敗列錯誤摘要 |
| `imported_by` | `TEXT` (UUID) | YES | `NULL` | FK -> `users.id` |
| `created_at_utc` | `TEXT` | NO | - | 匯入時間 |

#### 10. `orders`
- **Purpose**：唯讀記錄委託單基本資訊與最新累計成交狀態。
- **Primary Key**：`id`
- **Foreign Keys**：`account_id -> broker_accounts.id (ON DELETE RESTRICT)`, `instrument_id -> instruments.id (ON DELETE RESTRICT)`
- **Unique Constraints**：`UQ_orders_ext_id (environment, account_id, source, external_order_id)`
- **Indexes**：`IX_orders_account_status (account_id, status, ordered_at_utc)`, `IX_orders_symbol_date (instrument_id, trade_date)`
- **Related Requirement IDs**：`FR-002`, `FR-010`, `NFR-003`, `NFR-014`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `id` | `TEXT` (UUID) | NO | - | PK |
| `environment` | `TEXT` | NO | - | `mock`/`prod` |
| `account_id` | `TEXT` (UUID) | NO | - | FK -> `broker_accounts.id` |
| `instrument_id` | `TEXT` (UUID) | NO | - | FK -> `instruments.id` |
| `source` | `TEXT` | NO | - | 資料來源（`MOCK_API` 等） |
| `external_order_id` | `TEXT` | NO | - | 券商委託編號 |
| `side` | `TEXT` | NO | - | `CHECK (side IN ('BUY','SELL'))` |
| `order_price` | `DEC_TEXT` | YES | `NULL` | 委託價（市價單可為 `NULL`） |
| `order_quantity` | `DEC_TEXT` | NO | - | 委託股數 `> 0` |
| `filled_quantity` | `DEC_TEXT` | NO | `'0'` | 累計已成交股數 `>= 0` |
| `avg_filled_price` | `DEC_TEXT` | YES | `NULL` | 累計加權成交均價 |
| `currency` | `TEXT` | NO | - | 委託幣別 |
| `status` | `TEXT` | NO | `'UNCONFIRMED'` | `OPEN`/`PARTIALLY_FILLED`/`FILLED`/`CANCELLED`/`REJECTED`/`UNCONFIRMED` |
| `trade_date` | `TEXT` | NO | - | 交易所日期 `YYYY-MM-DD` |
| `ordered_at_utc` | `TEXT` | NO | - | 委託發生時間 UTC |
| `received_at_utc` | `TEXT` | NO | - | IMS 接收時間 UTC |
| `updated_at_utc` | `TEXT` | NO | - | 最後狀態更新時間 UTC |

#### 11. `order_status_history`
- **Purpose**：不可變記錄每筆委託之狀態變更歷程。
- **Primary Key**：`id`
- **Foreign Keys**：`order_id -> orders.id (ON DELETE CASCADE)`
- **Unique Constraints**：None（可選 `UQ_order_hist_seq (order_id, sequence_no)`）
- **Indexes**：`IX_order_hist_order_time (order_id, occurred_at_utc)`
- **Related Requirement IDs**：`FR-002`, `NFR-008`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `id` | `TEXT` (UUID) | NO | - | PK |
| `order_id` | `TEXT` (UUID) | NO | - | FK -> `orders.id` |
| `sequence_no` | `INTEGER` | NO | - | 同一委託單調遞增序號 |
| `previous_status` | `TEXT` | YES | `NULL` | 變更前狀態 |
| `new_status` | `TEXT` | NO | - | 變更後狀態 |
| `filled_quantity_snapshot` | `DEC_TEXT` | NO | `'0'` | 當下累計成交量 |
| `reason` | `TEXT` | YES | `NULL` | 拒絕／取消／變更說明 |
| `source` | `TEXT` | NO | - | 事件來源 |
| `occurred_at_utc` | `TEXT` | NO | - | 事件發生時間 UTC |
| `received_at_utc` | `TEXT` | NO | - | IMS 接收時間 UTC |

#### 12. `executions`
- **Purpose**：儲存不可變原始成交事件，透過唯一約束達成嚴格去重與部分成交累計依據。
- **Primary Key**：`id`
- **Foreign Keys**：`account_id -> broker_accounts.id (ON DELETE RESTRICT)`, `order_id -> orders.id (ON DELETE SET NULL)`, `instrument_id -> instruments.id (ON DELETE RESTRICT)`, `import_batch_id -> import_batches.id (ON DELETE SET NULL)`
- **Unique Constraints**：`UQ_executions_dedup (environment, account_id, source, external_execution_id)`
- **Indexes**：`IX_executions_account_time (account_id, executed_at_utc)`, `IX_executions_order (order_id)`, `IX_executions_instrument_date (instrument_id, trade_date)`
- **Related Requirement IDs**：`FR-003`, `FR-005`, `NFR-002`, `NFR-003`, `NFR-014`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `id` | `TEXT` (UUID) | NO | - | PK |
| `environment` | `TEXT` | NO | - | `mock`/`prod` |
| `account_id` | `TEXT` (UUID) | NO | - | FK -> `broker_accounts.id` |
| `order_id` | `TEXT` (UUID) | YES | `NULL` | FK -> `orders.id`（手動／匯入無委託單時可空） |
| `instrument_id` | `TEXT` (UUID) | NO | - | FK -> `instruments.id` |
| `import_batch_id` | `TEXT` (UUID) | YES | `NULL` | FK -> `import_batches.id` |
| `source` | `TEXT` | NO | - | `MOCK_API`/`BROKER_API`/`CSV`/`EXCEL`/`EMAIL`/`MANUAL` |
| `external_execution_id` | `TEXT` | NO | - | 成交編號（匯入無編號時以決定性指紋鍵生成並標註） |
| `side` | `TEXT` | NO | - | `CHECK (side IN ('BUY','SELL'))` |
| `price` | `DEC_TEXT` | NO | - | 成交單價 `> 0` |
| `quantity` | `DEC_TEXT` | NO | - | 成交股數 `> 0`（支援零股／碎股） |
| `gross_amount` | `DEC_TEXT` | NO | - | 成交金額（`price * quantity` 精確值） |
| `fee_amount` | `DEC_TEXT` | YES | `NULL` | 手續費；未知為 `NULL`，禁填 0 |
| `fee_status` | `TEXT` | NO | `'UNKNOWN'` | `CHECK (fee_status IN ('ACTUAL','ESTIMATED','UNKNOWN'))` |
| `tax_amount` | `DEC_TEXT` | YES | `NULL` | 交易稅；買進可標實際 0，未知則為 `NULL` |
| `tax_status` | `TEXT` | NO | `'UNKNOWN'` | `CHECK (tax_status IN ('ACTUAL','ESTIMATED','UNKNOWN'))` |
| `currency` | `TEXT` | NO | - | 交易幣別（`TWD`, `USD` 等） |
| `trade_date` | `TEXT` | NO | - | 交易所成交日期 `YYYY-MM-DD` |
| `settlement_date` | `TEXT` | YES | `NULL` | 交割日期 `YYYY-MM-DD` |
| `executed_at_utc` | `TEXT` | NO | - | 成交發生時間 UTC |
| `received_at_utc` | `TEXT` | NO | - | IMS 接收時間 UTC |
| `is_superseded` | `INTEGER` | NO | `0` | 若經修正標記為 `1`，原紀錄仍保留供稽核 |
| `created_at_utc` | `TEXT` | NO | - | 寫入時間 UTC |

#### 13. `execution_corrections`
- **Purpose**：記錄券商或使用者對原始成交之修正、沖正或更正歷程，確保原成交不可覆寫且完全可追溯。
- **Primary Key**：`id`
- **Foreign Keys**：`original_execution_id -> executions.id (ON DELETE RESTRICT)`, `replacement_execution_id -> executions.id (ON DELETE SET NULL)`
- **Unique Constraints**：`UQ_exec_corr_ext (original_execution_id, external_correction_id)`
- **Indexes**：`IX_exec_corr_orig (original_execution_id, occurred_at_utc)`
- **Related Requirement IDs**：`FR-003`, `NFR-003`, `NFR-008`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `id` | `TEXT` (UUID) | NO | - | PK |
| `original_execution_id` | `TEXT` (UUID) | NO | - | FK -> `executions.id` |
| `replacement_execution_id` | `TEXT` (UUID) | YES | `NULL` | 若產生更正後新成交則指向之 |
| `external_correction_id` | `TEXT` | YES | `NULL` | 外部更正事件編號 |
| `correction_type` | `TEXT` | NO | - | `AMEND`/`CANCEL`/`FEE_FINALIZE`/`MANUAL_ADJUST` |
| `before_snapshot_json` | `TEXT` | NO | - | 修正前欄位快照 |
| `after_snapshot_json` | `TEXT` | NO | - | 修正後欄位快照 |
| `reason` | `TEXT` | NO | - | 修正原因 |
| `occurred_at_utc` | `TEXT` | NO | - | 事件發生時間 UTC |
| `received_at_utc` | `TEXT` | NO | - | IMS 接收時間 UTC |

#### 14. `transactions`
- **Purpose**：統一帳務總帳（Ledger），收斂成交、定期定額、股票移轉、股息再投入與公司行動對持股成本之原子流水，作為歷史成本可重算之單一真實來源。
- **Primary Key**：`id`
- **Foreign Keys**：`account_id -> broker_accounts.id (ON DELETE RESTRICT)`, `instrument_id -> instruments.id (ON DELETE RESTRICT)`, `execution_id -> executions.id (ON DELETE RESTRICT)`, `dividend_id -> dividends.id (ON DELETE RESTRICT)`, `corporate_action_id -> corporate_actions.id (ON DELETE RESTRICT)`
- **Unique Constraints**：`UQ_transactions_exec (execution_id)`（當非空時）
- **Indexes**：`IX_transactions_replay (environment, account_id, instrument_id, effective_at_utc, sequence_no)`
- **Related Requirement IDs**：`FR-003`, `FR-005`, `FR-006`, `FR-007`, `FR-011`, `FR-013`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `id` | `TEXT` (UUID) | NO | - | PK |
| `environment` | `TEXT` | NO | - | `mock`/`prod` |
| `account_id` | `TEXT` (UUID) | NO | - | FK -> `broker_accounts.id` |
| `instrument_id` | `TEXT` (UUID) | NO | - | FK -> `instruments.id` |
| `tx_type` | `TEXT` | NO | - | `BUY`/`SELL`/`DCA_BUY`/`TRANSFER_IN`/`TRANSFER_OUT`/`DRIP`/`SPLIT_ADJUST`/`REVERSAL` |
| `execution_id` | `TEXT` (UUID) | YES | `NULL` | FK -> `executions.id` |
| `dividend_id` | `TEXT` (UUID) | YES | `NULL` | FK -> `dividends.id` |
| `corporate_action_id` | `TEXT` (UUID) | YES | `NULL` | FK -> `corporate_actions.id` |
| `quantity_delta` | `DEC_TEXT` | NO | - | 股數增減（買入正、賣出負） |
| `unit_price` | `DEC_TEXT` | YES | `NULL` | 交易單價（移轉缺成本可為 `NULL`） |
| `fee_amount` | `DEC_TEXT` | YES | `NULL` | 手續費（未知為 `NULL`） |
| `fee_status` | `TEXT` | NO | `'UNKNOWN'` | `ACTUAL`/`ESTIMATED`/`UNKNOWN` |
| `tax_amount` | `DEC_TEXT` | YES | `NULL` | 交易稅（未知為 `NULL`） |
| `tax_status` | `TEXT` | NO | `'UNKNOWN'` | `ACTUAL`/`ESTIMATED`/`UNKNOWN` |
| `net_cash_amount` | `DEC_TEXT` | YES | `NULL` | 淨收付金額（缺費時為 `NULL`） |
| `currency` | `TEXT` | NO | - | 交易幣別 |
| `fx_rate_to_base` | `DEC_TEXT` | YES | `NULL` | 交易日換算基準幣別匯率（未知為 `NULL`） |
| `fx_rate_status` | `TEXT` | NO | `'UNKNOWN'` | `ACTUAL`/`REFERENCE`/`UNKNOWN`/`NOT_APPLICABLE` |
| `trade_date` | `TEXT` | NO | - | 交易所日期 `YYYY-MM-DD` |
| `effective_at_utc` | `TEXT` | NO | - | 帳務生效時間 UTC（重算排序鍵） |
| `sequence_no` | `INTEGER` | NO | - | 同時間點確定性排序序號 |
| `is_voided` | `INTEGER` | NO | `0` | 沖正標記（`0`/`1`） |
| `notes` | `TEXT` | YES | `NULL` | 備註 |
| `created_at_utc` | `TEXT` | NO | - | 寫入時間 UTC |

---

### 4.4 批次成本、FIFO、加權平均、持股與對帳

#### 15. `tax_lots`
- **Purpose**：追蹤每批買進紀錄（含定期定額、DRIP、股票轉入）之原始成本、調整後股數與剩餘股數，支援歷史買進成本比較與 FIFO 分配。
- **Primary Key**：`id`
- **Foreign Keys**：`account_id -> broker_accounts.id (ON DELETE RESTRICT)`, `instrument_id -> instruments.id (ON DELETE RESTRICT)`, `open_transaction_id -> transactions.id (ON DELETE RESTRICT)`
- **Unique Constraints**：`UQ_tax_lots_tx (open_transaction_id)`
- **Indexes**：`IX_tax_lots_fifo_open (account_id, instrument_id, is_closed, acquired_at_utc)`
- **Related Requirement IDs**：`FR-005`, `FR-006`, `FR-007`, `CALC-001`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `id` | `TEXT` (UUID) | NO | - | PK |
| `environment` | `TEXT` | NO | - | `mock`/`prod` |
| `account_id` | `TEXT` (UUID) | NO | - | FK -> `broker_accounts.id` |
| `instrument_id` | `TEXT` (UUID) | NO | - | FK -> `instruments.id` |
| `open_transaction_id` | `TEXT` (UUID) | NO | - | FK -> `transactions.id` |
| `acquired_date` | `TEXT` | NO | - | 買進交易所日期 `YYYY-MM-DD` |
| `acquired_at_utc` | `TEXT` | NO | - | 買進時間 UTC（FIFO 排序鍵） |
| `original_quantity` | `DEC_TEXT` | NO | - | 原始買進股數 `> 0` |
| `adjusted_quantity` | `DEC_TEXT` | NO | - | 經股票分割／公司行動調整後股數 `> 0` |
| `remaining_quantity` | `DEC_TEXT` | NO | - | 目前剩餘股數 `>= 0` |
| `original_unit_price` | `DEC_TEXT` | YES | `NULL` | 原始買進單價 |
| `total_cost_basis` | `DEC_TEXT` | YES | `NULL` | 含費總成本（缺成本或費用時為 `NULL`） |
| `remaining_cost_basis` | `DEC_TEXT` | YES | `NULL` | 剩餘持股對應成本 |
| `cost_per_share` | `DEC_TEXT` | YES | `NULL` | 調整後每股持有成本 |
| `cost_basis_status` | `TEXT` | NO | `'UNKNOWN'` | `ACTUAL`/`ESTIMATED`/`UNKNOWN` |
| `currency` | `TEXT` | NO | - | 成本幣別 |
| `is_closed` | `INTEGER` | NO | `0` | 剩餘股數為 0 時標記 `1` |
| `formula_version` | `TEXT` | NO | - | 計算引擎公式版本 |
| `updated_at_utc` | `TEXT` | NO | - | 更新時間 UTC |

#### 16. `fifo_allocations`
- **Purpose**：記錄每筆賣出／轉出交易依 FIFO 順序從特定 `tax_lots` 扣減之股數、已出售成本與單批已實現損益（與加權平均完全分離）。
- **Primary Key**：`id`
- **Foreign Keys**：`sell_transaction_id -> transactions.id (ON DELETE RESTRICT)`, `tax_lot_id -> tax_lots.id (ON DELETE RESTRICT)`
- **Unique Constraints**：`UQ_fifo_alloc_pair (sell_transaction_id, tax_lot_id, formula_version)`
- **Indexes**：`IX_fifo_alloc_sell (sell_transaction_id)`, `IX_fifo_alloc_lot (tax_lot_id)`
- **Related Requirement IDs**：`FR-007`, `CALC-001`, `NFR-002`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `id` | `TEXT` (UUID) | NO | - | PK |
| `sell_transaction_id` | `TEXT` (UUID) | NO | - | FK -> `transactions.id` |
| `tax_lot_id` | `TEXT` (UUID) | NO | - | FK -> `tax_lots.id` |
| `allocated_quantity` | `DEC_TEXT` | NO | - | 扣減股數 `> 0` |
| `allocated_cost_basis` | `DEC_TEXT` | YES | `NULL` | 已出售持股成本（未知為 `NULL`） |
| `proceeds_net` | `DEC_TEXT` | YES | `NULL` | 對應比例之賣出淨收入 |
| `realized_pnl` | `DEC_TEXT` | YES | `NULL` | `proceeds_net - allocated_cost_basis` |
| `pnl_status` | `TEXT` | NO | `'UNKNOWN'` | `ACTUAL`/`ESTIMATED`/`UNKNOWN` |
| `currency` | `TEXT` | NO | - | 幣別 |
| `formula_version` | `TEXT` | NO | - | 計算公式版本 |
| `calculated_at_utc` | `TEXT` | NO | - | 計算時間 UTC |

#### 17. `weighted_avg_cost_ledger`
- **Purpose**：獨立記錄加權平均成本法之逐筆變動與已實現損益流水，嚴格禁止與 FIFO 混用。
- **Primary Key**：`id`
- **Foreign Keys**：`account_id -> broker_accounts.id (ON DELETE RESTRICT)`, `instrument_id -> instruments.id (ON DELETE RESTRICT)`, `transaction_id -> transactions.id (ON DELETE RESTRICT)`
- **Unique Constraints**：`UQ_wac_tx_ver (transaction_id, formula_version)`
- **Indexes**：`IX_wac_account_inst_time (account_id, instrument_id, effective_at_utc)`
- **Related Requirement IDs**：`FR-007`, `CALC-001`, `NFR-002`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `id` | `TEXT` (UUID) | NO | - | PK |
| `environment` | `TEXT` | NO | - | `mock`/`prod` |
| `account_id` | `TEXT` (UUID) | NO | - | FK -> `broker_accounts.id` |
| `instrument_id` | `TEXT` (UUID) | NO | - | FK -> `instruments.id` |
| `transaction_id` | `TEXT` (UUID) | NO | - | FK -> `transactions.id` |
| `effective_at_utc` | `TEXT` | NO | - | 對應交易生效時間 UTC |
| `qty_after` | `DEC_TEXT` | NO | - | 變動後剩餘持股股數 `>= 0` |
| `total_cost_after` | `DEC_TEXT` | YES | `NULL` | 變動後剩餘持股總成本 |
| `avg_unit_cost_after` | `DEC_TEXT` | YES | `NULL` | 變動後加權平均持有成本 |
| `disposed_cost_basis` | `DEC_TEXT` | YES | `NULL` | 賣出時已出售持股成本 |
| `realized_pnl` | `DEC_TEXT` | YES | `NULL` | 賣出時已實現損益 |
| `calc_status` | `TEXT` | NO | `'UNKNOWN'` | `ACTUAL`/`ESTIMATED`/`UNKNOWN` |
| `currency` | `TEXT` | NO | - | 幣別 |
| `formula_version` | `TEXT` | NO | - | 計算公式版本 |
| `calculated_at_utc` | `TEXT` | NO | - | 計算時間 UTC |

#### 18. `positions`
- **Purpose**：儲存目前持股即時彙總，分別獨立呈現「IMS 加權平均」、「IMS FIFO」與「券商回報成本」，並包含即時市值與未實現／已實現／今日損益。
- **Primary Key**：`id`
- **Foreign Keys**：`account_id -> broker_accounts.id (ON DELETE RESTRICT)`, `instrument_id -> instruments.id (ON DELETE RESTRICT)`
- **Unique Constraints**：`UQ_positions_acct_inst (environment, account_id, instrument_id)`
- **Indexes**：`IX_positions_env_qty (environment, account_id, holding_quantity)`
- **Related Requirement IDs**：`FR-005`, `FR-007`, `FR-010`, `CALC-001`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `id` | `TEXT` (UUID) | NO | - | PK |
| `environment` | `TEXT` | NO | - | `mock`/`prod` |
| `account_id` | `TEXT` (UUID) | NO | - | FK -> `broker_accounts.id` |
| `instrument_id` | `TEXT` (UUID) | NO | - | FK -> `instruments.id` |
| `currency` | `TEXT` | NO | - | 標的計價幣別 |
| `holding_quantity` | `DEC_TEXT` | NO | `'0'` | IMS 計算持有股數 |
| `available_quantity` | `DEC_TEXT` | YES | `NULL` | 可用股數（未知為 `NULL`） |
| `wac_remaining_cost` | `DEC_TEXT` | YES | `NULL` | IMS 加權平均剩餘總成本 |
| `wac_avg_cost` | `DEC_TEXT` | YES | `NULL` | IMS 加權平均每股成本 |
| `wac_unrealized_pnl` | `DEC_TEXT` | YES | `NULL` | 加權平均未實現損益 |
| `wac_unrealized_return_pct` | `DEC_TEXT` | YES | `NULL` | 加權平均未實現報酬率（%） |
| `wac_realized_pnl_cum` | `DEC_TEXT` | YES | `NULL` | 加權平均累計已實現損益 |
| `fifo_remaining_cost` | `DEC_TEXT` | YES | `NULL` | IMS FIFO 剩餘總成本 |
| `fifo_avg_cost` | `DEC_TEXT` | YES | `NULL` | IMS FIFO 剩餘平均成本 |
| `fifo_unrealized_pnl` | `DEC_TEXT` | YES | `NULL` | FIFO 未實現損益 |
| `fifo_unrealized_return_pct` | `DEC_TEXT` | YES | `NULL` | FIFO 未實現報酬率（%） |
| `fifo_realized_pnl_cum` | `DEC_TEXT` | YES | `NULL` | FIFO 累計已實現損益 |
| `broker_reported_quantity` | `DEC_TEXT` | YES | `NULL` | 券商回報股數（與 IMS 分離） |
| `broker_reported_avg_cost` | `DEC_TEXT` | YES | `NULL` | 券商回報成本（與 IMS 分離） |
| `reconciliation_status` | `TEXT` | NO | `'UNKNOWN'` | `MATCHED`/`MISMATCH`/`UNKNOWN` |
| `latest_price` | `DEC_TEXT` | YES | `NULL` | 計算所採之最新股價 |
| `market_value` | `DEC_TEXT` | YES | `NULL` | 目前市值 |
| `daily_pnl` | `DEC_TEXT` | YES | `NULL` | 今日損益 |
| `calc_status` | `TEXT` | NO | `'UNKNOWN'` | `ACTUAL`/`ESTIMATED`/`UNKNOWN` |
| `formula_version` | `TEXT` | NO | - | 計算公式版本 |
| `quote_updated_at_utc` | `TEXT` | YES | `NULL` | 報價來源時間 UTC |
| `updated_at_utc` | `TEXT` | NO | - | 更新時間 UTC |

#### 19. `position_snapshots`
- **Purpose**：每日／定期保存持股與資產淨值歷史快照，支撐歷史資產變化圖、區間報酬與最大回撤分析。
- **Primary Key**：`id`
- **Foreign Keys**：`account_id -> broker_accounts.id (ON DELETE RESTRICT)`, `instrument_id -> instruments.id (ON DELETE RESTRICT)`
- **Unique Constraints**：`UQ_pos_snap_day (environment, account_id, instrument_id, snapshot_date)`
- **Indexes**：`IX_pos_snap_date (environment, snapshot_date)`
- **Related Requirement IDs**：`FR-006`, `FR-010`, `FR-012`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `id` | `TEXT` (UUID) | NO | - | PK |
| `environment` | `TEXT` | NO | - | `mock`/`prod` |
| `account_id` | `TEXT` (UUID) | NO | - | FK -> `broker_accounts.id` |
| `instrument_id` | `TEXT` (UUID) | NO | - | FK -> `instruments.id` |
| `snapshot_date` | `TEXT` | NO | - | 快照日期 `YYYY-MM-DD`（交易所日結日） |
| `holding_quantity` | `DEC_TEXT` | NO | - | 當日持有股數 |
| `close_price` | `DEC_TEXT` | YES | `NULL` | 當日收盤價 |
| `market_value` | `DEC_TEXT` | YES | `NULL` | 原幣別市值 |
| `wac_remaining_cost` | `DEC_TEXT` | YES | `NULL` | 當日加權平均剩餘成本 |
| `fifo_remaining_cost` | `DEC_TEXT` | YES | `NULL` | 當日 FIFO 剩餘成本 |
| `wac_unrealized_pnl` | `DEC_TEXT` | YES | `NULL` | 當日未實現損益（加權平均） |
| `currency` | `TEXT` | NO | - | 原幣別 |
| `fx_rate_to_twd` | `DEC_TEXT` | YES | `NULL` | 換算 TWD 參考匯率（未知為 `NULL`） |
| `formula_version` | `TEXT` | NO | - | 公式版本 |
| `created_at_utc` | `TEXT` | NO | - | 快照建立時間 UTC |

#### 20. `broker_reconciliations`
- **Purpose**：記錄券商庫存與 IMS 計算庫存的差異核對歷史，不覆蓋原始交易紀錄。
- **Primary Key**：`id`
- **Foreign Keys**：`account_id -> broker_accounts.id (ON DELETE RESTRICT)`, `instrument_id -> instruments.id (ON DELETE RESTRICT)`
- **Unique Constraints**：None
- **Indexes**：`IX_reconcile_account_time (account_id, checked_at_utc)`, `IX_reconcile_status (status)`
- **Related Requirement IDs**：`FR-005`, `NFR-003`, `NFR-008`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `id` | `TEXT` (UUID) | NO | - | PK |
| `environment` | `TEXT` | NO | - | `mock`/`prod` |
| `account_id` | `TEXT` (UUID) | NO | - | FK -> `broker_accounts.id` |
| `instrument_id` | `TEXT` (UUID) | NO | - | FK -> `instruments.id` |
| `ims_quantity` | `DEC_TEXT` | NO | - | IMS 計算股數 |
| `broker_quantity` | `DEC_TEXT` | YES | `NULL` | 券商回報股數 |
| `quantity_diff` | `DEC_TEXT` | YES | `NULL` | `broker_quantity - ims_quantity` |
| `ims_wac_cost` | `DEC_TEXT` | YES | `NULL` | IMS 加權平均成本 |
| `broker_avg_cost` | `DEC_TEXT` | YES | `NULL` | 券商回報平均成本 |
| `cost_diff` | `DEC_TEXT` | YES | `NULL` | 成本差額 |
| `status` | `TEXT` | NO | - | `MATCHED`/`MISMATCH`/`RESOLVED` |
| `source` | `TEXT` | NO | - | 券商快照來源 |
| `notes` | `TEXT` | YES | `NULL` | 人工確認或差異說明 |
| `checked_at_utc` | `TEXT` | NO | - | 核對時間 UTC |

---

### 4.5 行情、匯率、股息、公司行動與績效

#### 21. `latest_quotes`
- **Purpose**：儲存各監控標的最新報價與透明性元資料（來源、即時／延遲／過期狀態、交易所範圍、市場時段）。
- **Primary Key**：`instrument_id`
- **Foreign Keys**：`instrument_id -> instruments.id (ON DELETE CASCADE)`
- **Unique Constraints**：PK
- **Indexes**：`IX_latest_quotes_stale (is_stale, received_at_utc)`, `IX_latest_quotes_source (source)`
- **Related Requirement IDs**：`FR-004`, `FR-010`, `NFR-014`, `NFR-016`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `instrument_id` | `TEXT` (UUID) | NO | - | PK & FK -> `instruments.id` |
| `environment` | `TEXT` | NO | - | `mock`/`prod` |
| `source` | `TEXT` | NO | - | 如 `MOCK_QUOTE`, `TWSE_PUBLIC`, `ALPACA_BASIC`, `TAISHIN_NOVA` |
| `exchange_scope` | `TEXT` | NO | - | `FULL_MARKET`/`PARTIAL_EXCHANGE_IEX`/`MOCK`/`UNKNOWN` |
| `last_price` | `DEC_TEXT` | YES | `NULL` | 最新成交價 |
| `open_price` | `DEC_TEXT` | YES | `NULL` | 開盤價 |
| `high_price` | `DEC_TEXT` | YES | `NULL` | 最高價 |
| `low_price` | `DEC_TEXT` | YES | `NULL` | 最低價 |
| `prev_close_price` | `DEC_TEXT` | YES | `NULL` | 昨日收盤價 |
| `change_amount` | `DEC_TEXT` | YES | `NULL` | 漲跌金額 |
| `change_pct` | `DEC_TEXT` | YES | `NULL` | 漲跌百分比（%） |
| `volume` | `DEC_TEXT` | YES | `NULL` | 成交量 |
| `currency` | `TEXT` | NO | - | 報價幣別 |
| `freshness_status` | `TEXT` | NO | `'UNKNOWN'` | `REALTIME`/`DELAYED`/`END_OF_DAY`/`MOCK`/`UNKNOWN` |
| `delay_seconds` | `INTEGER` | YES | `NULL` | 已知延遲秒數（未知為 `NULL`） |
| `market_session` | `TEXT` | NO | `'UNKNOWN'` | `PRE_MARKET`/`REGULAR`/`POST_MARKET`/`CLOSED`/`UNKNOWN` |
| `is_stale` | `INTEGER` | NO | `0` | 超過過期門檻標記 `1`，阻擋一般股價通知 |
| `trade_date` | `TEXT` | YES | `NULL` | 交易所日期 `YYYY-MM-DD` |
| `quote_time_utc` | `TEXT` | YES | `NULL` | 行情原始時間 UTC |
| `received_at_utc` | `TEXT` | NO | - | IMS 接收時間 UTC |

#### 22. `historical_quotes`
- **Purpose**：保存日線與區間歷史行情 OHLCV，供歷史股價與買進成本比較圖及績效分析使用。
- **Primary Key**：`id`
- **Foreign Keys**：`instrument_id -> instruments.id (ON DELETE CASCADE)`
- **Unique Constraints**：`UQ_hist_quotes_bar (instrument_id, timeframe, trade_date, source)`
- **Indexes**：`IX_hist_quotes_lookup (instrument_id, timeframe, trade_date)`
- **Related Requirement IDs**：`FR-004`, `FR-006`, `FR-012`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `id` | `TEXT` (UUID) | NO | - | PK |
| `instrument_id` | `TEXT` (UUID) | NO | - | FK -> `instruments.id` |
| `timeframe` | `TEXT` | NO | `'1D'` | `1D`/`1W`/`1M` |
| `trade_date` | `TEXT` | NO | - | 交易所日期 `YYYY-MM-DD` |
| `open_price` | `DEC_TEXT` | YES | `NULL` | 開盤價 |
| `high_price` | `DEC_TEXT` | YES | `NULL` | 最高價 |
| `low_price` | `DEC_TEXT` | YES | `NULL` | 最低價 |
| `close_price` | `DEC_TEXT` | NO | - | 收盤價 |
| `adjusted_close` | `DEC_TEXT` | YES | `NULL` | 還原收盤價（可選） |
| `volume` | `DEC_TEXT` | YES | `NULL` | 成交量 |
| `currency` | `TEXT` | NO | - | 幣別 |
| `source` | `TEXT` | NO | - | 資料來源 |
| `received_at_utc` | `TEXT` | NO | - | 接收時間 UTC |

#### 23. `exchange_rates`
- **Purpose**：儲存多幣別歷史與最新匯率（如 `USD/TWD`），支援雙幣別損益與匯率損益計算。
- **Primary Key**：`id`
- **Foreign Keys**：None
- **Unique Constraints**：`UQ_fx_pair_date_src (base_currency, quote_currency, rate_date, source)`
- **Indexes**：`IX_fx_latest (base_currency, quote_currency, rate_date)`
- **Related Requirement IDs**：`FR-007`, `FR-012`, `NFR-002`, `NFR-014`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `id` | `TEXT` (UUID) | NO | - | PK |
| `base_currency` | `TEXT` | NO | - | 如 `USD` |
| `quote_currency` | `TEXT` | NO | - | 如 `TWD` |
| `rate` | `DEC_TEXT` | NO | - | 精確匯率 `> 0` |
| `rate_type` | `TEXT` | NO | `'REFERENCE'` | `SPOT`/`REFERENCE`/`MANUAL`/`MOCK` |
| `source` | `TEXT` | NO | - | 匯率來源名稱 |
| `rate_date` | `TEXT` | NO | - | 匯率基準日期 `YYYY-MM-DD` |
| `observed_at_utc` | `TEXT` | NO | - | 匯率發布時間 UTC |
| `received_at_utc` | `TEXT` | NO | - | IMS 接收時間 UTC |

#### 24. `dividends`
- **Purpose**：管理除權息排程、預估與實際入帳股息、預扣稅、股息再投入（DRIP）與年度股息統計。
- **Primary Key**：`id`
- **Foreign Keys**：`account_id -> broker_accounts.id (ON DELETE RESTRICT)`, `instrument_id -> instruments.id (ON DELETE RESTRICT)`
- **Unique Constraints**：`UQ_dividends_acct_ex (environment, account_id, instrument_id, ex_dividend_date, dividend_type)`
- **Indexes**：`IX_dividends_dates (ex_dividend_date, payment_date)`, `IX_dividends_status (account_id, status)`
- **Related Requirement IDs**：`FR-007`, `FR-008`, `FR-011`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `id` | `TEXT` (UUID) | NO | - | PK |
| `environment` | `TEXT` | NO | - | `mock`/`prod` |
| `account_id` | `TEXT` (UUID) | NO | - | FK -> `broker_accounts.id` |
| `instrument_id` | `TEXT` (UUID) | NO | - | FK -> `instruments.id` |
| `dividend_type` | `TEXT` | NO | `'CASH'` | `CASH`/`STOCK`/`DRIP` |
| `ex_dividend_date` | `TEXT` | NO | - | 除權息日 `YYYY-MM-DD` |
| `payment_date` | `TEXT` | YES | `NULL` | 股息發放日 `YYYY-MM-DD` |
| `eligible_quantity` | `DEC_TEXT` | YES | `NULL` | 參與除權息股數 |
| `cash_per_share` | `DEC_TEXT` | YES | `NULL` | 每股現金股利 |
| `estimated_gross_amount` | `DEC_TEXT` | YES | `NULL` | 預估股息總額 |
| `actual_gross_amount` | `DEC_TEXT` | YES | `NULL` | 實際入帳前毛額 |
| `withholding_tax` | `DEC_TEXT` | YES | `NULL` | 預扣稅／補充保費（未知為 `NULL`） |
| `actual_net_amount` | `DEC_TEXT` | YES | `NULL` | 實際入帳淨額（僅 `PAID` 狀態計入實領） |
| `currency` | `TEXT` | NO | - | 配息幣別 |
| `fx_rate_to_base` | `DEC_TEXT` | YES | `NULL` | 入帳匯率（未知為 `NULL`） |
| `is_reinvested` | `INTEGER` | NO | `0` | 是否股息再投入（`0`/`1`） |
| `status` | `TEXT` | NO | `'ESTIMATED'` | `ESTIMATED`/`CONFIRMED`/`PAID` |
| `source` | `TEXT` | NO | - | 資料來源（`MANUAL`/`IMPORT`/`MOCK` 等） |
| `created_at_utc` | `TEXT` | NO | - | 建立時間 UTC |
| `updated_at_utc` | `TEXT` | NO | - | 更新時間 UTC |

#### 25. `corporate_actions`
- **Purpose**：記錄股票分割、反向分割、減資、合併與股票股利事件，支援批次成本與股數可追溯調整。
- **Primary Key**：`id`
- **Foreign Keys**：`instrument_id -> instruments.id (ON DELETE RESTRICT)`
- **Unique Constraints**：`UQ_corp_action (environment, instrument_id, action_type, effective_date)`
- **Indexes**：`IX_corp_action_inst_date (instrument_id, effective_date)`
- **Related Requirement IDs**：`FR-005`, `FR-011`, `NFR-002`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `id` | `TEXT` (UUID) | NO | - | PK |
| `environment` | `TEXT` | NO | - | `mock`/`prod` |
| `instrument_id` | `TEXT` (UUID) | NO | - | FK -> `instruments.id` |
| `action_type` | `TEXT` | NO | - | `SPLIT`/`REVERSE_SPLIT`/`STOCK_DIVIDEND`/`CAPITAL_REDUCTION`/`MERGER` |
| `effective_date` | `TEXT` | NO | - | 生效日期 `YYYY-MM-DD` |
| `ratio_numerator` | `DEC_TEXT` | NO | - | 新股分子 `> 0`（如 2-for-1 為 `2`） |
| `ratio_denominator` | `DEC_TEXT` | NO | - | 舊股分母 `> 0`（如 2-for-1 為 `1`） |
| `status` | `TEXT` | NO | `'PENDING'` | `PENDING`/`APPLIED`/`REVERTED` |
| `source` | `TEXT` | NO | - | 來源 |
| `notes` | `TEXT` | YES | `NULL` | 說明 |
| `created_at_utc` | `TEXT` | NO | - | 建立時間 UTC |

#### 26. `portfolio_performance_metrics`
- **Purpose**：儲存定期計算之多期間報酬（日／週／月／季／年）、含股息總報酬、匯率損益、XIRR、TWR、持股集中度與歷史最大回撤結果。
- **Primary Key**：`id`
- **Foreign Keys**：`account_id -> broker_accounts.id (ON DELETE CASCADE)`, `instrument_id -> instruments.id (ON DELETE CASCADE)`
- **Unique Constraints**：`UQ_perf_metric (environment, scope_type, scope_key, period_type, as_of_date, cost_method, formula_version)`
- **Indexes**：`IX_perf_lookup (environment, scope_type, period_type, as_of_date)`
- **Related Requirement IDs**：`FR-007`, `FR-010`, `FR-012`, `CALC-001`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `id` | `TEXT` (UUID) | NO | - | PK |
| `environment` | `TEXT` | NO | - | `mock`/`prod` |
| `scope_type` | `TEXT` | NO | - | `PORTFOLIO`/`ACCOUNT`/`MARKET`/`ASSET_TYPE`/`INSTRUMENT` |
| `scope_key` | `TEXT` | NO | - | 對應範圍鍵值（如 `ALL`, `TW`, `US`, `ETF` 或 UUID） |
| `account_id` | `TEXT` (UUID) | YES | `NULL` | FK（帳戶層級時填值） |
| `instrument_id` | `TEXT` (UUID) | YES | `NULL` | FK（標的層級時填值） |
| `period_type` | `TEXT` | NO | - | `DAILY`/`WEEKLY`/`MONTHLY`/`QUARTERLY`/`YEARLY`/`ALL_TIME`/`CUSTOM` |
| `period_start_date` | `TEXT` | NO | - | 期間起日 `YYYY-MM-DD` |
| `as_of_date` | `TEXT` | NO | - | 基準日 `YYYY-MM-DD` |
| `cost_method` | `TEXT` | NO | - | `WEIGHTED_AVG`/`FIFO`（嚴格分離） |
| `base_currency` | `TEXT` | NO | - | 彙算幣別（`TWD`/`USD`） |
| `total_return_pct` | `DEC_TEXT` | YES | `NULL` | 不含息報酬率（%） |
| `total_return_with_div_pct` | `DEC_TEXT` | YES | `NULL` | 含股息總報酬率（%） |
| `fx_pnl_amount` | `DEC_TEXT` | YES | `NULL` | 匯率損益 |
| `xirr_pct` | `DEC_TEXT` | YES | `NULL` | XIRR 年化報酬率（%） |
| `twr_pct` | `DEC_TEXT` | YES | `NULL` | TWR 時間加權報酬率（%） |
| `max_drawdown_pct` | `DEC_TEXT` | YES | `NULL` | 歷史最大回撤（%） |
| `concentration_hhi` | `DEC_TEXT` | YES | `NULL` | 持股集中度指標 |
| `calc_status` | `TEXT` | NO | `'UNKNOWN'` | `ACTUAL`/`ESTIMATED`/`UNKNOWN` |
| `formula_version` | `TEXT` | NO | - | 計算公式版本 |
| `calculated_at_utc` | `TEXT` | NO | - | 計算時間 UTC |

---

### 4.6 通知規則、管道、配額與發送紀錄

#### 27. `notification_channels`
- **Purpose**：管理六種通知管道（Web Push、LINE、Telegram、Email、Windows Toast、Web Center）之啟用狀態與非機密設定。
- **Primary Key**：`id`
- **Foreign Keys**：None
- **Unique Constraints**：`UQ_notify_channels_code (channel_code)`
- **Indexes**：`IX_notify_channels_enabled (is_enabled, fallback_priority)`
- **Related Requirement IDs**：`FR-009`, `NFR-001`, `NFR-012`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `id` | `TEXT` (UUID) | NO | - | PK |
| `channel_code` | `TEXT` | NO | - | `WEB_PUSH`/`LINE`/`TELEGRAM`/`EMAIL`/`WINDOWS_TOAST`/`WEB_CENTER` |
| `display_name` | `TEXT` | NO | - | 繁體中文管道名稱 |
| `is_enabled` | `INTEGER` | NO | `0` | `CHECK (is_enabled IN (0,1))` |
| `is_free_tier_only` | `INTEGER` | NO | `1` | 強制免費模式（`1` 時絕不允許超額發送） |
| `supports_delivery_receipt` | `INTEGER` | NO | `0` | 管道是否提供可確認送達回執 |
| `fallback_priority` | `INTEGER` | NO | `100` | 免費備援切換順序（數字越小越優先） |
| `secret_ref_key` | `TEXT` | YES | `NULL` | Windows Credential Manager 鍵名，禁存 Token 明文 |
| `config_json` | `TEXT` | NO | `'{}'` | 非機密參數（如 SMTP Host/Port、接收群組識別） |
| `updated_at_utc` | `TEXT` | NO | - | 更新時間 UTC |

#### 28. `notification_quotas`
- **Purpose**：控管各通知管道之可配置免費額度（如 LINE Messaging API 每月免費額度），額度歸零即停止或切換免費備援。
- **Primary Key**：`id`
- **Foreign Keys**：`channel_id -> notification_channels.id (ON DELETE CASCADE)`
- **Unique Constraints**：`UQ_notify_quota_period (channel_id, period_type, period_start_utc)`
- **Indexes**：`IX_notify_quota_active (channel_id, period_end_utc)`
- **Related Requirement IDs**：`FR-008`, `FR-009`, `FR-010`, `NFR-012`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `id` | `TEXT` (UUID) | NO | - | PK |
| `channel_id` | `TEXT` (UUID) | NO | - | FK -> `notification_channels.id` |
| `period_type` | `TEXT` | NO | `'MONTHLY'` | `DAILY`/`MONTHLY` |
| `period_start_utc` | `TEXT` | NO | - | 配額週期起點 UTC |
| `period_end_utc` | `TEXT` | NO | - | 配額週期終點 UTC |
| `configured_limit` | `INTEGER` | YES | `NULL` | 使用者可配置上限（`NULL` 表無限制；LINE 必須顯式設定，未確認前不可寫死） |
| `used_count` | `INTEGER` | NO | `0` | 已使用次數 `>= 0` |
| `exhausted_action` | `TEXT` | NO | `'FALLBACK'` | `CHECK (exhausted_action IN ('STOP','FALLBACK'))`（禁止付費） |
| `warn_threshold_pct` | `INTEGER` | NO | `80` | 剩餘額度預警百分比（1–100） |
| `updated_at_utc` | `TEXT` | NO | - | 更新時間 UTC |

#### 29. `notification_rules`
- **Purpose**：儲存使用者自訂的 20 類智慧通知規則，含門檻穿越狀態、冷卻時間、重新觸發、優先級、勿擾時段與隱私模式。
- **Primary Key**：`id`
- **Foreign Keys**：`user_id -> users.id (ON DELETE CASCADE)`, `account_id -> broker_accounts.id (ON DELETE CASCADE)`, `instrument_id -> instruments.id (ON DELETE CASCADE)`
- **Unique Constraints**：None
- **Indexes**：`IX_notify_rules_eval (environment, is_enabled, event_type, instrument_id)`
- **Related Requirement IDs**：`FR-008`, `FR-009`, `NFR-013`, `NFR-016`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `id` | `TEXT` (UUID) | NO | - | PK |
| `environment` | `TEXT` | NO | - | `mock`/`prod` |
| `user_id` | `TEXT` (UUID) | NO | - | FK -> `users.id` |
| `rule_name` | `TEXT` | NO | - | 規則名稱 |
| `event_type` | `TEXT` | NO | - | 對應 20 類事件枚舉（如 `BUY_FILLED`, `PRICE_ABOVE`, `PRICE_CROSS_AVG_COST`, `QUOTE_STALE` 等） |
| `account_id` | `TEXT` (UUID) | YES | `NULL` | 限定帳戶（空值表全部帳戶） |
| `instrument_id` | `TEXT` (UUID) | YES | `NULL` | 限定標的（空值表全部或組合層級） |
| `condition_json` | `TEXT` | NO | `'{}'` | 條件參數（門檻價格/百分比/金額皆存為十進位字串） |
| `trigger_mode` | `TEXT` | NO | `'EDGE_CROSS'` | `IMMEDIATE`/`EDGE_CROSS`/`SCHEDULED` |
| `last_eval_state` | `TEXT` | YES | `NULL` | 門檻穿越上次狀態（`ABOVE`/`BELOW`/`ARMED`/`DISARMED`） |
| `rearm_condition_json` | `TEXT` | YES | `NULL` | 條件重新觸發設定 |
| `cooldown_seconds` | `INTEGER` | NO | `0` | 冷卻時間秒數 `>= 0` |
| `last_triggered_at_utc` | `TEXT` | YES | `NULL` | 上次觸發時間 UTC |
| `priority` | `TEXT` | NO | `'NORMAL'` | `LOW`/`NORMAL`/`HIGH`/`CRITICAL` |
| `quiet_hours_start_local` | `TEXT` | YES | `NULL` | 勿擾起點（如 `23:00`） |
| `quiet_hours_end_local` | `TEXT` | YES | `NULL` | 勿擾終點（如 `07:00`） |
| `bypass_quiet_hours` | `INTEGER` | NO | `0` | 高優先級是否穿透勿擾（`0`/`1`） |
| `target_channels_json` | `TEXT` | NO | `'[]'` | 指定主管道清單 |
| `allow_free_fallback` | `INTEGER` | NO | `1` | 額度用盡時是否切換免費備援（`0`/`1`） |
| `privacy_mask_override` | `INTEGER` | YES | `NULL` | 規則層級隱私遮罩覆寫（`NULL` 跟隨系統設定） |
| `is_enabled` | `INTEGER` | NO | `1` | `CHECK (is_enabled IN (0,1))` |
| `created_at_utc` | `TEXT` | NO | - | 建立時間 UTC |
| `updated_at_utc` | `TEXT` | NO | - | 更新時間 UTC |

#### 30. `notification_queue_deliveries`
- **Purpose**：持久化通知佇列與發送歷史紀錄，提供重複通知去重、失敗重試、備援追蹤與精確送達狀態管理。
- **Primary Key**：`id`
- **Foreign Keys**：`rule_id -> notification_rules.id (ON DELETE SET NULL)`, `channel_id -> notification_channels.id (ON DELETE RESTRICT)`, `fallback_from_delivery_id -> notification_queue_deliveries.id (ON DELETE SET NULL)`
- **Unique Constraints**：`UQ_notify_dedup (environment, dedup_key, channel_id)`
- **Indexes**：`IX_notify_queue_poll (status, next_retry_at_utc, priority)`, `IX_notify_history (environment, created_at_utc)`
- **Related Requirement IDs**：`FR-008`, `FR-009`, `FR-010`, `NFR-005`, `NFR-012`, `NFR-013`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `id` | `TEXT` (UUID) | NO | - | PK |
| `environment` | `TEXT` | NO | - | `mock`/`prod` |
| `dedup_key` | `TEXT` | NO | - | 事件＋規則＋時間窗決定性去重鍵 |
| `rule_id` | `TEXT` (UUID) | YES | `NULL` | FK -> `notification_rules.id` |
| `source_event_id` | `TEXT` (UUID) | YES | `NULL` | 觸發之內部事件 ID |
| `channel_id` | `TEXT` (UUID) | NO | - | FK -> `notification_channels.id` |
| `fallback_from_delivery_id` | `TEXT` (UUID) | YES | `NULL` | 若由免費備援切換而來，指向原紀錄 |
| `priority` | `TEXT` | NO | `'NORMAL'` | `LOW`/`NORMAL`/`HIGH`/`CRITICAL` |
| `is_privacy_masked` | `INTEGER` | NO | `0` | 是否已套用隱藏帳戶／金額／股數遮罩 |
| `title` | `TEXT` | NO | - | 通知標題（遮罩後安全內容） |
| `body` | `TEXT` | NO | - | 通知內容（遮罩後安全內容） |
| `status` | `TEXT` | NO | `'SCHEDULED'` | `SCHEDULED`/`SENT`/`DELIVERED_CONFIRMED`/`FAILED`/`SUPPRESSED` |
| `suppression_reason` | `TEXT` | YES | `NULL` | `COOLDOWN`/`QUIET_HOURS`/`QUOTA_EXHAUSTED`/`STALE_QUOTE`/`DUPLICATE` |
| `attempt_count` | `INTEGER` | NO | `0` | 已嘗試發送次數 |
| `max_attempts` | `INTEGER` | NO | `3` | 最大重試次數 |
| `next_retry_at_utc` | `TEXT` | YES | `NULL` | 下次重試時間 UTC |
| `external_message_id` | `TEXT` | YES | `NULL` | 外部管道回傳之訊息 ID |
| `last_error_code` | `TEXT` | YES | `NULL` | 失敗錯誤碼（禁含 Token） |
| `last_error_message` | `TEXT` | YES | `NULL` | 遮罩後錯誤摘要 |
| `scheduled_at_utc` | `TEXT` | NO | - | 排程入列時間 UTC |
| `sent_at_utc` | `TEXT` | YES | `NULL` | 實際送出時間 UTC |
| `confirmed_at_utc` | `TEXT` | YES | `NULL` | 可確認送達時間 UTC |
| `read_at_utc` | `TEXT` | YES | `NULL` | 網站通知中心已讀時間 UTC |
| `created_at_utc` | `TEXT` | NO | - | 建立時間 UTC |

---

### 4.7 同步進度、連線狀態、Transactional Outbox、稽核與備份

#### 31. `api_sync_checkpoints`
- **Purpose**：保存各帳戶與資料類型之同步游標（Checkpoint），確保斷線重連與系統重啟後能精準補回漏失事件。
- **Primary Key**：`id`
- **Foreign Keys**：`account_id -> broker_accounts.id (ON DELETE CASCADE)`
- **Unique Constraints**：`UQ_sync_ckpt (environment, account_id, source, sync_scope)`
- **Indexes**：`IX_sync_ckpt_status (last_status, last_synced_at_utc)`
- **Related Requirement IDs**：`FR-001`, `FR-003`, `FR-013`, `NFR-005`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `id` | `TEXT` (UUID) | NO | - | PK |
| `environment` | `TEXT` | NO | - | `mock`/`prod` |
| `account_id` | `TEXT` (UUID) | YES | `NULL` | FK -> `broker_accounts.id`（全市場行情同步時可空） |
| `source` | `TEXT` | NO | - | Adapter 識別 |
| `sync_scope` | `TEXT` | NO | - | `ORDERS`/`EXECUTIONS`/`POSITIONS`/`QUOTES`/`FX`/`DIVIDENDS` |
| `last_cursor` | `TEXT` | YES | `NULL` | 外部 API 游標或最後編號（台新格式 `UNKNOWN` 故採彈性字串） |
| `last_event_at_utc` | `TEXT` | YES | `NULL` | 最後處理事件之發生時間 UTC |
| `last_synced_at_utc` | `TEXT` | YES | `NULL` | 最後同步執行時間 UTC |
| `last_status` | `TEXT` | NO | `'NEVER'` | `NEVER`/`SUCCESS`/`PARTIAL`/`FAILED` |
| `last_error_summary` | `TEXT` | YES | `NULL` | 遮罩後錯誤摘要 |
| `updated_at_utc` | `TEXT` | NO | - | 更新時間 UTC |

#### 32. `api_connection_states`
- **Purpose**：追蹤各券商與行情 Adapter 的連線健康狀態、最後心跳與指數退避重連排程。
- **Primary Key**：`id`
- **Foreign Keys**：`broker_id -> brokers.id (ON DELETE CASCADE)`
- **Unique Constraints**：`UQ_conn_state_comp (environment, component_key)`
- **Indexes**：`IX_conn_state_status (status, next_reconnect_at_utc)`
- **Related Requirement IDs**：`FR-001`, `FR-004`, `FR-010`, `FR-013`, `NFR-005`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `id` | `TEXT` (UUID) | NO | - | PK |
| `environment` | `TEXT` | NO | - | `mock`/`prod` |
| `component_key` | `TEXT` | NO | - | 元件唯一鍵（如 `broker:mock:acct_1`, `market:mock_tw`） |
| `component_type` | `TEXT` | NO | - | `BROKER`/`MARKET_DATA`/`FX`/`NOTIFICATION`/`BRIDGE` |
| `broker_id` | `TEXT` (UUID) | YES | `NULL` | FK -> `brokers.id` |
| `status` | `TEXT` | NO | `'DISCONNECTED'` | `CONNECTED`/`DEGRADED`/`DISCONNECTED`/`RECONNECTING` |
| `last_heartbeat_at_utc` | `TEXT` | YES | `NULL` | 最後成功心跳 UTC |
| `disconnected_since_utc` | `TEXT` | YES | `NULL` | 開始斷線時間 UTC |
| `consecutive_failures` | `INTEGER` | NO | `0` | 連續失敗次數（驅動指數退避） |
| `next_reconnect_at_utc` | `TEXT` | YES | `NULL` | 下次允許重連時間 UTC |
| `last_error_code` | `TEXT` | YES | `NULL` | 錯誤碼 |
| `last_error_message` | `TEXT` | YES | `NULL` | 遮罩後錯誤訊息 |
| `updated_at_utc` | `TEXT` | NO | - | 更新時間 UTC |

#### 33. `outbox_events`
- **Purpose**：SQLite Transactional Outbox 核心資料表，與業務交易原子提交，確保關鍵內部事件不遺失、有序派送並支援重啟復原。
- **Primary Key**：`sequence_id`（遞增整數序號確保嚴格 FIFO 順序）
- **Foreign Keys**：None（刻意與業務表解耦避免刪除級聯中斷稽核與事件重放）
- **Unique Constraints**：`UQ_outbox_event_id (event_id)`, `UQ_outbox_idempotency (environment, idempotency_key)`
- **Indexes**：`IX_outbox_dispatch (status, next_retry_at_utc, sequence_id)`, `IX_outbox_agg (aggregate_key, sequence_id)`
- **Related Requirement IDs**：`FR-003`, `FR-008`, `NFR-003`, `NFR-005`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `sequence_id` | `INTEGER` | NO | AUTOINCREMENT | PK，全域單調遞增順序鍵 |
| `event_id` | `TEXT` (UUID) | NO | - | 全域唯一事件 ID |
| `environment` | `TEXT` | NO | - | `mock`/`prod` |
| `event_type` | `TEXT` | NO | - | 對應 `architecture.md` 15 種事件類型 |
| `schema_version` | `INTEGER` | NO | `1` | Payload 結構版本 |
| `aggregate_key` | `TEXT` | NO | - | 順序保證分組鍵（如 `acct_id:inst_id`） |
| `idempotency_key` | `TEXT` | NO | - | 唯一去重鍵，防重複入列 |
| `source` | `TEXT` | NO | - | 產生模組／Adapter |
| `correlation_id` | `TEXT` | YES | `NULL` | 跨步驟追蹤識別碼 |
| `payload_json` | `TEXT` | NO | - | JSON 內容（禁含機密；金融數值皆字串） |
| `status` | `TEXT` | NO | `'PENDING'` | `PENDING`/`PROCESSING`/`PROCESSED`/`RETRY_SCHEDULED`/`DEAD_LETTER` |
| `retry_count` | `INTEGER` | NO | `0` | 重試次數 |
| `max_retries` | `INTEGER` | NO | `5` | 重試上限 |
| `locked_until_utc` | `TEXT` | YES | `NULL` | 處理租約截止時間（重啟逾時可回收） |
| `next_retry_at_utc` | `TEXT` | YES | `NULL` | 下次重試時間 UTC |
| `last_error` | `TEXT` | YES | `NULL` | 遮罩後錯誤摘要 |
| `occurred_at_utc` | `TEXT` | NO | - | 業務事件發生時間 UTC |
| `created_at_utc` | `TEXT` | NO | - | 寫入 Outbox 時間 UTC |
| `processed_at_utc` | `TEXT` | YES | `NULL` | 完成派送時間 UTC |

#### 34. `outbox_processed_consumers`
- **Purpose**：記錄每個事件消費者已處理完成之 `event_id`，達成 At-least-once 派送下的嚴格冪等消費。
- **Primary Key**：`(consumer_name, event_id)`
- **Foreign Keys**：`event_id -> outbox_events.event_id (ON DELETE CASCADE)`
- **Unique Constraints**：複合 PK
- **Indexes**：`IX_outbox_consumed_time (processed_at_utc)`
- **Related Requirement IDs**：`FR-003`, `NFR-003`, `NFR-005`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `consumer_name` | `TEXT` | NO | - | PK 部分，消費者模組名稱（如 `MOD-15_PORTFOLIO`, `MOD-18_NOTIFY`） |
| `event_id` | `TEXT` (UUID) | NO | - | PK 部分 & FK -> `outbox_events.event_id` |
| `processed_at_utc` | `TEXT` | NO | - | 消費完成時間 UTC |

#### 35. `audit_logs`
- **Purpose**：不可隨意竄改之系統稽核紀錄，完整保存設定變更、登入、同步異常、資料匯入、對帳與通知派送軌跡。
- **Primary Key**：`id`（`INTEGER AUTOINCREMENT` 利於時間順序稽核）
- **Foreign Keys**：`actor_user_id -> users.id (ON DELETE SET NULL)`
- **Unique Constraints**：None
- **Indexes**：`IX_audit_time_cat (occurred_at_utc, category)`, `IX_audit_resource (resource_type, resource_id)`
- **Related Requirement IDs**：`FR-013`, `NFR-001`, `NFR-008`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `id` | `INTEGER` | NO | AUTOINCREMENT | PK，僅允許追加（Append-only） |
| `environment` | `TEXT` | NO | - | `mock`/`prod` |
| `actor_type` | `TEXT` | NO | - | `USER`/`SYSTEM`/`SCHEDULER`/`ADAPTER` |
| `actor_user_id` | `TEXT` (UUID) | YES | `NULL` | FK -> `users.id` |
| `category` | `TEXT` | NO | - | `AUTH`/`CONFIG`/`SYNC`/`IMPORT`/`NOTIFICATION`/`RECONCILE`/`BACKUP`/`SECURITY` |
| `action` | `TEXT` | NO | - | 具體操作動詞（如 `RULE_UPDATED`, `QUOTA_EXHAUSTED`） |
| `resource_type` | `TEXT` | YES | `NULL` | 影響資源類型 |
| `resource_id` | `TEXT` | YES | `NULL` | 影響資源 ID |
| `result` | `TEXT` | NO | - | `SUCCESS`/`FAILURE`/`BLOCKED` |
| `details_masked_json` | `TEXT` | NO | `'{}'` | 強制經遮罩管線過濾之摘要（禁含帳密／憑證／API Key） |
| `occurred_at_utc` | `TEXT` | NO | - | 事件時間 UTC |

#### 36. `backup_records`
- **Purpose**：記錄資料庫備份與還原作業之檔名、Schema 版本、SHA-256 校驗碼與安全狀態。
- **Primary Key**：`id`
- **Foreign Keys**：`initiated_by -> users.id (ON DELETE SET NULL)`
- **Unique Constraints**：None
- **Indexes**：`IX_backup_time_type (environment, operation_type, started_at_utc)`
- **Related Requirement IDs**：`FR-013`, `NFR-001`, `NFR-011`

| Column Name | Data Type | Nullable | Default | Validation Rules / Notes |
| --- | --- | --- | --- | --- |
| `id` | `TEXT` (UUID) | NO | - | PK |
| `environment` | `TEXT` | NO | - | `mock`/`prod` |
| `operation_type` | `TEXT` | NO | - | `BACKUP`/`RESTORE`/`VERIFY` |
| `trigger_mode` | `TEXT` | NO | - | `MANUAL`/`SCHEDULED`/`PRE_RESTORE_SAFETY` |
| `file_name` | `TEXT` | NO | - | 備份檔名 |
| `schema_revision` | `TEXT` | NO | - | Alembic 版本號 |
| `file_size_bytes` | `INTEGER` | YES | `NULL` | 檔案大小 `>= 0` |
| `sha256_checksum` | `TEXT` | YES | `NULL` | 完整性雜湊碼 |
| `is_encrypted` | `INTEGER` | NO | `0` | 是否啟用密碼加密封存（`0`/`1`） |
| `contains_secrets` | `INTEGER` | NO | `0` | 強制為 `0`（備份不含 Credential Manager 機密） |
| `status` | `TEXT` | NO | - | `IN_PROGRESS`/`SUCCESS`/`FAILED` |
| `error_message` | `TEXT` | YES | `NULL` | 遮罩後錯誤摘要 |
| `initiated_by` | `TEXT` (UUID) | YES | `NULL` | FK -> `users.id` |
| `started_at_utc` | `TEXT` | NO | - | 開始時間 UTC |
| `completed_at_utc` | `TEXT` | YES | `NULL` | 完成時間 UTC |

---

## 5. Table Relationships（資料表關聯摘要）

1. **主檔階層**：`brokers (1) -> (N) broker_accounts`；`markets (1) -> (N) market_calendar_days` 與 `instruments`。跨市場商品透過 `(market_code, symbol)` 唯一識別，徹底避免台美股代碼衝突。
2. **交易監控鏈**：`orders (1) -> (N) order_status_history`；`orders (1) -> (N) executions`（支援多筆部分成交累計至同一委託單）；`executions (1) -> (N) execution_corrections`（保留不可變原始成交）。
3. **帳務與雙成本法分離鏈**：`executions` / `dividends` / `corporate_actions` 匯入統一總帳 `transactions`。由 `transactions` 分叉出兩條**完全獨立**之成本軌跡：
   - **FIFO 軌跡**：`transactions (買) -> tax_lots`，`transactions (賣) + tax_lots -> fifo_allocations`。
   - **加權平均軌跡**：`transactions -> weighted_avg_cost_ledger`。
   - 兩軌跡計算結果分別寫入 `positions` 的獨立欄位，並與 `broker_reported_*` 分離顯示，另透過 `broker_reconciliations` 記錄差異。
4. **事件驅動與通知鏈**：交易提交同時寫入 `outbox_events`；消費者完成後寫入 `outbox_processed_consumers`；`notification_rules` 觸發並經 `notification_quotas` 檢查後寫入 `notification_queue_deliveries`（由 `notification_channels` 路由派送）。

---

## 6. Index Strategy（索引策略）

1. **去重與唯一性覆蓋索引**：優先於 `executions`、 `orders`、`outbox_events`、`notification_queue_deliveries`、`import_batches` 建立複合 Unique Index，於資料庫層硬性阻擋重複資料。
2. **熱路徑輪詢索引**：
   - `outbox_events (status, next_retry_at_utc, sequence_id)`：讓 Outbox Worker 毫秒級撈取待派發事件。
   - `notification_queue_deliveries (status, next_retry_at_utc, priority)`：加速通知排程與重試掃描。
   - `latest_quotes (is_stale, received_at_utc)`：快速偵測行情過期。
3. **重算與時間序列查詢索引**：
   - `transactions (environment, account_id, instrument_id, effective_at_utc, sequence_no)`：支援單一標的歷史成本快速重算。
   - `tax_lots (account_id, instrument_id, is_closed, acquired_at_utc)`：加速 FIFO 扣減與未實現批次比較。
   - `historical_quotes (instrument_id, timeframe, trade_date)`：加速 ECharts 日／週／月／季／年區間載入。
4. **寫入成本節制**：SQLite 單寫入特性下避免建立冗餘單欄索引，複合索引依高選擇性／等值欄位在前、範圍／排序欄位在後原則設計。

---

## 7. Transaction Strategy（交易與並行控制策略）

1. **原子性 Unit of Work（成交熱路徑）**：單筆成交入庫必須在同一個 `BEGIN IMMEDIATE` SQLite 交易內完成：
   - 檢查／寫入 `executions`（觸發 Unique Constraint 去重）。
   - 更新對應 `orders.filled_quantity` 與狀態（含寫入 `order_status_history`）。
   - 寫入 `transactions` 帳務流水。
   - 寫入 `outbox_events`（`ExecutionReceived`）。
   - 更新 `api_sync_checkpoints` 游標。
   - 任何一步失敗全數 `ROLLBACK`，確保無半套帳務或遺漏事件。
2. **短交易原則（Short Transactions）**：嚴禁在開啟資料庫交易期間進行外部 HTTP/WebSocket 呼叫、等待網路回應或執行耗時檔案解析；所有外部 I/O 均於交易外完成。
3. **並行存取控制**：
   - 單一背景寫入行程 + WAL 模式允許 Dashboard API / WebSocket 讀取者無阻塞讀取。
   - 使用 `BEGIN IMMEDIATE` 預先取得寫鎖，配合 `PRAGMA busy_timeout=5000` 避免 `DEFERRED` 交易升級鎖時發生立即 `SQLITE_BUSY` 死鎖。
4. **冪等重算事務**：執行公司行動分割、成交修正或成本重算時，於單一交易內針對特定 `(account_id, instrument_id)` 重建 `tax_lots`、`fifo_allocations`、`weighted_avg_cost_ledger` 與 `positions`，確保讀寫快照一致。

---

## 8. Data Integrity Rules（資料完整性驗證規則）

| 完整性目標 | 資料庫與應用層保障機制 |
| --- | --- |
| 成交資料去重 | `executions` 之 `UQ_executions_dedup (environment, account_id, source, external_execution_id)` 唯一約束；重複寫入回報冪等跳過，不新增帳務亦不寫入新 Outbox 事件。 |
| 部分成交正確累計 | 多筆 `executions` 關聯同一 `order_id`，`orders.filled_quantity` 與 `avg_filled_price` 皆由所有有效（`is_superseded=0`）`executions` 以 `Decimal` 精確加總計算，禁止覆蓋前筆成交。 |
| 成交修正可追溯 | 原始 `executions` 永不物理刪除，修正時新增 `execution_corrections`（保存前後快照）並視需要標記 `is_superseded=1` 及新增沖正／替代 `transactions` 觸發重算。 |
| 庫存與交易一致 | `positions` 為 `transactions` 之衍生視圖（Projection），隨時可依 `transactions` + `corporate_actions` 完整重算；券商回報值另存 `broker_reported_*` 並由 `broker_reconciliations` 核對差異。 |
| 不同券商／帳戶隔離 | 所有交易、委託、批次、持股與同步游標皆強制綁定 `account_id` 外鍵，且唯一鍵均以 `account_id` 為作用域前綴。 |
| Mock / Production 隔離 | 實體分檔（`ims_mock.db` vs `ims_prod.db`）＋ 全核心表 `environment` 欄位 `CHECK` 檢查 ＋ 應用層環境閘道阻擋跨環境寫入。 |
| 台美股商品識別正確 | `instruments` 以 `(market_code, symbol)` 唯一鍵識別並關聯 `markets`（明確標註幣別、時區與交易日曆）。 |
| 歷史成本可重新計算 | 保留完整不可變 `transactions`、`executions`、`corporate_actions` 與 `formula_version`，任何時候皆可重建 `tax_lots`、`fifo_allocations` 與 `weighted_avg_cost_ledger`。 |
| 系統重啟恢復同步進度 | `api_sync_checkpoints`、`outbox_events` 與 `notification_queue_deliveries` 全部持久化於 SQLite WAL，重啟時讀取游標補回斷線資料並回收逾時 `PROCESSING` 任務。 |

---

## 9. Timezone, Security, Retention, and Backup（時區、安全、資料保留與備份）

### 9.1 時間與時區規範
- **UTC 強制儲存**：所有事件發生時間（`*_at_utc`）與系統接收時間（`received_at_utc`）均分開記錄並統一以 UTC 儲存。
- **交易所當地日期**：所有成交、委託、行情、除息與快照均同步保存交易所當地日期 `trade_date` / `snapshot_date`（`YYYY-MM-DD`），避免美股夜間交易（台北時間隔日凌晨）錯歸入錯誤交易日。
- **美國夏令時間（DST）**：透過 `markets.timezone = 'America/New_York'` 與 `market_calendar_days` 每日顯式紀錄 `is_dst_active` 及對應 UTC 開收盤邊界，精準判斷盤前／盤中／盤後／休市與行情過期。

### 9.2 安全性規範
- **零明文機密**：資料庫任何欄位皆**禁止**存放券商登入密碼、電子憑證檔案／密碼、LINE Token、Telegram Bot Token、SMTP 密碼或 API Key；僅於 `broker_accounts.secret_ref_key` 與 `notification_channels.secret_ref_key` 保存 Windows Credential Manager 索引鍵。
- **帳號遮罩**：`broker_accounts.masked_account_no` 僅存遮罩帳號（如 `****1234`）。
- **Audit Log 遮罩**：`audit_logs.details_masked_json` 寫入前強制經過敏感鍵字過濾器，且表格層級採追加寫入（Append-only）。
- **唯讀底線**：Schema 不包含任何交易下單／改單／刪單表。

### 9.3 資料保留（Data Retention）與備份安全
- **永久保留**：`broker_accounts`, `executions`, `execution_corrections`, `transactions`, `dividends`, `corporate_actions`, `tax_lots`, `fifo_allocations`, `weighted_avg_cost_ledger`, `audit_logs`, `backup_records`。
- **分層清理（可配置）**：
  - `outbox_events` 與 `outbox_processed_consumers`：已處理（`PROCESSED`）超過 30–90 天可歸檔或清理（`DEAD_LETTER` 須人工處理後才可清除）。
  - `notification_queue_deliveries`：預設保留 180–365 天（可依使用者設定調整）。
  - `historical_quotes`（日線）長期保留；若未來新增高頻分鐘級明細則定期清理過期細粒度資料。
- **安全線上備份與還原**：
  - 採用 SQLite Online Backup API（Python `sqlite3.Connection.backup()`）安全支援 WAL 模式熱備份，避免直接複製磁碟檔案導致 `-wal` 不一致。
  - 每次備份寫入 `backup_records`（含 Alembic `schema_revision` 與 `sha256_checksum`），並確認 `contains_secrets = 0`。
  - 還原前先對現行資料庫建立 `PRE_RESTORE_SAFETY` 自動回滾快照，驗證校驗碼與 Schema 版本相容後始執行置換。

---

## 10. Requirement Traceability Matrix（需求對應驗證矩陣）

| Req ID | 需求名稱 | 對應資料表 | 完整性／精確性保障 |
| --- | --- | --- | --- |
| `FR-001` | 券商帳戶管理 | `brokers`, `broker_accounts`, `api_connection_states`, `api_sync_checkpoints` | 多帳戶、台／美複委託區分、`secret_ref_key`、Mock/Prod 隔離 |
| `FR-002` | 委託監控 | `orders`, `order_status_history` | 完整 6 種狀態與狀態變更歷史、唯讀設計 |
| `FR-003` | 成交監控 | `executions`, `execution_corrections`, `transactions`, `import_batches`, `api_sync_checkpoints` | 唯一約束去重、部分成交關聯累計、斷線游標補回 |
| `FR-004` | 市場行情監控 | `markets`, `market_calendar_days`, `instruments`, `latest_quotes`, `historical_quotes` | 來源／延遲／過期／交易所範圍／時段元資料完整標註 |
| `FR-005` | 持股管理 | `positions`, `tax_lots`, `transactions`, `corporate_actions`, `broker_reconciliations` | 持有／可用股數、批次剩餘、零股碎股、分割移轉與庫存差異核對 |
| `FR-006` | 歷史成本比較 | `tax_lots`, `transactions`, `historical_quotes`, `latest_quotes`, `position_snapshots` | 逐批買進日期／價格／股數／剩餘股數與區間歷史股價對照 |
| `FR-007` | 損益計算 | `tax_lots`, `fifo_allocations`, `weighted_avg_cost_ledger`, `positions`, `exchange_rates`, `dividends`, `portfolio_performance_metrics` | 加權平均與 FIFO 獨立分表、券商成本獨立欄位、未知費用匯率 `NULL`+`UNKNOWN` |
| `FR-008` | 智慧通知規則 | `notification_rules`, `notification_queue_deliveries`, `notification_quotas`, `outbox_events` | 20 類規則、門檻穿越狀態、去重鍵、冷卻、勿擾、優先級與重試 |
| `FR-009` | 多平台通知 | `notification_channels`, `notification_quotas`, `notification_queue_deliveries` | 六管道設定、可配置免費額度硬停／備援切換、隱私遮罩旗標 |
| `FR-010` | Dashboard | `positions`, `position_snapshots`, `orders`, `executions`, `notification_queue_deliveries`, `latest_quotes`, `api_connection_states`, `notification_quotas`, `portfolio_performance_metrics` | 覆蓋首頁全部 19 項總覽、明細、圖表與系統狀態指標 |
| `FR-011` | 股息及除權息管理 | `dividends`, `corporate_actions`, `transactions` | 預估 vs 實際股息分離、DRIP 連動、分割與公司行動追蹤 |
| `FR-012` | 投資績效分析 | `portfolio_performance_metrics`, `position_snapshots`, `instruments`, `exchange_rates` | 多期間報酬、個股/ETF/台美股/幣別/產業、集中度與最大回撤 |
| `FR-013` | 系統管理 | `users`, `user_sessions`, `system_settings`, `audit_logs`, `backup_records`, `import_batches`, `api_connection_states` | 設定、健康狀態、Audit Log、備份還原、匯入匯出、主題與台美股漲跌色 |
| `CALC-001` | 獨立計算引擎規範 | `tax_lots`, `fifo_allocations`, `weighted_avg_cost_ledger`, `positions`, `portfolio_performance_metrics` | `DEC_TEXT` 精確字串、`formula_version`、`UNKNOWN` 狀態明確保存 |
| `NFR-001` | Security | `users`, `user_sessions`, `broker_accounts`, `notification_channels`, `audit_logs`, `backup_records` | 密碼雜湊、僅存 `secret_ref_key`、無交易下單表 |
| `NFR-002` | Data Accuracy | 所有含 `DEC_TEXT` 與 `*_status` 之金融表 | 禁用 `REAL`/`FLOAT`、Canonical Decimal Text、`UNKNOWN` 不補 0 |
| `NFR-003` | Data Integrity | `executions`, `orders`, `transactions`, `outbox_events`, `outbox_processed_consumers`, `broker_reconciliations` | `foreign_keys=ON`、Unique Constraints、原子交易、Mock/Prod 分檔 |
| `NFR-004` | Performance | 熱路徑複合索引＋`latest_quotes`＋WAL 模式 | 設計支援 <=3s 成交處理與 <=1s 行情損益更新（待實測） |
| `NFR-005` | Availability | `outbox_events`, `notification_queue_deliveries`, `api_sync_checkpoints`, `api_connection_states` | 重啟回收未完成事件、游標斷線補回、退避重連狀態持久化 |
| `NFR-006` | Maintainability | 清晰邊界表設計＋Alembic 版本控制 | 模組擁有權明確、無跨模組隱式耦合 |
| `NFR-007` | Scalability | `brokers`, `markets`, `instruments`, `exchange_rates`, `notification_channels` | 多券商、多市場、多幣別與 PostgreSQL 遷移相容型別 |
| `NFR-008` | Auditability | `audit_logs`, `order_status_history`, `execution_corrections`, `import_batches` | Append-only 稽核軌跡與原始紀錄不可覆蓋 |
| `NFR-009` | Usability | `system_settings`, `markets` | 深淺模式、台股紅漲綠跌與美股綠漲紅跌設定 |
| `NFR-010` | Cross-platform | `user_sessions`, `notification_channels` | 支援多裝置 Session 與 PWA Web Push 訂閱設定 |
| `NFR-011` | Backup & Recovery | `backup_records` | WAL 線上備份、SHA-256 校驗、還原前安全快照 |
| `NFR-012` | Zero Subscription Cost | `notification_quotas`, `notification_channels` | `is_free_tier_only=1`、`exhausted_action` 僅允許 `STOP`/`FALLBACK` |
| `NFR-013` | Privacy Protection | `system_settings`, `notification_rules`, `notification_queue_deliveries`, `broker_accounts` | 通知隱私遮罩旗標、遮罩帳號欄位、本機資料掌控 |
| `NFR-014` | Data Source Transparency | `broker_accounts`, `orders`, `executions`, `latest_quotes`, `exchange_rates`, `dividends` | 全面保存 `source`, `environment`, `freshness_status`, `exchange_scope` |
| `NFR-015` | Automated Testing | `ims_mock.db` 隔離架構與決定性欄位 | 支援獨立記憶體／暫存 SQLite 執行完整 Pytest 測試套件 |
| `NFR-016` | Timezone & Calendar | `markets`, `market_calendar_days`, 全表 `*_utc` 與 `*_date` | UTC 儲存、交易所日期分離與美股夏令時間支援 |

---

## 11. Self-Validation Summary（自主驗證檢查結果）

- **需求覆蓋**：`FR-001`–`FR-013`、`CALC-001`、`NFR-001`–`NFR-016` 共 30 項需求 100% 對應至 36 張資料表，無任何無依據之多餘資料表。
- **關聯合理性與無矛盾欄位**：所有外鍵參照一致，無重複冗餘主鍵；加權平均（`weighted_avg_cost_ledger`＋`positions.wac_*`）、FIFO（`tax_lots`＋`fifo_allocations`＋`positions.fifo_*`）與券商回報（`positions.broker_reported_*`）嚴格分欄分表，零混淆。
- **部分成交與重複成交**：`UQ_executions_dedup` 攔截重複成交；多筆 `executions` 關聯同一 `order_id` 精確累計部分成交。
- **每批買進成本追蹤**：`tax_lots` 完整保存每批買進日期、原股數、分割調整股數、剩餘股數與成本基準，並透過 `transactions` 隨時可全量重算。
- **通知去重與免費額度**：`notification_queue_deliveries.UQ_notify_dedup` 保證去重；`notification_quotas` 強制免費上限控管並只允許 `STOP`/`FALLBACK`。
- **斷線與重啟恢復**：`api_sync_checkpoints`、`api_connection_states`、`outbox_events` 與 `notification_queue_deliveries` 共同保證重啟恢復與斷線補回。
- **金融精度風險**：禁用 SQLite `REAL`/`DECIMAL` 浮點陷阱，全面採用 Canonical Decimal Text＋Python `Decimal` 運算＋`NULL`/`UNKNOWN` 狀態分離。

---

## 12. Risks and Open Questions（風險與待確認項目）

| ID | 類型 | 說明 | 當前狀態與緩解策略 |
| --- | --- | --- | --- |
| `DB-OQ-01` | 外部欄位 `UNKNOWN` | 台新 Core / Nova / 美股複委託 API 之實際委託編號、成交編號、同步游標格式、手續費與交易稅回傳欄位均尚未確認（等待營業員回覆）。 | 標記為 `UNKNOWN`；目前以彈性 `TEXT` 外部鍵（`external_order_id`, `external_execution_id`, `last_cursor`）設計，不虛構台新專屬欄位。 |
| `DB-OQ-02` | 計算細則待定 | 手續費進位方式、最低手續費、股票分割畸零股現金補償、股息再投入成本分攤與雙幣別匯率取價時點等細則尚未定案。 | 依計畫留待 **TASK-004** 定義，資料表已預留 `formula_version` 與 `*_status` 欄位以相容定案規則。 |
| `DB-OQ-03` | 匯入去重指紋 | 若券商匯出之 CSV / Excel 或成交 Email 不包含官方唯一成交編號，需定義決定性合成去重鍵規則（例如帳戶＋標的＋方向＋時間＋價格＋股數＋同秒序號）。 | 將於取得實際台新匯出檔案／信件樣本後於匯入 Adapter 規格中確認。 |
| `DB-RISK-01` | SQLite 數值排序限制 | 採用 Canonical Decimal Text 後，SQLite 層無法直接針對金融金額做精確 `ORDER BY` 或 `SUM()`。 | 個人投資組合資料量小，所有金額排序與統計於應用層 Python `Decimal` 完成，並在程式碼審查嚴禁 SQLite `SUM()/AVG()` 金融聚合。 |
| `DB-RISK-02` | SQLite WAL 膨脹 | 若有長時間未關閉之讀取交易，WAL 檔案可能持續增長。 | 規定所有讀取交易皆為短查詢並於排程維護時執行 `PRAGMA wal_checkpoint(TRUNCATE)`。 |
| `DB-RISK-03` | 檔案遺失或損壞 | 本機硬碟故障可能造成 SQLite 檔案遺失。 | 透過 `MOD-21` 定期執行 SQLite Online Backup API 備份與 SHA-256 驗證，並建議使用者將加密後備份同步至個人既有備份儲存位置。 |
