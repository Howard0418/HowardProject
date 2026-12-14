# IMS 專案開發任務清單（Master Task List）

## 文件資訊

- **專案名稱**：IMS（Investment Monitor System，個人投資即時監控暨智慧通知系統）
- **文件版本**：v1.0（TASK-AUTO-001 建置）
- **前置規範**：`AGENTS.md`、`docs/requirements.md`、`docs/architecture.md`、`docs/database.md`
- **執行模式**：半自動自主開發（`AUTONOMOUS_MODE = ON`、`ONE_TASK_ONLY = ON`、`MOCK_FIRST = ON`、`REAL_BROKER_API = LOCKED`、`SUBSCRIPTION_BUDGET_TWD = 0`）

---

## 1. 開發階段總覽與閘門條件（Development Phases）

| Phase ID | 階段名稱 | 涵蓋任務 | 進入條件（Entry Criteria） | 完成條件（Exit Criteria） | 人工授權閘門 |
| --- | --- | --- | --- | --- | --- |
| `PHASE-01` | 規劃及設計 | `TASK-000`–`TASK-010`, `TASK-AUTO-001` | 專案目標已確立 | 所有規格文件（需求、架構、資料庫、計算、通知、API、安全、測試計畫）與任務／進度機制皆完成驗證 | 進入 `PHASE-02` 前須確認候選技術架構（`OQ-ARCH-01`） |
| `PHASE-02` | 開發環境及基礎架構 | `TASK-011`–`TASK-013` | `PHASE-01` 完成且使用者確認技術架構 | 本機免費開發環境就緒、專案初始化完成、FastAPI 基礎骨架與健康端點通過驗證 | 若需系統管理員權限或安裝全域工具須人工授權 |
| `PHASE-03` | 資料庫及核心資料模型 | `TASK-014`–`TASK-016` | `PHASE-02` 完成 | SQLite WAL、ExactDecimal、Alembic Migration、36 張核心 ORM 模型與 Unit of Work 通過測試 | 無破壞性資料庫操作時自動執行 |
| `PHASE-04` | Mock API 及資料接收 | `TASK-017`–`TASK-020` | `PHASE-03` 完成 | Adapter Ports、`MOD-01`、`MockBrokerAdapter`、`MockMarketDataAdapter` 及手動／CSV／Excel／Email 匯入皆通過驗證 | 嚴禁串接真實 API |
| `PHASE-05` | 金融計算及持股管理 | `TASK-021`–`TASK-025` | `PHASE-04` 完成且 `TASK-004` 計算規則明確 | 獨立 `Decimal` 計算引擎、FIFO、加權平均、持股對帳、歷史成本比較、股息、匯率與績效全數通過單元測試 | 若遇未定義金融規則須停下請人工裁決 |
| `PHASE-06` | 成交及行情監控 | `TASK-026`–`TASK-030` | `PHASE-05` 完成 | Outbox 事件處理、帳戶／委託／成交監控（去重與部分成交）、行情快取／過期與時區行事曆、排程與健康監控全數通過整合測試 | Mock 環境自動執行 |
| `PHASE-07` | 通知系統 | `TASK-031`–`TASK-034` | `PHASE-06` 完成 | 通知規則引擎、持久化佇列、免費額度控管、六管道 Mock 驗證與 Windows User-Session 桌面代理通過測試 | 嚴禁未授權發送真實外部通知 |
| `PHASE-08` | 前端及 Dashboard | `TASK-035`–`TASK-039` | `PHASE-07` 完成 | React+TS+Vite 前端、Dashboard 19 項區塊、ECharts 歷史成本圖、通知與設定頁、RWD/PWA 完成建置與元件測試 | Mock 環境自動執行 |
| `PHASE-09` | 安全性及可靠性 | `TASK-040`–`TASK-042` | `PHASE-08` 完成 | 本地認證、Windows Credential Manager、遮罩與 Audit Log、唯讀靜態查核、WAL 線上備份與還原全數通過驗證 | 發現重大安全漏洞立即停止回報 |
| `PHASE-10` | 整合測試及驗收 | `TASK-043`–`TASK-046` | `PHASE-09` 完成 | 後端單元／整合、前端 Vitest、Playwright E2E 及本機內部效能基準（<=3s / <=1s 目標）全部執行並產出報告 | 測試兩次重試失敗須人工介入 |
| `PHASE-11` | Windows 部署 | `TASK-047`–`TASK-049` | `PHASE-10` 完成 | Windows 背景服務部署腳本與文件、繁體中文操作手冊及 Mock 環境最終驗收報告完成 | 實際安裝 Windows Service、修改防火牆或設定遠端存取須人工授權 |
| `PHASE-12` | 真實券商 API 整合 | `TASK-050`–`TASK-052` | 台新營業員回覆確認＋使用者明確人工授權 | 確認唯讀權限、免費成本與合規條件後完成真實 Adapter 與外部通知正式啟用驗證 | **強制人工授權（`REAL_BROKER_API = LOCKED`）** |

---

## 2. 授權範圍與狀態說明

- **Authorization Scope**：
  - `AUTO_AUTHORIZED`：已授權於半自動自主開發模式中依序執行並自動驗證。
  - `HUMAN_APPROVAL_REQUIRED`：執行關鍵動作（如安裝服務、修改防火牆、外部帳號或真實通知）前須停止取得使用者明確確認。
  - `LOCKED_REAL_BROKER_API`：涉及真實券商 API／憑證／帳號，目前鎖定禁止執行，須使用者正式解鎖。
- **Status**：`PENDING`、`IN_PROGRESS`、`COMPLETED`、`BLOCKED`、`FAILED`。

---

## 3. 完整任務清單（Tasks by Phase）

### 流程管理獨立任務（不影響既有 TASK-000 起之編號）

#### TASK-AUTO-001 — Autonomous Development Setup
- **Task ID**：`TASK-AUTO-001`
- **Task Name**：自主開發流程建置
- **Objective**：更新 `AGENTS.md` 加入半自動自主開發與 `RESUME IMS` 機制，並建立 `docs/tasks.md` 與 `docs/progress.md`。
- **Priority**：`P0`
- **Dependencies**：`TASK-000`, `TASK-001`, `TASK-002`, `TASK-003`
- **Allowed Files**：`AGENTS.md`, `docs/tasks.md`, `docs/progress.md`
- **Deliverables**：更新後之 `AGENTS.md`、完整 `docs/tasks.md`、`docs/progress.md`
- **Acceptance Criteria**：保留原有安全限制、無規則衝突、完整規劃 12 階段任務、`TASK-004` 為下一任務、真實券商 API 保持 `LOCKED`。
- **Test Method**：文件完整性與規範一致性人工／讀取檢查。
- **Requirement IDs**：`NFR-001`, `NFR-006`, `NFR-012`
- **Authorization Scope**：`AUTO_AUTHORIZED`（完成後停止等待 `RESUME IMS`）
- **Status**：`COMPLETED`

---

### PHASE-01：規劃及設計

#### TASK-000 — Initialize AGENTS.md
- **Task ID**：`TASK-000`
- **Task Name**：AI 開發規範初始化
- **Objective**：建立專案根目錄 `AGENTS.md` 記錄專案目標、強制安全規則與開發規範。
- **Priority**：`P0`
- **Dependencies**：None
- **Allowed Files**：`AGENTS.md`
- **Deliverables**：`AGENTS.md`
- **Acceptance Criteria**：包含完整專案資訊、強制規則、券商狀態、架構原則與任務回報格式。
- **Test Method**：文件內容完整性檢查。
- **Requirement IDs**：`NFR-001`, `NFR-012`, `NFR-014`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-001 — Requirements Specification
- **Task ID**：`TASK-001`
- **Task Name**：專案需求規格文件
- **Objective**：建立完整、可追溯之功能與非功能需求規格。
- **Priority**：`P0`
- **Dependencies**：`TASK-000`
- **Allowed Files**：`docs/requirements.md`
- **Deliverables**：`docs/requirements.md`
- **Acceptance Criteria**：涵蓋 `FR-001`–`FR-013`、`CALC-001`、`NFR-001`–`NFR-016`、驗收標準、分級與 Open Questions。
- **Test Method**：需求完整性與追溯性檢查。
- **Requirement IDs**：`FR-001`–`FR-013`, `CALC-001`, `NFR-001`–`NFR-016`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-002 — System Architecture Specification
- **Task ID**：`TASK-002`
- **Task Name**：系統架構規格文件
- **Objective**：定義 Modular Monolith 6 層架構、21 個無循環依賴模組、Adapter、Outbox 事件與部署策略。
- **Priority**：`P0`
- **Dependencies**：`TASK-001`
- **Allowed Files**：`docs/architecture.md`
- **Deliverables**：`docs/architecture.md`
- **Acceptance Criteria**：涵蓋 ADR、技術評估、Mermaid 圖（A–H 流程）、需求追溯 30/30 與未確認台新項目清單。
- **Test Method**：架構一致性與需求覆蓋檢查。
- **Requirement IDs**：`FR-001`–`FR-013`, `CALC-001`, `NFR-001`–`NFR-016`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-003 — Database Design Specification
- **Task ID**：`TASK-003`
- **Task Name**：資料庫設計規格文件
- **Objective**：設計 SQLite WAL 資料庫結構（保留 PostgreSQL 遷移能力）、ER 圖與 Canonical Decimal Text 精確數值策略。
- **Priority**：`P0`
- **Dependencies**：`TASK-002`
- **Allowed Files**：`docs/database.md`
- **Deliverables**：`docs/database.md`
- **Acceptance Criteria**：涵蓋 36 張資料表完整欄位／主外鍵／約束／索引、ER 圖、精度評估、交易與備份策略及 30/30 需求追溯。
- **Test Method**：資料模型完整性、精度與關聯一致性檢查。
- **Requirement IDs**：`FR-001`–`FR-013`, `CALC-001`, `NFR-001`–`NFR-016`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-004 — Financial Calculation Rules
- **Task ID**：`TASK-004`
- **Task Name**：金融計算規則規格
- **Objective**：完整定義獨立 Calculation Engine 所有精確計算規則（手續費／折讓／最低費、台美股交易稅、加權平均與 FIFO 演算法、每批成本、含息總報酬、匯率損益、公司行動分割、XIRR、TWR、進位與 `UNKNOWN` 傳播）。
- **Priority**：`P0`
- **Dependencies**：`TASK-003`, `TASK-AUTO-001`
- **Allowed Files**：`docs/calculation-rules.md`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：`docs/calculation-rules.md`
- **Acceptance Criteria**：所有公式具精確 `Decimal` 進位規則、零股／碎股精度、除以零處理、缺值 `UNKNOWN` 處理與可手動驗算之標準範例案例。
- **Test Method**：文件公式驗算與邊界情境一致性檢查。
- **Requirement IDs**：`CALC-001`, `FR-005`, `FR-006`, `FR-007`, `FR-011`, `FR-012`, `NFR-002`, `NFR-015`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-005 — Notification Rules Specification
- **Task ID**：`TASK-005`
- **Task Name**：智慧通知規則規格
- **Objective**：定義 20 類通知事件條件 Schema、門檻穿越狀態機、去重鍵規則、冷卻時間、重新觸發、勿擾時間、隱私遮罩範本與免費額度硬停／備援流程。
- **Priority**：`P0`
- **Dependencies**：`TASK-004`
- **Allowed Files**：`docs/notification-rules.md`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：`docs/notification-rules.md`
- **Acceptance Criteria**：完整涵蓋 20 類事件與 6 種管道行為、LINE 可配置額度規則、過期行情阻擋與送達狀態機。
- **Test Method**：規則覆蓋率與狀態轉移一致性檢查。
- **Requirement IDs**：`FR-008`, `FR-009`, `FR-010`, `NFR-012`, `NFR-013`, `NFR-016`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-006 — API Interface Specification
- **Task ID**：`TASK-006`
- **Task Name**：API 介面規格（REST & WebSocket）
- **Objective**：定義前後端所有 REST API 端點、WebSocket 事件協議、錯誤碼、分頁格式與金融數值字串序列化標準（嚴禁定義任何下單／改單／刪單端點）。
- **Priority**：`P0`
- **Dependencies**：`TASK-005`
- **Allowed Files**：`docs/api-spec.md`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：`docs/api-spec.md`
- **Acceptance Criteria**：完整覆蓋 Dashboard、持股、委託成交、歷史成本圖、通知、系統管理、認證與健康檢查端點；確認零交易呼叫端點。
- **Test Method**：API 契約與前後端需求對應檢查。
- **Requirement IDs**：`FR-001`–`FR-013`, `NFR-001`, `NFR-002`, `NFR-014`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-007 — Security Specification
- **Task ID**：`TASK-007`
- **Task Name**：安全性規格文件
- **Objective**：細化本機認證、Session 安全、Windows Credential Manager（DPAPI）鍵名規範、Log 與通知遮罩清單、HTTPS/PWA 安全來源、備份安全與唯讀合規檢核表。
- **Priority**：`P0`
- **Dependencies**：`TASK-006`
- **Allowed Files**：`docs/security.md`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：`docs/security.md`
- **Acceptance Criteria**：涵蓋所有安全禁止項目、敏感鍵字遮罩清單、防暴力破解參數與券商無唯讀權限之 Security Blocker 處理程序。
- **Test Method**：安全威脅清單與 `NFR-001`/`NFR-008`/`NFR-013` 對照檢查。
- **Requirement IDs**：`FR-001`, `FR-009`, `FR-013`, `NFR-001`, `NFR-008`, `NFR-011`, `NFR-013`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-008 — Test Plan
- **Task ID**：`TASK-008`
- **Task Name**：自動化測試計畫
- **Objective**：建立 Pytest、Vitest、Playwright、效能基準與斷線重啟測試計畫及測試案例矩陣。
- **Priority**：`P0`
- **Dependencies**：`TASK-007`
- **Allowed Files**：`docs/test-plan.md`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：`docs/test-plan.md`
- **Acceptance Criteria**：涵蓋 14 項系統驗收標準（AC-01–AC-14）、全部金融公式邊界、去重、配額耗盡、Mock/Prod 隔離與時區 DST 測試案例。
- **Test Method**：驗收標準覆蓋率檢查。
- **Requirement IDs**：`NFR-004`, `NFR-015`, `CALC-001`, `FR-001`–`FR-013`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-009 — Refine and Verify Implementation Task List
- **Task ID**：`TASK-009`
- **Task Name**：實作任務清單細化及驗證
- **Objective**：依據 `TASK-004`–`TASK-008` 定案規格，審查並微調 `docs/tasks.md` 中 `TASK-011`–`TASK-052` 的 Allowed Files、相依性與驗收條件。
- **Priority**：`P0`
- **Dependencies**：`TASK-008`
- **Allowed Files**：`docs/tasks.md`, `docs/progress.md`
- **Deliverables**：完成細化與驗證之 `docs/tasks.md`
- **Acceptance Criteria**：確認所有實作任務粒度合理、無循環依賴、100% 覆蓋 `requirements.md` 與 `docs/api-spec.md`。
- **Test Method**：任務 DAG 與需求覆蓋率檢查。
- **Requirement IDs**：`NFR-006`, `NFR-015`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-010 — Verify Progress Tracking Mechanism
- **Task ID**：`TASK-010`
- **Task Name**：進度追蹤與恢復機制驗證
- **Objective**：驗證 `docs/progress.md`、`docs/tasks.md` 與 `AGENTS.md` 的一致性與中斷恢復演練檢核，並確認進入 `PHASE-02` 前須待使用者確認的技術架構決策清單。
- **Priority**：`P0`
- **Dependencies**：`TASK-009`
- **Allowed Files**：`docs/progress.md`, `docs/tasks.md`
- **Deliverables**：驗證完成之 `docs/progress.md` 與 Phase-01 結案摘要
- **Acceptance Criteria**：進度表與實際檔案 100% 一致；若使用者尚未核准候選技術架構（`OQ-ARCH-01`），於進入 `PHASE-02` 前依規範停止請求確認。
- **Test Method**：檔案對照與恢復規則檢核。
- **Requirement IDs**：`NFR-005`, `NFR-006`, `NFR-008`
- **Authorization Scope**：`AUTO_AUTHORIZED`（轉入 `PHASE-02` 前檢查 `OQ-ARCH-01` 人工確認閘門）
- **Status**：`COMPLETED`

---

### PHASE-02：開發環境及基礎架構

#### TASK-011 — Free Development Environment Check
- **Task ID**：`TASK-011`
- **Task Name**：免費開發環境檢查
- **Objective**：檢查本機 Windows 環境之 Python、Node.js、npm/pnpm、Git、SQLite 版本與可用性，記錄環境檢查結果（不安裝付費工具）。
- **Priority**：`P0`
- **Dependencies**：`TASK-010`（及使用者核准技術架構）
- **Allowed Files**：`docs/progress.md`, `docs/tasks.md`
- **Deliverables**：環境版本檢查紀錄於 `docs/progress.md`
- **Acceptance Criteria**：確認 Python 3.11+、Node.js LTS、Git、SQLite3 可用；若缺少免費工具則回報清單。
- **Test Method**：執行唯讀版本查詢命令（`python --version`, `node --version`, `git --version`）。
- **Requirement IDs**：`NFR-010`, `NFR-012`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-012 — Project Initialization & Repository Skeleton
- **Task ID**：`TASK-012`
- **Task Name**：專案初始化與目錄骨架建置
- **Objective**：依 `docs/architecture.md` 建立專案目錄骨架、`.gitignore`（嚴格排除 `.env`、`.db`、憑證檔）、`backend/pyproject.toml`、`frontend/package.json` 並建立虛擬環境與安裝免費開源相依套件。
- **Priority**：`P0`
- **Dependencies**：`TASK-011`
- **Allowed Files**：`.gitignore`, `backend/pyproject.toml`, `backend/src/**`, `backend/tests/**`, `frontend/package.json`, `frontend/vite.config.ts`, `frontend/tsconfig.json`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：可運作之後端與前端初始專案骨架
- **Acceptance Criteria**：`pytest` 與 `vitest` 空測試集可成功啟動；`.gitignore` 排除所有敏感與資料庫檔案。
- **Test Method**：執行 `pytest --version`、`npm run build` 骨架驗證。
- **Requirement IDs**：`NFR-001`, `NFR-006`, `NFR-012`, `NFR-015`
- **Authorization Scope**：`AUTO_AUTHORIZED`（若需安裝網路套件依工具規範執行）
- **Status**：`COMPLETED`

#### TASK-013 — Backend Core Infrastructure Setup
- **Task ID**：`TASK-013`
- **Task Name**：後端基礎架構建置
- **Objective**：建立 FastAPI 應用程式入口（Composition Root）、安全組態載入（強制預設 `IMS_ENV=mock`）、依 `docs/security.md` 實作結構化遮罩日誌（`SensitiveDataMasker`）、統一錯誤處理與 `GET /api/v1/health/live` 端點。
- **Priority**：`P0`
- **Dependencies**：`TASK-012`
- **Allowed Files**：`backend/src/ims/main.py`, `backend/src/ims/config.py`, `backend/src/ims/infrastructure/logging/**`, `backend/src/ims/presentation/api/health.py`, `backend/tests/unit/test_core_infra.py`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：FastAPI 核心骨架與遮罩日誌模組
- **Acceptance Criteria**：`GET /api/v1/health/live` 免認證僅回 `{"status": "ok"}`；日誌單元測試證明 `docs/security.md` 全部敏感鍵字均被遮罩為 `[REDACTED]`。
- **Test Method**：Pytest 單元與 TestClient 整合測試。
- **Requirement IDs**：`FR-013`, `NFR-001`, `NFR-006`, `NFR-008`, `NFR-014`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

---

### PHASE-03：資料庫及核心資料模型

#### TASK-014 — SQLite WAL Engine, ExactDecimal Type & Alembic Setup
- **Task ID**：`TASK-014`
- **Task Name**：SQLite WAL 引擎、ExactDecimal 與 Alembic 建置
- **Objective**：實作 SQLAlchemy 2.x SQLite WAL 連線工廠（含強制 `foreign_keys=ON`, `busy_timeout=5000`）、Canonical Decimal Text `ExactDecimal` TypeDecorator、環境分檔（`ims_mock.db`）與 Alembic Batch Mode 初始化。
- **Priority**：`P0`
- **Dependencies**：`TASK-013`
- **Allowed Files**：`backend/alembic.ini`, `backend/alembic/**`, `backend/src/ims/infrastructure/persistence/database.py`, `backend/src/ims/infrastructure/persistence/types.py`, `backend/tests/unit/test_exact_decimal.py`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：SQLite WAL 連線模組、`ExactDecimal` 型別、Alembic 組態
- **Acceptance Criteria**：驗證 WAL 模式開啟、外鍵生效、`ExactDecimal` 精確讀寫 8 位小數碎股且拒絕科學記號／NaN。
- **Test Method**：Pytest 單元與暫存 SQLite 驗證測試。
- **Requirement IDs**：`NFR-002`, `NFR-003`, `NFR-007`, `NFR-015`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-015 — Core ORM Models & Initial Migration
- **Task ID**：`TASK-015`
- **Task Name**：核心資料模型與初始 Migration
- **Objective**：依 `docs/database.md` 實作全部 36 張核心 SQLAlchemy ORM 模型、主外鍵、Unique Constraints、CHECK 約束與索引，並產生初始 Alembic Migration。
- **Priority**：`P0`
- **Dependencies**：`TASK-014`
- **Allowed Files**：`backend/src/ims/infrastructure/persistence/models/**`, `backend/alembic/versions/**`, `backend/tests/integration/test_migrations.py`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：36 張表 ORM 模型與初始 Migration 腳本
- **Acceptance Criteria**：`alembic upgrade head` 與 `downgrade` 於全新測試 SQLite 成功執行；外鍵與唯一約束驗證生效。
- **Test Method**：Pytest Migration 升降級與約束觸發整合測試。
- **Requirement IDs**：`FR-001`–`FR-013`, `NFR-002`, `NFR-003`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-016 — Repository Layer & Unit of Work
- **Task ID**：`TASK-016`
- **Task Name**：Repository 層與 Unit of Work 交易管理
- **Objective**：建立 Domain Repository Ports 與 SQLAlchemy Repository 實作，實作 `BEGIN IMMEDIATE` 原子 Unit of Work 交易控制與環境隔離檢查。
- **Priority**：`P0`
- **Dependencies**：`TASK-015`
- **Allowed Files**：`backend/src/ims/domain/ports/repositories.py`, `backend/src/ims/infrastructure/persistence/uow.py`, `backend/src/ims/infrastructure/persistence/repositories/**`, `backend/tests/integration/test_uow.py`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：Repository 實作與 Unit of Work 模組
- **Acceptance Criteria**：驗證交易提交原子性、例外自動 Rollback 與跨環境資料寫入攔截。
- **Test Method**：Pytest 交易原子性與回滾整合測試。
- **Requirement IDs**：`NFR-003`, `NFR-006`, `NFR-014`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

---

### PHASE-04：Mock API 及資料接收

#### TASK-017 — Adapter Ports & Data Validation Module (MOD-01)
- **Task ID**：`TASK-017`
- **Task Name**：Adapter 抽象介面與資料驗證模組
- **Objective**：實作 5 類統一 Port 介面（`BrokerAdapter` 嚴格唯讀、`MarketDataAdapter`、`NotificationAdapter`、`ExchangeRateAdapter`、`TradeImportAdapter`）及 `MOD-01 Data Validation`。
- **Priority**：`P0`
- **Dependencies**：`TASK-016`
- **Allowed Files**：`backend/src/ims/domain/ports/**`, `backend/src/ims/domain/models/**`, `backend/src/ims/domain/validation/**`, `backend/tests/unit/test_validation.py`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：全部外部 Port 介面與資料驗證器
- **Acceptance Criteria**：`BrokerAdapter` 無任何下單／改單／刪單方法；`MOD-01` 拒絕負股數／浮點污染並正確標示缺值 `UNKNOWN`。
- **Test Method**：Pytest 參數化邊界驗證單元測試。
- **Requirement IDs**：`FR-002`, `FR-003`, `FR-004`, `NFR-001`, `NFR-002`, `NFR-006`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-018 — Mock Broker Adapter & Synthetic Portfolio Generator
- **Task ID**：`TASK-018`
- **Task Name**：Mock Broker Adapter 與合成資料產生器
- **Objective**：實作 `MockBrokerAdapter`，可模擬台美股委託、部分成交、全部成交、重複事件、取消／拒絕、斷線重連補回與庫存差異情境，強制標記 `environment=mock`。
- **Priority**：`P0`
- **Dependencies**：`TASK-017`
- **Allowed Files**：`backend/src/ims/adapters/brokers/mock_broker.py`, `backend/tests/unit/test_mock_broker.py`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：`MockBrokerAdapter` 與合成測試腳本產生器
- **Acceptance Criteria**：可決定性重放全部委託／成交／斷線情境，且所有資料均帶 `source=MOCK_API` 與 `environment=mock`。
- **Test Method**：Pytest Mock Adapter 單元測試。
- **Requirement IDs**：`FR-001`, `FR-002`, `FR-003`, `FR-005`, `NFR-014`, `NFR-015`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-019 — Mock Market Data & Mock FX Adapters
- **Task ID**：`TASK-019`
- **Task Name**：Mock Market Data 與 Mock 匯率 Adapter
- **Objective**：實作 `MockMarketDataAdapter`（支援台美股個股與 ETF、即時／延遲／過期／部分交易所標記、盤前盤中盤後休市及歷史日線）與 `MockExchangeRateAdapter`。
- **Priority**：`P0`
- **Dependencies**：`TASK-017`
- **Allowed Files**：`backend/src/ims/adapters/market_data/mock_market.py`, `backend/src/ims/adapters/fx/mock_fx.py`, `backend/tests/unit/test_mock_market_fx.py`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：Mock 行情與匯率 Adapter
- **Acceptance Criteria**：正確回傳來源、延遲秒數、交易所範圍與歷史 OHLCV；支援模擬過期與缺匯率情境。
- **Test Method**：Pytest 單元測試。
- **Requirement IDs**：`FR-004`, `FR-006`, `FR-007`, `NFR-014`, `NFR-015`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-020 — Trade Import Adapters (Manual / CSV / Excel / Email)
- **Task ID**：`TASK-020`
- **Task Name**：交易資料匯入轉接器實作
- **Objective**：實作 `ManualTradeAdapter`、`CsvTradeAdapter`、`ExcelTradeAdapter` 與 `EmailTradeAdapter`（以測試樣本驗證解析與決定性去重指紋），並記錄 `import_batches`。
- **Priority**：`P0`（Manual/CSV P0；Excel/Email 解析架構 P1）
- **Dependencies**：`TASK-017`
- **Allowed Files**：`backend/src/ims/adapters/imports/**`, `backend/tests/unit/test_trade_imports.py`, `backend/tests/fixtures/**`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：四種交易匯入轉接器與範例測試檔
- **Acceptance Criteria**：正確解析合成 CSV／Excel／Email 樣本，重複匯入同一檔案可被雜湊或去重鍵攔截。
- **Test Method**：Pytest 樣本檔案與異常格式單元測試。
- **Requirement IDs**：`FR-003`, `FR-013`, `NFR-003`, `NFR-008`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

---

### PHASE-05：金融計算及持股管理

#### TASK-021 — Independent Calculation Engine Core (MOD-02)
- **Task ID**：`TASK-021`
- **Task Name**：獨立金融計算引擎基礎實作
- **Objective**：依 `docs/calculation-rules.md` 實作純函式 `MOD-02 Calculation Engine` 基礎公式（每股價差、價格變動率、市值、未實現／已實現損益、零股碎股精度、除以零保護、`UNKNOWN` 傳播與公式版本標記）。
- **Priority**：`P0`
- **Dependencies**：`TASK-004`, `TASK-017`
- **Allowed Files**：`backend/src/ims/domain/calculation/**`, `backend/tests/unit/test_calculation_core.py`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：獨立純函式計算核心模組
- **Acceptance Criteria**：零 `float` 參與計算、零外部 I/O 依賴、全部基礎公式與 `UNKNOWN` 案例 100% 通過單元測試。
- **Test Method**：Pytest 參數化精確數值單元測試。
- **Requirement IDs**：`CALC-001`, `FR-007`, `NFR-002`, `NFR-015`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-022 — FIFO & Weighted Average Cost Calculators
- **Task ID**：`TASK-022`
- **Task Name**：FIFO 與加權平均成本獨立演算法實作
- **Objective**：在 `MOD-02` 實作嚴格分離的 `FifoLotCalculator` 與 `WeightedAverageCalculator`，支援多筆買賣、部分出清、定期定額、費用區分（實際／預估／未知）與分割調整。
- **Priority**：`P0`
- **Dependencies**：`TASK-021`
- **Allowed Files**：`backend/src/ims/domain/calculation/fifo.py`, `backend/src/ims/domain/calculation/weighted_avg.py`, `backend/tests/unit/test_cost_methods.py`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：FIFO 與加權平均雙引擎計算模組
- **Acceptance Criteria**：同一組多筆交易各自獨立產出 FIFO 與加權平均結果，與人工試算表驗算完全一致，嚴禁混用。
- **Test Method**：Pytest 多情境對照單元測試。
- **Requirement IDs**：`CALC-001`, `FR-005`, `FR-007`, `NFR-002`, `NFR-015`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-023 — Portfolio Management, Corporate Actions & Broker Reconciliation
- **Task ID**：`TASK-023`
- **Task Name**：持股管理、公司行動與券商庫存核對
- **Objective**：實作 `MOD-12 Transaction Management`、`MOD-13 Corporate Actions` 與 `MOD-15 Portfolio Management`，支援持股重算、每批剩餘股數、股票分割／移轉、券商成本與 IMS 成本分開呈現及庫存差異核對。
- **Priority**：`P0`
- **Dependencies**：`TASK-016`, `TASK-022`
- **Allowed Files**：`backend/src/ims/application/transactions/**`, `backend/src/ims/application/corporate_actions/**`, `backend/src/ims/application/portfolio/**`, `backend/tests/integration/test_portfolio_reconcile.py`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：交易總帳、公司行動與持股對帳服務
- **Acceptance Criteria**：分割後總成本守恆；券商與 IMS 庫存不一致時產生差異報告且不覆蓋原始交易。
- **Test Method**：Pytest 整合測試。
- **Requirement IDs**：`FR-005`, `FR-007`, `FR-011`, `NFR-002`, `NFR-003`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-024 — Historical Cost Analysis & Dividend Management
- **Task ID**：`TASK-024`
- **Task Name**：歷史買進成本比較與股息除權息管理
- **Objective**：實作 `MOD-14 Dividend Management`（除權息日、發放日、預估 vs 實際股息、DRIP、年度統計）與 `MOD-16 Historical Cost Analysis`（逐批 9 項比較欄位、日／週／月／季／年及自訂區間與買賣點標記序列）。
- **Priority**：`P1`
- **Dependencies**：`TASK-019`, `TASK-023`
- **Allowed Files**：`backend/src/ims/application/dividends/**`, `backend/src/ims/application/historical_cost/**`, `backend/tests/integration/test_historical_cost_dividends.py`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：股息管理與歷史成本比較服務
- **Acceptance Criteria**：預估與實際股息嚴格分離；歷史成本比較輸出全部 9 項欄位與正確區間時間序列。
- **Test Method**：Pytest 單元與整合測試。
- **Requirement IDs**：`FR-006`, `FR-011`, `FR-007`, `NFR-002`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-025 — Exchange Rate Management & Performance Analysis
- **Task ID**：`TASK-025`
- **Task Name**：匯率管理與投資績效分析
- **Objective**：實作 `MOD-06 Exchange Rate Management`（TWD/USD 與多幣別查詢、缺值 `UNKNOWN`）與 `MOD-17 Performance Analysis`（多期報酬、含息總報酬、匯率損益、XIRR、TWR、配置比例、集中度與歷史最大回撤）。
- **Priority**：`P1`（匯率）/ `P2`（進階績效）
- **Dependencies**：`TASK-019`, `TASK-024`
- **Allowed Files**：`backend/src/ims/application/fx/**`, `backend/src/ims/application/performance/**`, `backend/src/ims/domain/calculation/performance.py`, `backend/tests/unit/test_performance_fx.py`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：匯率管理與投資績效分析服務
- **Acceptance Criteria**：XIRR、TWR、最大回撤與雙幣別匯率損益通過固定資料集驗證；缺匯率或產業分類標示 `UNKNOWN`。
- **Test Method**：Pytest 決定性測試資料驗證。
- **Requirement IDs**：`FR-007`, `FR-012`, `NFR-002`, `NFR-014`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

---

### PHASE-06：成交及行情監控

#### TASK-026 — Transactional Outbox & Event Processing (MOD-05)
- **Task ID**：`TASK-026`
- **Task Name**：Transactional Outbox 與事件處理引擎
- **Objective**：實作 `MOD-05 Event Processing`，支援 15 種內部事件封裝、同交易 Outbox 寫入、冪等消費紀錄、有序派發、重試、Dead-Letter 與重啟逾時回收。
- **Priority**：`P0`
- **Dependencies**：`TASK-016`
- **Allowed Files**：`backend/src/ims/application/events/**`, `backend/tests/integration/test_outbox_events.py`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：Outbox Worker 與事件匯流排
- **Acceptance Criteria**：模擬崩潰重啟後未完成事件自動恢復且已消費事件不重複執行。
- **Test Method**：Pytest 崩潰恢復與冪等性整合測試。
- **Requirement IDs**：`FR-003`, `FR-008`, `NFR-003`, `NFR-005`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-027 — Account Management, Broker Integration & Order Monitoring
- **Task ID**：`TASK-027`
- **Task Name**：帳戶管理、券商整合與委託監控
- **Objective**：實作 `MOD-07 Account Management`、`MOD-08 Broker Integration`（唯讀連線、指數退避重連、游標補回）與 `MOD-09 Order Monitoring`（6 種委託狀態與狀態變更歷史）。
- **Priority**：`P0`
- **Dependencies**：`TASK-018`, `TASK-026`
- **Allowed Files**：`backend/src/ims/application/accounts/**`, `backend/src/ims/application/broker/**`, `backend/src/ims/application/orders/**`, `backend/tests/integration/test_broker_orders.py`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：帳戶、唯讀券商協調與委託監控服務
- **Acceptance Criteria**：委託狀態變更皆寫入歷史；模擬斷線發送 `ConnectionLost` 並於重連後以游標補回資料。
- **Test Method**：Pytest Mock Broker 斷線重連整合測試。
- **Requirement IDs**：`FR-001`, `FR-002`, `NFR-003`, `NFR-005`, `NFR-014`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-028 — Execution Monitoring, Deduplication & Corrections (MOD-10)
- **Task ID**：`TASK-028`
- **Task Name**：成交監控、去重、部分成交累計與修正
- **Objective**：實作 `MOD-10 Execution Monitoring`，串聯 `MOD-01`、`MOD-15` 與 `MOD-05`，確保成交唯一去重、部分成交合併累計與成交修正可追溯。
- **Priority**：`P0`
- **Dependencies**：`TASK-023`, `TASK-027`
- **Allowed Files**：`backend/src/ims/application/executions/**`, `backend/tests/integration/test_execution_flow.py`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：成交監控與修正服務
- **Acceptance Criteria**：重複投遞相同成交不重複入庫亦不重發事件；部分成交累計正確；成交修正保留原始快照並觸發重算。
- **Test Method**：Pytest 成交端對端流整合測試。
- **Requirement IDs**：`FR-003`, `FR-005`, `NFR-002`, `NFR-003`, `NFR-004`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-029 — Market Data Monitoring, Cache, Stale Detection & Calendar (MOD-11)
- **Task ID**：`TASK-029`
- **Task Name**：行情監控、快取、過期偵測與市場行事曆
- **Objective**：實作 `MOD-11 Market Data` 與 `infrastructure/calendar`（台股與美股交易日曆、美國夏令時間 DST、有界行情快取、來源／延遲／部分交易所標註、過期行情偵測與即時損益聯動）。
- **Priority**：`P0`
- **Dependencies**：`TASK-019`, `TASK-023`, `TASK-026`
- **Allowed Files**：`backend/src/ims/infrastructure/calendar/**`, `backend/src/ims/infrastructure/cache/**`, `backend/src/ims/application/market_data/**`, `backend/tests/integration/test_market_data.py`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：行情監控服務、快取與台美股行事曆模組
- **Acceptance Criteria**：盤中逾時標記 `is_stale=1` 並發 `QuoteStale`；休市與美股 DST 切換不誤報過期；收到有效報價即時更新持股市值損益。
- **Test Method**：Pytest 時間凍結（DST／休市／過期）測試。
- **Requirement IDs**：`FR-004`, `NFR-004`, `NFR-014`, `NFR-016`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-030 — Background Scheduler & System Health (MOD-19 / MOD-20)
- **Task ID**：`TASK-030`
- **Task Name**：背景排程與系統健康檢查
- **Objective**：實作 `MOD-19 System Health`（探針註冊架構）與 `MOD-20 Scheduler`（APScheduler + 單一實例鎖防重複排程 + 市場時段排程任務與 WebSocket 推送閘道）。
- **Priority**：`P0`
- **Dependencies**：`TASK-028`, `TASK-029`
- **Allowed Files**：`backend/src/ims/application/health/**`, `backend/src/ims/application/scheduler/**`, `backend/src/ims/presentation/ws/**`, `backend/tests/integration/test_scheduler_health.py`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：單一實例排程器、健康檢查服務與 WebSocket Gateway
- **Acceptance Criteria**：防止雙重啟動排程；健康端點正確回報各元件狀態；WebSocket 支援行情與事件即時推送與節流。
- **Test Method**：Pytest 排程鎖、健康降級與 WebSocket 測試。
- **Requirement IDs**：`FR-004`, `FR-010`, `FR-013`, `NFR-005`, `NFR-016`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

---

### PHASE-07：通知系統

#### TASK-031 — Notification Rule Engine (MOD-18 Part 1)
- **Task ID**：`TASK-031`
- **Task Name**：智慧通知規則引擎實作
- **Objective**：依 `docs/notification-rules.md` 實作全部 20 類規則評估、門檻穿越（Edge Trigger）、冷卻時間、重新觸發、優先級、勿擾時間、去重鍵與過期行情阻擋邏輯。
- **Priority**：`P0`
- **Dependencies**：`TASK-005`, `TASK-030`
- **Allowed Files**：`backend/src/ims/application/notifications/rule_engine.py`, `backend/tests/unit/test_notification_rules.py`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：通知規則評估引擎
- **Acceptance Criteria**：20 類規則全部可測；冷卻內不重複觸發；過期行情嚴格阻擋一般股價通知。
- **Test Method**：Pytest 規則矩陣單元測試。
- **Requirement IDs**：`FR-008`, `NFR-016`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-032 — Persistent Queue, Free Quota Manager, Retry & Delivery Tracker (MOD-18 Part 2)
- **Task ID**：`TASK-032`
- **Task Name**：通知佇列、免費額度控管、重試與送達追蹤
- **Objective**：實作 `Persistent Notification Queue`、`Quota Manager`（可配置免費額度上限、耗盡硬停或切換已授權免費備援、NT$0 保護）、`Notification Router`（含隱私遮罩）、`Retry Manager` 與 `Delivery Tracker`。
- **Priority**：`P0`
- **Dependencies**：`TASK-031`
- **Allowed Files**：`backend/src/ims/application/notifications/**`, `backend/tests/integration/test_notification_pipeline.py`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：完整通知調度與免費額度管控管線
- **Acceptance Criteria**：模擬 LINE 配額歸零時強制阻擋並切換免費備援，絕不超額；隱私模式遮蔽帳戶、金額與股數；重啟後佇列續發。
- **Test Method**：Pytest 配額耗盡、備援切換、重試與隱私遮罩整合測試。
- **Requirement IDs**：`FR-008`, `FR-009`, `FR-010`, `NFR-005`, `NFR-012`, `NFR-013`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-033 — Six Notification Channel Adapters (Mock/Test Verification)
- **Task ID**：`TASK-033`
- **Task Name**：六種通知管道轉接器實作與測試驗證
- **Objective**：實作 `WebPushAdapter`、`LineMessagingAdapter`、`TelegramAdapter`、`EmailAdapter`、`WindowsToastAdapter`、`WebNotificationAdapter`，全數使用 Mock HTTP / 測試介面驗證契約，嚴禁發送真實外部通知。
- **Priority**：`P0`
- **Dependencies**：`TASK-032`
- **Allowed Files**：`backend/src/ims/adapters/notifications/**`, `backend/tests/unit/test_notification_adapters.py`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：6 個標準化通知 Adapter 與 Mock 驗證測試
- **Acceptance Criteria**：6 管道皆實作 `NotificationAdapter` 並正確回報 `SENT`/`DELIVERED_CONFIRMED`/`FAILED`；未執行任何真實外送。
- **Test Method**：Pytest Mock HTTP / SMTP 契約測試。
- **Requirement IDs**：`FR-009`, `NFR-001`, `NFR-012`
- **Authorization Scope**：`AUTO_AUTHORIZED`（禁止未授權發送真實通知）
- **Status**：`COMPLETED`

#### TASK-034 — Windows User-Session Desktop Notification Agent
- **Task ID**：`TASK-034`
- **Task Name**：Windows 使用者工作階段桌面通知代理
- **Objective**：實作輕量 `desktop_agent`（透過 `127.0.0.1` 認證連線接收 IMS Core 桌面通知事件並呼叫 Windows Toast 介面，附 Mock 測試模式以相容無桌面 Session 測試環境）。
- **Priority**：`P1`
- **Dependencies**：`TASK-033`
- **Allowed Files**：`desktop_agent/**`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：`desktop_agent` 輕量代理程式與本機測試
- **Acceptance Criteria**：正確處理斷線重連、認證與訊息解析，解決 Windows Service Session 0 隔離限制。
- **Test Method**：Pytest 本機模擬端點連線與 Toast 呼叫單元測試。
- **Requirement IDs**：`FR-009`, `NFR-005`, `NFR-010`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

---

### PHASE-08：前端及 Dashboard

#### TASK-035 — Frontend Core, Auth UI, Theme & TW/US Color Conventions
- **Task ID**：`TASK-035`
- **Task Name**：前端基礎架構、認證、深淺主題與台美股漲跌色
- **Objective**：依 `docs/api-spec.md` 建立後端主要 REST Routers（全金融數值字串序列化、零交易端點、`IMS_ENV=mock` 專屬 `/api/v1/mock/simulate/*` 與 `X-CSRF-Token` 基礎契約）及前端 React+TS+Vite 路由、登入頁、API/WebSocket Client、繁體中文語系、深淺色模式切換、台股紅漲綠跌／美股綠漲紅跌共用元件與 Mock 環境警示橫幅。
- **Priority**：`P0`
- **Dependencies**：`TASK-006`, `TASK-033`
- **Allowed Files**：`backend/src/ims/presentation/api/**`, `frontend/src/app/**`, `frontend/src/services/**`, `frontend/src/components/**`, `frontend/tests/unit/**`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：符合 `docs/api-spec.md` 之 REST 路由、前端核心框架與共用 UI 元件
- **Acceptance Criteria**：全部 API 金融數值為字串且零下單端點；深淺模式與台美股漲跌配色切換正確；Mock 模式固定顯示不可隱藏之模擬警示標記。
- **Test Method**：Vitest 元件測試與 `npm run build` 驗證。
- **Requirement IDs**：`FR-010`, `FR-013`, `NFR-009`, `NFR-014`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-036 — Dashboard Overview Page & Real-time WebSocket Updates
- **Task ID**：`TASK-036`
- **Task Name**：Dashboard 首頁與即時更新串接
- **Objective**：實作首頁 Dashboard 全部 19 項資訊區塊（成本／市值／各類損益／台美股資產／股息／持股明細／最新成交／未成交委託／最新通知／圖表摘要／行情更新時間／API 連線狀態／通知剩餘免費額度）並串接 WebSocket 即時更新。
- **Priority**：`P0`
- **Dependencies**：`TASK-035`
- **Allowed Files**：`frontend/src/features/dashboard/**`, `frontend/tests/unit/dashboard.test.tsx`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：Dashboard 總覽介面
- **Acceptance Criteria**：全部 19 項區塊正確呈現，缺值呈現 `UNKNOWN` 或空狀態不造假；行情過期與延遲標籤醒目顯示。
- **Test Method**：Vitest 元件與 Mock WS 狀態測試。
- **Requirement IDs**：`FR-010`, `FR-004`, `NFR-014`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-037 — Portfolio, Orders/Executions, ECharts Historical Cost & Analytics Pages
- **Task ID**：`TASK-037`
- **Task Name**：持股、委託成交、歷史成本比較圖與績效股息頁
- **Objective**：實作持股明細（並排呈現加權平均／FIFO／券商成本與庫存核對）、委託與成交監控頁、Apache ECharts 歷史股價與買進成本比較圖（含買賣標記與日／週／月／季／年及自訂區間）、股息管理與績效分析頁面。
- **Priority**：`P0`（持股／委託成交）/ `P1`（歷史成本圖／股息）/ `P2`（進階績效）
- **Dependencies**：`TASK-036`
- **Allowed Files**：`frontend/src/features/portfolio/**`, `frontend/src/features/orders/**`, `frontend/src/features/historical-cost/**`, `frontend/src/features/dividends/**`, `frontend/src/features/performance/**`, `frontend/tests/unit/**`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：完整投資監控與圖表分析前端頁面
- **Acceptance Criteria**：無任何下單按鈕；ECharts 正確渲染買賣標記與區間切換；券商成本與 IMS 成本清楚分欄。
- **Test Method**：Vitest 單元測試與建置驗證。
- **Requirement IDs**：`FR-002`, `FR-003`, `FR-005`, `FR-006`, `FR-007`, `FR-011`, `FR-012`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-038 — Notification Rules, Web Notification Center, Settings & Import/Export UI
- **Task ID**：`TASK-038`
- **Task Name**：通知規則、通知中心、系統管理與匯入匯出介面
- **Objective**：實作 20 類通知規則編輯頁、免費額度監控與管道設定頁（機密不回顯明文）、網站通知中心、系統健康檢查、Audit Log 檢視、備份還原介面與手動／CSV／Excel 匯入匯出介面。
- **Priority**：`P0`
- **Dependencies**：`TASK-036`
- **Allowed Files**：`frontend/src/features/notifications/**`, `frontend/src/features/settings/**`, `frontend/src/features/imports/**`, `frontend/tests/unit/**`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：通知與系統管理前端介面
- **Acceptance Criteria**：可設定所有規則參數與 LINE 免費額度上限；憑證儲存後不回顯明文；支援手動／CSV 匯入操作。
- **Test Method**：Vitest 表單驗證與互動測試。
- **Requirement IDs**：`FR-008`, `FR-009`, `FR-013`, `NFR-001`, `NFR-012`, `NFR-013`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-039 — RWD & PWA Implementation
- **Task ID**：`TASK-039`
- **Task Name**：RWD 響應式介面與 PWA 實作
- **Objective**：完善桌面與行動裝置（iOS/Android）RWD 版面、PWA `manifest.webmanifest`、Service Worker、快取策略與 Web Push 前端訂閱／權限狀態引導（含 iOS 加入主畫面提示）。
- **Priority**：`P1`
- **Dependencies**：`TASK-037`, `TASK-038`
- **Allowed Files**：`frontend/public/**`, `frontend/src/sw/**`, `frontend/vite.config.ts`, `frontend/src/**`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：可安裝 PWA 與多裝置 RWD 前端建置產物
- **Acceptance Criteria**：`npm run build` 產生有效 PWA Manifest 與 Service Worker；行動與桌面視窗版面無破版。
- **Test Method**：建置產物檢查與 RWD 視窗快照驗證。
- **Requirement IDs**：`FR-009`, `FR-010`, `NFR-009`, `NFR-010`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

---

### PHASE-09：安全性及可靠性

#### TASK-040 — Local Auth, Session Management & Windows Credential Manager (MOD-04)
- **Task ID**：`TASK-040`
- **Task Name**：本地認證、Session 與機密管理實作
- **Objective**：依 `docs/security.md` 實作 `MOD-04 Authentication`（Argon2id/bcrypt、失敗鎖定、HttpOnly/SameSite Session Cookie、輪換與登出撤銷）及 `Windows Credential Manager`（`keyring`/DPAPI）封裝與安全測試替身。
- **Priority**：`P0`
- **Dependencies**：`TASK-007`, `TASK-035`
- **Allowed Files**：`backend/src/ims/application/auth/**`, `backend/src/ims/infrastructure/security/**`, `backend/tests/unit/test_auth_security.py`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：認證、Session 與安全機密存取模組
- **Acceptance Criteria**：未認證請求受保護 API 回傳 401；連續失敗觸發鎖定；資料庫與設定檔零明文機密。
- **Test Method**：Pytest 安全與認證整合測試。
- **Requirement IDs**：`FR-001`, `FR-013`, `NFR-001`, `NFR-013`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-041 — Audit Log Integration (MOD-03) & Static Security Verification
- **Task ID**：`TASK-041`
- **Task Name**：Audit Log 全系統串接與安全底線查核
- **Objective**：實作 `MOD-03 Audit Log` 追加寫入與查詢端點，串接全部關鍵模組操作事件，並依 `docs/security.md` 建立自動化靜態與執行期安全守衛測試（完整覆蓋 `SEC-CHK-01` 至 `SEC-CHK-06`）。
- **Priority**：`P0`
- **Dependencies**：`TASK-040`
- **Allowed Files**：`backend/src/ims/application/audit/**`, `backend/tests/unit/test_audit_and_security_guard.py`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：Audit Log 服務與 `SEC-CHK-01`–`SEC-CHK-06` 自動化安全守衛測試
- **Acceptance Criteria**：設定異動、登入、匯入、配額耗盡皆有遮罩後稽核紀錄；`SEC-CHK-01`–`SEC-CHK-06` 全數通過。
- **Test Method**：Pytest 稽核與靜態守衛測試。
- **Requirement IDs**：`FR-013`, `NFR-001`, `NFR-008`, `NFR-013`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-042 — SQLite WAL Backup & Restore (MOD-21)
- **Task ID**：`TASK-042`
- **Task Name**：SQLite WAL 線上備份與安全還原
- **Objective**：實作 `MOD-21 Backup and Restore`（SQLite Online Backup API、SHA-256 校驗、排除機密、還原前自動 `PRE_RESTORE_SAFETY` 快照與版本檢查）。
- **Priority**：`P1`
- **Dependencies**：`TASK-041`
- **Allowed Files**：`backend/src/ims/application/backup/**`, `backend/tests/integration/test_backup_restore.py`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：線上備份與安全還原模組
- **Acceptance Criteria**：於模擬寫入過程中執行備份並還原至乾淨目錄，全部資料 100% 一致且備份檔不含機密。
- **Test Method**：Pytest 備份、篡改校驗失敗與乾淨環境還原整合測試。
- **Requirement IDs**：`FR-013`, `NFR-001`, `NFR-003`, `NFR-011`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

---

### PHASE-10：整合測試及驗收

#### TASK-043 — Backend Comprehensive Unit Test Suite
- **Task ID**：`TASK-043`
- **Task Name**：後端核心單元測試補齊與驗證
- **Objective**：依 `docs/test-plan.md` 補齊並執行全套後端單元測試（覆蓋全部金融公式、零股碎股、FIFO/加權平均、`UNKNOWN` 傳播、20 類通知規則、去重、配額與時區 DST）。
- **Priority**：`P0`
- **Dependencies**：`TASK-008`, `TASK-042`
- **Allowed Files**：`backend/tests/unit/**`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：完整通過之 Pytest 單元測試套件與實測報告紀錄
- **Acceptance Criteria**：全部單元測試實測 `PASS` 且無跳過關鍵金融計算用例。
- **Test Method**：實際執行 `pytest backend/tests/unit`。
- **Requirement IDs**：`CALC-001`, `NFR-002`, `NFR-015`, `NFR-016`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-044 — End-to-End Backend Event & Recovery Integration Tests
- **Task ID**：`TASK-044`
- **Task Name**：端對端事件流與斷線重啟恢復整合測試
- **Objective**：驗證完整成交監控流（Flow A）、行情監控流（Flow B）、通知配額備援流（Flow C）、重啟 Outbox 恢復（Flow D）、斷線游標補回（Flow E）、Mock/Prod 隔離（Flow F）與庫存核對（Flow G）。
- **Priority**：`P0`
- **Dependencies**：`TASK-043`
- **Allowed Files**：`backend/tests/integration/**`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：完整整合測試套件與實測紀錄
- **Acceptance Criteria**：AC-03 至 AC-14 相關後端整合驗證全數實測 `PASS`。
- **Test Method**：實際執行 `pytest backend/tests/integration`。
- **Requirement IDs**：`FR-001`–`FR-013`, `NFR-003`, `NFR-005`, `NFR-012`, `NFR-014`, `NFR-015`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-045 — Frontend Unit (Vitest) & E2E (Playwright) Tests
- **Task ID**：`TASK-045`
- **Task Name**：前端單元測試與 E2E 自動化測試
- **Objective**：執行全套前端 Vitest 單元測試與 Playwright E2E 測試（登入、Mock 橫幅、Dashboard 19 項區塊、深淺主題、台美股漲跌配色、歷史成本比較圖、通知規則與匯入流程）。
- **Priority**：`P0`
- **Dependencies**：`TASK-039`, `TASK-044`
- **Allowed Files**：`frontend/tests/**`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：通過實測之 Vitest 與 Playwright 測試套件
- **Acceptance Criteria**：全部前端單元與 E2E 測試實測 `PASS`，確認介面無任何下單操作入口。
- **Test Method**：實際執行 Vitest 與 Playwright 測試。
- **Requirement IDs**：`FR-006`, `FR-008`, `FR-010`, `FR-013`, `NFR-009`, `NFR-010`, `NFR-014`, `NFR-015`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-046 — Local Performance Benchmark Tests
- **Task ID**：`TASK-046`
- **Task Name**：本機內部效能基準測試
- **Objective**：於本機 Mock 環境實測內部處理效能，驗證 AC-01（成交事件 <= 3 秒內完成內部處理與通知排程）與 AC-02（有效行情 <= 1 秒內完成持股損益更新）及長時間記憶體穩定性。
- **Priority**：`P0`
- **Dependencies**：`TASK-044`
- **Allowed Files**：`backend/tests/performance/**`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：效能基準測試腳本與實測數據報告
- **Acceptance Criteria**：實測結果達標（明確標註為本機內部實測，不代表外部 API 保證）。
- **Test Method**：實際執行 Pytest Benchmark 並記錄 p50/p95/p99 耗時。
- **Requirement IDs**：`NFR-004`, `NFR-015`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

---

### PHASE-11：Windows 部署

#### TASK-047 — Windows Background Service Scripts & Deployment Guide
- **Task ID**：`TASK-047`
- **Task Name**：Windows 背景服務封裝腳本與部署文件
- **Objective**：撰寫免費 WinSW/NSSM Windows Service 設定範本、啟動／備份腳本、User-Session 桌面通知代理啟動腳本與區網／安全遠端存取（Tailscale / Cloudflare Tunnel）部署指南。**注意：僅產出腳本與文件，未經人工授權不得實際安裝 Windows Service、修改防火牆或公開網路。**
- **Priority**：`P0`
- **Dependencies**：`TASK-045`, `TASK-046`
- **Allowed Files**：`scripts/**`, `docs/deployment-windows.md`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：Windows 部署腳本範本與 `docs/deployment-windows.md`
- **Acceptance Criteria**：清楚說明開機自啟、登出運作、休眠限制、Session 0 代理與零公網直接暴露安全步驟。
- **Test Method**：腳本語法檢查（PowerShell / XML 驗證）；實際安裝系統服務標記待人工授權。
- **Requirement IDs**：`FR-013`, `NFR-001`, `NFR-005`, `NFR-010`, `NFR-012`
- **Authorization Scope**：`HUMAN_APPROVAL_REQUIRED`（產出腳本可自動完成；實際註冊服務／修改防火牆須停止請使用者授權）
- **Status**：`COMPLETED`

#### TASK-048 — User Manual & Operations Guide
- **Task ID**：`TASK-048`
- **Task Name**：使用者操作手冊與維運文件
- **Objective**：撰寫繁體中文使用者操作手冊（首次初始化、Mock 模式體驗、CSV/Excel/手動匯入、通知規則與免費額度設定、隱私模式、PWA 安裝、備份還原與常見排錯）。
- **Priority**：`P1`
- **Dependencies**：`TASK-047`
- **Allowed Files**：`docs/user-guide.md`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：`docs/user-guide.md`
- **Acceptance Criteria**：涵蓋全部主要功能操作步驟、免費額度注意事項與休眠限制說明。
- **Test Method**：文件內容與實際介面流程對照檢查。
- **Requirement IDs**：`FR-001`–`FR-013`, `NFR-009`, `NFR-011`, `NFR-012`
- **Authorization Scope**：`AUTO_AUTHORIZED`
- **Status**：`COMPLETED`

#### TASK-049 — Final Mock-Environment Acceptance Report
- **Task ID**：`TASK-049`
- **Task Name**：Mock 環境最終驗收報告
- **Objective**：彙整 AC-01 至 AC-14 全部實測證據、安全性檢核、需求覆蓋率與剩餘外部阻礙，產出 Mock 階段最終驗收報告，並停止等待使用者檢閱與決定是否進入 `PHASE-12`。
- **Priority**：`P0`
- **Dependencies**：`TASK-048`
- **Allowed Files**：`docs/acceptance-report.md`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：`docs/acceptance-report.md`
- **Acceptance Criteria**：AC-01–AC-14 皆附可驗證之實測紀錄（無虛構數據）；明確列出 `PHASE-12` 進入條件。
- **Test Method**：全量回歸測試與報告對照檢查。
- **Requirement IDs**：`FR-001`–`FR-013`, `CALC-001`, `NFR-001`–`NFR-016`
- **Authorization Scope**：`AUTO_AUTHORIZED`（完成後遇 `PHASE-12` 人工閘門立即停止）
- **Status**：`COMPLETED`

---

### PHASE-12：真實券商 API 整合（HUMAN APPROVAL REQUIRED / LOCKED）

#### TASK-050 — Real Broker API Feasibility Verification (Taishin)
- **Task ID**：`TASK-050`
- **Task Name**：真實券商 API 可行性確認（台新證券）
- **Objective**：依據台新證券營業員正式回覆與官方文件，確認 Core / Nova / 美股複委託 API 之申請資格、費用（是否 NT$0）、行情費用、憑證相容性、**唯讀權限**、PhoneEZ 成交同步及 Rate/WS Limit；若無唯讀權限標記為 Security Blocker。
- **Priority**：`P1`
- **Dependencies**：`TASK-049`（及台新營業員回覆與使用者解鎖）
- **Allowed Files**：`docs/broker-feasibility.md`, `AGENTS.md`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：`docs/broker-feasibility.md`（基於官方文件與營業員回覆）
- **Acceptance Criteria**：所有 `UNKNOWN` 項目更新為實證狀態；確認符合唯讀與 NT$0 原則或由使用者書面裁決替代方案。
- **Test Method**：官方文件與營業員回覆核對。
- **Requirement IDs**：`FR-001`, `FR-002`, `FR-003`, `FR-004`, `FR-005`, `NFR-001`, `NFR-012`
- **Authorization Scope**：`LOCKED_REAL_BROKER_API`（`HUMAN_APPROVAL_REQUIRED`）
- **Status**：`BLOCKED`

#### TASK-051 — Read-Only Real Broker Adapter & Optional Windows Broker Bridge
- **Task ID**：`TASK-051`
- **Task Name**：真實券商唯讀 Adapter 與選配 Windows Broker Bridge 實作
- **Objective**：在 `TASK-050` 確認可行且取得使用者明確授權後，實作台新唯讀 Adapter（及若需 DLL 則實作選配 `broker_bridge`），嚴禁任何交易下單實作。
- **Priority**：`P1`
- **Dependencies**：`TASK-050`
- **Allowed Files**：`backend/src/ims/adapters/brokers/taishin/**`, `broker_bridge/**`, `backend/tests/integration/test_taishin_readonly.py`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：唯讀台新券商 Adapter（及選配 Bridge）
- **Acceptance Criteria**：通過唯讀驗證測試、憑證透過 Windows Credential Manager 讀取、零交易呼叫。
- **Test Method**：受控唯讀整合測試（需使用者授權帳號與憑證）。
- **Requirement IDs**：`FR-001`, `FR-002`, `FR-003`, `FR-005`, `NFR-001`, `NFR-005`
- **Authorization Scope**：`LOCKED_REAL_BROKER_API`（`HUMAN_APPROVAL_REQUIRED`）
- **Status**：`BLOCKED`

#### TASK-052 — Live Free Market Data & External Notification Channel Activation
- **Task ID**：`TASK-052`
- **Task Name**：合法免費即時／公開行情與外部通知正式管道啟用驗證
- **Objective**：經使用者授權並完成免費帳號設定與官方配額查核後，啟用並驗證合法免費行情來源（TWSE / Alpaca Basic / 台新行情）及正式外部通知管道（PWA Web Push / LINE / Telegram / Email）。
- **Priority**：`P1`
- **Dependencies**：`TASK-049`（及使用者提供外部服務帳號／金鑰與發送授權）
- **Allowed Files**：`backend/src/ims/adapters/market_data/**`, `docs/live-activation-report.md`, `docs/progress.md`, `docs/tasks.md`
- **Deliverables**：正式免費行情與外部通知啟用驗收紀錄
- **Acceptance Criteria**：行情來源／延遲／部分交易所標示正確；LINE 免費上限依官方文件設定並通過配額保護檢查；外部通知測試僅於使用者授權後送出。
- **Test Method**：使用者監看下之受控連線與單筆測試通知驗證。
- **Requirement IDs**：`FR-004`, `FR-009`, `NFR-001`, `NFR-012`, `NFR-014`
- **Authorization Scope**：`HUMAN_APPROVAL_REQUIRED`
- **Status**：`BLOCKED`

---

## 4. 任務依賴 DAG 與規格覆蓋驗證摘要（TASK-009 核對結果）

- **任務總數**：54 項（`TASK-000`–`TASK-052` + `TASK-AUTO-001`），完整對應 12 個開發階段。
- **DAG 無循環驗證**：所有任務依賴皆嚴格指向已完成或較小編號之前置任務，零循環依賴。
- **規格對齊驗證**：
  - `docs/requirements.md`：30 / 30 需求（`FR-001`–`FR-013`, `CALC-001`, `NFR-001`–`NFR-016`）100% 覆蓋。
  - `docs/calculation-rules.md`：全部公式與黃金測試向量對應 `TASK-021`, `TASK-022`, `TASK-025`, `TASK-043`。
  - `docs/notification-rules.md`：20 類規則、6 管道、免費配額硬停與隱私遮罩對應 `TASK-031`–`TASK-034`, `TASK-044`。
  - `docs/api-spec.md`：REST / WebSocket 契約、字串精確數值與零交易端點對應 `TASK-013`, `TASK-030`, `TASK-035`–`TASK-038`。
  - `docs/security.md`：`SEC-CHK-01`–`SEC-CHK-06` 對應 `TASK-013`, `TASK-040`–`TASK-042`。
  - `docs/test-plan.md`：`AC-01`–`AC-14` 與全部 `TC-*` 套件對應 `TASK-043`–`TASK-046`。
- **安全與預算鎖定**：`REAL_BROKER_API = LOCKED`（`PHASE-12` 標記 `BLOCKED`）、`AUTO_TRADING = OFF`、`SUBSCRIPTION_BUDGET_TWD = 0`。
