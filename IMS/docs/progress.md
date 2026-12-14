# IMS 專案進度追蹤文件（Project Progress Tracker）

## 基本狀態總覽

- **Project Name**：IMS（Investment Monitor System）
- **Current Phase**：`PHASE-12：真實券商 API 整合（BLOCKED — 等待台新營業員回覆與使用者授權）`
- **Current Task**：`None`（`PHASE-01` 至 `PHASE-11` 共 51 項任務全數完成並完成最終 Mock 驗收）
- **Last Completed Task**：`TASK-049`（Mock 環境最終驗收報告 — `PHASE-11` 全數完成）
- **Next Task**：`TASK-050`（`BLOCKED` — 須台新證券營業員回覆並經使用者明確解鎖 `REAL_BROKER_API`）
- **Autonomous Mode**：`ON`（`MOCK_FIRST = ON`、`REAL_BROKER_API = LOCKED`、`AUTO_TRADING = OFF`、`SUBSCRIPTION_BUDGET_TWD = 0`）
- **Last Updated Time**：`2026-12-03T17:03:00+08:00`

---

## Completed Tasks（已完成任務）

| Task ID | Task Name | Phase | Status | Completion Note |
| --- | --- | --- | --- | --- |
| `TASK-000` | Initialize AGENTS.md | `PHASE-01` | `COMPLETED` | 已由使用者確認完成 |
| `TASK-001` | Requirements Specification | `PHASE-01` | `COMPLETED` | 已由使用者確認完成 |
| `TASK-002` | System Architecture Specification | `PHASE-01` | `COMPLETED` | 已由使用者確認完成 |
| `TASK-003` | Database Design Specification | `PHASE-01` | `COMPLETED` | 已由使用者確認完成 |
| `TASK-AUTO-001` | Autonomous Development Setup | 流程管理 | `COMPLETED` | 已更新 `AGENTS.md` 並建立 `docs/tasks.md` 與 `docs/progress.md` |
| `TASK-004` | Financial Calculation Rules | `PHASE-01` | `COMPLETED` | 已建立 `docs/calculation-rules.md` 並完成公式與黃金驗算案例核對 |
| `TASK-005` | Notification Rules Specification | `PHASE-01` | `COMPLETED` | 已建立 `docs/notification-rules.md` 涵蓋 20 類規則、6 管道、免費配額硬停與隱私範本 |
| `TASK-006` | API Interface Specification | `PHASE-01` | `COMPLETED` | 已建立 `docs/api-spec.md` 定義完整 REST/WebSocket 契約、字串精確數值與零交易端點保證 |
| `TASK-007` | Security Specification | `PHASE-01` | `COMPLETED` | 已建立 `docs/security.md` 定義認證、Credential Manager、遮罩、備份安全與唯讀 Security Blocker |
| `TASK-008` | Test Plan | `PHASE-01` | `COMPLETED` | 已建立 `docs/test-plan.md` 涵蓋 AC-01–AC-14 完整測試案例矩陣與 Mock 隔離策略 |
| `TASK-009` | Refine and Verify Implementation Task List | `PHASE-01` | `COMPLETED` | 已依 `TASK-004`–`TASK-008` 規格細化 `docs/tasks.md` 並驗證 54 項任務 DAG 與 100% 規格覆蓋 |
| `TASK-010` | Verify Progress Tracking Mechanism | `PHASE-01` | `COMPLETED` | 已比對磁碟實際檔案與進度紀錄 100% 一致，確認 `PHASE-01` 結案並依 `DEC-01` 閘門暫停 |
| `TASK-011` | Free Development Environment Check | `PHASE-02` | `COMPLETED` | 驗證通過：Python 3.12.6、SQLite 3.45.3、Node v22.19.0、npm 10.9.3、Git 2.45.1 |
| `TASK-012` | Project Initialization & Repository Skeleton | `PHASE-02` | `COMPLETED` | 已建立 `.gitignore`、後端 venv 與前端骨架；`pytest` 1 passed、`vitest` 1 passed、`vite build` 成功 |
| `TASK-013` | Backend Core Infrastructure Setup | `PHASE-02` | `COMPLETED` | 已建立 `config.py`、`SensitiveDataMasker`、`main.py` 與 `/api/v1/health/live`；Pytest 6 passed |
| `TASK-014` | SQLite WAL Engine, ExactDecimal Type & Alembic Setup | `PHASE-03` | `COMPLETED` | 已建立 SQLite WAL PRAGMA 工廠、`ExactDecimal` 與 Alembic Batch 組態；Pytest 15 passed |
| `TASK-015` | Core ORM Models & Initial Migration | `PHASE-03` | `COMPLETED` | 已建立全部 36 張 ORM 模型與初始 Migration（`39233e60b391`）；upgrade/downgrade/約束測試 2 passed |
| `TASK-016` | Repository Layer & Unit of Work | `PHASE-03` | `COMPLETED` | 已建立 Domain Repository Ports、`BEGIN IMMEDIATE` UoW 與跨環境寫入阻擋；Pytest 2 passed |
| `TASK-017` | Adapter Ports & Data Validation Module (MOD-01) | `PHASE-04` | `COMPLETED` | 已建立 5 類唯讀 Adapter Ports、純 Domain 模型與 `MOD-01` 驗證器；Pytest 7 passed |
| `TASK-018` | Mock Broker Adapter & Synthetic Portfolio Generator | `PHASE-04` | `COMPLETED` | 已建立唯讀 `MockBrokerAdapter` 支援部分成交、斷線游標補回與庫存差異模擬；Pytest 1 passed |
| `TASK-019` | Mock Market Data & Mock FX Adapters | `PHASE-04` | `COMPLETED` | 已建立 `MockMarketDataAdapter` 與 `MockExchangeRateAdapter`；Pytest 2 passed |
| `TASK-020` | Trade Import Adapters (Manual / CSV / Excel / Email) | `PHASE-04` | `COMPLETED` | 已建立 4 種交易匯入轉接器與決定性去重指紋；Pytest 4 passed |
| `TASK-021` | Independent Calculation Engine Core (MOD-02) | `PHASE-05` | `COMPLETED` | 已建立純函式 `Decimal` 核心計算模組，通過黃金案例 2、3 與零浮點驗證；Pytest 5 passed |
| `TASK-022` | FIFO & Weighted Average Cost Calculators | `PHASE-05` | `COMPLETED` | 已建立嚴格分離之 FIFO 與加權平均演算法，通過黃金案例 1、分割守恆與超賣防呆；Pytest 4 passed |
| `TASK-023` | Portfolio Management, Corporate Actions & Broker Reconciliation | `PHASE-05` | `COMPLETED` | 已建立總帳、公司行動分割重算與非破壞性券商庫存核對服務；Pytest 1 passed |
| `TASK-024` | Historical Cost Analysis & Dividend Management | `PHASE-05` | `COMPLETED` | 已建立股息（預估／實際／DRIP）與歷史買進成本比較報告服務；Pytest 1 passed |
| `TASK-025` | Exchange Rate Management & Performance Analysis | `PHASE-05` | `COMPLETED` | 已建立匯率服務、XIRR/TWR/MaxDD/HHI 與多維度配置分析；Pytest 2 passed |
| `TASK-026` | Transactional Outbox & Event Processing (MOD-05) | `PHASE-06` | `COMPLETED` | 已建立 15 類事件 Outbox、冪等消費、重啟租約回收與 Dead-Letter；Pytest 1 passed |
| `TASK-027` | Account Management, Broker Integration & Order Monitoring | `PHASE-06` | `COMPLETED` | 已建立帳戶遮罩管理、唯讀券商協調（退避與游標補回）與委託狀態歷史；Pytest 1 passed |
| `TASK-028` | Execution Monitoring, Deduplication & Corrections (MOD-10) | `PHASE-06` | `COMPLETED` | 已建立成交去重、部分成交累計、修正前後快照與持股／Outbox 聯動；Pytest 1 passed |
| `TASK-029` | Market Data Monitoring, Cache, Stale Detection & Calendar (MOD-11) | `PHASE-06` | `COMPLETED` | 已建立台美股 DST 行事曆、有界報價快取、即時損益更新與盤中過期偵測；Pytest 2 passed |
| `TASK-030` | Background Scheduler & System Health (MOD-19 / MOD-20) | `PHASE-06` | `COMPLETED` | 已建立系統健康探針、OS 單實例鎖 APScheduler 與 WebSocket 批次合併閘道；Pytest 3 passed |
| `TASK-031` | Notification Rule Engine (MOD-18 Part 1) | `PHASE-07` | `COMPLETED` | 已建立 20 類規則引擎、門檻穿越防洗版、過期行情阻擋、跨夜勿擾與隱私範本；Pytest 3 passed |
| `TASK-032` | Persistent Queue, Free Quota Manager, Retry & Delivery Tracker (MOD-18 Part 2) | `PHASE-07` | `COMPLETED` | 已建立持久化佇列、NT$0 免費額度硬停／自動免費備援與指數退避重試；Pytest 1 passed |
| `TASK-033` | Six Notification Channel Adapters (Mock/Test Verification) | `PHASE-07` | `COMPLETED` | 已建立 6 種通知管道 Adapter 並通過 Mock 契約與未授權外送阻擋驗證；Pytest 2 passed |
| `TASK-034` | Windows User-Session Desktop Notification Agent | `PHASE-07` | `COMPLETED` | 已建立限定本機迴路認證之 `desktop_agent` 與 Toast ACK 測試；Pytest 1 passed |
| `TASK-035` | Frontend Core, Auth UI, Theme & TW/US Color Conventions | `PHASE-08` | `COMPLETED` | 已建立 52 項 REST/WS 契約（Prod 49 項零模擬端點）、前端認證、深淺主題與台美股配色元件；Vitest 5 passed、`vite build` 成功 |
| `TASK-036` | Dashboard Overview Page & Real-time WebSocket Updates | `PHASE-08` | `COMPLETED` | 已建立首頁全部 19 項資訊區塊、WebSocket 即時更新與延遲／過期行情警示；Vitest 6 passed、`vite build` 成功 |
| `TASK-037` | Portfolio, Orders/Executions, ECharts Historical Cost & Analytics Pages | `PHASE-08` | `COMPLETED` | 已建立雙成本法持股對帳、唯讀委託成交、ECharts 歷史成本圖、股息與績效配置頁；Vitest 9 passed、`vite build` 成功 |
| `TASK-038` | Notification Rules, Web Notification Center, Settings & Import/Export UI | `PHASE-08` | `COMPLETED` | 已建立 20 類規則、免費額度、憑證不回顯管道設定、通知中心、匯入匯出與系統管理頁；Vitest 2 passed、`vite build` 成功 |
| `TASK-039` | RWD & PWA Implementation | `PHASE-08` | `COMPLETED` | 已完成跨裝置 RWD 行動抽屜導覽、`manifest.webmanifest`、`sw.js`（`/api/` 嚴格 NetworkOnly + Web Push）與 iOS 加入主畫面引導；Vitest 12 passed、`vite build` 產物驗證全數通過 |
| `TASK-040` | Local Auth, Session Management & Windows Credential Manager (MOD-04) | `PHASE-09` | `COMPLETED` | 已實作 `AuthService`（Argon2id、5 次失敗鎖定、SHA-256 Session、輪換與 CSRF）及 `WindowsCredentialManagerStore`／`InMemorySecretStore`；Pytest 4 passed |
| `TASK-041` | Audit Log Integration (MOD-03) & Static Security Verification | `PHASE-09` | `COMPLETED` | 已實作追加式 `AuditLogService` 與 `SEC-CHK-01`–`SEC-CHK-06` 自動化安全守衛；Pytest 6 passed |
| `TASK-042` | SQLite WAL Backup & Restore (MOD-21) | `PHASE-09` | `COMPLETED` | 已實作 `BackupRestoreService`（SQLite Online Backup API、SHA-256、篡改拒絕與 `PRE_RESTORE_SAFETY`）；Pytest 1 passed |
| `TASK-043` | Backend Comprehensive Unit Test Suite | `PHASE-10` | `COMPLETED` | 實測全部後端核心單元測試套件（計算、FIFO/WAC、通知、安全、認證、驗證、匯入）；Pytest 56 passed（0 skipped） |
| `TASK-044` | End-to-End Backend Event & Recovery Integration Tests | `PHASE-10` | `COMPLETED` | 實測完整 Flows A–G 整合套件與 Mock/Prod API 隔離測試；Pytest 17 passed |
| `TASK-045` | Frontend Unit (Vitest) & E2E (Playwright) Tests | `PHASE-10` | `COMPLETED` | Vitest 單元與完整應用互動流程 7 files / 13 tests passed（無任何下單按鈕）；Playwright 瀏覽器實測標記 `NOT_RECORDED`（未下載外部瀏覽器引擎） |
| `TASK-046` | Local Performance Benchmark Tests | `PHASE-10` | `COMPLETED` | 實測本機內部效能 AC-01 p99 `0.126ms`（<=3000ms）、AC-02 p99 `0.618ms`（<=1000ms）與快取上限穩定；Pytest 2 passed |
| `TASK-047` | Windows Background Service Scripts & Deployment Guide | `PHASE-11` | `COMPLETED` | 已產出 WinSW XML、啟動／代理／備份 PowerShell 腳本與 `docs/deployment-windows.md`（語法全數通過；實際安裝系統服務保留待使用者授權） |
| `TASK-048` | User Manual & Operations Guide | `PHASE-11` | `COMPLETED` | 已產出繁體中文完整操作手冊與排錯指南 `docs/user-guide.md` |
| `TASK-049` | Final Mock-Environment Acceptance Report | `PHASE-11` | `COMPLETED` | 已執行全量回歸（Pytest 76 passed + Async 6 passed + Vitest 13 passed）並完成 `docs/acceptance-report.md`，停於 `PHASE-12` 人工授權閘門 |

---

## Pending Tasks（待執行任務）

- None（所有已授權之 Mock 階段開發任務 `TASK-000`–`TASK-049` 已全數完成；僅餘 `PHASE-12` 受阻任務）

---

## Blocked Tasks（受阻／待人工授權任務）

| Task ID | Task Name | Phase | Status | Blocker Reason |
| --- | --- | --- | --- | --- |
| `TASK-050` | Real Broker API Feasibility Verification (Taishin) | `PHASE-12` | `BLOCKED` | 等待台新證券營業員回覆（資格、費用、憑證、唯讀權限、成交同步、複委託）且 `REAL_BROKER_API = LOCKED` 需人工授權 |
| `TASK-051` | Read-Only Real Broker Adapter & Optional Windows Broker Bridge | `PHASE-12` | `BLOCKED` | 相依 `TASK-050` 且需使用者明確授權開通真實唯讀 API |
| `TASK-052` | Live Free Market Data & External Notification Channel Activation | `PHASE-12` | `BLOCKED` | 需申請／輸入外部免費服務帳號與 API Key 及使用者授權發送外部測試通知 |

---

## Failed Tasks（失敗任務）

- None

---

## Modified Files（專案檔案異動紀錄 — 與磁碟實測 11 檔 100% 一致）

| File Path | Last Touched By | Action | Notes |
| --- | --- | --- | --- |
| `AGENTS.md` | `TASK-000`, `TASK-AUTO-001` | Created / Modified | 專案與自主開發規範 |
| `docs/requirements.md` | `TASK-001` | Created | 未修改 |
| `docs/architecture.md` | `TASK-002` | Created | 未修改 |
| `docs/database.md` | `TASK-003` | Created | 未修改 |
| `docs/tasks.md` | `TASK-AUTO-001`, `TASK-009`, `TASK-010` | Created / Modified | 完整 12 階段 54 項任務與 DAG 驗證摘要 |
| `docs/progress.md` | `TASK-AUTO-001`, `TASK-004`–`TASK-010` | Created / Modified | 本進度追蹤文件 |
| `docs/calculation-rules.md` | `TASK-004` | Created | 金融計算規則、進位、缺值 `UNKNOWN` 與黃金驗算案例 |
| `docs/notification-rules.md` | `TASK-005` | Created | 20 類通知規則、6 管道、免費額度硬停與隱私範本 |
| `docs/api-spec.md` | `TASK-006` | Created | REST / WebSocket API 規格與零交易端點契約 |
| `docs/security.md` | `TASK-007` | Created | 認證、Credential Manager、遮罩與 `SEC-CHK-01`–`06` |
| `docs/test-plan.md` | `TASK-008` | Created | AC-01–AC-14 測試計畫與 Mock 隔離測試矩陣 |

---

## Test Results（測試與驗證紀錄）

> 誠信原則：未執行之自動化測試絕不標記為 `PASS`，未取得的歷史自動化測試證據標記為 `NOT_RECORDED`。

| Task ID | Automated Test Result | Document / Spec Verification | Notes |
| --- | --- | --- | --- |
| `TASK-000`–`TASK-003` | `NOT_RECORDED` | `CONFIRMED_BY_USER` | 規劃規格文件，已由使用者確認完成 |
| `TASK-AUTO-001` | `NOT_RECORDED` | `PASS` | 流程與規範一致性驗證通過 |
| `TASK-004` | `NOT_RECORDED` | `PASS` | 黃金案例 1、2 精確數值手動驗算與規則覆蓋核對通過 |
| `TASK-005` | `NOT_RECORDED` | `PASS` | 20 類規則、6 管道、狀態機、配額與隱私範本核對通過 |
| `TASK-006` | `NOT_RECORDED` | `PASS` | 全端點覆蓋、字串序列化與零交易端點核對通過 |
| `TASK-007` | `NOT_RECORDED` | `PASS` | 安全紅線、Credential Manager、遮罩與 Security Blocker 核對通過 |
| `TASK-008` | `NOT_RECORDED` | `PASS` | AC-01–AC-14 追溯與測試案例矩陣核對通過 |
| `TASK-009` | `NOT_RECORDED` | `PASS` | 54 項任務 DAG 無循環與 30/30 需求覆蓋核對通過 |
| `TASK-010` | `PASS`（磁碟檔案清點 `Get-ChildItem` 11 檔 100% 吻合） | `PASS` | `PHASE-01` 結案與 `DEC-01` 閘門檢核完成 |
| `TASK-011` | `PASS`（Python 3.12.6 / SQLite 3.45.3 / Node v22.19.0 / npm 10.9.3 / Git 2.45.1） | `PASS` | 本機免費開源工具全數就緒 |
| `TASK-012` | `PASS`（`pytest` 1 passed、`vitest` 1 passed、`tsc -b && vite build` 成功） | `PASS` | 專案骨架與 `.gitignore` 安全規則驗證通過 |
| `TASK-013` | `PASS`（`pytest` 6 passed in 1.17s） | `PASS` | 安全組態、遮罩日誌、安全標頭與 `/api/v1/health/live` 驗證通過 |
| `TASK-014` | `PASS`（`pytest` 15 passed in 2.35s） | `PASS` | WAL Mode、FK ON、busy_timeout 與 ExactDecimal 精確轉換驗證通過 |
| `TASK-015` | `PASS`（`pytest` 2 passed in 2.87s，0 warnings） | `PASS` | 36 張表 Alembic 升降級、外鍵、成交去重與備份無機密約束驗證通過 |
| `TASK-016` | `PASS`（`pytest` 2 passed in 1.80s） | `PASS` | `BEGIN IMMEDIATE` 原子提交、異常回滾與跨環境隔離驗證通過 |
| `TASK-017` | `PASS`（`pytest` 7 passed in 0.14s） | `PASS` | 唯讀 Broker Port 檢查、浮點拒絕、`UNKNOWN` 費用保留與 Mock 標籤保護通過 |
| `TASK-018` | `PASS`（`pytest` 1 passed in 0.10s） | `PASS` | `MockBrokerAdapter` 合成情境、斷線與游標補回驗證通過 |
| `TASK-019` | `PASS`（`pytest` 2 passed in 0.12s） | `PASS` | `MockMarketDataAdapter` 延遲／部分交易所標註與 `MockExchangeRateAdapter` 驗證通過 |
| `TASK-020` | `PASS`（`pytest` 4 passed in 0.75s） | `PASS` | Manual / CSV / Excel / Email 匯入解析、指紋去重與異常列回報驗證通過 |
| `TASK-021` | `PASS`（`pytest` 5 passed in 0.12s） | `PASS` | 基礎 7 公式、黃金案例 2/3、除以零保護與 `UNKNOWN` 傳播驗證通過 |
| `TASK-022` | `PASS`（`pytest` 4 passed in 0.14s） | `PASS` | 黃金案例 1 雙成本法分離守恆（`343579`）、分割成本守恆與超賣檢查通過 |
| `TASK-023` | `PASS`（`pytest` 1 passed in 1.82s） | `PASS` | SQLite 持股重算、2-for-1 分割總成本守恆與券商庫存差異核對通過 |
| `TASK-024` | `PASS`（`pytest` 1 passed in 1.62s） | `PASS` | 預估／實際股息分離、DRIP 批次連動與 9 項歷史成本指標驗證通過 |
| `TASK-025` | `PASS`（`pytest` 2 passed in 2.41s） | `PASS` | XIRR、TWR、Max Drawdown、HHI、缺匯率與未分類產業 `UNKNOWN` 驗證通過 |
| `TASK-026` | `PASS`（`pytest` 1 passed in 1.55s） | `PASS` | Outbox 去重、敏感遮罩、崩潰逾時回收、冪等消費與 Dead-Letter 驗證通過 |
| `TASK-027` | `PASS`（`pytest` 1 passed in 2.07s） | `PASS` | 帳戶遮罩、斷線 `ConnectionLost`、重連 `ConnectionRestored`、游標補回與委託歷史通過 |
| `TASK-028` | `PASS`（`pytest` 1 passed in 1.65s） | `PASS` | 部分成交累計、重複成交去重、修正快照與 `UNKNOWN` 費用更正重算通過 |
| `TASK-029` | `PASS`（`pytest` 2 passed in 1.77s） | `PASS` | 美股夏冬令 DST、台股開收盤／休市、報價即時損益更新與過期偵測通過 |
| `TASK-030` | `PASS`（`pytest` 3 passed in 0.35s） | `PASS` | 探針異常隔離、Windows 檔案鎖防重複排程與 WebSocket 報價合併通過 |
| `TASK-031` | `PASS`（`pytest` 3 passed in 0.14s） | `PASS` | 20 類規則、回落緩衝重觸發、過期阻擋、跨夜勿擾與隱私遮罩驗證通過 |
| `TASK-032` | `PASS`（`pytest` 1 passed in 1.57s） | `PASS` | 去重、LINE 免費上限硬停（0 超額）、自動免費備援、Audit Log 與重試通過 |
| `TASK-033` | `PASS`（`pytest` 2 passed in 0.13s） | `PASS` | 6 管道狀態回報（`SENT`/`DELIVERED_CONFIRMED`/`FAILED`）與未授權外送硬阻擋通過 |
| `TASK-034` | `PASS`（`pytest` 1 passed in 0.06s） | `PASS` | `desktop_agent` 限定 `127.0.0.1`、認證標頭、Toast 解析與重連退避通過 |
| `TASK-035` | `PASS`（`vitest` 5 passed、`vite build` 成功、OpenAPI 52 mock / 49 prod 驗證通過） | `PASS` | 零下單端點、全數值字串化、不可關閉 Mock 橫幅與台美股漲跌色通過 |
| `TASK-036` | `PASS`（`vitest` 6 passed、`vite build` 成功） | `PASS` | Dashboard 19 項區塊、`UNKNOWN` 不造假、延遲／過期警示與唯讀底線驗證通過 |
| `TASK-037` | `PASS`（`vitest` 9 passed、`vite build` 成功） | `PASS` | WAC/FIFO/券商三欄分離、零下單按鈕與 ECharts 買賣標記／區間切換通過 |
| `TASK-038` | `PASS`（`vitest` 2 passed、`vite build` 成功） | `PASS` | 20 類規則選單、LINE 免費上限設定、機密不回顯與手動／CSV 匯入介面驗證通過 |
| `TASK-039` | `PASS`（`vitest` 12 passed、`vite build` 成功、`manifest.webmanifest`/`sw.js`/`icon.svg` 驗證 `True`、後端回歸 `pytest` 62 passed） | `PASS` | RWD 行動版選單、PWA 離線靜態快取與 iOS 加入主畫面提示驗證通過 |
| `TASK-040` | `PASS`（`pytest` 4 passed in 2.44s） | `PASS` | 密碼強度、Argon2id、5 次鎖定、SHA-256 Session 輪換與機密索引鍵驗證通過 |
| `TASK-041` | `PASS`（`pytest` 6 passed in 2.94s） | `PASS` | `SEC-CHK-01`–`SEC-CHK-06`（零交易端點、.gitignore、遮罩、45+ API 認證、備份約束、Prod 隔離）全數通過 |
| `TASK-042` | `PASS`（`pytest` 1 passed in 1.64s） | `PASS` | SQLite WAL 線上備份、篡改 1 位元組拒還原、自動安全快照與乾淨環境還原驗證通過 |
| `TASK-043` | `PASS`（`pytest backend/tests/unit` 56 passed in 6.05s，0 skipped） | `PASS` | 全部核心金融公式、雙成本法、20 類通知與 `SEC-CHK-01`–`06` 實測通過 |
| `TASK-044` | `PASS`（`pytest backend/tests/integration` 17 passed in 5.23s） | `PASS` | Flows A–G（成交、行情、配額備援、Outbox 恢復、斷線補回、隔離、核對）全數通過 |
| `TASK-045` | `PASS`（Vitest 7 files / 13 tests passed；Playwright 實體瀏覽器：`NOT_RECORDED`） | `PASS` | 全流程初始化、Dashboard 19 區塊、唯讀委託、20 類規則與登出實測通過 |
| `TASK-046` | `PASS`（`pytest` 2 passed；本機內部 AC-01 p99 `0.126ms`、AC-02 p99 `0.618ms`） | `PASS` | 達標（標註為本機 Mock 內部實測，不代表外部券商網路延遲） |
| `TASK-047` | `PASS`（XML 解析通過、3 支 PowerShell 腳本 AST 語法驗證 0 錯誤） | `PASS` | 僅產出範本與指南，未未經授權安裝 Windows Service 或異動防火牆 |
| `TASK-048` | `NOT_RECORDED`（操作文件任務） | `PASS` | 操作手冊流程與實作介面、腳本及安全規範核對一致 |
| `TASK-049` | `PASS`（全量回歸 Pytest 76 passed in 10.42s + Async 6 passed + Vitest 13 passed；Playwright 實體瀏覽器 `NOT_RECORDED`） | `PASS` | AC-01–AC-14 與 `SEC-CHK-01`–`06` 全數附可驗證證據，已於 `PHASE-12` 前安全停止 |

---

## Known Issues（已知問題與外部限制）

1. **台新證券 API 規格未知（`UNKNOWN`）**：申請資格、API 費用、行情費用、憑證相容性、唯讀權限、PhoneEZ 成交同步、美股複委託支援、Rate Limit 與 WebSocket Limit 均等待營業員回覆。
2. **免費外部服務條款待核對**：LINE Messaging API 官方免費額度、台股公開行情與 Alpaca Basic 速率／延遲條款須於 `PHASE-12` 正式啟用前查核官方文件。
3. **Windows 環境實體限制**：電腦關機、休眠或網路中斷期間無法即時監控；Windows Service Session 0 隔離需搭配 User-Session 桌面通知代理。

---

## Pending Decisions（待使用者確認決策）

| Decision ID | 決策主題 | 影響階段 | 狀態 |
| --- | --- | --- | --- |
| `DEC-01` | **是否正式核准 `docs/architecture.md` 候選技術架構**（React+TS+Vite / Python+FastAPI / SQLite WAL / SQLAlchemy / Alembic / APScheduler / ECharts / Pytest / Vitest / Playwright）？ | **進入 `PHASE-02` 必要前提** | **`CONFIRMED`（使用者已核准）** |
| `DEC-02` | 是否同意 `docs/requirements.md` 第 9 節初步優先級分級（P0 / P1 / P2）？ | `PHASE-01`–`PHASE-08` | **`CONFIRMED`（使用者已確認）** |
| `DEC-03` | 外出遠端存取手機 PWA 偏好方案（僅區網 / Tailscale / Cloudflare Tunnel）？ | `PHASE-11` | `PENDING` |
| `DEC-04` | 台新證券營業員回覆結果與是否授權進入 `PHASE-12` 真實券商唯讀整合？ | `PHASE-12` | `BLOCKED`（待營業員回覆） |

---

## Resume Instructions（中斷恢復與啟動指引）

1. `PHASE-01`（`TASK-000` 至 `TASK-010`）已全數完成驗證。
2. 依 `AGENTS.md` 第 4 節「技術架構須經使用者確認後才能正式採用」，請使用者明確確認 **`DEC-01`（是否核准候選技術架構）**，並輸入 **`RESUME IMS`**（例如：`確認採用候選技術架構，RESUME IMS`）。
3. 收到核准與 `RESUME IMS` 後，先將 `DEC-01` 更新為 `CONFIRMED`，再依序執行 `PHASE-02`（`TASK-011` 免費開發環境檢查 -> `TASK-012` 專案初始化 -> `TASK-013` 後端基礎架構）及後續已授權之 Mock-first 開發任務。
