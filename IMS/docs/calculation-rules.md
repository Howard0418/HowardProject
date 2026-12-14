# IMS 金融計算規則規格文件（Financial Calculation Rules Specification）

## 文件資訊

- **專案名稱**：IMS（Investment Monitor System，個人投資即時監控暨智慧通知系統）
- **文件版本**：v1.0（`FORMULA_VERSION = "v1.0"`，TASK-004 初版）
- **語言**：繁體中文（zh-TW）
- **前置文件**：`AGENTS.md`、`docs/requirements.md`、`docs/architecture.md`、`docs/database.md`
- **對應模組**：`MOD-02 Calculation Engine`（Domain Layer，純函式無外部 I/O 依賴）
- **對應需求**：`CALC-001`, `FR-005`, `FR-006`, `FR-007`, `FR-011`, `FR-012`, `NFR-002`, `NFR-015`

---

## 1. 核心數值精度與進位規範（Precision & Rounding Policy）

### 1.1 精確數值型別

1. **強制使用 `decimal.Decimal`**：所有單價、股數、金額、費用、稅額、匯率、配息、報酬率與風險指標皆以 Python `decimal.Decimal` 計算。
2. **內部工作精度**：Calculation Engine 內部上下文設定 `prec = 28`（28 位有效數字），中間運算**不提前四捨五入**，僅於最終金額結算或畫面顯示層執行指定進位。
3. **禁止未受控浮點數**：嚴禁以 `float` 建構 `Decimal`（必須由字串 `Decimal("123.45")` 或整數轉換）。

### 1.2 精度與進位標準表

| 數值類別 | 儲存精度（內部 Canonical Decimal Text） | 結算／顯示進位規則 | 說明 |
| --- | --- | --- | --- |
| 台股股數（含零股） | 最多 8 位小數（實務多為整數股，保留碎股擴充） | 精確保存，不進位 | 支援 1 股零股至任意碎股 |
| 美股股數（含碎股） | 最多 8 位小數 | 精確保存，不進位 | 支援 DRIP 與碎股定期定額 |
| 成交價／報價 | 原始精確小數（最多 8 位） | 原值保留 | TWD / USD 皆無損保存 |
| 台股成交金額（TWD） | 精確值 | 結算金額採 `ROUND_HALF_UP` 至整數（0 位小數）或依券商實際對帳金額 | 實際成交金額優先於估算 |
| 美股成交金額（USD） | 精確值 | 結算金額採 `ROUND_HALF_UP` 至 2 位小數（分） | 實際成交金額優先於估算 |
| 台股手續費（估算） | 整數 TWD | 依台灣券商實務常見**無條件捨去（`ROUND_DOWN`）至整數元**，未滿最低手續費則採可配置最低額 | 僅供 `ESTIMATED`；有券商回報時一律以 `ACTUAL` 覆蓋 |
| 台股交易稅（估算） | 整數 TWD | 依台灣法規採**無條件捨去（`ROUND_DOWN`）至整數元** | 僅賣出課徵；有實際稅額時以 `ACTUAL` 優先 |
| 每股成本／價差 | 內部最多 8 位小數 | 顯示層依幣別格式化（TWD 2 位、USD 4 位） | 避免累計誤差 |
| 報酬率／變動百分比 | 內部最多 6 位小數（百分比值，如 `12.345600` 代表 `12.3456%`） | 顯示層 `ROUND_HALF_UP` 至 2 位小數 | 皆以百分比數值標準化表示 |
| 匯率（FX Rate） | 最多 6–8 位小數 | 原值保留 | 禁止提前截斷 |

---

## 2. 缺值（UNKNOWN）傳播與除以零處理規範

### 2.1 三態數值模型（ExactValue / UnknownValue）

所有 Calculation Engine 輸出皆封裝於明確的結果結構：

- `value: Decimal | None`
- `status: ACTUAL | ESTIMATED | UNKNOWN | UNDEFINED_DIV_ZERO`
- `reason: str | None`（當狀態為 `UNKNOWN` 或 `UNDEFINED_DIV_ZERO` 時必填說明，如 `MISSING_BUY_FEE`, `MISSING_FX_RATE`, `ZERO_COST_BASIS`）
- `formula_version: str`（固定記錄如 `"v1.0"`）

### 2.2 強制傳播規則

1. **嚴禁將未知費用、成本或匯率視為 0**：
   - 若交易之 `fee_status == UNKNOWN`（`fee_amount is None`）或 `tax_status == UNKNOWN`（賣出時 `tax_amount is None`），涉及該費用的淨成本與淨損益必須標示 `status = UNKNOWN`（`value = None`），同時可另行提供明確標註「不含未知費用之毛額（Gross）」欄位供參考，絕不可混淆為淨損益。
   - 若混合使用 `ACTUAL` 與 `ESTIMATED` 費用，最終結果狀態降級標示為 `ESTIMATED`。
   - 跨幣別換算缺少該日或最新有效匯率時，換算後金額與匯率損益標示 `UNKNOWN`。
2. **除以零安全防護**：
   - `剩餘持股數量 == 0` 時：`平均持有成本` 回傳 `value = None, status = UNDEFINED_DIV_ZERO`。
   - `每股持有成本 == 0` 或 `剩餘持股總成本 == 0`（例如零成本股票股利或移轉無成本）時：`價格變動率` 與 `未實現報酬率` 回傳 `value = None, status = UNDEFINED_DIV_ZERO`，嚴禁拋出 `ZeroDivisionError` 或顯示偽造的 `0%` / `∞`。

---

## 3. 交易費用與稅務規則（Actual vs Estimated）

> 規範原則：若券商 API、對帳單、CSV/Excel 或使用者手動輸入提供**實際費用**（`ACTUAL`），系統**一律採用實際值**。僅當使用者明確啟用「依參數預估費用」且無實際值時，才套用以下**可配置參數**計算並強制標記為 `ESTIMATED`；未啟用預估且缺值時標記為 `UNKNOWN`。

### 3.1 台股交易費用預估參數（可配置，不寫死於單一券商條件）

- **法定手續費上限費率**：`0.001425`（0.1425%），買進與賣出皆收。
- **券商折讓（Discount）**：使用者依帳戶自訂（如 6 折 `0.6`、2.8 折 `0.28`，預設 `1.0`；台新個人折讓屬帳戶參數，未設定前不假設）。
- **最低手續費（Minimum Fee）**：依整張／零股／定期定額可分別設定（如整張 20 TWD、零股 1 TWD，依券商實際條件配置）。
- **估算公式**：
  - `raw_fee = floor_int(gross_amount × fee_rate × discount)`
  - `estimated_fee = max(raw_fee, min_fee)`
- **台股證券交易稅（僅賣出）**：
  - 一般個股法定參考稅率：`0.003`（0.3%）；ETF 法定參考稅率：`0.001`（0.1%）；當沖稅率依參數設定。
  - `estimated_tax = floor_int(gross_amount × tax_rate)`；買進交易稅固定為 `ACTUAL 0`。

### 3.2 美股複委託交易費用（可配置，台新實際費率目前為 `UNKNOWN`）

- 因台新證券美股複委託手續費率、最低手續費及 SEC/TAF 規費尚未由營業員確認（`UNKNOWN`），系統不寫死任何台新複委託費率。
- 提供帳戶層級可配置欄位：`commission_rate`、`min_commission_usd`、`sec_fee_rate`（僅賣出）；未設定且無實際費用時，一律標示 `UNKNOWN`。

---

## 4. 核心基礎公式（對齊 `CALC-001`）

以下 7 條基礎公式為全系統標準定義：

1. **成交總金額（Gross Amount）**：
   - `gross_amount = price × quantity`
2. **買進總成本（Buy Total Cost）**：
   - `buy_total_cost = gross_amount + buy_fee`（若買進有其他實際規費則計入；缺 `buy_fee` 時為 `UNKNOWN`）
3. **賣出淨收入（Sell Net Proceeds）**：
   - `sell_net_proceeds = gross_amount - sell_fee - sell_tax`（缺費／稅時為 `UNKNOWN`）
4. **平均持有成本（Average Holding Cost）**：
   - `avg_cost = remaining_total_cost / remaining_quantity`（`remaining_quantity > 0`）
5. **每股價差（Price Spread per Share）**：
   - `price_diff = current_price - cost_per_share`
6. **價格變動率（Price Change %）**：
   - `price_change_pct = (price_diff / cost_per_share) × 100`（`cost_per_share > 0`）
7. **目前市值（Market Value）**：
   - `market_value = current_price × holding_quantity`
8. **未實現損益（Unrealized P&L）**：
   - `unrealized_pnl = market_value - remaining_total_cost`
   - 註：此定義直接對應 `CALC-001` 基礎未實現損益（不含尚未發生之預估賣出費用）；前端若選配顯示「扣除預估賣出費用後淨損益」，必須另以獨立欄位標示 `ESTIMATED`。
9. **未實現報酬率（Unrealized Return %）**：
   - `unrealized_return_pct = (unrealized_pnl / remaining_total_cost) × 100`（`remaining_total_cost > 0`）
10. **已實現損益（Realized P&L）**：
    - `realized_pnl = sell_net_proceeds - disposed_cost_basis`
11. **今日損益（Daily P&L）**：
    - 針對前一日收盤已持有之股數 `qty_prev` 與今日新買進股數 `qty_bought_today`、今日賣出股數 `qty_sold_today`：
    - `daily_pnl = (current_price - prev_close_price) × qty_holding_from_prev + (current_price - buy_price_today) × qty_bought_today_remaining + (sell_price_today - prev_close_price) × qty_sold_from_prev`（若同日當沖買賣則以當日買賣價差計）；若缺少 `prev_close_price` 則標示 `UNKNOWN`。
12. **累計損益（Cumulative P&L）**：
    - 不含股息：`cumulative_pnl = realized_pnl_cum + unrealized_pnl`
    - 含股息：`cumulative_pnl_with_div = realized_pnl_cum + unrealized_pnl + actual_net_dividends_cum`

---

## 5. 雙成本法嚴格分離演算法（Weighted Average vs FIFO）

> 強制規則：加權平均成本（Weighted Average）與先進先出（FIFO）必須分別獨立重放同一組 `transactions` 流水，寫入獨立資料表與獨立欄位，嚴禁混用；券商回報成本亦獨立分欄顯示。

### 5.1 加權平均成本法（Weighted Average Cost — Moving Average）

對同一 `(account_id, instrument_id)` 按 `(effective_at_utc, sequence_no)` 遞增重放有效交易：

- **初始狀態**：`Q = 0`, `C = 0`, `realized_cum = 0`
- **買進／定期定額／DRIP／帶成本轉入（`qty_in > 0`, `cost_in`）**：
  - `Q_new = Q + qty_in`
  - `C_new = C + cost_in`
  - `avg_cost_new = C_new / Q_new`
- **賣出／轉出（`qty_out > 0`, `net_proceeds`）**：
  - 檢核 `qty_out <= Q`（若超賣回報資料異常 `OVERSELL_ERROR` 並停止覆蓋，觸發對帳警示）。
  - 處分前均價：`avg_cost = C / Q`
  - 若全數賣出（`qty_out == Q`）：
    - `disposed_cost = C`（避免除法尾差殘留）
    - `Q_new = 0`, `C_new = 0`
  - 若部分賣出（`qty_out < Q`）：
    - `disposed_cost = avg_cost × qty_out`
    - `Q_new = Q - qty_out`
    - `C_new = C - disposed_cost`
  - `realized_pnl = net_proceeds - disposed_cost`
  - `realized_cum += realized_pnl`

### 5.2 先進先出法（FIFO — Lot-based）

對同一 `(account_id, instrument_id)` 按 `(effective_at_utc, sequence_no)` 遞增維護 `lots` 佇列：

- **買進／定期定額／DRIP／帶成本轉入**：
  - 建立新批次 `Lot(acquired_at_utc, original_qty, remaining_qty=qty_in, total_cost_basis=cost_in, remaining_cost_basis=cost_in, cost_per_share=cost_in/qty_in)` 加入佇列尾端。
- **賣出（`qty_out > 0`, `net_proceeds`）**：
  - 初始化 `need = qty_out`，依佇列最舊未結清 `lot`（`remaining_qty > 0`）依序扣減：
    - `take = min(lot.remaining_qty, need)`
    - 若 `take == lot.remaining_qty`：`alloc_cost = lot.remaining_cost_basis`（精確歸零無尾差），`lot.is_closed = True`
    - 否則：`alloc_cost = lot.remaining_cost_basis × (take / lot.remaining_qty)`
    - `lot.remaining_qty -= take`
    - `lot.remaining_cost_basis -= alloc_cost`
    - 依比例分攤賣出淨收入：`alloc_proceeds = net_proceeds × (take / qty_out)`（最後一筆扣減批次取剩餘 `net_proceeds - sum(prev_alloc_proceeds)` 確保分攤總和 100% 等於 `net_proceeds`）。
    - 寫入 `fifo_allocations`：`realized_pnl_part = alloc_proceeds - alloc_cost`。
    - `need -= take` 直至 `need == 0`。
- **FIFO 剩餘持股彙總**：
  - `fifo_remaining_qty = sum(lot.remaining_qty for open lots)`
  - `fifo_remaining_cost = sum(lot.remaining_cost_basis for open lots)`
  - `fifo_avg_cost = fifo_remaining_cost / fifo_remaining_qty`（`> 0` 時）

---

## 6. 歷史買進成本比較規則（對應 `FR-006`）

針對每一筆買進批次 `Lot`（無論是否部分賣出），計算以下 9 項對照指標：

| 指標 | 計算規則 |
| --- | --- |
| 買進日期 | `lot.acquired_date`（交易所當地日期） |
| 買進價格 | `lot.original_unit_price`（若曾經分割，介面同步標註分割調整後每股成本 `lot.cost_per_share`） |
| 買進股數 | `lot.original_quantity`（分割後標註 `adjusted_quantity`） |
| 剩餘股數 | `lot.remaining_quantity` |
| 目前股價 | `latest_quote.last_price` |
| 每股價差 | `current_price - lot.cost_per_share` |
| 價格變動百分比 | `((current_price - lot.cost_per_share) / lot.cost_per_share) × 100` |
| 未實現損益 | `(current_price × lot.remaining_quantity) - lot.remaining_cost_basis` |
| 持有期間 | `(as_of_date - lot.acquired_date).days` 天（已結清批次計算至最後賣出日） |

---

## 7. 公司行動與股息規則（對應 `FR-005`, `FR-011`）

### 7.1 股票分割、反向分割與股票股利

給定生效日 `effective_date` 與比例 `factor = ratio_numerator / ratio_denominator`（例如 2-for-1 分割 `factor = 2/1`；1-for-5 反向分割 `factor = 1/5`；每股配股 0.1 股 `factor = 1.1/1`）：

- **總成本守恆原則**：分割或配股不產生已實現損益，調整前後剩餘持股總成本保持不變。
- 對所有生效日前取得且尚未結清之 `tax_lots`：
  - `adjusted_quantity = adjusted_quantity × factor`
  - `remaining_quantity = remaining_quantity × factor`
  - `cost_per_share = remaining_cost_basis / remaining_quantity`
- 對加權平均帳務：`Q_new = Q × factor`，`C_new = C`，`avg_cost_new = C_new / Q_new`。
- 若反向分割產生畸零股現金補償（Cash-in-Lieu），視為單獨一筆賣出畸零股之交易紀錄處理。

### 7.2 股息與股息再投入（DRIP）

1. **預估 vs 實際**：僅 `status == 'PAID'` 之 `actual_net_amount` 計入已領股息與含息總報酬率；`ESTIMATED` / `CONFIRMED` 僅供預估現金流顯示。
2. **股息再投入（DRIP）**：記錄實際入帳淨股息後，同步建立一筆 `tx_type = 'DRIP'` 之買進交易（成本為實際再投入金額，股數為實際配發股數），建立新 `tax_lot` 並更新加權平均成本。
3. **含股息總報酬率**：
   - `total_return_with_div_pct = ((unrealized_pnl + realized_pnl_cum + actual_net_dividends_cum) / total_invested_cost) × 100`

---

## 8. 雙幣別（TWD / USD）與匯率損益規則

當持有外幣資產（如 USD）換算至基準幣別（如 TWD）時：

- 設買進時交易日匯率為 `FX_buy`、當前評價匯率為 `FX_now`、原幣成本為 `Cost_usd`、原幣市值為 `MV_usd`：
  - **原幣（USD）未實現損益**：`PnL_usd = MV_usd - Cost_usd`
  - **基準幣（TWD）成本**：`Cost_twd = Cost_usd × FX_buy`
  - **基準幣（TWD）市值**：`MV_twd = MV_usd × FX_now`
  - **基準幣總未實現損益**：`Total_PnL_twd = MV_twd - Cost_twd`
  - **資產價格貢獻（換算為 TWD）**：`Asset_PnL_twd = (MV_usd - Cost_usd) × FX_now`
  - **匯率損益（FX P&L，歸因於本金匯差）**：`FX_PnL_twd = Cost_usd × (FX_now - FX_buy)`
  - 驗證恆等式：`Asset_PnL_twd + FX_PnL_twd = MV_usd × FX_now - Cost_usd × FX_buy = Total_PnL_twd`（完全可追溯且無殘差）。
- 若 `FX_buy` 或 `FX_now` 缺失，則 `Cost_twd`、`MV_twd` 與 `FX_PnL_twd` 一律標示 `UNKNOWN`，同時仍正確顯示原幣（USD）損益。

---

## 9. 進階績效與風險指標公式（對應 `FR-007`, `FR-012`）

### 9.1 XIRR（擴展內部報酬率）

- 針對不定期現金流序列 `(CF_i, d_i)`（資金投入為負值、賣出撤出與實際入帳股息為正值，期末總市值作為期末正現金流 `CF_n`），求解使淨現值為零之年化報酬率 `r`：
  - `NPV(r) = sum( CF_i / (1 + r)^((d_i - d_0) / 365) ) = 0`
- 數值求解：採用牛頓法（Newton-Raphson）搭配二分法保底（收斂容差 `1e-10`，區間 `[-0.999999, +100]`），結果轉回 `Decimal`；若現金流不足（無正負交替或持有天數為 0）回傳 `UNKNOWN`（附原因 `INSUFFICIENT_CASHFLOWS`）。

### 9.2 TWR（時間加權報酬率）

- 將區間依每次外部資金進出切分為 `k` 個子期間，計算各子期間報酬 `R_t = (V_end,t - CF_t) / V_start,t - 1`（或期初投入規則 `V_end,t / (V_start,t + CF_start,t) - 1`），連乘得：
  - `TWR = (prod(1 + R_t) - 1) × 100%`
- 任何子期間期初資產為 0 或缺少當日估值快照時標示 `UNKNOWN`。

### 9.3 歷史最大回撤（Max Drawdown）與持股集中度（HHI）

- **Max Drawdown**：對期間內每日總資產淨值（或累計淨值指數）序列 `V_t`：
  - `Peak_t = max(V_0 .. V_t)`
  - `Drawdown_t = (V_t - Peak_t) / Peak_t × 100%`（<= 0%）
  - `Max_Drawdown = min(Drawdown_t)`
- **持股集中度（HHI）**：各標的市值佔總市值權重 `w_i = MV_i / Total_MV`：
  - `HHI = sum(w_i^2)`（介於 `1/N` 至 `1`，同步呈現前 1／前 3／前 5 大持股權重百分比）。

---

## 10. 可驗證標準範例案例（Golden Test Vectors）

> 以下範例供 `TASK-021` / `TASK-022` / `TASK-043` 單元測試作為標準黃金驗算向量。

### 案例 1：台股多批買進＋部分賣出（加權平均 vs FIFO 分離驗算）

- **事件 1（2026-01-05 買進 2330）**：1,000 股 @ `1000` TWD，實際手續費 `855` TWD -> 買進總成本 = `1,000,855`（每股 `1000.855`）
- **事件 2（2026-02-05 買進 2330）**：1,000 股 @ `1100` TWD，實際手續費 `940` TWD -> 買進總成本 = `1,100,940`（每股 `1100.940`）
- **事件 3（2026-03-05 賣出 2330）**：1,000 股 @ `1200` TWD，實際手續費 `1,026` TWD，實際交易稅 `3,600` TWD -> 賣出淨收入 = `1,200,000 - 1,026 - 3,600 = 1,195,374`
- **目前市價**：`1250` TWD

| 指標 | 加權平均法（Weighted Average） | 先進先出法（FIFO） |
| --- | --- | --- |
| 賣出前總成本 | `2,101,795`（2,000 股，均價 `1050.8975`） | Lot1 `1,000,855` + Lot2 `1,100,940` |
| 已出售持股成本 | `1,050,897.5` | `1,000,855`（完全扣減 Lot1） |
| 已實現損益 | `1,195,374 - 1,050,897.5 = 144,476.5` | `1,195,374 - 1,000,855 = 194,519` |
| 剩餘持股總成本（1,000 股） | `1,050,897.5`（每股 `1050.8975`） | `1,100,940`（剩餘 Lot2，每股 `1100.940`） |
| 目前市值（1,000 × 1250） | `1,250,000` | `1,250,000` |
| 未實現損益 | `199,102.5` | `149,060` |
| 累計總損益（已實現＋未實現） | `144,476.5 + 199,102.5 = 343,579` | `194,519 + 149,060 = 343,579`（恆等守恆） |

### 案例 2：美股碎股＋雙幣別匯率損益驗算

- 買進 `VOO` `0.50000000` 股 @ `500.00` USD，實際手續費 `0.00` USD -> `Cost_usd = 250.00`，買進日匯率 `FX_buy = 31.0000`（`Cost_twd = 7,750.00`）。
- 當前市價 `520.00` USD（`MV_usd = 260.00`），當前匯率 `FX_now = 32.0000`（`MV_twd = 8,320.00`）。
- 驗算：
  - `PnL_usd = +10.00` USD（`+4.00%`）
  - `Asset_PnL_twd = 10.00 × 32.0000 = +320.00` TWD
  - `FX_PnL_twd = 250.00 × (32.0000 - 31.0000) = +250.00` TWD
  - `Total_PnL_twd = 320.00 + 250.00 = +570.00` TWD（`= 8,320.00 - 7,750.00`）

### 案例 3：未知手續費與零股數邊界

- 若事件 1 手續費為 `NULL`（`fee_status = UNKNOWN`）：`buy_total_cost` 必須回傳 `value=None, status=UNKNOWN, reason="MISSING_BUY_FEE"`，嚴禁以 `0` 計算並標為 `ACTUAL`。
- 若全部出清後 `remaining_quantity = 0`：`avg_cost` 回傳 `value=None, status=UNDEFINED_DIV_ZERO`。
