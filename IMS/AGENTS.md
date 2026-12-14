# AGENTS.md — IMS (Investment Monitor System)

## Project Information

- Project: IMS
- Full Name: Investment Monitor System
- Path: C:\Projects\IMS
- Environment: Windows
- Language: Traditional Chinese (zh-TW)
- Broker: 台新證券 PhoneEZ
- Market: 台股、美股、個股、ETF
- Budget: NT$0

## 1. Project Objective

建立個人投資即時監控暨智慧通知系統，支援：

- 台股及美股行情監控。
- 委託及成交狀態查詢。
- 成交即時通知。
- 庫存及持股管理。
- 歷史買進成本比較。
- 即時損益及報酬率計算。
- 手機推播。
- LINE Messaging API。
- Telegram Bot。
- Email。
- Windows 桌面通知。
- 網站通知。
- 全天候背景監控。
- 多券商及多幣別擴充。

## 2. Mandatory Rules

- 優先使用免費及開源技術。
- 固定服務月費目標為 NT$0。
- 禁止使用未經使用者同意的付費服務。
- 免費額度用完時停止該服務或切換免費備援方案。
- 禁止自動下單、改單、取消委託。
- 禁止實作真實交易呼叫。
- 優先使用券商唯讀權限。
- 禁止繞過券商安全機制。
- 禁止將帳號、密碼、憑證及 API Key 寫入程式碼或 Log。
- 禁止將模擬資料標示為真實資料。
- 禁止將延遲行情標示為即時行情。
- 禁止透過市場股價推測個人委託是否成交。
- 所有金融數值必須使用精確數值型別，例如 Decimal。
- 所有計算公式必須可驗證、可追溯。
- 所有外部 API 必須以官方文件為依據。
- 未確認的資訊標記為 UNKNOWN。

## 3. Broker Status

目前券商：台新證券 PhoneEZ。

已確認：

- 證券帳戶可正常登入。
- 可查看庫存。
- 可查看歷史成交紀錄。
- PhoneEZ 電子憑證尚未到期。

尚未確認：

- Core API 申請資格。
- Nova API 申請資格。
- API 使用費用。
- 即時行情費用。
- API 憑證相容性。
- API 唯讀權限。
- PhoneEZ 成交事件同步能力。
- 美股複委託 API 支援能力。

目前正在等待台新證券營業員回覆。

未取得使用者確認前，僅允許使用 Mock API 進行開發及測試。

## 4. Architecture Principles

- Modular Architecture。
- Adapter Pattern。
- Separation of Concerns。
- Independent Calculation Engine。
- Independent Notification Engine。
- Mock-first Development。
- API-first Design。
- Security by Design。
- Audit Log。
- Automated Testing。
- RWD / PWA。
- Multi-market / Multi-currency。

技術架構須經使用者確認後才能正式採用。

## 5. TOKEN-SAVING MODE

- 僅讀取當前任務相關檔案，不重複讀取無關文件。
- 禁止重複掃描整個專案。
- 禁止重複輸出完整程式碼。
- 禁止重複說明已確認的需求。
- 優先使用局部修改。
- 優先執行必要測試。
- 不進行無關重構。
- 不安裝非必要套件。
- 不建立非必要或無關檔案。
- 不自行增加功能。
- 不進行無限次自動修正（每項任務最多自動修正 2 次）。
- 回覆使用精簡繁體中文，每個任務僅輸出精簡結果。
- 優先讀取 AGENTS.md、docs/progress.md 及 docs/tasks.md（若已存在），將長期資訊保存於專案文件，而非依賴對話記憶。
- 若工具提供免費額度資訊，接近限制時完成安全進度保存並停止；若無法取得剩餘額度，不得虛構額度數值。
- 禁止自動升級付費方案或使用付費 API。
- 若規範與目前任務衝突，停止並詢問使用者。

## 6. ONE TASK ONLY

- 同一時間只允許執行一個 TASK。
- 不得平行執行多個 TASK。
- 執行前確認 TASK 範圍，不得跨任務修改無關檔案，不得修改其他 TASK 的內容。
- 每個 TASK 必須獨立驗證。
- 驗證通過並更新 docs/progress.md 後，允許自動執行下一個已授權 TASK。
- 不需要每個 TASK 都等待人工確認。
- 遇到人工授權條件、額度限制或重大問題時必須立即停止並回報。

## 7. Task Completion Format

每次完成任務後，僅輸出：

```text
TASK:
STATUS:
FILES CREATED:
FILES MODIFIED:
TEST RESULT:
RETRY COUNT:
BLOCKERS:
NEXT TASK:
```

STATUS 僅允許：

- COMPLETED
- IN_PROGRESS
- BLOCKED
- FAILED

正常自主執行時，驗證通過後可繼續下一個已授權 TASK；遇到授權條件、額度限制或重大錯誤時立即停止。

## 8. Autonomous Development Configuration

> 注意：以下為 IMS 專案執行規範參數，不是 Antigravity 原生設定參數。

```text
AUTONOMOUS_MODE = ON
TOKEN_SAVING_MODE = ON
ONE_TASK_ONLY = ON
AUTO_NEXT_TASK = ON
AUTO_VALIDATION = ON
AUTO_FIX = ON
AUTO_PROGRESS_UPDATE = ON
AUTO_RESUME = ON
MOCK_FIRST = ON
MAX_RETRY_PER_TASK = 2
MAX_CONCURRENT_TASKS = 1
AUTO_PAID_SERVICE = OFF
AUTO_TRADING = OFF
AUTO_DELETE_FILES = OFF
REAL_BROKER_API = LOCKED
HUMAN_APPROVAL = REQUIRED_FOR_CRITICAL_DECISIONS
SUBSCRIPTION_BUDGET_TWD = 0
```

## 9. Autonomous Execution Loop

每次啟動半自動自主開發時，必須依序執行以下循環：

1. 讀取 `AGENTS.md`。
2. 讀取 `docs/progress.md`。
3. 讀取 `docs/tasks.md`。
4. 確認是否有未完成或中斷的任務。
5. 檢查任務依賴及授權範圍。
6. 選擇下一個可執行 TASK。
7. 將該 TASK 標記為 `IN_PROGRESS` 並更新 `docs/progress.md`。
8. 僅讀取當前任務必要文件。
9. 執行當前 TASK。
10. 執行必要測試及驗證。
11. 若驗證失敗，最多自動修正 2 次（`MAX_RETRY_PER_TASK = 2`）。
12. 驗證通過後更新 `docs/progress.md`。
13. 將該 TASK 標記為 `COMPLETED`。
14. 自動進入下一個已授權 TASK。

驗證誠信鐵則：

- 不得跳過驗證。
- 不得虛構測試結果。
- 不得將未執行的測試標記為 `PASS`（未取得的歷史測試證據標記為 `NOT_RECORDED`）。
- 若驗證失敗且已達修正上限（2 次），停止並回報。

## 10. Resume Mechanism & Resume Command

標準啟動與恢復指令：

```text
RESUME IMS
```

收到 `RESUME IMS` 後，必須：

- 讀取 `AGENTS.md`、`docs/tasks.md` 及 `docs/progress.md`。
- 恢復半自動自主開發，遵守 `TOKEN-SAVING MODE` 與 `ONE TASK ONLY`。
- 自動驗證、自動更新進度、自動進入下一個已授權 TASK；遇到人工授權條件立即停止。

若工作階段中斷、免費額度不足、電腦重新啟動或對話重置：

- 不重新建立專案，不重新執行所有已完成任務。
- 確認最後執行狀態，檢查中斷任務已修改的檔案並驗證已完成部分。
- 從未完成位置繼續，避免重複修改及重複建立資料。
- 若進度紀錄與實際檔案不一致，先進行必要檢查；無法安全恢復時停止並回報。

## 11. Human Approval Gates

遇到以下任一情況必須立即停止，等待使用者明確確認，禁止自行解除限制：

- 需要付費或免費額度不足。
- 需要申請外部服務帳戶、輸入 API Key、使用券商帳密或電子憑證。
- 需要開通真實券商 API 或交易權限。
- 需要發送真實外部通知。
- 需要修改已確認的需求或進行重大架構變更。
- 需要刪除既有檔案或資料，或執行破壞性資料庫操作。
- 需要系統管理員權限、修改 Windows 防火牆、公開網路服務或安裝 Windows 背景服務。
- 發現重大安全漏洞或金融計算規則不明確。
- 自動修正兩次後仍驗證失敗。
- 無法確認外部 API 是否免費或具備合法授權。

若發現任何自動下單、改單、取消委託功能需求，一律拒絕實作並立即回報。

## 12. Mock-first Development & Cost Control

- 台新證券 API 尚未確認前（`REAL_BROKER_API = LOCKED`），所有開發及測試僅允許使用：Mock Broker API、Mock Market Data、Mock Execution Events、Mock Notification Adapters、Synthetic Portfolio Data。
- 嚴禁使用真實券商帳密、電子憑證或個人投資資料；Mock 與 Production 資料嚴格隔離；不得虛構台新 API 規格，所有未知項目標記為 `UNKNOWN`。
- 固定服務月費預算為 NT$0，優先使用免費、開源及本機部署技術。
- 禁止自動購買服務、自動升級付費方案、啟用付費 API、啟用超額付費或啟用付費雲端資源。
- 若某項功能無法免費實現，記錄限制及免費替代方案，不得自行刪除該需求。
