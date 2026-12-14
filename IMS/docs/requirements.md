# IMS 專案需求規格文件（Requirements Specification）

## 文件資訊

- **專案名稱**：IMS（Investment Monitor System，個人投資即時監控暨智慧通知系統）
- **文件版本**：v1.0（TASK-001 初版）
- **語言**：繁體中文（zh-TW）
- **目標環境**：Windows（本機/背景服務）與跨平台存取（Windows、macOS、iOS、Android）
- **主要券商**：台新證券 PhoneEZ
- **涵蓋市場**：台股、美股、個股、ETF
- **固定服務月費目標**：NT$0
- **參考規範**：`AGENTS.md`

---

## 1. 專案目標（Project Objective）

建立個人股票與 ETF 即時投資監控暨智慧通知系統（IMS），達成以下核心目標：

1. 即時掌握股票及 ETF 何時成交。
2. 清楚掌握每筆成交價格及成交數量。
3. 掌握目前股價與歷史買進成本的差異。
4. 自動計算持股損益及報酬率。
5. 達到使用者自訂條件時主動發送通知。
6. 減少頻繁開啟券商 APP 查詢的需求。
7. 支援全天候背景監控運作。
8. 固定服務月費以 NT$0 為目標。

---

## 2. 專案限制與強制規範（Project Constraints）

以下限制為系統設計、開發與驗證的強制底線：

1. **語言**：系統介面與文件使用繁體中文（zh-TW）。
2. **跨平台支援**：支援 Windows、macOS、iOS、Android。
3. **市場與標的**：支援台股、美股、個股及 ETF。
4. **幣別支援**：支援 TWD、USD 及多幣別擴充能力。
5. **免費與開源優先**：優先採用免費、開源技術及官方 API。
6. **零未授權付費**：禁止使用未經使用者同意的付費服務；免費額度用完時停止該服務或切換免費備援方案。
7. **禁止交易操作**：禁止自動下單、改單、取消委託；禁止實作任何真實交易呼叫。
8. **合規與安全**：禁止繞過券商安全機制；優先使用券商唯讀權限 API；帳號、密碼、憑證及 API Key 禁止寫入程式碼或 Log。
9. **Mock-first 限制**：未取得券商 API 正式確認與使用者同意前，僅允許使用 Mock 資料進行開發與測試。
10. **資料透明度**：
    - 不得將延遲行情標示為即時行情。
    - 不得將模擬資料標示為真實資料。
    - 不得透過市場股價推測個人委託是否成交。
    - 不得將部分交易所行情視為全市場即時行情。
11. **未確認資訊標記**：所有尚未確認的外部規格與能力一律標記為 `UNKNOWN`，不得假設已支援。

---

## 3. 券商與資料來源需求（Broker Requirements）

### 3.1 目前券商狀態（台新證券 PhoneEZ）

| 項目 | 目前狀態 | 驗證狀態 | 備註 |
| --- | --- | --- | --- |
| 證券帳戶登入 | 已確認可正常登入 | `CONFIRMED` | 使用者已驗證 |
| 庫存查詢（PhoneEZ） | 已確認可查看庫存 | `CONFIRMED` | 使用者已驗證 |
| 歷史成交紀錄查詢（PhoneEZ） | 已確認可查看 | `CONFIRMED` | 使用者已驗證 |
| PhoneEZ 電子憑證有效性 | 已確認尚未到期 | `CONFIRMED` | 使用者已驗證 |
| Taishin Core API 申請資格 | `UNKNOWN` | `REQUIRES_CONTACT` | 等待台新證券營業員回覆 |
| Taishin Nova API 申請資格 | `UNKNOWN` | `REQUIRES_CONTACT` | 等待台新證券營業員回覆 |
| API 使用費用 | `UNKNOWN` | `REQUIRES_CONTACT` | 等待台新證券營業員回覆 |
| 即時行情費用 | `UNKNOWN` | `REQUIRES_CONTACT` | 等待台新證券營業員回覆 |
| API 憑證相容性 | `UNKNOWN` | `REQUIRES_CONTACT` | 等待台新證券營業員回覆 |
| API 唯讀權限支援 | `UNKNOWN` | `REQUIRES_CONTACT` | 等待台新證券營業員回覆 |
| PhoneEZ 成交事件同步能力 | `UNKNOWN` | `REQUIRES_CONTACT` | 等待台新證券營業員回覆 |
| 美股複委託 API 支援能力 | `UNKNOWN` | `REQUIRES_CONTACT` | 等待台新證券營業員回覆 |

> 未取得使用者確認前，僅允許使用 Mock API 進行開發與測試。

### 3.2 規劃支援之券商與資料匯入來源

| 來源 ID | 資料來源類型 | 階段定位（初步） | 驗證狀態 | 說明 |
| --- | --- | --- | --- | --- |
| BRK-01 | Mock API | P0 | `CONFIRMED` | 開發與自動化測試用模擬來源，須與真實資料嚴格隔離 |
| BRK-02 | 手動輸入 | P0 | `CONFIRMED` | 支援使用者手動登錄成交、持股與成本資料 |
| BRK-03 | CSV 匯入 | P0 | `CONFIRMED` | 支援匯入券商或使用者整理之 CSV 成交／庫存檔 |
| BRK-04 | Excel 匯入 | P1 | `CONFIRMED` | 支援匯入 Excel（`.xlsx` 等）成交／庫存檔 |
| BRK-05 | 成交 Email 解析 | P1 | `REQUIRES_TEST` | 解析券商寄發之成交通知信件（需確認實際信件格式） |
| BRK-06 | Taishin Core API | P1 | `REQUIRES_CONTACT` | 能力、費用與權限目前為 `UNKNOWN`，待營業員回覆 |
| BRK-07 | Taishin Nova API | P1 | `REQUIRES_CONTACT` | 能力、費用與權限目前為 `UNKNOWN`，待營業員回覆 |
| BRK-08 | 台新美股複委託 API | P1 | `REQUIRES_CONTACT` | 是否支援目前為 `UNKNOWN`，待營業員回覆 |
| BRK-09 | 未來其他券商 Adapter | P2 | `CONFIRMED` | 透過 Adapter Pattern 預留多券商擴充介面 |

---

## 4. 需求分級與驗證狀態定義（Requirement Classification）

### 4.1 優先級定義（初步規劃）

> 本文件所列之需求優先級為初步規劃，未經使用者確認前，不得刪除任何需求。

- **P0（核心必要功能）**：建立系統 MVP、核心監控、精確損益計算、通知機制與安全基礎所必需。
- **P1（第二階段功能）**：強化歷史成本視覺化比較、股息與公司行動管理、跨平台體驗與維護備援能力。
- **P2（進階擴充功能）**：進階投資組合績效分析與多券商／多市場水平擴充能力。

### 4.2 驗證狀態定義（Verification Status）

- `CONFIRMED`：需求或條件已明確確認，可依規範設計與實作。
- `UNKNOWN`：關鍵資訊或外部支援能力尚未確認。
- `REQUIRES_ACCOUNT`：需透過實際帳號申請或開通後確認。
- `REQUIRES_CONTACT`：需等待券商營業員或官方窗口回覆確認。
- `REQUIRES_TEST`：需透過實際整合或樣本資料測試驗證。

---

## 5. 功能需求（Functional Requirements）

### FR-001 券商帳戶管理

- **Requirement ID**：`FR-001`
- **Requirement Name**：券商帳戶管理
- **Priority**：`P0`
- **Dependencies**：`NFR-001`, `NFR-013`, `NFR-014`
- **Verification Status**：`REQUIRES_CONTACT`（帳戶管理模型為 `CONFIRMED`；台新真實 API 連線規格為 `UNKNOWN`，待營業員回覆）
- **Description**：
  - 支援管理多個券商帳戶（包含未來其他券商 Adapter）。
  - 區分台股帳戶與美股複委託帳戶。
  - 顯示每個帳戶的即時連線狀態。
  - 記錄並顯示各帳戶最後同步時間。
  - 明確標示每筆帳戶與關聯資料的資料來源識別（例如 Mock、手動輸入、CSV、Excel、Email、特定券商 API）。
  - 帳戶憑證、金鑰與敏感設定須安全保存，禁止寫入程式碼或 Log。
- **Acceptance Criteria**：
  - 可新增、編輯、停用多個不同類型（台股／美股複委託／Mock）的券商帳戶。
  - 介面清楚顯示各帳戶連線狀態、最後同步時間與資料來源標籤。
  - Mock 帳戶與真實帳戶資料完全隔離，且不得將 Mock 帳戶標示為真實資料。
  - 資料庫檔案與 Log 中不得出現明文密碼、憑證或 API Key。

---

### FR-002 委託監控

- **Requirement ID**：`FR-002`
- **Requirement Name**：委託監控
- **Priority**：`P0`
- **Dependencies**：`FR-001`, `NFR-003`, `NFR-014`
- **Verification Status**：`REQUIRES_CONTACT`（資料模型與 Mock 流程為 `CONFIRMED`；台新 API 委託回報能力為 `UNKNOWN`）
- **Description**：
  - 記錄並顯示委託基本欄位：委託編號、委託時間、委託價格、委託數量。
  - 支援追蹤完整委託狀態：未成交、部分成交、全部成交、已取消、已拒絕、尚未確認。
  - 保存每筆委託的狀態變更歷史紀錄（委託狀態歷史）。
  - 僅限唯讀監控，嚴禁提供任何下單、改單、刪單功能或呼叫。
- **Acceptance Criteria**：
  - 所有委託狀態皆能依資料來源正確映射並顯示，無法確認狀態時標示為「尚未確認」。
  - 委託狀態發生轉移時，系統自動追加歷史紀錄並保留時間戳記。
  - 系統不得僅因市場行情觸及委託價就將委託狀態變更為成交。
  - 介面與 API 中不存在任何下單、改單或取消委託操作入口。

---

### FR-003 成交監控

- **Requirement ID**：`FR-003`
- **Requirement Name**：成交監控
- **Priority**：`P0`
- **Dependencies**：`FR-001`, `FR-002`, `NFR-002`, `NFR-003`, `NFR-004`
- **Verification Status**：`REQUIRES_CONTACT`（核心邏輯與 Mock 驗證為 `CONFIRMED`；PhoneEZ 下單後的成交同步能力為 `UNKNOWN`，待 API 驗證）
- **Description**：
  - 記錄並顯示完整成交資訊：成交編號、買進及賣出方向、成交時間、成交價格、成交數量、成交金額、手續費、交易稅、交易幣別、交割日期。
  - 支援同一委託之多筆部分成交合併顯示與累計統計。
  - 具備成交資料去重機制，避免重複寫入與重複通知。
  - 支援斷線重新連線後的成交資料補回機制（依官方 API 支援能力或匯入補登）。
  - 規劃支援於 PhoneEZ 下單後的成交事件同步（需待台新 API 驗證確認）。
- **Acceptance Criteria**：
  - 收到有效成交事件後，正常環境下 3 秒內完成內部處理、寫入及通知排程。
  - 重複傳入相同成交事件（依唯一鍵／成交編號判定）時，不重複增加庫存亦不重複發送通知。
  - 部分成交可正確累計已成交股數、金額與加權成交均價。
  - 模擬斷線後恢復同步時，缺漏期間之成交事件可正確補回且不產生重複紀錄。

---

### FR-004 市場行情監控

- **Requirement ID**：`FR-004`
- **Requirement Name**：市場行情監控
- **Priority**：`P0`
- **Dependencies**：`NFR-002`, `NFR-004`, `NFR-012`, `NFR-014`, `NFR-016`
- **Verification Status**：`REQUIRES_CONTACT`（台新 Nova/Core 行情資格與費用為 `UNKNOWN`；合法公開行情與 Alpaca Basic 須確認官方條款，標記 `REQUIRES_ACCOUNT` / `REQUIRES_TEST`）
- **Description**：
  - 支援台股及美股之個股與 ETF 行情監控。
  - 記錄與顯示行情欄位：最新成交價、開盤價、最高價、最低價、昨日收盤價、漲跌金額、漲跌百分比、成交量。
  - 記錄與顯示行情元資料：行情來源、最後更新時間、即時或延遲狀態（含延遲標示）、市場交易時段狀態（盤前、盤中、盤後、休市）。
  - 提供 API 斷線及行情過期警示。
  - 行情來源優先評估原則：
    - 台股：優先評估台新 Nova、Core 及合法公開行情。
    - 美股：優先評估 Alpaca Basic 或其他合法免費行情。
  - 嚴格限制：不得將延遲行情標示為即時行情；不得將部分交易所行情（例如單一交易所報價）視為全市場即時行情。
- **Acceptance Criteria**：
  - 每筆報價皆附帶行情來源、最後更新時間、即時／延遲標籤與市場時段狀態。
  - 超過設定門檻未更新之報價自動標示為「行情過期」，並觸發系統警示且不觸發一般股價通知。
  - 收到有效行情後，正常環境下 1 秒內完成相關持股損益更新。
  - 若使用部分交易所行情（如 Alpaca IEX），介面與資料模型須明確標註來源範圍，不得標示為全市場即時行情。

---

### FR-005 持股管理

- **Requirement ID**：`FR-005`
- **Requirement Name**：持股管理
- **Priority**：`P0`（基礎持股、批次、零股／碎股與對帳為 P0；股票分割／反向分割與移轉可於 P1 與 `FR-011` 同步深化）
- **Dependencies**：`FR-001`, `FR-003`, `FR-004`, `CALC-001`, `NFR-002`, `NFR-003`
- **Verification Status**：`REQUIRES_CONTACT`（內部帳務與批次管理為 `CONFIRMED`；券商庫存自動同步能力為 `UNKNOWN`）
- **Description**：
  - 追蹤各標的之持有股數、可用股數、原始買進成本、平均持有成本、剩餘持股成本。
  - 維護每批買進紀錄（Lot）與每批剩餘股數。
  - 支援券商庫存同步與 IMS 帳務庫存差異核對，標示差異項目。
  - 支援台股零股及美股碎股高精度股數。
  - 支援定期定額買進紀錄管理。
  - 支援股票分割、反向分割及股票移轉（匯撥／轉入／轉出）對持股與批次成本的調整。
- **Acceptance Criteria**：
  - 買進成交後自動新增對應批次（Lot）；賣出成交後依設定成本法正確扣減剩餘股數並更新持股。
  - 券商回報庫存與 IMS 計算庫存不一致時，系統明確列出差異標的、股數與成本差額，不強制覆蓋原始交易紀錄。
  - 零股與小數點碎股運算無浮點精度遺失。
  - 定期定額、股票分割／反向分割及股票移轉紀錄可完整追溯調整前後股數與成本。

---

### FR-006 歷史成本比較

- **Requirement ID**：`FR-006`
- **Requirement Name**：歷史成本比較
- **Priority**：`P1`
- **Dependencies**：`FR-003`, `FR-004`, `FR-005`, `CALC-001`
- **Verification Status**：`CONFIRMED`
- **Description**：
  - 針對每筆買進紀錄提供與當前市場價之完整比較資訊：買進日期、買進價格、買進股數、剩餘股數、目前股價、每股價差、價格變動百分比、未實現損益、持有期間。
  - 提供視覺化圖表：
    - 歷史成本比較圖。
    - 歷史股價與買進成本比較圖。
    - 圖表上標示買進及賣出時間標記。
  - 支援時間區間篩選：日、週、月、季、年及自訂日期區間。
- **Acceptance Criteria**：
  - 使用者可檢視任一標的之所有歷史買進批次，每筆皆準確呈現 9 項指定比較欄位。
  - 歷史股價與買進成本圖表可正確疊加買進／賣出時間點標記。
  - 切換日、週、月、季、年與自訂日期區間時，數據與圖表能正確對應區間更新。

---

### FR-007 損益計算

- **Requirement ID**：`FR-007`
- **Requirement Name**：損益計算
- **Priority**：`P0`（基礎平均成本、FIFO、市值、每股價差、已實現／未實現／今日／累計損益與費用為 P0；含股息總報酬率、匯率損益、雙幣別彙總、XIRR、TWR 隨 `FR-011` 與 `FR-012` 於 P1/P2 完善）
- **Dependencies**：`FR-003`, `FR-004`, `FR-005`, `CALC-001`, `FR-011`（含股息報酬率）, `NFR-002`
- **Verification Status**：`CONFIRMED`（詳細費用、股息、匯率與公司行動細則留待後續獨立任務確認）
- **Description**：
  - 計算並呈現：總投資成本、加權平均持有成本、FIFO 成本計算、目前持股市值、每股價差、已實現損益、未實現損益、今日損益、累計損益、投資報酬率。
  - 納入並區分手續費及交易稅、股息收入、含股息總報酬率。
  - 支援匯率損益以及 TWD 與 USD 雙幣別損益計算。
  - 支援進階報酬指標：XIRR（內部報酬率）與 TWR（時間加權報酬率）。
  - 強制分離規則：
    - 加權平均成本與 FIFO 必須分別獨立計算，嚴禁混用。
    - 券商回報成本與 IMS 計算成本必須分開顯示，不得互相覆蓋。
- **Acceptance Criteria**：
  - 同一標的同時可檢視「加權平均成本」與「FIFO」各自獨立的計算結果，且數值可透過單元測試反推驗證。
  - 介面與報表明確區分「券商成本」與「IMS 計算成本」欄位。
  - 當缺少成本、手續費、交易稅或匯率資料時，相關欄位標示為 `UNKNOWN`，不得以 0 冒充已確認數值。
  - 所有損益計算皆由獨立 Calculation Engine 執行並通過單元測試。

---

### FR-008 智慧通知規則

- **Requirement ID**：`FR-008`
- **Requirement Name**：智慧通知規則
- **Priority**：`P0`（成交、委託、價格／損益／系統異常與基礎摘要規則為 P0；除息與股息發放提醒隨 `FR-011` 於 P1 啟用）
- **Dependencies**：`FR-002`, `FR-003`, `FR-004`, `FR-007`, `FR-009`, `FR-011`
- **Verification Status**：`CONFIRMED`
- **Description**：
  - 所有通知條件均可由使用者自行新增、啟用、停用與調整門檻。
  - 支援觸發事件類型：
    - 交易與委託類：買進成交、賣出成交、部分成交、委託取消、委託拒絕。
    - 價格與成本類：股價高於指定價格、股價低於指定價格、股價突破平均成本、股價跌破平均成本、單日漲跌幅異常。
    - 損益類：獲利達指定百分比、虧損達指定百分比、投資組合損益達指定金額。
    - 股息類：除息提醒、股息發放提醒。
    - 系統健康類：API 連線異常、行情過期、資料同步異常。
    - 定期摘要類：每日投資摘要、每週投資摘要。
  - 支援通知控管與可靠度機制：
    - 重複通知去重。
    - 冷卻時間（Cooldown）。
    - 門檻穿越判斷（Edge Trigger，避免停留在門檻上方時連續洗版）。
    - 條件重新觸發（Reset / Re-arm）設定。
    - 通知優先級分級。
    - 勿擾時間（Quiet Hours，並支援高優先級例外策略設定）。
    - 發送失敗自動重試。
    - 完整通知歷史紀錄。
    - 免費額度管理。
    - 通知管道切換（含主／備援管道設定）。
- **Acceptance Criteria**：
  - 使用者可為上述全部 20 類事件設定規則並套用去重、冷卻時間、門檻穿越、重新觸發、優先級與勿擾時間。
  - 同一事件在冷卻時間內或未滿足重新觸發條件前，不得重複發送通知。
  - 行情標記為過期時，不得觸發一般股價或損益類通知，僅允許觸發「行情過期」系統通知。
  - 通知發送失敗時依重試策略重試並記錄結果於通知歷史。

---

### FR-009 多平台通知

- **Requirement ID**：`FR-009`
- **Requirement Name**：多平台通知
- **Priority**：`P0`
- **Dependencies**：`FR-008`, `NFR-001`, `NFR-010`, `NFR-012`, `NFR-013`
- **Verification Status**：`REQUIRES_ACCOUNT`（通知引擎架構為 `CONFIRMED`；LINE Messaging API、Telegram Bot、Email SMTP、Web Push VAPID 需實際帳號設定與查核官方免費額度限制）
- **Description**：
  - 支援六種通知管道：
    1. PWA 手機 Web Push。
    2. LINE Messaging API。
    3. Telegram Bot。
    4. Email。
    5. Windows 桌面通知。
    6. 網站通知中心。
  - 免費額度管控規範：
    - LINE 免費額度上限必須可由使用者設定，正式啟用前須查核 LINE 官方最新免費方案限制（目前具體專案配額標記為 `UNKNOWN`）。
    - 任一管道免費額度用完時，立即停止使用該管道，或自動切換至其他使用者已授權的免費通知管道。
    - 嚴禁自動升級或產生任何付費費用。
  - 隱私保護選項：通知內容支援隱私模式，可隱藏帳戶資訊、金額及持股數量。
- **Acceptance Criteria**：
  - 六種通知管道皆可獨立啟用、停用與執行測試發送，並由獨立 Notification Engine 統一調度。
  - 當模擬 LINE（或其他有額度上限管道）達設定免費額度上限時，系統自動阻擋該管道發送並記錄警告，若設定備援管道則切換至已授權之免費管道，保證不產生費用。
  - 啟用隱私模式後，所有對外推播內容皆遮蔽帳戶名稱／編號、交易金額與持股數量。

---

### FR-010 Dashboard

- **Requirement ID**：`FR-010`
- **Requirement Name**：Dashboard 投資總覽首頁
- **Priority**：`P0`（核心摘要、持股、委託成交、通知與系統狀態為 P0；歷史資產變化、歷史成本比較與進階配置圖表隨 `FR-006`、`FR-011`、`FR-012` 於 P1/P2 逐步完整化）
- **Dependencies**：`FR-001`, `FR-002`, `FR-003`, `FR-004`, `FR-005`, `FR-006`, `FR-007`, `FR-009`, `FR-011`, `FR-012`
- **Verification Status**：`CONFIRMED`
- **Description**：
  - 首頁集中呈現以下資訊：
    - 資產與損益總覽：總投資成本、目前總市值、今日損益、已實現損益、未實現損益、累計報酬率、台股資產、美股資產、股息收入。
    - 即時作業明細：持股明細、最新成交、未成交委託、最新通知。
    - 分析與視覺化摘要：歷史資產變化、歷史成本比較、資產配置。
    - 系統狀態與透明資訊：行情更新時間（含即時／延遲／過期狀態）、API 連線狀態、各通知管道剩餘免費額度。
- **Acceptance Criteria**：
  - Dashboard 清楚顯示上述 19 項資訊區塊，且支援 RWD 行動裝置與桌面瀏覽。
  - 所有資料區塊均標示資料來源屬性（如 Mock 警示橫幅、行情最後更新時間與即時／延遲標記）。
  - 尚未啟用或無資料之次階段區塊（如股息、歷史資產曲線）須明確呈現空狀態或 `UNKNOWN`，不得顯示假數據。

---

### FR-011 股息及除權息管理

- **Requirement ID**：`FR-011`
- **Requirement Name**：股息及除權息管理
- **Priority**：`P1`
- **Dependencies**：`FR-005`, `FR-007`, `FR-008`, `CALC-001`
- **Verification Status**：`REQUIRES_TEST`（資料模型與手動登錄為 `CONFIRMED`；免費官方除權息自動資料源待評估確認，標記 `UNKNOWN`）
- **Description**：
  - 管理每檔標的之除權息日期與股息發放日期。
  - 記錄並區分預估股息與實際入帳股息。
  - 支援股息再投入（DRIP）紀錄，並正確連動持股與成本計算。
  - 提供歷史股息明細查詢與年度股息統計。
  - 支援股票分割及其他公司行動（如減資、合併、股票股利等）紀錄管理。
- **Acceptance Criteria**：
  - 可新增、編輯並查詢除權息與發放排程，並觸發 `FR-008` 除息與發放提醒。
  - 系統明確區分「預估股息」與「實際入帳股息」，僅於入帳確認後計入實際已領股息。
  - 股票分割與股息再投入可正確更新持股批次並保留完整異動紀錄。

---

### FR-012 投資績效分析

- **Requirement ID**：`FR-012`
- **Requirement Name**：投資績效分析
- **Priority**：`P2`
- **Dependencies**：`FR-005`, `FR-006`, `FR-007`, `FR-011`, `CALC-001`
- **Verification Status**：`CONFIRMED`
- **Description**：
  - 多期間報酬分析：日、週、月、季、年報酬。
  - 分類績效分析：個股績效、ETF 績效、台股及美股績效。
  - 配置與風險分析：幣別配置、產業配置、持股集中度、歷史最大回撤（Max Drawdown）。
  - 整體趨勢分析：資產變化追蹤與投資組合綜合分析。
- **Acceptance Criteria**：
  - 各期報酬率、配置比例、持股集中度與歷史最大回撤均透過 Calculation Engine 計算且公式可追溯。
  - 標的缺少產業分類或歷史淨值資料時，明確標示為未分類或 `UNKNOWN`，不得錯誤歸類。

---

### FR-013 系統管理

- **Requirement ID**：`FR-013`
- **Requirement Name**：系統管理
- **Priority**：`P0`（API 設定、通知設定、健康檢查、背景監控、自動重連、Audit Log、資料匯入匯出、主題與台美股漲跌色為 P0；完整自動化備份與還原精靈可於 P1 強化）
- **Dependencies**：`FR-001`, `FR-009`, `NFR-001`, `NFR-005`, `NFR-008`, `NFR-009`, `NFR-011`
- **Verification Status**：`CONFIRMED`
- **Description**：
  - 提供 API 設定與通知管道設定介面（含免費額度門檻設定）。
  - 提供系統健康檢查（Health Check）與背景服務監控狀態顯示。
  - 支援外部連線中斷後依官方規範自動重新連線（含退避策略，避免觸發限流）。
  - 維護完整 Audit Log，記錄設定變更、資料匯入、同步異常、通知發送與系統事件。
  - 提供資料備份與資料還原功能。
  - 提供資料匯入及匯出功能（支援 CSV／JSON 等標準格式與 Excel 匯入）。
  - 介面顯示個人化：
    - 支援深色模式與淺色模式切換。
    - 台股預設採「紅漲綠跌」配色。
    - 美股預設採「綠漲紅跌」配色。
- **Acceptance Criteria**：
  - 使用者可透過設定頁面管理 API 與通知設定，敏感憑證儲存後不再明文回顯。
  - 關閉瀏覽器後，背景服務仍持續執行監控與通知，系統重啟後可自動恢復監控狀態。
  - 備份檔案可成功還原至乾淨環境並保持資料一致性。
  - 深色／淺色主題切換正常，台股與美股分別正確套用「紅漲綠跌」與「綠漲紅跌」配色規則。

---

## 6. 計算引擎需求（Calculation Requirements）

建立獨立的 **Calculation Engine**（與 UI、Adapter 及資料庫存取解耦），作為全系統金融計算之唯一權威來源。

### CALC-001 核心金融計算引擎

- **Requirement ID**：`CALC-001`
- **Requirement Name**：獨立金融計算引擎與基礎公式規範
- **Priority**：`P0`
- **Dependencies**：`NFR-002`, `NFR-015`
- **Verification Status**：`CONFIRMED`（基礎公式已確認；詳細交易費用、股息、匯率、公司行動及成本分配規則留待後續獨立任務定義）
- **Description**：
  - 實作以下基礎計算公式：
    - `每股價差 = 目前股價 - 每股持有成本`
    - `價格變動率 = 每股價差 / 每股持有成本 × 100%`
    - `平均持有成本 = 剩餘持股總成本 / 剩餘持股數量`
    - `目前市值 = 目前股價 × 持有股數`
    - `未實現損益 = 目前市值 - 剩餘持股總成本`
    - `未實現報酬率 = 未實現損益 / 剩餘持股總成本 × 100%`
    - `已實現損益 = 賣出淨收入 - 已出售持股成本`
  - 強制技術與數值規範：
    1. 所有金融數值必須使用 `Decimal` 或其他精確金融數值型別。
    2. 禁止未受控的浮點數（`float`）誤差。
    3. 支援台股零股及美股碎股精度。
    4. 所有除法運算必須安全處理除以零（例如持股數量為 0 或持有成本為 0 時回傳定義明確之無效／`UNKNOWN` 狀態，不得崩潰）。
    5. 缺少成本、手續費、交易稅或匯率資料時，標示為 `UNKNOWN`，不得靜默以預設值冒充實際數值。
    6. 明確區分「實際費用」與「預估費用」。
    7. 所有公式必須可驗證、可追溯（保留輸入參數、公式版本／方法標識如加權平均或 FIFO）且可獨立單元測試。
  - **後續延伸範圍聲明**：以上為基礎公式，詳細交易費用（券商折讓、最低手續費、美股複委託費率與規費）、股息稅務、匯率換算基準、公司行動（分割／除權息）及成本分配規則，留待後續獨立規格任務定義。
- **Acceptance Criteria**：
  - 所有基礎公式皆有對應單元測試，涵蓋正常案例、零股／碎股精度、負報酬、零成本／零股數邊界條件及缺值標示 `UNKNOWN`。
  - 相同輸入資料重複執行計算結果 100% 一致，無浮點誤差。
  - 加權平均成本與 FIFO 計算模組嚴格分離，各自輸出可追溯之明細。

---

## 7. 非功能需求（Non-functional Requirements）

### NFR-001 Security（安全性）

- **Requirement ID**：`NFR-001`
- **Requirement Name**：Security（安全性）
- **Priority**：`P0`
- **Dependencies**：None
- **Verification Status**：`CONFIRMED`
- **Description**：保護系統存取、敏感憑證與交易安全邊界。禁止將帳號、密碼、電子憑證、Token 及 API Key 寫入程式碼、版控或 Log；禁止繞過券商安全機制；系統架構層級禁止實作真實下單、改單或取消委託呼叫；優先使用券商唯讀權限。
- **Acceptance Criteria**：靜態掃描與人工審查確認程式碼與 Log 零敏感資訊外洩；無任何交易下單端點或呼叫實作；所有機密資訊透過環境變數或安全加密保存。

### NFR-002 Data Accuracy（資料準確性）

- **Requirement ID**：`NFR-002`
- **Requirement Name**：Data Accuracy（資料準確性）
- **Priority**：`P0`
- **Dependencies**：`CALC-001`
- **Verification Status**：`CONFIRMED`
- **Description**：所有金額、價格、股數、匯率與報酬率皆使用精確金融數值型別（如 `Decimal`），杜絕未受控浮點誤差；實際費用與預估費用分開記錄；缺值明確標示為 `UNKNOWN`。
- **Acceptance Criteria**：核心計算與帳務匯總單元測試全數通過，與標準人工／試算表驗算結果完全吻合。

### NFR-003 Data Integrity（資料完整性）

- **Requirement ID**：`NFR-003`
- **Requirement Name**：Data Integrity（資料完整性）
- **Priority**：`P0`
- **Dependencies**：`FR-002`, `FR-003`, `FR-005`
- **Verification Status**：`CONFIRMED`
- **Description**：確保成交、委託、庫存與批次成本間的一致性；實作成交事件去重、部分成交正確累計、交易寫入原子性（Transaction），並嚴格隔離模擬資料與真實資料。
- **Acceptance Criteria**：重複投遞相同成交事件不產生重複庫存或帳務錯誤；模擬環境與真實環境資料不可跨區混算。

### NFR-004 Performance（效能）

- **Requirement ID**：`NFR-004`
- **Requirement Name**：Performance（效能）
- **Priority**：`P0`
- **Dependencies**：`FR-003`, `FR-004`, `CALC-001`
- **Verification Status**：`REQUIRES_TEST`
- **Description**：系統內部事件處理須具備低延遲反應能力，滿足即時成交通知與即時損益更新之本機／內部效能目標（不代表外部 API 延遲保證）。
- **Acceptance Criteria**：正常環境下，收到有效成交事件後 3 秒內完成內部處理與通知排程；收到有效行情後 1 秒內完成持股損益更新。

### NFR-005 Availability（可用性）

- **Requirement ID**：`NFR-005`
- **Requirement Name**：Availability（可用性）
- **Priority**：`P0`
- **Dependencies**：`FR-013`
- **Verification Status**：`REQUIRES_TEST`
- **Description**：支援全天候背景監控運作；關閉瀏覽器不影響背景監控服務；發生網路或 API 斷線時能依官方規範自動重新連線；系統重啟後能自動恢復監控任務與既有狀態。
- **Acceptance Criteria**：關閉前端瀏覽器後背景服務仍可接收 Mock 事件並發送通知；重新啟動背景服務後自動載入既有監控標的與規則。

### NFR-006 Maintainability（可維護性）

- **Requirement ID**：`NFR-006`
- **Requirement Name**：Maintainability（可維護性）
- **Priority**：`P1`
- **Dependencies**：None
- **Verification Status**：`CONFIRMED`
- **Description**：遵循 Modular Architecture、Separation of Concerns、Adapter Pattern 與 API-first Design，將券商／行情接入層、計算引擎、通知引擎與前端展示層清晰分離，並維持完整技術文件。
- **Acceptance Criteria**：新增或替換任一券商或通知 Adapter 時，不需修改 Calculation Engine 或核心領域邏輯。

### NFR-007 Scalability（可擴充性）

- **Requirement ID**：`NFR-007`
- **Requirement Name**：Scalability（可擴充性）
- **Priority**：`P2`
- **Dependencies**：`NFR-006`
- **Verification Status**：`CONFIRMED`
- **Description**：架構預留多券商、多市場（台股、美股及未來其他市場）、多幣別（TWD、USD 及未來幣別）與多通知管道之水平擴充能力。
- **Acceptance Criteria**：透過實作標準介面即可擴充新券商 Adapter、新幣別或新通知管道，無需重構核心資料模型。

### NFR-008 Auditability（可稽核性）

- **Requirement ID**：`NFR-008`
- **Requirement Name**：Auditability（可稽核性）
- **Priority**：`P0`
- **Dependencies**：`FR-013`
- **Verification Status**：`CONFIRMED`
- **Description**：建立不可任意竄改之 Audit Log，記錄關鍵系統事件、資料來源、同步結果、計算方法、設定變更、通知發送紀錄與異常事件；Log 不得包含機密憑證。
- **Acceptance Criteria**：任一通知發送、設定修改、資料匯入或同步錯誤皆可於 Audit Log 依時間與事件類型完整追溯，且不含敏感資訊。

### NFR-009 Usability（易用性）

- **Requirement ID**：`NFR-009`
- **Requirement Name**：Usability（易用性）
- **Priority**：`P1`
- **Dependencies**：`FR-010`, `FR-013`
- **Verification Status**：`CONFIRMED`
- **Description**：提供直覺清晰的繁體中文介面、深色／淺色模式切換，並符合投資人習慣之漲跌配色（台股紅漲綠跌、美股綠漲紅跌），降低操作與檢視成本。
- **Acceptance Criteria**：主要監控指標於首頁一目了然；深淺模式與台美股漲跌配色切換正確且一致。

### NFR-010 Cross-platform Compatibility（跨平台相容性）

- **Requirement ID**：`NFR-010`
- **Requirement Name**：Cross-platform Compatibility（跨平台相容性）
- **Priority**：`P1`
- **Dependencies**：`FR-009`, `FR-010`
- **Verification Status**：`REQUIRES_TEST`
- **Description**：核心背景服務於 Windows 環境穩定運行，前端採 RWD / PWA 設計，支援透過 Windows、macOS、iOS、Android 裝置瀏覽與接收推播通知（依各作業系統 PWA 規範）。
- **Acceptance Criteria**：桌面與行動裝置瀏覽器皆可正常顯示與操作主要頁面；支援於支援 PWA 之裝置安裝與接收通知（iOS Web Push 需依蘋果官方加入主畫面規範驗證）。

### NFR-011 Backup and Recovery（備份與還原）

- **Requirement ID**：`NFR-011`
- **Requirement Name**：Backup and Recovery（備份與還原）
- **Priority**：`P1`
- **Dependencies**：`FR-013`, `NFR-003`
- **Verification Status**：`REQUIRES_TEST`
- **Description**：支援資料庫與非機密系統設定之定期／手動備份與完整還原，防止本機硬體故障或誤操作造成歷史投資紀錄遺失。
- **Acceptance Criteria**：執行備份並於乾淨環境還原後，所有帳戶（不含應重新綁定之本機機密，或依安全策略處理）、交易、持股與通知歷史紀錄 100% 完整一致。

### NFR-012 Zero Subscription Cost（零月費目標）

- **Requirement ID**：`NFR-012`
- **Requirement Name**：Zero Subscription Cost（零月費目標）
- **Priority**：`P0`
- **Dependencies**：`FR-004`, `FR-009`
- **Verification Status**：`CONFIRMED`（外部服務免費條款需於正式採用前逐一查核官方文件）
- **Description**：固定服務月費目標為 NT$0；優先使用開源與免費額度方案；嚴禁未經使用者授權啟用付費項目；免費額度耗盡時自動停用或切換免費備援方案。
- **Acceptance Criteria**：系統內無自動升級或自動扣款機制；所有有免費上限之外部服務皆具備配額追蹤與停用／備援切換測試驗證。

### NFR-013 Privacy Protection（隱私保護）

- **Requirement ID**：`NFR-013`
- **Requirement Name**：Privacy Protection（隱私保護）
- **Priority**：`P0`
- **Dependencies**：`FR-001`, `FR-009`, `NFR-001`
- **Verification Status**：`CONFIRMED`
- **Description**：個人持股、交易紀錄與資產金額預設保存於使用者掌控之環境，避免無故外傳；對外推播通知支援隱藏帳戶、金額與持股數量之隱私模式。
- **Acceptance Criteria**：啟用通知隱私模式後，外部通知訊息不出現帳戶編號、具體金額及持股數量；未經使用者同意不將個人投資明細傳送至非必要第三方服務。

### NFR-014 Data Source Transparency（資料來源透明度）

- **Requirement ID**：`NFR-014`
- **Requirement Name**：Data Source Transparency（資料來源透明度）
- **Priority**：`P0`
- **Dependencies**：`FR-001`, `FR-004`, `FR-010`
- **Verification Status**：`CONFIRMED`
- **Description**：清楚標示每一筆行情、成交與庫存資料之來源、更新時間、模擬／真實屬性、即時／延遲／過期狀態以及交易所涵蓋範圍。禁止將模擬資料標示為真實資料、禁止將延遲行情標示為即時行情、禁止將部分交易所行情標示為全市場即時行情。
- **Acceptance Criteria**：所有顯示行情與交易資料的頁面及 API 回應皆包含明確來源與狀態欄位；Mock 模式於 UI 持續顯示顯著識別標記。

### NFR-015 Automated Testing（自動化測試）

- **Requirement ID**：`NFR-015`
- **Requirement Name**：Automated Testing（自動化測試）
- **Priority**：`P0`
- **Dependencies**：`CALC-001`
- **Verification Status**：`CONFIRMED`
- **Description**：建立自動化測試套件，特別覆蓋 Calculation Engine 所有金融公式、成交去重、部分成交累計、通知規則判斷（含冷卻／去重／額度上限）及 Mock Adapter 整合測試。
- **Acceptance Criteria**：所有金融計算公式與核心通知規則皆具備可重複執行之自動化單元測試且全部通過。

### NFR-016 Timezone and Market Calendar（時區與市場行事曆）

- **Requirement ID**：`NFR-016`
- **Requirement Name**：Timezone and Market Calendar（時區與市場行事曆）
- **Priority**：`P0`
- **Dependencies**：`FR-004`, `FR-008`
- **Verification Status**：`CONFIRMED`
- **Description**：正確處理台股（Asia/Taipei, UTC+8）與美股（America/New_York，含夏令／冬令日光節約時間切換）之時間戳記、交易時段（盤前、盤中、盤後、休市）與休市日曆，避免跨時區日結與行情過期誤判。
- **Acceptance Criteria**：所有內部時間戳記採統一含時區格式（如 UTC / ISO 8601）儲存，顯示時依市場或使用者時區正確轉換；美股夏令／冬令切換及休市期間不誤報行情過期或錯判交易時段。

---

## 8. 系統層級驗收標準（Acceptance Criteria）

> 以下為系統內部處理驗收目標，不代表外部券商 API 或第三方行情服務之 SLA 保證。

| AC ID | 驗收項目 | 關聯需求 |
| --- | --- | --- |
| AC-01 | 收到有效成交事件後，正常環境下 3 秒內完成內部處理及通知排程。 | `FR-003`, `FR-008`, `NFR-004` |
| AC-02 | 收到有效行情後，正常環境下 1 秒內完成持股損益更新。 | `FR-004`, `FR-007`, `NFR-004` |
| AC-03 | 重複成交事件不得造成重複庫存及重複通知。 | `FR-003`, `FR-005`, `FR-008`, `NFR-003` |
| AC-04 | 部分成交必須正確累計股數、金額與相關費用。 | `FR-003`, `FR-005`, `NFR-003` |
| AC-05 | API 斷線後可依官方能力重新連線，並標示連線異常狀態。 | `FR-001`, `FR-004`, `FR-013`, `NFR-005` |
| AC-06 | 延遲行情及過期行情必須明確標示，不得標示為即時行情。 | `FR-004`, `FR-010`, `NFR-014` |
| AC-07 | 過期行情不得觸發一般股價通知。 | `FR-004`, `FR-008` |
| AC-08 | 關閉瀏覽器後，背景服務仍可持續運作。 | `FR-013`, `NFR-005` |
| AC-09 | 系統重啟後可恢復監控狀態。 | `FR-013`, `NFR-005` |
| AC-10 | 免費額度用完不得產生額外費用（應停用該管道或切換免費備援）。 | `FR-008`, `FR-009`, `NFR-012` |
| AC-11 | 不得執行真實下單、改單或取消委託。 | `FR-002`, `NFR-001` |
| AC-12 | 模擬資料與真實資料必須嚴格隔離，且模擬資料不得標示為真實資料。 | `FR-001`, `NFR-003`, `NFR-014` |
| AC-13 | 所有金融計算均需具備自動化單元測試並通過驗證。 | `CALC-001`, `FR-007`, `NFR-002`, `NFR-015` |
| AC-14 | 敏感資訊（帳號、密碼、憑證、API Key）不得出現在程式碼及 Log。 | `FR-001`, `NFR-001`, `NFR-008` |

---

## 9. 需求追溯與分級總表（Traceability & Priority Matrix）

> 註：下表優先級為初步規劃，須經使用者確認後定案，未經確認不刪除任何需求。

| ID | 需求名稱 | 初步優先級 | 驗證狀態 | 主要相依項目 |
| --- | --- | --- | --- | --- |
| `FR-001` | 券商帳戶管理 | P0 | `REQUIRES_CONTACT` | `NFR-001`, `NFR-013`, `NFR-014` |
| `FR-002` | 委託監控 | P0 | `REQUIRES_CONTACT` | `FR-001`, `NFR-003`, `NFR-014` |
| `FR-003` | 成交監控 | P0 | `REQUIRES_CONTACT` | `FR-001`, `FR-002`, `NFR-002`, `NFR-003`, `NFR-004` |
| `FR-004` | 市場行情監控 | P0 | `REQUIRES_CONTACT` | `NFR-002`, `NFR-004`, `NFR-012`, `NFR-014`, `NFR-016` |
| `FR-005` | 持股管理 | P0 | `REQUIRES_CONTACT` | `FR-001`, `FR-003`, `FR-004`, `CALC-001` |
| `FR-006` | 歷史成本比較 | P1 | `CONFIRMED` | `FR-003`, `FR-004`, `FR-005`, `CALC-001` |
| `FR-007` | 損益計算 | P0 | `CONFIRMED` | `FR-003`, `FR-004`, `FR-005`, `CALC-001`, `FR-011` |
| `FR-008` | 智慧通知規則 | P0 | `CONFIRMED` | `FR-002`, `FR-003`, `FR-004`, `FR-007`, `FR-009`, `FR-011` |
| `FR-009` | 多平台通知 | P0 | `REQUIRES_ACCOUNT` | `FR-008`, `NFR-001`, `NFR-010`, `NFR-012`, `NFR-013` |
| `FR-010` | Dashboard | P0 | `CONFIRMED` | `FR-001`~`FR-007`, `FR-009`, `FR-011`, `FR-012` |
| `FR-011` | 股息及除權息管理 | P1 | `REQUIRES_TEST` | `FR-005`, `FR-007`, `FR-008`, `CALC-001` |
| `FR-012` | 投資績效分析 | P2 | `CONFIRMED` | `FR-005`, `FR-006`, `FR-007`, `FR-011`, `CALC-001` |
| `FR-013` | 系統管理 | P0 | `CONFIRMED` | `FR-001`, `FR-009`, `NFR-001`, `NFR-005`, `NFR-008`, `NFR-011` |
| `CALC-001` | 獨立金融計算引擎與基礎公式規範 | P0 | `CONFIRMED` | `NFR-002`, `NFR-015` |
| `NFR-001` | Security（安全性） | P0 | `CONFIRMED` | None |
| `NFR-002` | Data Accuracy（資料準確性） | P0 | `CONFIRMED` | `CALC-001` |
| `NFR-003` | Data Integrity（資料完整性） | P0 | `CONFIRMED` | `FR-002`, `FR-003`, `FR-005` |
| `NFR-004` | Performance（效能） | P0 | `REQUIRES_TEST` | `FR-003`, `FR-004`, `CALC-001` |
| `NFR-005` | Availability（可用性） | P0 | `REQUIRES_TEST` | `FR-013` |
| `NFR-006` | Maintainability（可維護性） | P1 | `CONFIRMED` | None |
| `NFR-007` | Scalability（可擴充性） | P2 | `CONFIRMED` | `NFR-006` |
| `NFR-008` | Auditability（可稽核性） | P0 | `CONFIRMED` | `FR-013` |
| `NFR-009` | Usability（易用性） | P1 | `CONFIRMED` | `FR-010`, `FR-013` |
| `NFR-010` | Cross-platform Compatibility（跨平台相容性） | P1 | `REQUIRES_TEST` | `FR-009`, `FR-010` |
| `NFR-011` | Backup and Recovery（備份與還原） | P1 | `REQUIRES_TEST` | `FR-013`, `NFR-003` |
| `NFR-012` | Zero Subscription Cost（零月費目標） | P0 | `CONFIRMED` | `FR-004`, `FR-009` |
| `NFR-013` | Privacy Protection（隱私保護） | P0 | `CONFIRMED` | `FR-001`, `FR-009`, `NFR-001` |
| `NFR-014` | Data Source Transparency（資料來源透明度） | P0 | `CONFIRMED` | `FR-001`, `FR-004`, `FR-010` |
| `NFR-015` | Automated Testing（自動化測試） | P0 | `CONFIRMED` | `CALC-001` |
| `NFR-016` | Timezone and Market Calendar（時區與市場行事曆） | P0 | `CONFIRMED` | `FR-004`, `FR-008` |

---

## 10. 待釐清項目（Open Questions）

| OQ ID | 問題描述 | 影響範圍 | 當前狀態 |
| --- | --- | --- | --- |
| OQ-01 | 台新證券 Core API 與 Nova API 之個人申請資格、使用費用、即時行情費用、電子憑證相容性、唯讀權限、PhoneEZ 下單成交同步及美股複委託 API 支援能力為何？ | `FR-001`, `FR-002`, `FR-003`, `FR-004`, `FR-005` | `REQUIRES_CONTACT`（等待營業員回覆，目前標記 `UNKNOWN`） |
| OQ-02 | 台股公開行情與美股免費行情（如 Alpaca Basic 或其他合法免費來源）之官方速率限制、延遲規格、歷史日線提供能力與使用條款為何？ | `FR-004`, `FR-006`, `NFR-012`, `NFR-014` | `REQUIRES_ACCOUNT` / `UNKNOWN`（正式採用前須依官方文件查核） |
| OQ-03 | LINE Messaging API 正式使用時之官方免費訊息額度與計算規則為何？免費額度耗盡時預設切換哪一個已授權免費通知管道（Telegram / Web Push / Email）？ | `FR-008`, `FR-009`, `NFR-012` | `REQUIRES_ACCOUNT` / `UNKNOWN` |
| OQ-04 | 詳細金融計算規則（台股手續費折讓、最低手續費、ETF 與個股交易稅率差異、美股複委託手續費與外國股息預扣稅、雙幣別匯率取價時點、股息再投入與分割成本分攤規則）應採何種標準？ | `CALC-001`, `FR-005`, `FR-007`, `FR-011` | `UNKNOWN`（依任務規劃留待後續獨立 Calculation Engine 規格任務定義） |
| OQ-05 | 免費且合法的台美股除權息與公司行動（股票分割、減資等）官方資料來源為何？在缺乏自動來源時是否以手動登錄為主？ | `FR-005`, `FR-011`, `NFR-012` | `UNKNOWN` / `REQUIRES_TEST` |
| OQ-06 | 成交 Email 解析所需支援之台新證券通知信件實際格式與欄位結構為何？ | `FR-003`, BRK-05 | `REQUIRES_TEST` / `UNKNOWN` |
| OQ-07 | iOS 裝置使用 PWA Web Push 須使用者手動「加入主畫面」且受限於作業系統版本，是否接受於 iOS 優先搭配 Telegram / LINE 作為備援推播管道？ | `FR-009`, `NFR-010` | `UNKNOWN`（待使用者確認） |
| OQ-08 | 本文件第 9 節所列之初步需求優先級（P0 / P1 / P2）是否符合使用者預期，或需調整特定需求（如 `FR-006` 歷史成本比較）之優先級？ | 第 9 節 | `UNKNOWN`（待使用者確認） |
