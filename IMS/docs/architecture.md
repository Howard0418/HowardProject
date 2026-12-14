# IMS 系統架構規格文件（System Architecture Specification）

## 文件資訊

- **專案名稱**：IMS（Investment Monitor System，個人投資即時監控暨智慧通知系統）
- **文件版本**：v1.0（TASK-002 初版）
- **語言**：繁體中文（zh-TW）
- **前置文件**：`AGENTS.md`、`docs/requirements.md`
- **架構狀態**：候選架構規格（須經使用者確認後始得正式採用）
- **固定服務月費目標**：NT$0

---

## 1. Architecture Overview（架構總覽）

IMS 採用 **Modular Monolith（模組化單體）** 搭配 **Adapter Pattern（轉接器模式）** 與 **Event-driven Architecture（事件驅動架構）**，在 Windows 本機全天候背景服務上穩定運行，同時透過 RWD / PWA 提供跨平台（Windows、macOS、iOS、Android）存取與多管道智慧通知。

### 1.1 核心架構原則

- **Modular Monolith**：單一部署單元內以明確邊界與介面切分業務模組，兼具低維運成本與未來拆分彈性。
- **Adapter Pattern**：券商、行情、匯率、交易匯入與通知管道皆透過統一介面（Port）抽離，可獨立替換。
- **Event-driven Architecture**：以持久化內部事件串接成交、行情、持股更新、損益重算與通知派送。
- **Separation of Concerns**：嚴格分離表現層、應用編排層、核心領域／計算邏輯、基礎設施與外部整合層。
- **Dependency Injection**：高階模組僅依賴抽象介面，於組合根（Composition Root）注入具體實作（Mock 或未來正式 Adapter）。
- **API-first Design**：所有前後端互動以明確定義之 REST API 與 WebSocket 契約為準。
- **Mock-first Development**：在未取得台新證券 API 確認與使用者同意前，全部開發與測試僅以 Mock Adapter 進行，且模擬資料與真實資料嚴格隔離。
- **Security by Design**：預設唯讀、零真實下單呼叫、機密不入碼不入 Log、不直接暴露後端至公網。
- **Testability**：獨立純函式 Calculation Engine 與可替換 Adapter，支援高覆蓋率單元、整合與 E2E 測試。
- **Multi-market / Multi-currency / Cross-platform**：原生支援台股、美股、TWD、USD 及未來擴充，前端採 RWD / PWA。
- **Zero Subscription Cost**：固定月費目標 NT$0，嚴禁未授權付費與自動升級。

### 1.2 反過度設計約束（Phase 1 Scope Guard）

第一階段明確**不採用**以下重型元件：

- Kubernetes（K8s）或容器編排平台。
- Redis、Kafka、RabbitMQ 等外部訊息中介軟體。
- 付費雲端託管資料庫或雲端服務。
- 非必要微服務拆分（Microservices）。

---

## 2. Architecture Decision Records（ADR）

| ADR ID | 決策主題 | 採用方案 | 決策理由 | 風險與緩解 |
| --- | --- | --- | --- | --- |
| `ADR-001` | 系統拓撲 | Modular Monolith（單體模組化） | 符合個人本機 NT$0 部署、低維運與快速開發需求，同時透過模組介面保留擴充性。 | 若未嚴守邊界易退化為大泥球；透過分層規範與單向依賴檢查防止耦合。 |
| `ADR-002` | 可靠事件機制 | SQLite Transactional Outbox | 無需引入 Redis / Kafka / RabbitMQ 即可於同一資料庫交易中保證業務狀態與重要事件原子寫入與重啟復原。 | 高頻行情事件寫入量較大；區分「關鍵持久化事件」與「高頻即時快取事件」避免寫入瓶頸。 |
| `ADR-003` | 金融數值精度 | 獨立 Calculation Engine + Python `Decimal` + DB 精確字串儲存 | 杜絕 IEEE 754 浮點誤差，完整支援台股零股與美股碎股，且可獨立進行單元測試與公式追溯。 | SQLite 無原生高精度 NUMERIC 行為一致性；透過 SQLAlchemy 自訂 `TypeDecorator` 以標準字串存取並於序列化輸出字串。 |
| `ADR-004` | 券商 DLL 隔離 | 選配 Windows Broker Bridge（獨立本機程序） | 若未來台新 SDK 強制依賴 Windows DLL（或特定位元數環境），隔離於獨立選配 Bridge 避免污染 IMS Core。 | 增加一層本機 IPC；僅在確認需要 DLL 時啟用，Mock 與純 HTTP/WS Adapter 不經由 Bridge。 |
| `ADR-005` | Windows 桌面通知 | 獨立 User-Session Desktop Agent | Windows Service 運行於 Session 0 隔離環境，無法直接向使用者桌面彈出 Toast 通知，須由使用者工作階段常駐輕量代理接收本地推播。 | 使用者未登入桌面時無 Toast；此時仍由 Web Push / LINE / Telegram / Email 負責通知。 |
| `ADR-006` | Mock 與正式資料隔離 | 獨立環境設定與獨立 SQLite 檔案（`ims_mock.db` vs `ims_prod.db`）+ 資料層環境標記 | 從實體檔案與資料欄位雙重阻斷模擬資料混入正式帳務或誤標為真實資料。 | 切換環境需明確重啟或隔離實例；UI 固定顯示環境橫幅與來源標籤。 |
| `ADR-007` | 唯讀安全底線 | 架構層禁止任何下單／改單／刪單介面與實作 | 徹底消除程式誤觸真實下單之風險；若未來券商無唯讀權限，視為 Security Blocker 交由使用者決策。 | 若券商 API 未區分唯讀與交易權限，需等待使用者確認替代策略（如 Email / CSV 匯入）。 |

---

## 3. Technology Stack Evaluation（技術架構評估）

以下為候選技術堆疊之相容性、授權、維護成本與 Windows 部署可行性評估（待使用者確認後正式採用）：

| 類別 | 候選技術 | 免費與開源授權 | 相容性與維護成本評估 | Windows 部署可行性 | 潛在限制與替代方案 |
| --- | --- | --- | --- | --- | --- |
| Frontend | React + TypeScript + Vite | MIT（全免費） | 生態成熟、強型別可降低金融欄位誤用風險、維護成本低。 | 打包為靜態檔，由 FastAPI 或本機反向代理提供，零額外依賴。 | 若未來需極簡 SSR 可評估其他框架，目前純 SPA+PWA 最適合本機架構。 |
| Backend | Python + FastAPI | PSF / MIT（全免費） | 與金融運算（`Decimal`）、資料匯入（CSV/Excel）、未來台新 Python SDK 相容性極高；OpenAPI 自動生成符合 API-first。 | 原生支援 Windows 64-bit，可透過虛擬環境（venv）封裝。 | 需固定單一主背景行程（避免多 Worker 重複觸發排程與 WS 狀態分裂）。 |
| Database | SQLite WAL | Public Domain（全免費） | 零伺服器維運、內建於 Python 標準庫、WAL 模式支援讀寫並行，完美契合 NT$0 與單機部署。 | 單一檔案極易備份與遷移，Windows 原生穩定。 | 同時間僅允許單一寫入交易；高頻寫入需縮短交易與批次處理。未來可無痛遷移至 PostgreSQL（開源免費）。 |
| ORM | SQLAlchemy 2.x | MIT（全免費） | 抽象層完善，同時支援 SQLite 與 PostgreSQL，利於未來資料庫遷移。 | 跨平台純 Python 穩定運作。 | 需注意 SQLite `Decimal` 映射，須以自訂精確型別確保零精度遺失。 |
| Migration | Alembic | MIT（全免費） | SQLAlchemy 官方遷移工具，版本控制清晰。 | 完整支援 Windows CLI 執行。 | SQLite 對 `ALTER TABLE` 支援有限，遷移腳本必須啟用 `render_as_batch=True`。 |
| Scheduler | APScheduler | MIT（全免費） | 支援 Cron / Interval / Date 排程與時區設定，無需外部 Broker。 | 與 FastAPI 生命週期整合容易。 | 多進程環境會重複觸發排程；必須以單一排程行程加程序鎖（Mutex/Lock）管控。 |
| Real-time | FastAPI WebSocket | MIT（全免費） | 原生支援、免額外訊息伺服器，足以支撐個人多裝置即時看板推送。 | 穩定支援 Windows 本機與區域網路連線。 | 斷線需前端實作自動重連與快照補齊；若跨公網須走 WSS（HTTPS）。 |
| Chart | Apache ECharts | Apache 2.0（全免費） | 原生支援 K 線、折線、買賣點標記（markPoint）、縮放區間與 RWD，非常契合歷史成本比較圖。 | 純前端函式庫，無作業系統限制。 | 套件體積較大，採用按需引入（Tree-shaking）控制載入速度；輕量備選為 TradingView Lightweight Charts（Apache 2.0，功能較專注行情線圖）。 |
| Mobile | PWA + RWD | 開放網頁標準（免費） | 單一程式碼同時支援 Windows、macOS、iOS、Android，免上架費用（符合 NT$0）。 | 前端靜態資源打包即可支援。 | iOS Web Push 強制要求 HTTPS、使用者手動「加入主畫面」且受限於 iOS 版本；需搭配 Telegram / LINE 作為可靠行動通知備援。 |
| Calculation | Python `decimal.Decimal` | Python 標準庫（免費） | 精確十進位運算、可設定進位規則（`ROUND_HALF_UP` 等），完全避免二進位浮點誤差。 | 內建於 Python，無外部相依。 | 效能略低於 `float`，但個人投資組合規模（數十至數百檔標的）微秒級完成，遠低於 1 秒設計目標。 |
| Backend Test | Pytest | MIT（全免費） | 語法簡潔、Fixture 強大，適合參數化測試所有金融公式與邊界條件。 | Windows 完整支援。 | 無重大限制。 |
| Frontend Test | Vitest | MIT（全免費） | 與 Vite 原生整合、執行速度快，支援 TypeScript 元件與邏輯測試。 | Windows 完整支援。 | 無重大限制。 |
| E2E Test | Playwright | Apache 2.0（全免費） | 跨瀏覽器自動化測試穩定，可驗證 Dashboard、主題、漲跌色與 PWA 流程。 | Windows 完整支援。 | 首次安裝需下載瀏覽器二進位檔，僅限開發／CI 環境。 |
| Deployment | Windows 本機背景服務 | 免費（WinSW MIT / NSSM Public Domain） | 利用既有 Windows 電腦達成 NT$0 全天候運行。 | 成熟穩定，支援開機自啟與當機自動重啟。 | 受限於電腦休眠／關機與 Session 0 隔離（詳見第 10 節與第 14 節）。 |
| Version Control | Git | GPLv2（免費） | 標準版本控制工具，便於追蹤規格、程式碼與回滾。 | Windows 原生支援（Git for Windows）。 | 嚴禁將 `.env`、憑證、DB 檔提交至版控（須設 `.gitignore`）。 |

**整體評估結論**：候選技術堆疊在相容性、免費授權、維護成本及 Windows 本機部署可行性上均高度適配，**無需汰換主要技術**；惟實作時必須落實上述限制之架構對策（單一背景行程鎖、Alembic Batch Mode、`Decimal` 字串序列化、獨立 User-Session 桌面通知代理及 iOS PWA 備援通知）。

---

## 4. System Context & Component Diagrams

### 4.1 System Context Diagram（系統脈絡圖）

```mermaid
flowchart LR
    UserDesktop["使用者 (Windows/macOS 瀏覽器與桌面)"]
    UserMobile["使用者 (iOS/Android PWA 與行動通知)"]

    IMS["IMS 系統 (Modular Monolith + Background Service)"]
    ToastAgent["Windows User-Session 桌面通知代理"]
    Bridge["選配 Windows Broker Bridge (未來 DLL 隔離)"]

    MockExt["Mock Broker / Mock Market Data (目前開發與測試唯一來源)"]
    BrokerExt["未來外部券商 (台新 Core/Nova/複委託 API - UNKNOWN)"]
    ImportExt["靜態/手動來源 (手動輸入/CSV/Excel/成交 Email)"]
    MarketExt["未來行情來源 (TWSE/Alpaca Basic/台新行情 - 待查核)"]
    FxExt["免費公開匯率來源 (TWD/USD - 待查核)"]
    NotifyExt["外部通知服務 (Web Push/LINE/Telegram/Email)"]

    UserDesktop -->|"HTTPS / WSS"| IMS
    UserMobile -->|"HTTPS / WSS (經安全通道)"| IMS
    IMS -->|"本機 IPC / WS"| ToastAgent
    ToastAgent -->|"Windows Toast"| UserDesktop

    IMS -->|"Adapter Port"| MockExt
    IMS -.->|"選配本機 IPC"| Bridge
    Bridge -.->|"官方唯讀 API"| BrokerExt
    IMS -->|"TradeImport Port"| ImportExt
    IMS -.->|"MarketData Port"| MarketExt
    IMS -.->|"ExchangeRate Port"| FxExt
    IMS -->|"Notification Port (配額控管)"| NotifyExt
    NotifyExt -->|"推播/訊息/信件"| UserMobile
    NotifyExt -->|"推播/訊息/信件"| UserDesktop
```

### 4.2 Component Diagram（系統元件與分層圖）

```mermaid
flowchart TD
    subgraph L1["1. Presentation Layer"]
        UI["React + TypeScript + Vite PWA (Dashboard / 持股 / 成本圖 / 設定)"]
        API["FastAPI REST Controllers & WebSocket Gateway"]
    end

    subgraph L2["2. Application Layer"]
        Orch["Use Case Services (Account/Order/Execution/Market/Portfolio/Analytics)"]
        EvtProc["Event Processing (Outbox Worker & Dispatcher)"]
        Sched["Scheduler (APScheduler + Market Calendar)"]
        NotifEng["Notification Engine (Rule/Queue/Router/Quota/Retry/Tracker)"]
        SysOps["Auth / Audit Log / System Health / Backup & Restore"]
    end

    subgraph L3["3. Domain Layer"]
        CalcEng["Calculation Engine (Pure Decimal: AvgCost / FIFO / PnL / XIRR / TWR)"]
        Validator["Data Validation & Domain Models (Order/Execution/Lot/Quote/Dividend)"]
        Ports["Abstract Ports (Broker/MarketData/Notification/FX/Import/Repo)"]
    end

    subgraph L4["4. Infrastructure Layer"]
        Sec["Security & Secret Manager (Windows Credential Manager / DPAPI / Masking)"]
        LogHealth["Structured Logger & Health Probes"]
        Cache["In-Memory Latest Quote Cache & Rate Limiter"]
    end

    subgraph L5["5. Data Access Layer"]
        UoW["SQLAlchemy Unit of Work & Repositories"]
        DB["SQLite WAL (ims_mock.db / ims_prod.db + Outbox + Alembic)"]
    end

    subgraph L6["6. External Adapter Layer"]
        BrkAdp["Broker & Import Adapters (Mock / CSV / Excel / Email / Manual / Future Taishin)"]
        MktAdp["MarketData & FX Adapters (Mock / Future TWSE / Alpaca / Taishin)"]
        NtfAdp["Notification Adapters (WebPush / LINE / Telegram / Email / Toast / WebCenter)"]
    end

    UI --> API
    API --> Orch
    API --> SysOps
    Orch --> Validator
    Orch --> CalcEng
    Orch --> Ports
    EvtProc --> Orch
    EvtProc --> NotifEng
    Sched --> EvtProc
    NotifEng --> Ports
    SysOps --> Ports

    UoW -.->|"實作 Repo Port"| Ports
    UoW --> DB
    BrkAdp -.->|"實作 Broker/Import Port"| Ports
    MktAdp -.->|"實作 MarketData/FX Port"| Ports
    NtfAdp -.->|"實作 Notification Port"| Ports
    Sec --> SysOps
    Cache --> Orch
    LogHealth --> SysOps
```

---

## 5. Architecture Layers & Dependency Rules（架構分層與依賴規範）

### 5.1 六層職責定義

| 層級 | 名稱 | 核心職責 |
| --- | --- | --- |
| Layer 1 | **Presentation Layer** | 提供 RWD/PWA 前端介面、FastAPI REST 端點、WebSocket 推送閘道、請求參數基礎格式驗證與回應 DTO 序列化（所有金融數值以字串傳遞）。 |
| Layer 2 | **Application Layer** | 編排業務流程（Use Cases）、管理交易邊界（Unit of Work）、事件派發與 Outbox 消費、背景排程觸發、通知規則與額度調度、身分驗證與稽核記錄。 |
| Layer 3 | **Domain Layer** | 封裝核心領域實體、值物件（Value Objects）、領域不變量驗證、獨立純函式 Calculation Engine 以及外部依賴抽象介面（Ports）。 |
| Layer 4 | **Infrastructure Layer** | 提供跨模組技術能力：Windows Credential Manager / DPAPI 機密存取、Log 遮罩、記憶體行情快取、限流器（Rate Limiter）、時區與市場行事曆工具。 |
| Layer 5 | **Data Access Layer** | 實作 Domain/Application 定義的 Repository Ports，封裝 SQLAlchemy ORM 映射、SQLite WAL 連線管理、交易提交與 Alembic 資料庫遷移。 |
| Layer 6 | **External Adapter Layer** | 實作外部服務 Ports，負責將外部券商、行情、匯率、檔案匯入及通知管道之原生協定轉譯為 IMS 內部標準模型，並處理重試與連線狀態回報。 |

### 5.2 依賴方向規範（Dependency Inversion）

```text
Presentation Layer  --->  Application Layer  --->  Domain Layer (Zero outward dependency)
                                  ^                     ^
                                  | (DI / Port Impl)    | (Port Impl)
Infrastructure Layer / Data Access Layer / External Adapter Layer
```

- **唯一允許方向**：外層指向內層（Domain Layer 位於最核心，不依賴任何外層框架）。
- **依賴注入組裝**：僅由獨立的 Composition Root（應用程式啟動模組）負責將 Concrete Repositories 與 Concrete Adapters 注入 Application Services。

### 5.3 禁止跨層操作事項（Forbidden Operations）

1. **禁止 Presentation 直接存取資料庫或外部 Adapter**：前端或 FastAPI Route 不得直接執行 SQLAlchemy 查詢，亦不得直接呼叫券商、行情或通知 Adapter。
2. **禁止 Domain 層匯入框架或 I/O 套件**：Domain Layer（含 Calculation Engine）禁止匯入 `fastapi`、`sqlalchemy`、`httpx`、檔案 I/O 或直接存取系統環境變數／資料庫。
3. **禁止 External Adapter 直接寫入資料庫**：所有外部回傳之委託、成交與行情資料，必須回傳標準 DTO 交由 Application Layer 經過 `Data Validation`、`Deduplication` 與 `Transaction` 後方可寫入。
4. **禁止 Adapter 越權執行交易操作**：任何 `BrokerAdapter` 介面與實作嚴禁定義下單、改單、刪單方法。
5. **禁止跨模組直連私有資料表**：模組僅能透過公開介面（Public Interface）或領域事件互動，不得跨模組直接修改他模組擁有之資料表。
6. **禁止繞過 Audit Log 與 Masking**：任何設定異動、憑證操作與通知發送均須經由統一安全與稽核機制，禁止自行 `print()` 或輸出未遮罩之原始外部回應至 Log。

---

## 6. Core Modules & Responsibilities（核心模組設計）

所有 21 個核心模組依**嚴格有向無環圖（DAG）**規劃，編號較大之模組僅依賴編號較小之模組或抽象 Port，徹底杜絕循環依賴。

| Module ID | 模組名稱 | 所屬層級 | 對應需求 IDs |
| --- | --- | --- | --- |
| `MOD-01` | Data Validation | Domain | `FR-002`, `FR-003`, `FR-004`, `NFR-002`, `NFR-003` |
| `MOD-02` | Calculation Engine | Domain | `CALC-001`, `FR-007`, `NFR-002`, `NFR-015` |
| `MOD-03` | Audit Log | Application / Infra | `FR-013`, `NFR-001`, `NFR-008` |
| `MOD-04` | Authentication | Application / Infra | `FR-001`, `FR-013`, `NFR-001`, `NFR-013` |
| `MOD-05` | Event Processing | Application | `FR-003`, `FR-004`, `FR-008`, `NFR-003`, `NFR-005` |
| `MOD-06` | Exchange Rate Management | Application | `FR-007`, `FR-012`, `NFR-002`, `NFR-014` |
| `MOD-07` | Account Management | Application | `FR-001`, `NFR-001`, `NFR-013`, `NFR-014` |
| `MOD-08` | Broker Integration | Application | `FR-001`, `FR-002`, `FR-003`, `FR-005`, `NFR-005`, `NFR-014` |
| `MOD-09` | Order Monitoring | Application | `FR-002`, `NFR-003`, `NFR-014` |
| `MOD-10` | Execution Monitoring | Application | `FR-003`, `NFR-002`, `NFR-003`, `NFR-004` |
| `MOD-11` | Market Data | Application | `FR-004`, `NFR-002`, `NFR-004`, `NFR-012`, `NFR-014`, `NFR-016` |
| `MOD-12` | Transaction Management | Application | `FR-003`, `FR-005`, `FR-013`, `NFR-003` |
| `MOD-13` | Corporate Actions | Application | `FR-005`, `FR-011`, `NFR-002`, `NFR-003` |
| `MOD-14` | Dividend Management | Application | `FR-011`, `FR-007`, `FR-008`, `NFR-002` |
| `MOD-15` | Portfolio Management | Application | `FR-005`, `FR-007`, `FR-010`, `NFR-002`, `NFR-003` |
| `MOD-16` | Historical Cost Analysis | Application | `FR-006`, `FR-010`, `NFR-002` |
| `MOD-17` | Performance Analysis | Application | `FR-007`, `FR-010`, `FR-012`, `NFR-002` |
| `MOD-18` | Notification Engine | Application | `FR-008`, `FR-009`, `FR-010`, `NFR-012`, `NFR-013`, `NFR-016` |
| `MOD-19` | System Health | Application | `FR-010`, `FR-013`, `NFR-005`, `NFR-008` |
| `MOD-20` | Scheduler | Application | `FR-004`, `FR-008`, `FR-011`, `FR-013`, `NFR-005`, `NFR-016` |
| `MOD-21` | Backup and Restore | Application | `FR-013`, `NFR-001`, `NFR-003`, `NFR-011` |

### 6.1 各模組詳細規格

#### MOD-01 — Data Validation
- **Responsibility**：執行所有輸入資料（委託、成交、行情、匯率、匯入檔、公司行動）之型別、精確數值（`Decimal`）、時區（UTC）、幣別、市場代碼與欄位完整性驗證。
- **Input**：原始 DTO（來自 Adapter、API 或檔案解析器）。
- **Output**：驗證通過之標準領域物件，或結構化驗證錯誤清單（`ValidationResult`）。
- **Dependencies**：None（純領域邏輯）。
- **Public Interface**：`validate_execution()`, `validate_order()`, `validate_quote()`, `validate_import_batch()`, `validate_corporate_action()`。
- **Error Handling**：拒絕非法數值（如負股數、NaN、非 Decimal 精度異常）並回傳明確錯誤碼；缺漏之非強制費用／匯率標記為 `UNKNOWN` 而非補 0。
- **Testing Strategy**：Pytest 參數化單元測試覆蓋所有欄位邊界、格式錯誤與缺值標記。
- **Related Requirement IDs**：`FR-002`, `FR-003`, `FR-004`, `NFR-002`, `NFR-003`。

#### MOD-02 — Calculation Engine
- **Responsibility**：作為全系統唯一金融計算引擎，以純函式計算加權平均成本、FIFO 成本與批次扣減、每股價差、價格變動率、市值、未實現／已實現／今日／累計損益、含股息總報酬率、匯率損益、XIRR、TWR 與最大回撤。
- **Input**：不可變金融資料快照（交易批次、目前報價、費用、股息、匯率、公司行動調整紀錄、計算方法參數）。
- **Output**：含公式版本、計算方法、輸入摘要與精確 `Decimal` 數值（或缺值 `UNKNOWN` 狀態）之計算結果物件。
- **Dependencies**：`MOD-01`。
- **Public Interface**：`calculate_weighted_average()`, `calculate_fifo()`, `calculate_lot_comparison()`, `calculate_unrealized_pnl()`, `calculate_realized_pnl()`, `calculate_portfolio_metrics()`。
- **Error Handling**：安全處理除以零（回傳 `UNDEFINED` / `UNKNOWN` 狀態而非拋出未攔截例外）；任一關鍵輸入為 `UNKNOWN` 時向上傳播不確定狀態，絕不預設為 0。
- **Testing Strategy**：高覆蓋率 Pytest 單元測試與屬性測試，驗證與試算表人工驗算 100% 一致，涵蓋零股、碎股、負損益與缺值情境。
- **Related Requirement IDs**：`CALC-001`, `FR-007`, `NFR-002`, `NFR-015`。

#### MOD-03 — Audit Log
- **Responsibility**：記錄不可隨意竄改之系統稽核紀錄（設定變更、帳戶管理、同步結果、匯入作業、通知派送、驗證失敗與安全事件），並強制執行敏感資訊遮罩。
- **Input**：稽核事件物件（行為者、動作類型、資源 ID、結果、遮罩後摘要、時間戳 UTC）。
- **Output**：持久化之稽核紀錄與分頁查詢結果。
- **Dependencies**：DAL `AuditLogRepository` Port、Infra Masking Utility。
- **Public Interface**：`record_event()`, `query_audit_logs()`, `export_audit_logs()`。
- **Error Handling**：寫入前強制套用機密遮罩濾鏡；若資料庫暫時鎖定則重試並寫入本機安全故障紀錄檔（同樣遮罩敏感欄位）。
- **Testing Strategy**：單元測試驗證所有敏感關鍵字（Token、Password、Cert、API Key）皆被遮罩，並測試查詢過濾正確性。
- **Related Requirement IDs**：`FR-013`, `NFR-001`, `NFR-008`。

#### MOD-04 — Authentication
- **Responsibility**：管理使用者登入驗證、本機帳號密碼雜湊（Argon2/bcrypt）、Session 生命週期、登出撤銷、登入失敗速率限制與安全操作授權。
- **Input**：登入憑證、Session Token、密碼變更請求。
- **Output**：驗證結果、Session Cookie/Token、使用者安全上下文。
- **Dependencies**：`MOD-03`、DAL `AuthRepository` Port、Infra Secret Manager。
- **Public Interface**：`authenticate()`, `verify_session()`, `revoke_session()`, `rotate_session()`, `update_password()`。
- **Error Handling**：連續登入失敗觸發退避鎖定並寫入 `MOD-03` 稽核紀錄；錯誤訊息不洩漏帳號細節。
- **Testing Strategy**：單元與整合測試驗證密碼雜湊、過期 Session 拒絕、防暴力破解與登出失效。
- **Related Requirement IDs**：`FR-001`, `FR-013`, `NFR-001`, `NFR-013`。

#### MOD-05 — Event Processing
- **Responsibility**：管理系統內部事件匯流排與 SQLite Transactional Outbox，確保關鍵事件持久化、去重、有序派發、重試、Dead-Letter 隔離與重啟恢復。
- **Input**：領域事件（`ExecutionReceived`、`OrderUpdated`、`ThresholdCrossed` 等）。
- **Output**：事件派送至已註冊訂閱者（透過 DI 註冊，避免靜態循環依賴）與事件處理狀態紀錄。
- **Dependencies**：`MOD-03`、DAL `OutboxRepository` Port。
- **Public Interface**：`enqueue_in_tx()`, `publish_ephemeral()`, `register_handler()`, `process_pending_outbox()`, `recover_inflight_events()`。
- **Error Handling**：處理失敗依指數退避排入重試；超過上限轉入 Dead-Letter 並寫入稽核與系統異常告警。
- **Testing Strategy**：模擬程序崩潰與重複投遞之整合測試，驗證 Outbox 原子性、去重與重啟補跑。
- **Related Requirement IDs**：`FR-003`, `FR-004`, `FR-008`, `NFR-003`, `NFR-005`。

#### MOD-06 — Exchange Rate Management
- **Responsibility**：管理 TWD、USD 及未來幣別之匯率取得、來源標示、歷史匯率保存與查詢，支援雙幣別換算與匯率損益計算。
- **Input**：幣別對（如 `USD/TWD`）、日期、外部 `ExchangeRateAdapter` 回應或手動輸入匯率。
- **Output**：附帶來源、更新時間與即時／參考狀態之精確 `Decimal` 匯率（缺少時回傳 `UNKNOWN`）。
- **Dependencies**：`MOD-01`, `MOD-03`、`ExchangeRateAdapter` Port、DAL `ExchangeRateRepository` Port。
- **Public Interface**：`sync_latest_rates()`, `get_rate_at()`, `get_latest_rate()`, `record_manual_rate()`。
- **Error Handling**：外部匯率取得失敗時保留最後有效值並標示過期／延遲，若完全無資料則回傳 `UNKNOWN`，絕不補 0 或硬寫匯率。
- **Testing Strategy**：以 Mock Adapter 測試正常換算、跨日歷史查詢與缺失匯率回傳 `UNKNOWN`。
- **Related Requirement IDs**：`FR-007`, `FR-012`, `NFR-002`, `NFR-014`。

#### MOD-07 — Account Management
- **Responsibility**：管理多個券商帳戶（台股、美股複委託、Mock 測試帳戶）、連線狀態、最後同步時間、資料來源標籤及環境隔離檢查。
- **Input**：帳戶建立／更新請求、安全憑證參考識別（僅存 Reference Key，機密存 Windows Credential Manager）、連線狀態更新。
- **Output**：帳戶清單、連線與同步狀態摘要。
- **Dependencies**：`MOD-01`, `MOD-03`, `MOD-04`、DAL `AccountRepository` Port、Infra Secret Manager。
- **Public Interface**：`create_account()`, `update_account()`, `list_accounts()`, `update_connection_status()`, `record_sync_checkpoint()`。
- **Error Handling**：禁止於 Production 環境建立或混入 Mock 帳戶；刪除帳戶前檢查關聯資料採軟停用以保留歷史稽核。
- **Testing Strategy**：單元與整合測試驗證多帳戶隔離、憑證不入 DB 與狀態更新。
- **Related Requirement IDs**：`FR-001`, `NFR-001`, `NFR-013`, `NFR-014`。

#### MOD-08 — Broker Integration
- **Responsibility**：協調券商 Adapter（目前僅啟用 `MockBrokerAdapter`）與交易匯入 Adapter（手動、CSV、Excel、Email），管理唯讀連線、指數退避重連、斷線補回游標與原始事件標準化轉交。
- **Input**：帳戶設定、券商串流／輪詢事件、匯入檔案或信件內容。
- **Output**：標準化委託／成交／券商庫存快照事件，並透過 `MOD-05` 發布連線狀態（`ConnectionLost`、`ConnectionRestored`、`SyncCompleted`、`SyncFailed`）。
- **Dependencies**：`MOD-01`, `MOD-03`, `MOD-05`, `MOD-07`、`BrokerAdapter` Port、`TradeImportAdapter` Port。
- **Public Interface**：`connect_account()`, `disconnect_account()`, `sync_since_checkpoint()`, `import_trades()`, `fetch_broker_positions()`。
- **Error Handling**：連線中斷觸發指數退避重連與 `ConnectionLost` 事件；偵測到非唯讀或未授權操作立即阻斷並記錄安全阻礙。
- **Testing Strategy**：使用 `MockBrokerAdapter` 模擬斷線、重連補回、重複推送與錯誤回報。
- **Related Requirement IDs**：`FR-001`, `FR-002`, `FR-003`, `FR-005`, `NFR-005`, `NFR-014`。

#### MOD-09 — Order Monitoring
- **Responsibility**：維護唯讀委託單狀態（未成交、部分成交、全部成交、已取消、已拒絕、尚未確認）及完整狀態變更歷史紀錄。
- **Input**：來自 `MOD-08` 之標準化委託事件。
- **Output**：最新委託清單、未成交委託視圖、委託狀態歷史，並發送 `OrderUpdated` 事件。
- **Dependencies**：`MOD-01`, `MOD-03`, `MOD-05`, `MOD-07`、DAL `OrderRepository` Port。
- **Public Interface**：`upsert_order_from_event()`, `get_open_orders()`, `get_order_history()`。
- **Error Handling**：無法辨識之外部狀態一律映射為「尚未確認」並記錄警告；嚴禁依市場股價推定委託成交。
- **Testing Strategy**：狀態機單元測試覆蓋所有委託狀態轉換、亂序事件處理與未知狀態保護。
- **Related Requirement IDs**：`FR-002`, `NFR-003`, `NFR-014`。

#### MOD-10 — Execution Monitoring
- **Responsibility**：處理成交事件驗證、成交去重、同一委託部分成交累計、成交修正（`ExecutionCorrected`）與交易原語寫入。
- **Input**：來自 `MOD-08`（或匯入）之標準化成交事件。
- **Output**：去重後之不可變成交紀錄、部分成交彙總狀態，並於同一資料庫交易寫入 Outbox 發布 `ExecutionReceived` / `ExecutionCorrected`。
- **Dependencies**：`MOD-01`, `MOD-03`, `MOD-05`, `MOD-07`, `MOD-09`、DAL `ExecutionRepository` Port。
- **Public Interface**：`ingest_execution()`, `ingest_execution_batch()`, `get_recent_executions()`, `get_executions_by_order()`。
- **Error Handling**：依 `(account_id, source, external_execution_id)` 唯一約束攔截重複成交，視為冪等成功且不發重複通知；驗證失敗不入庫並記錄異常。
- **Testing Strategy**：單元與整合測試驗證重複事件冪等性、多筆部分成交累計正確性及 3 秒內內部處理設計目標。
- **Related Requirement IDs**：`FR-003`, `NFR-002`, `NFR-003`, `NFR-004`。

#### MOD-11 — Market Data
- **Responsibility**：從 `MarketDataAdapter` 接收或輪詢台股與美股個股／ETF 報價，驗證並標註來源、即時／延遲狀態、交易時段（盤前／盤中／盤後／休市）與交易所範圍，維護最新行情快取、歷史收盤價及行情過期偵測。
- **Input**：`MarketDataAdapter` 報價串流／輪詢資料、觀察標的清單、市場交易行事曆。
- **Output**：最新報價快取、歷史日線資料，並觸發 `QuoteReceived` 與 `QuoteStale` 事件。
- **Dependencies**：`MOD-01`, `MOD-03`, `MOD-05`、`MarketDataAdapter` Port、DAL `MarketDataRepository` Port、Infra Quote Cache & Market Calendar。
- **Public Interface**：`ingest_quote()`, `get_latest_quote()`, `get_historical_prices()`, `check_stale_quotes()`, `sync_watchlist_quotes()`。
- **Error Handling**：超過時效門檻且處於開盤時段自動標示 `STALE` 並發出 `QuoteStale`；休市時段維持收盤參考狀態不誤報過期；嚴禁將延遲或單一交易所報價標示為全市場即時行情。
- **Testing Strategy**：Mock 行情測試即時／延遲標籤、盤中過期偵測、夏令時間切換與 1 秒內更新傳遞鏈路。
- **Related Requirement IDs**：`FR-004`, `NFR-002`, `NFR-004`, `NFR-012`, `NFR-014`, `NFR-016`。

#### MOD-12 — Transaction Management
- **Responsibility**：整合來自 `MOD-10`（成交）、手動輸入、CSV/Excel 匯入、定期定額與股票移轉之帳務流水，提供統一、可稽核之交易總帳（Ledger）與匯出功能。
- **Input**：確認後之成交紀錄、手動／匯入交易、股票移轉紀錄。
- **Output**：標準化帳務交易總帳與 CSV/JSON 匯出資料。
- **Dependencies**：`MOD-01`, `MOD-03`, `MOD-07`, `MOD-10`、DAL `TransactionRepository` Port。
- **Public Interface**：`record_transaction()`, `list_transactions()`, `export_transactions()`, `get_symbol_ledger()`。
- **Error Handling**：維持帳務不可靜默覆蓋原則，更正以沖正／調整紀錄呈現並記錄於 `MOD-03`。
- **Testing Strategy**：整合測試驗證手動輸入、匯入與成交事件轉入總帳之欄位一致性與匯出完整性。
- **Related Requirement IDs**：`FR-003`, `FR-005`, `FR-013`, `NFR-003`。

#### MOD-13 — Corporate Actions
- **Responsibility**：管理股票分割、反向分割、減資、合併與股票股利等公司行動事件，產出供批次持股與成本調整使用之標準調整因子。
- **Input**：使用者登錄或驗證後之公司行動事件（標的、生效日、比例）。
- **Output**：公司行動紀錄與生效調整規則。
- **Dependencies**：`MOD-01`, `MOD-03`, `MOD-07`、DAL `CorporateActionRepository` Port。
- **Public Interface**：`register_corporate_action()`, `get_actions_for_symbol()`, `apply_split_factor()`。
- **Error Handling**：無效分割比例（<=0）直接拒絕；調整歷程可追溯且支援重算。
- **Testing Strategy**：單元測試驗證 2-for-1 分割、反向分割對股數與單位成本之總成本守恆。
- **Related Requirement IDs**：`FR-005`, `FR-011`, `NFR-002`, `NFR-003`。

#### MOD-14 — Dividend Management
- **Responsibility**：管理除權息日、股息發放日、預估股息與實際入帳股息、股息再投入（DRIP）、歷史股息與年度股息統計。
- **Input**：除權息排程、實際入帳確認、DRIP 設定。
- **Output**：股息明細、年度統計、除息／發放提醒觸發事件。
- **Dependencies**：`MOD-01`, `MOD-03`, `MOD-05`, `MOD-06`, `MOD-07`, `MOD-13`、DAL `DividendRepository` Port。
- **Public Interface**：`schedule_dividend()`, `confirm_dividend_payout()`, `record_drip()`, `get_annual_dividend_summary()`。
- **Error Handling**：嚴格區分「預估」與「實際入帳」，未確認入帳前不計入實際已領股息；缺稅率或匯率標示 `UNKNOWN`。
- **Testing Strategy**：單元測試驗證預估轉實際、跨幣別股息彙總與 DRIP 連動。
- **Related Requirement IDs**：`FR-011`, `FR-007`, `FR-008`, `NFR-002`。

#### MOD-15 — Portfolio Management
- **Responsibility**：維護持股彙總（持有股數、可用股數）、每批買進紀錄（Lot）與剩餘股數，呼叫 `MOD-02` 分別計算加權平均成本與 FIFO 損益，並執行券商庫存與 IMS 持股差異核對。
- **Input**：來自 `MOD-12` 交易總帳、`MOD-11` 最新報價、`MOD-06` 匯率、`MOD-13` 公司行動、`MOD-14` 股息與券商庫存快照。
- **Output**：持股明細、獨立之加權平均／FIFO 損益結果、券商成本 vs IMS 成本並排對照、庫存差異核對報告，並發布 `PositionUpdated` 與 `ProfitLossUpdated`。
- **Dependencies**：`MOD-02`, `MOD-03`, `MOD-05`, `MOD-06`, `MOD-07`, `MOD-11`, `MOD-12`, `MOD-13`, `MOD-14`、DAL `PortfolioRepository` Port。
- **Public Interface**：`rebuild_positions()`, `apply_execution_update()`, `recalculate_pnl_on_quote()`, `reconcile_with_broker_positions()`, `get_portfolio_summary()`。
- **Error Handling**：券商庫存與 IMS 計算不一致時產生差異報告與通知，絕不自動覆蓋原始成交紀錄；加權平均與 FIFO 獨立存放絕不混用。
- **Testing Strategy**：整合測試驗證買進／部分賣出／完全出清、對帳差異偵測與即時報價重算。
- **Related Requirement IDs**：`FR-005`, `FR-007`, `FR-010`, `NFR-002`, `NFR-003`。

#### MOD-16 — Historical Cost Analysis
- **Responsibility**：針對每筆買進紀錄計算與當前股價之比較指標（買進日期／價格／股數、剩餘股數、目前股價、每股價差、價格變動百分比、未實現損益、持有期間），並組裝日／週／月／季／年及自訂區間之歷史成本與買賣標記圖表資料。
- **Input**：標的代碼、時間區間參數、批次持股、交易時間標記、歷史股價序列。
- **Output**：批次成本比較表與 Apache ECharts 專用標準時間序列 DTO。
- **Dependencies**：`MOD-02`, `MOD-11`, `MOD-12`, `MOD-15`。
- **Public Interface**：`get_lot_cost_comparisons()`, `get_price_vs_cost_series()`。
- **Error Handling**：缺少部分日期歷史股價時於時間序列中標註缺值，不自行線性偽造真實成交價。
- **Testing Strategy**：單元測試驗證各時間區間過濾、買賣點座標對齊與批次價差計算正確性。
- **Related Requirement IDs**：`FR-006`, `FR-010`, `NFR-002`。

#### MOD-17 — Performance Analysis
- **Responsibility**：提供多期間（日／週／月／季／年）報酬、個股／ETF／台美股績效、幣別與產業配置、持股集中度、歷史最大回撤、XIRR、TWR 與歷史資產淨值變化分析。
- **Input**：投資組合歷史快照、現金流（交易與股息）、匯率序列、標的分類元資料。
- **Output**：投資組合績效報表與配置視覺化資料。
- **Dependencies**：`MOD-02`, `MOD-06`, `MOD-11`, `MOD-14`, `MOD-15`、DAL `SnapshotRepository` Port。
- **Public Interface**：`get_period_returns()`, `get_allocation_breakdown()`, `get_risk_metrics()`, `get_equity_curve()`。
- **Error Handling**：缺少產業分類或歷史淨值點時標示未分類／`UNKNOWN`，避免誤導績效結論。
- **Testing Strategy**：以固定測試資料集驗證最大回撤、集中度與 XIRR/TWR 計算一致性。
- **Related Requirement IDs**：`FR-007`, `FR-010`, `FR-012`, `NFR-002`。

#### MOD-18 — Notification Engine
- **Responsibility**：執行使用者自訂之 20 類智慧通知規則判斷、門檻穿越、去重、冷卻時間、重新觸發、優先級、勿擾時間、隱私遮罩、免費額度控管、管道路由／備援切換、持久化佇列重試與送達追蹤。
- **Input**：來自 `MOD-05` 之領域事件、使用者通知規則與額度設定。
- **Output**：呼叫 `NotificationAdapter` 發送通知、更新通知歷史與剩餘額度，並發布 `ThresholdCrossed`、`NotificationRequested`、`NotificationSent`、`NotificationFailed`。
- **Dependencies**：`MOD-01`, `MOD-03`, `MOD-05`、`NotificationAdapter` Ports、DAL `NotificationRepository` Port、Infra Market/Timezone Utility。
- **Public Interface**：`evaluate_event()`, `dispatch_pending_queue()`, `send_test_notification()`, `get_quota_status()`, `list_notification_history()`。
- **Error Handling**：行情過期時阻擋一般股價通知；任一管道達免費額度上限即硬停並切換已授權免費備援，絕不產生費用；發送失敗依指數退避重試。
- **Testing Strategy**：單元與整合測試完整驗證 20 類規則、門檻穿越防洗版、冷卻、勿擾、額度歸零備援切換與隱私模式遮罩。
- **Related Requirement IDs**：`FR-008`, `FR-009`, `FR-010`, `NFR-012`, `NFR-013`, `NFR-016`。

#### MOD-19 — System Health
- **Responsibility**：彙整系統健康檢查（資料庫狀態、背景服務存活、排程狀態、Outbox 積壓量、各外部 Adapter 連線狀態、行情過期數、通知剩餘免費額度）。
- **Input**：透過 `HealthProbe` 介面註冊之各元件探針回報。
- **Output**：健康檢查 API 回應與 Dashboard 狀態摘要。
- **Dependencies**：`MOD-03`, `MOD-05`、`HealthProbe` Port（由各元件於 Composition Root 註冊，無循環依賴）。
- **Public Interface**：`register_probe()`, `get_health_summary()`, `get_component_diagnostics()`。
- **Error Handling**：單一探針超時或異常時隔離標示該元件為 `DEGRADED`/`UNHEALTHY`，不影響整體健康端點回應。
- **Testing Strategy**：單元測試驗證單一元件異常時正確回報降級狀態。
- **Related Requirement IDs**：`FR-010`, `FR-013`, `NFR-005`, `NFR-008`。

#### MOD-20 — Scheduler
- **Responsibility**：以 APScheduler 執行定期排程任務（行情輪詢、過期偵測、斷線重試掃描、除息與發放提醒掃描、每日／每週投資摘要、歷史資產快照、定期備份檢查），並結合台股與美股交易日曆及夏令時間調整。
- **Input**：排程設定、市場行事曆與時區規則。
- **Output**：向 `MOD-05` 投遞定期排程命令／事件。
- **Dependencies**：`MOD-03`, `MOD-05`, `MOD-19`、Infra Market Calendar & Process Lock。
- **Public Interface**：`start()`, `shutdown()`, `trigger_job_now()`, `list_jobs()`。
- **Error Handling**：啟動時取得單一實例鎖防止重複排程；單一任務失敗捕捉記錄不中斷其他排程。
- **Testing Strategy**：單元測試驗證台美股休市日略過、夏令時間切換與防重入鎖機制。
- **Related Requirement IDs**：`FR-004`, `FR-008`, `FR-011`, `FR-013`, `NFR-005`, `NFR-016`。

#### MOD-21 — Backup and Restore
- **Responsibility**：執行 SQLite WAL 安全線上備份、非機密設定匯出、備份完整性校驗（SHA-256）與受控還原流程。
- **Input**：手動或排程備份指令、待還原之備份檔案與密碼／校驗碼。
- **Output**：版本化備份封存檔與還原驗證報告。
- **Dependencies**：`MOD-03`, `MOD-04`、DAL `BackupPort`。
- **Public Interface**：`create_backup()`, `verify_backup()`, `restore_backup()`, `list_backups()`。
- **Error Handling**：還原前自動建立回滾快照並驗證版本相容性與校驗碼；明文備份嚴禁納入 Windows Credential Manager 內之私密憑證。
- **Testing Strategy**：整合測試驗證於寫入進行中執行線上備份、校驗及還原至全新目錄後資料 100% 一致。
- **Related Requirement IDs**：`FR-013`, `NFR-001`, `NFR-003`, `NFR-011`。

---

## 7. External Adapter Architecture（外部轉接器架構）

所有外部整合皆以統一抽象介面（Port）實作，透過 DI 切換，**目前僅允許啟用 Mock Adapter 進行開發與測試**。

### 7.1 統一介面定義（Ports）

| Port 介面 | 核心職責與操作範圍 | 強制約束 |
| --- | --- | --- |
| `BrokerAdapter` | `connect()`, `disconnect()`, `health_check()`, `fetch_orders()`, `fetch_executions(since)`, `fetch_positions()`, `subscribe_events()` | **嚴格唯讀**：介面永久禁止宣告下單、改單、刪單方法；所有回傳必須附帶 `source` 與 `environment`。 |
| `MarketDataAdapter` | `connect()`, `disconnect()`, `get_quote(symbol)`, `subscribe_quotes(symbols)`, `get_historical_ohlcv(symbol, range)`, `get_capabilities()` | 必須明確回報 `is_realtime`、`delay_seconds`、`exchange_scope`（不得將單一交易所報價標為全市場即時）。 |
| `NotificationAdapter` | `send(message)`, `check_health()`, `supports_delivery_receipt()`, `get_channel_name()` | 須回傳結構化發送結果（`SENT` / `DELIVERED_CONFIRMED` / `FAILED` + 錯誤分類），不自行管理額度（由 Quota Manager 統一控管）。 |
| `ExchangeRateAdapter` | `get_latest_rate(base, quote)`, `get_historical_rate(base, quote, date)` | 必須標示來源、更新時間與是否為官方／參考匯率；查無資料回傳 `None`（由系統標記 `UNKNOWN`）。 |
| `TradeImportAdapter` | `parse(source_payload)`, `validate_schema()`, `get_import_source_type()` | 產出標準待審核交易批次並保留原始來源識別與去重鍵。 |

### 7.2 候選 Adapter 清單與確認狀態

| 分類 | Adapter 名稱 | 實作 Port | 當前狀態 | 說明 |
| --- | --- | --- | --- | --- |
| 券商 | `MockBrokerAdapter` | `BrokerAdapter` | `CONFIRMED`（目前唯一允許啟用） | 模擬委託、部分成交、全部成交、取消、拒絕、斷線與庫存差異。 |
| 券商 | `TaishinCoreAdapter` | `BrokerAdapter` | `UNKNOWN`（待營業員回覆） | 未確認資格、費用、憑證與唯讀權限，目前僅預留介面。 |
| 券商 | `TaishinNovaAdapter` | `BrokerAdapter` | `UNKNOWN`（待營業員回覆） | 未確認資格、費用、憑證與唯讀權限，目前僅預留介面。 |
| 券商 | `TaishinOverseasAdapter` | `BrokerAdapter` | `UNKNOWN`（待營業員回覆） | 美股複委託 API 支援性未確認，目前僅預留介面。 |
| 交易匯入 | `ManualTradeAdapter` | `TradeImportAdapter` | `CONFIRMED` | 處理使用者手動輸入之交易與持股調整。 |
| 交易匯入 | `CsvTradeAdapter` | `TradeImportAdapter` | `CONFIRMED` | 解析券商匯出或標準 CSV 交易／庫存檔。 |
| 交易匯入 | `ExcelTradeAdapter` | `TradeImportAdapter` | `CONFIRMED` | 對應 `requirements.md` BRK-04，解析 `.xlsx` 交易／庫存檔。 |
| 交易匯入 | `EmailTradeAdapter` | `TradeImportAdapter` | `REQUIRES_TEST` | 解析券商成交通知 Email，需實際信件樣本驗證格式。 |
| 行情 | `MockMarketDataAdapter` | `MarketDataAdapter` | `CONFIRMED`（目前唯一允許啟用） | 模擬台美股即時、延遲、過期與盤前／盤中／盤後／休市報價。 |
| 行情 | `TaishinMarketDataAdapter` | `MarketDataAdapter` | `UNKNOWN`（待營業員回覆） | 依賴台新 Nova/Core 行情費用與授權確認。 |
| 行情 | `TwseMarketDataAdapter` | `MarketDataAdapter` | `REQUIRES_TEST` | 合法公開台股行情，須查核官方速率限制與延遲特性。 |
| 行情 | `AlpacaMarketDataAdapter` | `MarketDataAdapter` | `REQUIRES_ACCOUNT` | 美股免費 Basic 方案（IEX 範圍），須標註部分交易所屬性，不得標示全市場即時。 |
| 通知 | `WebPushAdapter` | `NotificationAdapter` | `REQUIRES_ACCOUNT` | PWA 手機／瀏覽器推播（VAPID），須 HTTPS 安全來源。 |
| 通知 | `LineMessagingAdapter` | `NotificationAdapter` | `REQUIRES_ACCOUNT` | LINE Messaging API，免費額度採可配置上限並查核官方規範。 |
| 通知 | `TelegramAdapter` | `NotificationAdapter` | `REQUIRES_ACCOUNT` | Telegram Bot API，免費且跨平台可靠性高。 |
| 通知 | `EmailAdapter` | `NotificationAdapter` | `REQUIRES_ACCOUNT` | 標準 SMTP 寄信（如免費個人信箱應用密碼）。 |
| 通知 | `WindowsToastAdapter` | `NotificationAdapter` | `CONFIRMED` | 透過本機 User-Session 桌面代理發送 Windows Toast。 |
| 通知 | `WebNotificationAdapter` | `NotificationAdapter` | `CONFIRMED` | 寫入站內通知中心並透過 WebSocket 即時推送至前端。 |

### 7.3 選配 Windows Broker Bridge（DLL 隔離設計）

若未來台新 Core / Nova SDK 強制依賴 Windows 原生 DLL（或特定 32-bit 執行環境），IMS 不得讓整個 Core 後端直接綁定該 DLL，而是採**選配本機橋接程序（Windows Broker Bridge）**：

- **獨立程序**：Bridge 以獨立子服務運行於本機，封裝原生 DLL 與憑證呼叫，僅開放 `127.0.0.1` 或 Windows Named Pipe 供 IMS Core 透過雙向共享密鑰存取。
- **唯讀隔離**：Bridge 僅暴露查詢與唯讀訂閱端點，不實作任何交易方法。
- **故障隔離**：若原生 DLL 發生記憶體錯誤或崩潰，僅 Bridge 程序重啟並觸發 `ConnectionLost`，不導致 IMS Core、資料庫與通知引擎中斷。
- **零強制依賴**：未啟用原生 DLL 券商（例如 Mock、CSV、Email 或純 HTTP/WS API）時，無需安裝或啟動 Bridge。

---

## 8. Event-driven Architecture（事件驅動架構）

### 8.1 內部事件清單與持久化分級

| 事件名稱 | 觸發來源 | 持久化層級 | 主要消費者 |
| --- | --- | --- | --- |
| `OrderUpdated` | `MOD-09` | **Transactional Outbox（持久化）** | `MOD-18`（取消／拒絕通知）、WebSocket Gateway |
| `ExecutionReceived` | `MOD-10` | **Transactional Outbox（持久化）** | `MOD-12`, `MOD-15`, `MOD-18`、WebSocket Gateway |
| `ExecutionCorrected` | `MOD-10` | **Transactional Outbox（持久化）** | `MOD-12`, `MOD-15`, `MOD-18`, `MOD-03` |
| `PositionUpdated` | `MOD-15` | **Transactional Outbox（持久化）** | `MOD-18`（規則重評）、WebSocket Gateway |
| `QuoteReceived` | `MOD-11` | **記憶體快取＋非同步快照（高頻不阻塞 Outbox）** | `MOD-15`（即時損益）、`MOD-18`（價格門檻）、WebSocket Gateway |
| `QuoteStale` | `MOD-11` | **Transactional Outbox（持久化）** | `MOD-18`（過期警示）、`MOD-19`、WebSocket Gateway |
| `ProfitLossUpdated` | `MOD-15` | **記憶體即時推送（達門檻轉持久化事件）** | `MOD-18`（獲利／虧損／組合損益規則）、WebSocket Gateway |
| `ThresholdCrossed` | `MOD-18` | **Transactional Outbox（持久化）** | `MOD-18`（建立通知請求）、`MOD-03` |
| `NotificationRequested` | `MOD-18` | **Transactional Outbox / Persistent Queue** | `MOD-18`（Router / Quota / Dispatch） |
| `NotificationSent` | `MOD-18` | **Transactional Outbox（持久化）** | `MOD-18`（Delivery Tracker）、`MOD-03`、WebSocket Gateway |
| `NotificationFailed` | `MOD-18` | **Transactional Outbox（持久化）** | `MOD-18`（Retry / Fallback）、`MOD-03` |
| `ConnectionLost` | `MOD-08` / `MOD-11` | **Transactional Outbox（持久化）** | `MOD-18`（異常通知）、`MOD-19`、WebSocket Gateway |
| `ConnectionRestored` | `MOD-08` / `MOD-11` | **Transactional Outbox（持久化）** | `MOD-08`（觸發補回）、`MOD-19`、WebSocket Gateway |
| `SyncCompleted` | `MOD-08` / `MOD-11` | **Transactional Outbox（持久化）** | `MOD-07`（更新最後同步時間）、`MOD-19` |
| `SyncFailed` | `MOD-08` / `MOD-11` | **Transactional Outbox（持久化）** | `MOD-18`（同步異常通知）、`MOD-19`, `MOD-03` |

> 重要成交、委託、門檻觸發與通知事件**嚴禁僅保存於記憶體佇列**，必須透過 SQLite Transactional Outbox 持久化以防止程序崩潰或重啟造成漏單與漏通知。

### 8.2 標準事件封裝（Event Envelope）

每筆事件包含固定欄位：`event_id`（全局唯一 UUID）、`event_type`、`schema_version`、`occurred_at_utc`（ISO 8601 UTC）、`recorded_at_utc`、`environment`（`mock` / `prod`）、`source`、`account_id`（可空）、`aggregate_key`（排序分組鍵，如 `account_id:symbol`）、`correlation_id`、`idempotency_key`、`payload`。

### 8.3 生命週期、去重、順序與失敗復原

1. **生命週期**：`PENDING` -> `PROCESSING`（帶租約時間 `locked_until_utc`）-> `PROCESSED`；若暫時失敗 -> `RETRY_SCHEDULED`（設定 `next_retry_at_utc`）；超過最大重試次數 -> `DEAD_LETTER` 並觸發系統異常告警。
2. **原子寫入**：業務資料變更（如寫入成交紀錄）與新增 Outbox 事件於**同一個 SQLite Transaction** 提交，確保「狀態與事件同時成功或同時回滾」。
3. **去重機制**：
   - Outbox 寫入端對 `idempotency_key` 設唯一約束，防止相同事件重複入列。
   - 每個 Consumer 記錄已處理之 `(consumer_name, event_id)` 或業務冪等鍵，實現 At-least-once 派送下的冪等消費。
4. **順序處理**：Outbox Worker 依 `aggregate_key` 與單調遞增 `sequence_id` 依序派發，確保同一帳戶同標的之買賣成交與委託狀態不會倒序處理。
5. **重啟恢復**：系統啟動時，`MOD-05` 掃描所有未完成（`PENDING`、`RETRY_SCHEDULED` 及租約過期之 `PROCESSING`）事件，重設狀態並接續派發。

---

## 9. Data Flow Diagrams（核心資料流程圖）

### Flow A — 成交監控流程

```mermaid
flowchart LR
    A1["Broker Adapter (Mock/Future)"] --> A2["Execution Validation (MOD-01)"]
    A2 -->|"驗證通過"| A3["Deduplication Check (MOD-10)"]
    A2 -->|"驗證失敗"| AE["Audit Log & Error Alert (MOD-03)"]
    A3 -->|"重複事件"| AD["Idempotent Skip (No Duplicate)"]
    A3 -->|"新成交"| A4["SQLite Transaction (Execution + Ledger + Outbox)"]
    A4 -->|"ExecutionReceived"| A5["Portfolio & Lot Update (MOD-15)"]
    A5 --> A6["Calculation Engine (MOD-02: AvgCost & FIFO)"]
    A6 --> A7["Notification Engine (MOD-18) & WS Push"]
```

### Flow B — 行情監控流程

```mermaid
flowchart LR
    B1["Market Data Adapter (Mock/Future)"] --> B2["Quote Validation & Metadata Tagging (MOD-01/11)"]
    B2 --> B3["In-Memory Cache & Market Data Storage (MOD-11)"]
    B3 -->|"正常有效行情"| B4["Profit/Loss Calculation (MOD-15 + MOD-02)"]
    B3 -->|"過期行情 QuoteStale"| BS["標示過期並阻擋一般股價通知 -> 系統警示"]
    B4 -->|"ProfitLossUpdated"| B5["Rule Evaluation (MOD-18)"]
    B4 --> B6["WebSocket Gateway -> Frontend Dashboard"]
    B5 -->|"ThresholdCrossed"| B7["Persistent Notification Queue (MOD-18)"]
```

### Flow C — 通知流程

```mermaid
flowchart LR
    C1["Internal Event (Outbox / Real-time)"] --> C2["Notification Rule Engine (Edge/Cooldown/QuietHours)"]
    C2 -->|"未達條件或冷卻中"| CS["略過並記錄評估狀態"]
    C2 -->|"符合規則"| C3["Deduplication Check"]
    C3 --> C4["Quota Manager Check (Free Tier Guard)"]
    C4 -->|"額度足夠"| C5["Persistent Notification Queue"]
    C4 -->|"額度用盡"| CF["停止該管道 -> 切換已授權免費備援或中止 (NT$0)"]
    CF -->|"有免費備援"| C5
    C5 --> C6["Notification Router & Privacy Masking"]
    C6 --> C7["Channel Adapter (WebPush/LINE/Telegram/Email/Toast/Web)"]
    C7 --> C8["Delivery Tracker (Sent/Confirmed/Failed -> Retry Manager)"]
```

### Flow D — 系統重啟恢復流程

```mermaid
flowchart TD
    D1["Windows Service 啟動 IMS Core"] --> D2["取得單一實例鎖與驗證環境 (Mock vs Prod)"]
    D2 --> D3["檢查 SQLite WAL 完整性與執行 Alembic 狀態檢查"]
    D3 --> D4["載入帳戶設定、規則、剩餘配額與最後同步游標"]
    D4 --> D5["MOD-05 恢復未完成 Outbox 事件與持久化通知佇列"]
    D5 --> D6["啟動 Adapters 連線並針對離線期間執行資料補回"]
    D6 --> D7["啟動 APScheduler 與 Health Probes -> 進入正常監控狀態"]
```

### Flow E — API 斷線、重新連線及資料補回流程

```mermaid
flowchart TD
    E1["Adapter 偵測連線中斷或心跳超時"] --> E2["發布 ConnectionLost 並更新帳戶/健康狀態"]
    E2 --> E3["MOD-18 發送 API 連線異常通知"]
    E3 --> E4["進入指數退避重連排程 (含隨機抖動與速率限制)"]
    E4 -->|"重連失敗"| E4
    E4 -->|"重連成功"| E5["發布 ConnectionRestored"]
    E5 --> E6["讀取最後同步游標 (Checkpoint) 向來源請求期間資料"]
    E6 -->|"依官方能力補回成功"| E7["經 Validation 與 Deduplication 補寫漏單 -> SyncCompleted"]
    E6 -->|"來源不支援補回或失敗"| E8["發布 SyncFailed -> 提示使用者以匯入/核對補齊"]
```

### Flow F — Mock 與 Production 資料隔離流程

```mermaid
flowchart TD
    F1["啟動環境設定 (IMS_ENV=mock 或 prod)"] --> F2{"環境閘道檢查"}
    F2 -->|"mock"| F3["僅掛載 ims_mock.db 與 Mock Adapters"]
    F3 --> F4["所有 API/事件標註 environment=mock + 前端持續顯示模擬橫幅"]
    F2 -->|"prod (須使用者確認且 API 核准)"| F5["僅掛載 ims_prod.db 與已確認之真實/匯入 Adapters"]
    F5 --> F6["禁止寫入任何 environment=mock 資料 (Schema + Validation 雙重攔截)"]
```

### Flow G — 券商庫存與 IMS 持股資料核對流程

```mermaid
flowchart LR
    G1["取得券商庫存快照 (API/CSV/手動)"] --> G2["讀取 IMS 當前持股與批次明細 (MOD-15)"]
    G2 --> G3["逐標的比對股數、可用股數與成本 (分開保留券商成本 vs IMS 成本)"]
    G3 -->|"一致"| G4["記錄對帳完成 (Audit Log)"]
    G3 -->|"發現差異"| G5["產生庫存差異報告 (不覆蓋原始交易紀錄)"]
    G5 --> G6["觸發資料同步異常通知並顯示於 Dashboard 供人工查核"]
```

### Flow H — 歷史買進成本比較流程

```mermaid
flowchart LR
    H1["使用者選擇標的與時間區間 (日/週/月/季/年/自訂)"] --> H2["讀取該標的每筆買進 Lot 與買賣時間紀錄 (MOD-12/15)"]
    H2 --> H3["讀取最新有效報價與區間歷史股價 (MOD-11)"]
    H3 --> H4["Calculation Engine 逐批計算價差、報酬率與持有期間 (MOD-02)"]
    H4 --> H5["組裝批次比較明細與 ECharts 成本線/買賣標記序列 (MOD-16)"]
    H5 --> H6["回傳前端渲染歷史股價與買進成本比較圖"]
```

---

## 10. Financial Calculation Architecture（金融計算引擎架構）

- **模組隔離**：`MOD-02 Calculation Engine` 位於 Domain Layer，為純函式、無狀態、無資料庫／網路副作用的獨立計算核心。
- **精確數值規範**：
  - 全部金額、單價、股數（含台股零股與美股小數點碎股）、費率、匯率與報酬率均使用 Python `decimal.Decimal`。
  - 統一設定明確的上下文精度與四捨五入策略，資料庫與 API 傳輸一律使用標準化字串避免 JSON `number` 轉為 IEEE 754 `float`。
- **雙成本法嚴格分離**：
  - `WeightedAverageCalculator` 與 `FifoLotCalculator` 為獨立子策略，針對同一帳務流水各自產出可追蹤結果，嚴禁混用。
  - 券商回報成本欄位與 IMS 計算成本欄位在資料結構中獨立命名與呈現。
- **多維度計算能力**：涵蓋每批買進成本比較、已實現與未實現損益、手續費與交易稅（區分「實際」與「預估」）、股息與含股息總報酬率、TWD/USD 雙幣別換算與匯率損益、股票分割與公司行動調整。
- **可追溯性與缺值保護**：
  - 每份計算輸出皆附帶 `formula_version`、`cost_method`、`calculated_at_utc` 及輸入來源狀態。
  - 缺少成本、手續費、交易稅或匯率時，明確標示為 `UNKNOWN`（使用三態數值包裝，例如 `ExactValue | UnknownValue`），**嚴禁將未知費用或匯率視為 0**。
- **範圍聲明**：本次任務僅規劃計算引擎架構，不實作公式程式碼；完整交易費用、稅率、股息、匯率取價與成本分攤公式細則留待 **TASK-004** 定義。

---

## 11. Background Monitoring Architecture（Windows 全天候背景監控架構）

### 11.1 雙元件行程設計（克服 Session 0 隔離）

1. **IMS Core Background Service（Windows Service）**：
   - 以免費服務包裝器（WinSW 或 NSSM）註冊為 Windows 系統服務，設為**開機自動啟動（Automatic - Delayed Start）**。
   - 關閉瀏覽器、甚至使用者登出 Windows 後，後端 API、WebSocket、排程、行情／成交監控與跨平台通知仍持續運行。
   - 設定 Windows Service Recovery 策略（第 1、2 次失敗自動延遲重啟，避免無限緊迴圈並寫入系統事件日誌）。
   - 透過具名系統鎖（Windows Mutex / Lock File）保證單一實例運行，避免重複啟動排程。
2. **IMS Desktop Notification Agent（選配使用者工作階段代理）**：
   - 因應 Windows Session 0 隔離限制，Windows Service **不可假設能直接彈出桌面 Toast 通知**。
   - 規劃極輕量之使用者工作階段代理程式（於使用者登入時隨啟動資料夾自動啟動），透過 `127.0.0.1` 認證 WebSocket 訂閱 IMS Core 的桌面通知事件並呼叫 Windows Toast API 顯示。
   - 使用者未登入桌面時，通知仍正常派送至 Web Push、LINE、Telegram、Email 與網站通知中心。

### 11.2 重連、排程、時區與硬體限制

- **斷線重連與進度恢復**：外部連線採指數退避（Exponential Backoff + Jitter）並遵守速率上限；重啟後自 SQLite 讀取各帳戶／標的之同步游標（Checkpoint）接續補回。
- **時區與市場行事曆**：
  - 內部資料庫、事件與日誌一律儲存 **UTC（ISO 8601）**。
  - 前端畫面預設轉換為 **`Asia/Taipei`（UTC+8）**，並支援標註原市場時間。
  - 內建台股（`Asia/Taipei`）與美股（`America/New_York`，透過標準 IANA `zoneinfo` 自動處理美國夏令／冬令時間切換）交易時段與休市行事曆。
- **休眠與關機限制聲明**：Windows 電腦處於**關機、休眠（Hibernate）、睡眠（Sleep）或網路中斷期間，系統無法執行即時監控**，不得宣稱離線期間仍具備即時監控能力。建議於電源管理設定插電不休眠，並於系統喚醒／恢復連線後由背景服務自動執行健康檢查與斷線資料補回。

---

## 12. Notification Architecture（多平台智慧通知架構）

`MOD-18 Notification Engine` 內部拆分為六個專責子元件：

1. **Notification Rule Engine**：評估 20 類事件條件，實作門檻穿越狀態機（Edge Trigger，紀錄上次狀態 `BELOW`/`ABOVE` 避免重複觸發）、重新觸發條件（Reset/Re-arm）、冷卻時間（Cooldown）、優先級分級與勿擾時間（Quiet Hours，高優先級可設定是否穿透）。
2. **Persistent Notification Queue**：以 SQLite 持久化保存待發送通知，確保系統重啟不遺失重要成交通知。
3. **Notification Router**：依通知優先級、事件類型與隱私模式套用內容遮罩（隱藏帳戶、金額與持股數量），並決定主要與免費備援發送管道。
4. **Quota Manager**：追蹤各管道每日／每月免費額度使用量。LINE Messaging API 之免費額度上限採**使用者可配置參數**（不得寫死未查核之官方數字），達上限時立即硬阻擋該管道發送，**嚴禁自動付費**，並依設定自動切換至已授權之免費備援管道（如 Telegram / Web Push / Email）或寫入警示。
5. **Retry Manager**：針對可恢復之網路或暫時性 5xx 錯誤實作有限次數指數退避重試；對 4xx 認證／格式錯誤直接標記失敗並記錄稽核。
6. **Delivery Tracker**：完整保存通知歷史與精確狀態分級：
   - `SCHEDULED`（已排程入列）
   - `SENT`（已成功送出至外部管道 API，但外部未提供終端已讀／送達回執）
   - `DELIVERED_CONFIRMED`（僅限管道明確回傳終端確認時使用，如網站通知中心或具回執管道）
   - `FAILED`（重試耗盡或永久失敗）
   - `SUPPRESSED`（因去重、冷卻、勿擾或免費額度耗盡而抑制，須註明原因）

---

## 13. Database Architecture（資料庫架構）

第一階段候選資料庫採用 **SQLite（WAL Mode）**，並透過 SQLAlchemy 2.x + Alembic 保留未來無痛遷移至 **PostgreSQL** 之能力。

| 設計面向 | 規劃策略 |
| --- | --- |
| WAL Mode | 啟動時啟用 `PRAGMA journal_mode=WAL` 與 `PRAGMA synchronous=NORMAL`，兼顧寫入安全性與讀寫並行效率。 |
| Transaction Management | Application Layer 透過 Unit of Work 模式控制短交易，成交寫入與 Outbox 事件於同一交易提交。 |
| Foreign Key Enforcement | 每個連線建立時強制執行 `PRAGMA foreign_keys=ON`，確保參照完整性。 |
| Unique Constraints | 於成交 `(account_id, source, external_execution_id)`、Outbox `idempotency_key` 等關鍵欄位建立唯一約束防止重複。 |
| Index Strategy | 針對時間序列查詢（`symbol + timestamp_utc`）、帳戶與狀態查詢（`account_id + status`）及 Outbox 狀態輪詢建立複合索引。 |
| Concurrent Access Control | 採用單一背景行程與序列化寫入控制，避免多行程搶寫造成 `SQLITE_BUSY`。 |
| Busy Timeout | 設定 `PRAGMA busy_timeout=5000`（5 秒），搭配短交易避免鎖競爭失敗。 |
| Migration | 使用 Alembic 管理所有 Schema 版本變更，針對 SQLite 啟用 `render_as_batch=True`。 |
| Data Retention | 成交、交易總帳、股息、公司行動與 Audit Log 採長期保留；高頻盤中 Tick／報價採分層保留（例如保留日線與近期明細，定期清理過期高頻明細）。 |
| Backup and Restore | 使用 SQLite Online Backup API 進行一致性格點備份（支援 WAL 安全複製），搭配 SHA-256 校驗與還原前自動快照。 |
| Financial Precision | 所有金融數值於 SQLite 儲存為精確十進位字串（`TEXT`）並經由自訂 SQLAlchemy `TypeDecorator` 自動轉為 `Decimal`（遷移 PostgreSQL 時無縫對應 `NUMERIC`）。 |
| Mock / Production Isolation | 實體分檔（`ims_mock.db` 與 `ims_prod.db`）搭配資料欄位 `environment` 標記雙重隔離。 |

> 範圍聲明：本次不建立資料庫檔案、不撰寫 SQL DDL、不建立 ORM Model；詳細資料表與欄位設計留待 **TASK-003**。

---

## 14. Security Architecture（安全性架構）

### 14.1 安全控制設計

- **使用者登入驗證（Authentication）**：內建本機帳號密碼登入（Argon2id 或 bcrypt 加鹽雜湊），首次啟動強制初始化強密碼。
- **Session Management**：採用 `HttpOnly`、`SameSite=Lax/Strict`、`Secure`（HTTPS 時）Cookie Session，支援閒置逾時、絕對過期時間與登入重新生成 Session ID。
- **Access Control**：所有除登入與最小健康探針外之 API 與 WebSocket 皆需驗證；系統架構層永久鎖定為**唯讀監控權限**。
- **Secret Management & Windows Credential Manager**：券商憑證密碼、通知 Bot Token、LINE Channel Token、SMTP 密碼與 VAPID 私鑰一律存放於 **Windows Credential Manager（DPAPI 加密保護）**，設定檔與資料庫僅保存鍵名（Reference Key）。
- **API Key Protection**：嚴禁將任何帳密、憑證、Token、API Key 寫入程式碼、Git 版控、前端程式碼或 Log；前端僅顯示遮罩後狀態（如「已設定」）。
- **TLS / HTTPS**：區域網路與行動 PWA 存取皆需透過 HTTPS/WSS（本機受信任憑證或免費安全通道提供之 TLS），確保傳輸加密與 PWA Web Push 安全來源條件。
- **Audit Log & Sensitive Data Masking**：統一透過遮罩管線過濾敏感欄位後寫入 Audit Log；通知管道支援隱私模式隱藏帳戶、金額與股數。
- **Backup Security**：資料庫備份檔不包含 Windows Credential Manager 內之機密；如需跨機移轉可選配使用者密碼加密封存（AES-GCM / ZIP 加密）。
- **Network Access Control**：後端預設僅監聽 `127.0.0.1`；若啟用區網或安全遠端存取，須明確白名單控管並透過驗證，**嚴禁直接將未受保護之後端 Port 公開至 Internet**。

### 14.2 強制安全禁止清單與券商唯讀政策

- **嚴格禁止**：自動下單、改單、取消委託、實作真實交易呼叫、秘密資訊入碼或入 Log、繞過券商安全機制、未經授權公開系統至 Internet。
- **券商唯讀權限政策**：未來串接台新或其他券商 API 時，優先申請並啟用唯讀權限。**若券商無法提供唯讀權限，系統須標記為安全性阻礙（Security Blocker），停止整合並等待使用者明確決定，絕不自行開通交易權限**。

---

## 15. Deployment Architecture（部署架構）

所有部署模式皆以**既有 Windows 電腦＋免費開源工具（NT$0）**為優先前提：

### A. Windows Local Development（本機開發模式）
- 後端以 Python venv 啟動 FastAPI（`127.0.0.1`），前端以 Vite Dev Server 代理 API/WS，強制固定於 `IMS_ENV=mock` 與 `ims_mock.db`。

### B. Windows Background Service（本機全天候背景服務）
- 前端打包為靜態資源由 FastAPI 單一服務提供。
- IMS Core 以 WinSW/NSSM 註冊為 Windows Service（開機自啟、登出不斷線、異常自動重啟）。
- 使用者工作階段另行常駐輕量 `Desktop Notification Agent` 負責本機 Windows Toast 通知。

### C. Local Network Access（區域網路存取）
- 當使用者需於家中其他電腦或手機存取時，透過本機免費反向代理（如 Caddy）綁定區網介面並提供 HTTPS，搭配強制登入驗證與 Windows 防火牆僅允許區網子網段。

### D. Secure Remote Access（安全遠端存取 — 待使用者確認）
- 若需於外出時由手機開啟 Dashboard，**嚴禁直接於路由器開啟 Port Forwarding 暴露後端至公網**。
- 候選免費個人方案（均須待使用者確認後擇一採用）：
  1. **Tailscale（個人免費方案）**：建立點對點加密私人 VPN（WireGuard），僅使用者本人裝置可連線且免公網暴露；可搭配 Tailscale HTTPS 憑證。
  2. **Cloudflare Tunnel（Zero Trust 免費方案）**：免開防火牆入站 Port，搭配 HTTPS 與額外身分驗證保護。

### E. Mobile PWA Access（行動裝置 PWA 與 Web Push）
- 必要前置條件：有效 **HTTPS 安全來源**、已註冊之 **Service Worker**、本機生成之免費 **VAPID 金鑰**、使用者明確授予通知權限。
- **iOS 特殊限制**：iOS Safari 要求使用者手動執行「加入主畫面（Add to Home Screen）」安裝為 PWA 後，方可在支援之 iOS 版本中請求 Web Push 權限；架構上預設允許搭配 Telegram / LINE 作為跨平台穩定推播備援。

---

## 16. Performance and Reliability Strategy（效能與可靠度策略）

> 聲明：以下所有量化指標均為**設計目標（Design Targets）**，對應 `docs/requirements.md` 第 8 節驗收標準，目前尚未進入實作與實測階段，不得宣稱已測試通過。

| 面向 | 設計目標與架構策略 |
| --- | --- |
| 成交事件處理 | **設計目標 <= 3 秒（內部處理與通知排程）**。成交寫入採輕量短交易 + 立即喚醒 Outbox Worker（非長週期輪詢），快速串聯 `MOD-15`、`MOD-02` 與 `MOD-18`。 |
| 即時損益更新 | **設計目標 <= 1 秒（有效行情到達至損益更新）**。報價先更新記憶體最新快取，僅針對持有該標的之部位觸發增量重算。 |
| WebSocket 更新 | 針對高頻報價套用節流／合併推送（例如 250ms–500ms 批次合併），避免前端重繪風暴與行動裝置耗電。 |
| API Rate Limit | 每個外部 Adapter 內建 Token Bucket 限流器與 429 Retry-After 尊重機制，嚴格遵守官方配額。 |
| 資料庫並行存取 | SQLite WAL + `busy_timeout=5000` + 單一背景行程控制寫入序列化，讀寫不互相阻塞。 |
| 行情快取 | `MOD-11` 維護有界（Bounded）記憶體最新報價快取，查詢延遲微秒級，並定期非同步落盤快照。 |
| 歷史資料保留 | 交易與稽核永久保留；高頻盤中報價依可配置保留天數自動清理或降採樣為日線，控制資料庫成長。 |
| 記憶體使用 | 限制記憶體快取大小與串流緩衝區上限，避免長期 24/7 背景執行產生記憶體膨脹。 |
| 背景排程 | APScheduler 搭配單一實例鎖與市場交易時段過濾，非交易時段降低行情輪詢頻率。 |
| 故障恢復 | Windows Service 自動重啟 + SQLite Outbox 重放 + 同步游標斷線補回 + 備份還原演練。 |
| 資料一致性 | 唯一鍵去重、交易原子性、加權平均與 FIFO 獨立重算能力、定期券商庫存核對機制。 |

---

## 17. Architecture Traceability Matrix（需求追溯矩陣）

以下完整對應 `docs/requirements.md` 全部 30 項需求（`FR-001`–`FR-013`、`CALC-001`、`NFR-001`–`NFR-016`），無任何遺漏或刪除：

| Req ID | 需求名稱 | Architecture Component | Responsible Module | Data Flow | Security Control | Verification Method | Implementation Phase |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `FR-001` | 券商帳戶管理 | Account Service + Secret Manager + Mock/Future Broker Adapter | `MOD-07`, `MOD-08` | Flow E, Flow F | Credential Manager, Mock/Prod Isolation, Audit Log | Unit + Integration Test | P0 |
| `FR-002` | 委託監控 | Read-only Order Service + Broker Port | `MOD-09`, `MOD-08` | Flow E | Read-only Contract, No Order Execution API | State Machine Unit + Mock Test | P0 |
| `FR-003` | 成交監控 | Execution Ingestion + Dedup + Transactional Outbox | `MOD-10`, `MOD-05`, `MOD-08` | Flow A, Flow E | Idempotency Key, Atomic Tx, Source Tagging | Unit + Dedup/Replay Integration Test | P0 |
| `FR-004` | 市場行情監控 | MarketData Service + Cache + Stale Detector + Calendar | `MOD-11`, `MOD-20` | Flow B, Flow E | Source/Delay/Scope Transparency, Rate Limit | Mock Quote + Stale/DST Test | P0 |
| `FR-005` | 持股管理 | Portfolio & Lot Manager + Reconciliation Engine | `MOD-15`, `MOD-12`, `MOD-13` | Flow A, Flow G | Immutable Ledger, Non-destructive Reconcile | Unit + Lot/Split/Reconcile Test | P0（分割移轉深化於 P1） |
| `FR-006` | 歷史成本比較 | Historical Cost Analyzer + ECharts DTO Builder | `MOD-16`, `MOD-02` | Flow H | Read-only Query, Auth Session | Unit + Frontend Chart Test | P1 |
| `FR-007` | 損益計算 | Pure Decimal Calculation Engine (AvgCost & FIFO) | `MOD-02`, `MOD-15`, `MOD-06` | Flow A, Flow B | Strict Method Separation, `UNKNOWN` Propagation | Comprehensive Pytest Unit Suite | P0（含息／匯率／XIRR/TWR 於 P1/P2） |
| `FR-008` | 智慧通知規則 | Notification Rule Engine + Edge/Cooldown/QuietHours | `MOD-18`, `MOD-05`, `MOD-20` | Flow C | Stale-Quote Block, Dedup, Audit Log | Rule Matrix Unit Tests | P0（股息提醒於 P1） |
| `FR-009` | 多平台通知 | Notification Router + Quota Manager + 6 Adapters | `MOD-18` + 6 Adapters + Toast Agent | Flow C | Quota Hard-Stop (NT$0), Privacy Masking, Secret Store | Quota Exhaustion & Masking Test | P0 |
| `FR-010` | Dashboard | React PWA + FastAPI REST/WebSocket Gateway | Presentation + `MOD-15`, `MOD-19` | Flow B, Flow F | Auth Session, Mock Banner, Source Labels | Vitest + Playwright E2E | P0（進階圖表於 P1/P2） |
| `FR-011` | 股息及除權息管理 | Dividend & Corporate Action Services | `MOD-14`, `MOD-13` | Flow D, Flow H | Est vs Actual Separation, Audit Log | Unit + DRIP/Split Integration Test | P1 |
| `FR-012` | 投資績效分析 | Performance & Risk Analytics Engine | `MOD-17`, `MOD-02` | Flow H | `UNKNOWN` Unclassified Guard, Auth | Deterministic Dataset Unit Test | P2 |
| `FR-013` | 系統管理 | Settings, Health, Audit, Backup, Theme & Color Config | `MOD-03`, `MOD-19`, `MOD-20`, `MOD-21` | Flow D, Flow E | Auth, Masked Settings, Backup Integrity | Integration + Backup/Restore + E2E | P0（自動備份精靈於 P1） |
| `CALC-001` | 獨立金融計算引擎 | Domain Pure Calculation Engine (`Decimal`) | `MOD-02`, `MOD-01` | Flow A, Flow B, Flow H | Zero-div Guard, No Float, Formula Version | Parametrized Unit & Edge Tests | P0 |
| `NFR-001` | Security | Auth, Credential Manager, Read-only Ports, TLS | `MOD-04`, `MOD-03`, Infra Sec | Flow F | Zero Secret in Code/Log, No Trading Calls | Static Scan + Security Checklist | P0 |
| `NFR-002` | Data Accuracy | `Decimal` + Custom SQLAlchemy Type + Validator | `MOD-01`, `MOD-02` | Flow A, Flow B | Exact String Serialization, `UNKNOWN` Guard | Unit & Reconciliation Verification | P0 |
| `NFR-003` | Data Integrity | SQLite Tx + Outbox + Unique Constraints + Isolation | `MOD-05`, `MOD-10`, DAL | Flow A, Flow F, Flow G | FK ON, Atomic Unit of Work, Separate DBs | Crash/Duplicate/Isolation Tests | P0 |
| `NFR-004` | Performance | In-Memory Quote Cache + Fast Outbox + WS Coalescing | `MOD-10`, `MOD-11`, `MOD-15` | Flow A, Flow B | Rate Limiting, Bounded Queues | Benchmark Test (Design Targets) | P0 |
| `NFR-005` | Availability | Windows Service + Outbox Recovery + Backoff Reconnect | `MOD-05`, `MOD-08`, `MOD-19`, `MOD-20` | Flow D, Flow E | Single-Instance Lock, Safe Recovery | Restart & Disconnect Simulation | P0 |
| `NFR-006` | Maintainability | 6-Layer Modular Monolith + DI + Ports/Adapters | All Modules | All Flows | Strict Layer Dependency Rules | Architecture Review & Lint Rules | P1 |
| `NFR-007` | Scalability | Adapter Pattern + Multi-Market/Currency Schema | `MOD-06`, `MOD-07`, Adapters | Flow A, Flow B | Standardized Port Contracts | Adapter Swap Integration Test | P2 |
| `NFR-008` | Auditability | Append-only Audit Log + Sensitive Data Masker | `MOD-03` | All Flows | Log Masking, Immutable Event Trail | Audit Coverage & Masking Test | P0 |
| `NFR-009` | Usability | React zh-TW UI + Theme + TW/US Color Conventions | Presentation Layer | Flow B, Flow H | Clear Error & Status Indicators | Vitest + Playwright UI Test | P1 |
| `NFR-010` | Cross-platform | RWD/PWA + Windows Service + Toast Agent | Presentation + Deployment | Flow C | HTTPS Secure Origin for PWA Push | Multi-viewport & Platform Test | P1 |
| `NFR-011` | Backup & Recovery | SQLite Online Backup + Checksum + Safe Restore | `MOD-21` | Flow D | Secret Exclusion / Optional Encryption | Clean-Environment Restore Test | P1 |
| `NFR-012` | Zero Subscription Cost | Open-Source Stack + Quota Manager Hard-Stop | `MOD-18`, `MOD-11` | Flow C | No Auto-Upgrade / Auto-Billing | Quota Exhaustion Test & Audit | P0 |
| `NFR-013` | Privacy Protection | Local-first DB + Notification Privacy Mode | `MOD-04`, `MOD-18` | Flow C, Flow F | Field Masking, Localhost-first Bind | Privacy Payload Inspection Test | P0 |
| `NFR-014` | Data Source Transparency | Metadata Fields (`source`, `delay`, `env`, `scope`) | `MOD-07`, `MOD-11`, Presentation | Flow B, Flow F | Mandatory Source & Mock Banners | API Contract & UI E2E Test | P0 |
| `NFR-015` | Automated Testing | Pytest + Vitest + Playwright + Mock Adapters | All Modules | All Flows | Isolated Mock Test Environment | Automated CI / Local Test Run | P0 |
| `NFR-016` | Timezone & Calendar | UTC Storage + `zoneinfo` (Taipei/NY DST) + Calendar | `MOD-11`, `MOD-20`, Infra | Flow B, Flow D | Strict Timezone-aware Timestamps | DST & Holiday Boundary Unit Test | P0 |

### 17.1 覆蓋率與缺口檢查

- **內部架構需求覆蓋率**：30 / 30（100% 涵蓋，未刪除任何需求）。
- **外部依賴缺口（非架構缺漏）**：台新證券真實 API 整合（`FR-001`–`FR-005` 之真實連線部分）、外部行情免費條款（`FR-004`）、外部通知帳號（`FR-009`）及除權息自動資料源（`FR-011`）均受限於尚未確認之外部服務條件，目前全部透過 Mock Adapter 與手動／匯入機制解耦，不阻礙第一階段架構開發。

---

## 18. Open Questions, Risks, and Blockers（待確認事項、風險與阻礙）

### 18.1 台新證券 API 未確認清單（維持 `UNKNOWN`）

以下項目均等待台新證券營業員回覆，架構設計**不依賴**這些項目即可完成 Mock-first 開發與測試：

| 項目 | 狀態 | 架構應對策略 |
| --- | --- | --- |
| API 申請資格（Core / Nova） | `UNKNOWN` | 先以 `MockBrokerAdapter`、手動、CSV/Excel 完成完整閉環。 |
| API 使用費用 | `UNKNOWN` | 若需月費則違反 NT$0 原則，須交由使用者決策或改採免費匯入／Email 方案。 |
| 行情費用 | `UNKNOWN` | 預留 `TwseMarketDataAdapter` / `AlpacaMarketDataAdapter` 合法免費備選。 |
| 憑證相容性（PhoneEZ 電子憑證） | `UNKNOWN` | 憑證管理抽離於 `BrokerAdapter` 與選配 Windows Broker Bridge。 |
| 唯讀權限支援 | `UNKNOWN` | **潛在安全性阻礙**：若無唯讀權限，停止真實 API 整合並待使用者裁決。 |
| PhoneEZ 下單之成交事件同步能力 | `UNKNOWN` | 預留 `EmailTradeAdapter` 與手動／匯入對帳作為備援。 |
| 美股複委託 API 支援能力 | `UNKNOWN` | 帳戶模型預留美股複委託類型，實作先支援匯入與手動。 |
| API Rate Limit | `UNKNOWN` | Adapter 內建可配置 Token Bucket 限流器，待取得官方文件後填入參數。 |
| WebSocket Limit（連線與訂閱數上限） | `UNKNOWN` | 行情與券商 Adapter 支援可配置訂閱批次上限與輪詢降級模式。 |

### 18.2 其他架構風險與待確認事項

| ID | 類型 | 描述 | 緩解策略 / 需使用者確認項目 |
| --- | --- | --- | --- |
| `RISK-01` | 架構風險 | Windows 電腦休眠、關機或家用網路中斷期間無法執行即時監控。 | 明確於 UI/文件揭露限制；建議設定電源不休眠，並透過斷線補回流程於恢復後補齊資料。 |
| `RISK-02` | 技術風險 | SQLite 單寫入鎖於大量高頻報價同時寫入時可能引發競爭。 | 報價以記憶體快取為主、批次非同步寫入歷史，並啟用 WAL + `busy_timeout`。 |
| `RISK-03` | 平台限制 | iOS PWA Web Push 需 HTTPS 且須使用者加入主畫面。 | 搭配 Telegram Bot / LINE 作為 iOS 穩定推播備援管道。 |
| `RISK-04` | 外部政策 | 免費第三方服務（LINE、Alpaca、免費公開行情）未來可能調整免費額度或條款。 | Adapter 可替換、配額全可配置且耗盡即停，絕不自動產生付費。 |
| `OQ-ARCH-01` | 待確認 | 候選技術堆疊（React+TS+Vite / Python+FastAPI / SQLite WAL / ECharts 等）是否核准正式採用？ | 等待使用者確認後始進入後續實作階段。 |
| `OQ-ARCH-02` | 待確認 | 若需外出遠端存取手機 PWA，偏好採用 Tailscale、Cloudflare Tunnel 或僅限區網存取？ | 等待使用者明確決定；未確認前僅綁定本機 `127.0.0.1`。 |
| `OQ-ARCH-03` | 待確認 | 未來若台新 API 需要原生 Windows DLL，是否同意採用選配本機 Windows Broker Bridge 隔離方案？ | 待營業員回覆 API 技術規格後再確認。 |

---

## 19. Proposed Project Directory Structure（建議專案目錄結構）

> 注意：以下僅為架構規格建議之目錄藍圖，本次任務**未實際建立**任何目錄或程式碼檔案。

```text
IMS/
├── AGENTS.md
├── docs/
│   ├── requirements.md
│   ├── architecture.md
│   ├── database.md                 # TASK-003 預定
│   ├── calculation-engine.md       # TASK-004 預定
│   └── progress.md                 # 後續建立
├── backend/
│   ├── pyproject.toml
│   ├── alembic.ini
│   ├── alembic/
│   │   └── versions/
│   ├── src/
│   │   └── ims/
│   │       ├── main.py             # Composition Root & FastAPI Entrypoint
│   │       ├── config.py           # Environment & Safe Config Loader
│   │       ├── presentation/
│   │       │   ├── api/            # REST Routers & DTO Schemas
│   │       │   └── ws/             # WebSocket Gateway
│   │       ├── application/
│   │       │   ├── accounts/       # MOD-07
│   │       │   ├── auth/           # MOD-04
│   │       │   ├── audit/          # MOD-03
│   │       │   ├── backup/         # MOD-21
│   │       │   ├── broker/         # MOD-08
│   │       │   ├── corporate_actions/ # MOD-13
│   │       │   ├── dividends/      # MOD-14
│   │       │   ├── events/         # MOD-05 (Outbox Worker & Dispatcher)
│   │       │   ├── executions/     # MOD-10
│   │       │   ├── fx/             # MOD-06
│   │       │   ├── health/         # MOD-19
│   │       │   ├── historical_cost/# MOD-16
│   │       │   ├── market_data/    # MOD-11
│   │       │   ├── notifications/  # MOD-18 (Rule/Queue/Router/Quota/Retry/Tracker)
│   │       │   ├── orders/         # MOD-09
│   │       │   ├── performance/    # MOD-17
│   │       │   ├── portfolio/      # MOD-15
│   │       │   ├── scheduler/      # MOD-20
│   │       │   └── transactions/   # MOD-12
│   │       ├── domain/
│   │       │   ├── calculation/    # MOD-02 (Pure Decimal Calculation Engine)
│   │       │   ├── models/         # Core Entities & Value Objects
│   │       │   ├── ports/          # Abstract Adapter & Repository Interfaces
│   │       │   └── validation/     # MOD-01
│   │       ├── infrastructure/
│   │       │   ├── cache/          # Bounded Quote Cache
│   │       │   ├── calendar/       # TW / US Market Calendar & DST
│   │       │   ├── logging/        # Masked Structured Logger
│   │       │   ├── persistence/    # SQLAlchemy Engine, WAL, Repositories, Outbox
│   │       │   └── security/       # Windows Credential Manager / DPAPI / Rate Limiter
│   │       └── adapters/
│   │           ├── brokers/        # MockBrokerAdapter & Future Read-only Adapters
│   │           ├── fx/             # Mock & Future FX Adapters
│   │           ├── imports/        # Manual / CSV / Excel / Email Import Adapters
│   │           ├── market_data/    # Mock & Future TWSE / Alpaca / Taishin Adapters
│   │           └── notifications/  # WebPush / LINE / Telegram / Email / Toast / Web
│   └── tests/
│       ├── unit/
│       ├── integration/
│       └── fixtures/
├── frontend/
│   ├── package.json
│   ├── vite.config.ts
│   ├── public/                     # PWA Manifest & Icons
│   ├── src/
│   │   ├── app/                    # Router, Providers, Theme & Color Rules
│   │   ├── features/               # Dashboard, Portfolio, Orders, CostChart, Rules, Settings
│   │   ├── services/               # REST API Client & WebSocket Client
│   │   ├── components/             # Shared UI & ECharts Wrappers
│   │   └── sw/                     # Service Worker (PWA & Web Push)
│   └── tests/
│       ├── unit/                   # Vitest
│       └── e2e/                    # Playwright
├── desktop_agent/                  # 選配 Windows User-Session Toast 通知代理
├── broker_bridge/                  # 選配 Windows Broker Bridge (僅當未來 SDK 需 DLL 時啟用)
└── scripts/                        # Windows Service 安裝與維運腳本
```
