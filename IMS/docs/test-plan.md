# IMS 自動化測試計畫（Automated Test Plan）

## 文件資訊

- **專案名稱**：IMS（Investment Monitor System，個人投資即時監控暨智慧通知系統）
- **文件版本**：v1.0（TASK-008 初版）
- **語言**：繁體中文（zh-TW）
- **前置文件**：`AGENTS.md`、`docs/requirements.md`、`docs/architecture.md`、`docs/database.md`、`docs/calculation-rules.md`、`docs/notification-rules.md`、`docs/api-spec.md`、`docs/security.md`
- **對應需求**：`NFR-004`, `NFR-015`, `CALC-001`, `FR-001`–`FR-013`

---

## 1. 測試策略與環境隔離原則

### 1.1 測試工具鏈（全開源免費）

| 測試層級 | 工具 | 執行範圍 |
| --- | --- | --- |
| 後端單元測試 | `Pytest` | `MOD-01` 驗證、`MOD-02` 金融計算引擎、通知規則、行事曆／DST、安全遮罩 |
| 後端整合測試 | `Pytest` + 獨立暫存 SQLite WAL | Outbox 事件、成交去重／部分成交、斷線重啟恢復、配額耗盡備援、備份還原、FastAPI 端點與 WebSocket |
| 前端單元測試 | `Vitest` | Dashboard 元件、台美股漲跌配色、主題切換、表單驗證、API/WS 狀態管理 |
| 端對端測試（E2E） | `Playwright` | 登入、Mock 橫幅、Dashboard 19 區塊、ECharts 歷史成本圖、通知規則與匯入流程 |
| 本機效能基準 | `Pytest` Benchmark | AC-01（成交 <= 3s）與 AC-02（行情損益更新 <= 1s）本機內部處理耗時實測 |

### 1.2 Mock-first 測試隔離與誠信原則

- 所有自動化測試強制於 `IMS_ENV=mock`、獨立暫存 SQLite 資料庫與 `InMemorySecretStore` 執行。
- 嚴禁使用真實券商帳密、電子憑證、個人投資資料，嚴禁發送真實外部通知或呼叫付費 API。
- **測試誠信鐵則**：不得跳過關鍵驗證、不得虛構測試結果、未執行的測試一律標記 `NOT_RECORDED`；單一任務驗證失敗最多自動修正 2 次（`MAX_RETRY_PER_TASK = 2`），仍失敗立即停止回報。

---

## 2. 系統驗收標準追溯矩陣（AC-01 至 AC-14）

| AC ID | 驗收目標（內部處理目標） | 對應測試案例群組 | 測試工具 | 對應任務 |
| --- | --- | --- | --- | --- |
| `AC-01` | 有效成交事件 3 秒內完成內部處理與通知排程 | `TC-PERF-01` | Pytest Benchmark | `TASK-046` |
| `AC-02` | 有效行情 1 秒內完成持股損益更新 | `TC-PERF-02` | Pytest Benchmark | `TASK-046` |
| `AC-03` | 重複成交事件不造成重複庫存與通知 | `TC-EXEC-01` | Pytest Integration | `TASK-028`, `TASK-044` |
| `AC-04` | 部分成交正確累計股數、金額與費用 | `TC-EXEC-02` | Pytest Integration | `TASK-028`, `TASK-044` |
| `AC-05` | API 斷線後可依官方能力退避重連並補回 | `TC-REC-02` | Pytest Integration | `TASK-027`, `TASK-044` |
| `AC-06` | 延遲與過期行情明確標示，不標為即時 | `TC-MKT-01`, `TC-E2E-02` | Pytest + Playwright | `TASK-029`, `TASK-045` |
| `AC-07` | 過期行情不得觸發一般股價通知 | `TC-NTF-03` | Pytest Unit/Int | `TASK-031`, `TASK-043` |
| `AC-08` | 關閉瀏覽器後背景服務持續運作 | `TC-REC-03` | Pytest Integration | `TASK-030`, `TASK-044` |
| `AC-09` | 系統重啟後恢復監控、Outbox 與通知佇列 | `TC-REC-01` | Pytest Integration | `TASK-026`, `TASK-044` |
| `AC-10` | 免費額度用完不產生額外費用（硬停／免費備援） | `TC-NTF-04` | Pytest Integration | `TASK-032`, `TASK-044` |
| `AC-11` | 不得執行真實下單、改單或取消委託 | `TC-SEC-01` | Pytest Static Guard | `TASK-041`, `TASK-043` |
| `AC-12` | 模擬與真實資料嚴格隔離，不將模擬標為真實 | `TC-SEC-04`, `TC-E2E-01` | Pytest + Playwright | `TASK-016`, `TASK-044`, `TASK-045` |
| `AC-13` | 所有金融計算具備自動化單元測試並通過 | `TC-CALC-01`–`TC-CALC-08` | Pytest Unit | `TASK-021`, `TASK-022`, `TASK-043` |
| `AC-14` | 敏感資訊不出現在程式碼與 Log | `TC-SEC-02`, `TC-SEC-03` | Pytest Static/Unit | `TASK-013`, `TASK-041` |

---

## 3. 核心測試案例矩陣（Test Case Matrix）

### 3.1 金融計算引擎（`TC-CALC`）
- `TC-CALC-01`：基礎 7 公式與零股（1 股）／美股碎股（`0.00000001` 股）精確 `Decimal` 運算，驗證零浮點誤差。
- `TC-CALC-02`：黃金驗算案例 1（`2330` 多批買進＋部分賣出），驗證加權平均（已實現 `144,476.5`／未實現 `199,102.5`）與 FIFO（已實現 `194,519`／未實現 `149,060`）嚴格分離且累計總損益守恆（`343,579`）。
- `TC-CALC-03`：股票分割（2-for-1）與反向分割（1-for-5）後批次剩餘股數與總成本守恆驗證。
- `TC-CALC-04`：預估股息 vs 實際入帳股息、DRIP 再投入與含息總報酬率計算驗證。
- `TC-CALC-05`：黃金驗算案例 2（`VOO` 碎股＋TWD/USD 匯率損益恆等式 `Asset_PnL + FX_PnL = Total_PnL`）。
- `TC-CALC-06`：XIRR、TWR、Max Drawdown、HHI 持股集中度決定性資料集驗算。
- `TC-CALC-07`：除以零保護（清倉股數為 0、零成本股利）回傳 `UNDEFINED_DIV_ZERO` 不崩潰。
- `TC-CALC-08`：缺少手續費、交易稅、成本或匯率時向上傳播 `UNKNOWN`，絕不補 0。

### 3.2 成交、委託與資料完整性（`TC-EXEC`）
- `TC-EXEC-01`：重複投遞相同 `external_execution_id` 驗證唯一約束攔截，庫存、總帳與通知皆僅生效一次。
- `TC-EXEC-02`：同一委託 3 筆部分成交累計 `filled_quantity` 與 `avg_filled_price`，並於全部成交後狀態轉為 `FILLED`。
- `TC-EXEC-03`：成交修正保留原始 `executions` 並寫入 `execution_corrections` 前後快照且重算持股正確。
- `TC-EXEC-04`：市場行情穿越委託價時，委託狀態不得被推測變更為成交。
- `TC-EXEC-05`：券商庫存與 IMS 持股不一致時產生差異報告且不覆蓋原始交易紀錄。

### 3.3 行情監控、時區與美股夏令時間（`TC-MKT`）
- `TC-MKT-01`：驗證延遲行情、部分交易所行情（如 Alpaca IEX）與 Mock 行情皆保留完整透明標籤。
- `TC-MKT-02`：台股與美股開盤期間逾時無報價觸發 `is_stale=1` 與 `QuoteStale`；休市日與收盤後不誤報過期。
- `TC-MKT-03`：美股春分前夏令切換（Spring Forward）與秋末冬令切換（Fall Back）交易時段邊界 UTC 轉換精確無誤。

### 3.4 通知引擎與免費額度（`TC-NTF`）
- `TC-NTF-01`：20 類規則逐一觸發驗證（含門檻穿越防洗版與回落緩衝重新觸發）。
- `TC-NTF-02`：冷卻時間內抑制、勿擾時間內一般通知抑制與 `CRITICAL` 穿透測試。
- `TC-NTF-03`：過期行情（`is_stale=1`）嚴格阻擋股價／損益類規則，僅允許 `QUOTE_STALE` 系統警報。
- `TC-NTF-04`：模擬 LINE 免費額度用盡（`used_count == configured_limit`）驗證硬阻擋不外送、記錄 Audit Log 並切換至已授權免費備援管道（如 Telegram Mock），確保 NT$0 費用。
- `TC-NTF-05`：隱私模式開啟時檢查 6 管道推播內容均不含帳戶名稱／帳號、金額與持股股數；Mock 環境均含 `[MOCK]` 前綴。

### 3.5 重啟恢復、斷線補回與備份還原（`TC-REC`）
- `TC-REC-01`：模擬事件處理中途崩潰（`outbox_events` 留存逾時 `PROCESSING` 與 `PENDING` 通知佇列），重啟後自動回收完成派送且不重複消費。
- `TC-REC-02`：模擬 `MockBrokerAdapter` 斷線與離線成交，重連後透過 `api_sync_checkpoints` 補回漏單。
- `TC-REC-03`：無任何前端 WebSocket 連線（模擬關閉瀏覽器）時，背景排程與成交監控仍正常處理並排程通知。
- `TC-REC-04`：模擬寫入進行中執行 WAL Online Backup、驗證 SHA-256、測試篡改檔案拒絕還原、並驗證還原至全新目錄資料 100% 一致且不含機密。

### 3.6 安全、前端與效能（`TC-SEC` / `TC-E2E` / `TC-PERF`）
- `TC-SEC-01`–`TC-SEC-04`：執行 `docs/security.md` 全部 `SEC-CHK-01`–`SEC-CHK-06` 自動化安全守衛。
- `TC-E2E-01`–`TC-E2E-05`：Playwright 驗證首次設定／登入、Mock 橫幅、Dashboard 19 區塊、深淺主題與台美股漲跌配色、ECharts 歷史成本圖區間切換、通知規則設定與 CSV 匯入。
- `TC-PERF-01` / `TC-PERF-02`：連續注入 50 筆合成成交與 200 筆合成報價，量測 p50/p95/p99 內部端對端延遲，驗證是否低於 3 秒與 1 秒設計目標。
