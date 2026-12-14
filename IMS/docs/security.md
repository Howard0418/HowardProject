# IMS 安全性規格文件（Security Specification）

## 文件資訊

- **專案名稱**：IMS（Investment Monitor System，個人投資即時監控暨智慧通知系統）
- **文件版本**：v1.0（TASK-007 初版）
- **語言**：繁體中文（zh-TW）
- **前置文件**：`AGENTS.md`、`docs/requirements.md`、`docs/architecture.md`、`docs/database.md`、`docs/api-spec.md`
- **對應模組**：`MOD-03 Audit Log`、`MOD-04 Authentication`、Infrastructure Security
- **對應需求**：`FR-001`, `FR-009`, `FR-013`, `NFR-001`, `NFR-008`, `NFR-011`, `NFR-013`

---

## 1. 不可妥協之安全紅線（Hard Security Prohibitions）

1. **禁止任何交易操作**：系統程式碼、Adapter 介面、REST API、WebSocket 與資料庫 Schema 永久禁止實作自動下單、改單、取消委託或任何真實交易呼叫。
2. **禁止繞過券商安全機制**：禁止逆向破解、非官方攔截、自動模擬點擊登入或繞過憑證／驗證機制；僅允許依官方文件與合法授權串接。
3. **禁止機密外洩**：帳號密碼、電子憑證檔案與密碼、API Key、LINE/Telegram Token、SMTP 密碼、VAPID 私鑰與 Session Token 嚴禁寫入原始碼、Git 版控、前端程式碼、SQLite 明文欄位或任何 Log。
4. **禁止未授權公網暴露**：後端預設僅綁定 `127.0.0.1`，禁止未經使用者確認直接開放路由器 Port Forwarding 將後端公開至 Internet。
5. **禁止環境混用**：`mock` 與 `prod` 嚴格實體分檔與標記隔離，模擬控制路由於 `prod` 絕不註冊。

---

## 2. 本機認證與 Session 安全規範（`MOD-04`）

### 2.1 密碼與暴力破解防護

- **雜湊演算法**：採用 **Argon2id**（優先，透過開源 `argon2-cffi`；備選 `bcrypt` cost >= 12），隨機獨立鹽值，嚴禁使用 MD5 / SHA-1 / 未加鹽雜湊。
- **密碼強度**：首次建立本機帳號強制至少 12 字元且不可為常見弱密碼。
- **登入失敗鎖定**：同一帳號連續失敗 **5 次**後，鎖定 `locked_until_utc` 15 分鐘（後續再連續失敗採指數退避 15m -> 30m -> 60m），同時寫入 `Audit Log (category=AUTH, result=FAILURE)`。
- **錯誤訊息一致化**：登入失敗一律回傳統一訊息「帳號或密碼錯誤」，避免洩漏帳號狀態。

### 2.2 Session 與 CSRF 防護

- **Token 生成與儲存**：以 `secrets.token_urlsafe(32)` 生成 256-bit 隨機 Session Token，資料庫 `user_sessions.session_token_hash` 僅保存 **SHA-256 雜湊值**。
- **Cookie 屬性**：`HttpOnly = True`、`SameSite = Lax`、`Secure = True`（HTTPS 環境強制啟用）、`Path = /`。
- **逾時與輪換**：預設閒置逾時 30 分鐘、絕對效期 24 小時（可於設定調整）；登入成功與變更密碼時強制輪換新 Session ID 並撤銷舊 Session。
- **CSRF 防護**：所有狀態異動端點（`POST`/`PUT`/`PATCH`/`DELETE`）驗證 `X-CSRF-Token` 標頭與 Session 綁定值相符，並於 WebSocket 握手檢查 `Origin` 白名單。

---

## 3. 機密管理與 Windows Credential Manager 規範

### 3.1 儲存分層

- 所有外部服務機密一律存放於 **Windows Credential Manager（Windows DPAPI 保護）**，透過開源 Python `keyring` 存取；非 Windows 測試環境（CI）使用隔離之記憶體測試替身（`InMemorySecretStore`），嚴禁落地明文檔。
- 資料庫 `broker_accounts.secret_ref_key` 與 `notification_channels.secret_ref_key` 僅存放索引鍵名，不含任何機密本體。

### 3.2 標準索引鍵命名規範（`secret_ref_key`）

```text
ims:{environment}:{category}:{identifier}
```

| 用途 | 鍵名範例 | 說明 |
| --- | --- | --- |
| 通知管道金鑰 | `ims:prod:notify:line_channel_token` | LINE Messaging API Token |
| 通知管道金鑰 | `ims:prod:notify:telegram_bot_token` | Telegram Bot Token |
| 通知管道金鑰 | `ims:prod:notify:smtp_password` | Email SMTP 應用程式密碼 |
| PWA 推播私鑰 | `ims:prod:notify:vapid_private_key` | 本機生成之 VAPID 私鑰 |
| 桌面代理金鑰 | `ims:local:ipc:desktop_agent_secret` | 本機 `127.0.0.1` Toast Agent 認證密鑰 |
| 未來券商憑證 | `ims:prod:broker:{account_id}:api_secret` | 僅於 `PHASE-12` 人工授權解鎖後啟用 |

### 3.3 券商唯讀權限政策與 Security Blocker 程序

- 未來進入 `PHASE-12` 評估台新證券 API 時，必須先依官方文件驗證是否支援**唯讀權限（Read-Only Scope）**。
- 若券商無法提供唯讀權限，系統必須：
  1. 將 `brokers.read_only_verified` 設為 `'BLOCKED'`。
  2. 寫入 `Audit Log (category=SECURITY, action=BROKER_READONLY_UNAVAILABLE, result=BLOCKED)`。
  3. 立即停止真實 API 串接並回報使用者決定（例如改採 CSV / Excel / 成交 Email 匯入），**絕不自行開通具交易能力之憑證權限**。

---

## 4. 敏感資料遮罩清單與 Audit Log 規範（`MOD-03`）

### 4.1 強制遮罩欄位與模式

所有結構化應用程式 Log、異常堆疊摘要與 `audit_logs.details_masked_json` 寫入前必須通過統一 `SensitiveDataMasker`：

- **強制鍵名遮罩（不分大小寫，值一律替換為 `"[REDACTED]"`）**：
  `password`, `passwd`, `secret`, `token`, `access_token`, `refresh_token`, `api_key`, `apikey`, `authorization`, `cookie`, `set-cookie`, `private_key`, `cert`, `certificate`, `pfx`, `passphrase`, `pin`, `otp`, `smtp_pass`。
- **模式偵測遮罩（Regex）**：
  - `Bearer <token>` -> `Bearer [REDACTED]`
  - Basic Auth / URL 內嵌憑證 `https://user:pass@host` -> `https://[REDACTED]@host`
  - 完整券商帳號（>= 7 碼）-> 僅保留末 4 碼（如 `****1234`）。
- **通知隱私模式**：詳見 `docs/notification-rules.md` 第 6 節，遮蔽帳戶名稱／編號、金額與股數。

### 4.2 Audit Log 必記事件

`AUTH`（登入成功／失敗／鎖定／登出／改密）、`CONFIG`（API／通知／額度／系統設定變更）、`SYNC`（斷線／重連／同步失敗）、`IMPORT`（匯入批次與結果）、`RECONCILE`（庫存差異偵測）、`NOTIFICATION`（配額耗盡／備援切換／發送失敗）、`BACKUP`（備份／校驗／還原）、`SECURITY`（權限阻擋／環境違規）。

---

## 5. 網路存取控制、TLS 與備份安全

- **本機優先（Localhost-First）**：FastAPI 預設僅監聽 `127.0.0.1:8000`。
- **區域網路與遠端存取**：僅於使用者明確確認後透過 HTTPS 反向代理（如 Caddy）或零公網暴露之私人通道（Tailscale / Cloudflare Tunnel）存取；所有安全 HTTP 回應標頭包含 `X-Content-Type-Options: nosniff`、`X-Frame-Options: DENY`、`Referrer-Policy: no-referrer` 與適當之 `Content-Security-Policy`。
- **備份與還原安全**：
  - 備份檔案嚴禁納入 Windows Credential Manager 內之私密金鑰（`backup_records.contains_secrets = 0`）。
  - 每次備份產生 SHA-256 校驗碼，支援選配使用者密碼之 AES-256-GCM 加密封存。
  - 執行還原 API 前強制要求使用者重新輸入密碼確認，並先建立 `PRE_RESTORE_SAFETY` 自動回滾快照。

---

## 6. 自動化安全驗證檢核表（對應 `TASK-041`）

| 檢核 ID | 檢核項目 | 驗證方式 |
| --- | --- | --- |
| `SEC-CHK-01` | 程式碼與介面零下單／改單／刪單方法與端點 | Pytest AST／路由掃描守衛測試 |
| `SEC-CHK-02` | Git 倉庫與 `.gitignore` 零 `.env`、`.db`、憑證、API Key | 靜態關鍵字掃描與 `.gitignore` 檢查 |
| `SEC-CHK-03` | Log 與 Audit Log 零未遮罩之密碼／Token／API Key | Pytest 注入模擬機密驗證輸出全為 `[REDACTED]` |
| `SEC-CHK-04` | 未認證請求受保護 API 與 WebSocket 全數拒絕（401 / 4401） | Pytest 認證覆蓋測試 |
| `SEC-CHK-05` | 備份檔不含任何機密且校驗碼篡改時拒絕還原 | Pytest 備份安全整合測試 |
| `SEC-CHK-06` | `IMS_ENV=prod` 時 Mock 模擬端點完全未註冊（404） | Pytest 環境隔離測試 |
