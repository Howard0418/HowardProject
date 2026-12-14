# IMS Windows 本機背景服務與安全部署指南

## 1. 部署原則與安全紅線

- **零固定月費（NT$0）**：全程採用免費開源元件（Python、FastAPI、SQLite WAL、WinSW / NSSM、Caddy / Tailscale / Cloudflare Tunnel 免費方案）。
- **本機優先（Localhost-First）**：預設僅綁定 `127.0.0.1`，**嚴禁**在路由器直接設定 Port Forwarding 將後端暴露至公網。
- **唯讀與模擬隔離**：未經使用者完成 `PHASE-12` 授權前，一律強制 `IMS_ENV=mock`、`REAL_BROKER_API=LOCKED`、`AUTO_TRADING=OFF`。
- **人工授權邊界**：以下系統層操作（安裝 Windows Service、修改 Windows 防火牆規則、設定遠端通道）須由使用者以系統管理員身分親自確認並執行，程式絕不自動變更系統權限。

---

## 2. 本機手動啟動（不需系統管理員權限）

1. 先確認前端已建置：`cd frontend && npm run build`
2. 執行本機預覽腳本：[start-ims-mock.ps1](file:///c:/Users/a8057/Desktop/Project/IMS/scripts/start-ims-mock.ps1)
   ```powershell
   pwsh -File .\scripts\start-ims-mock.ps1 -Port 8010
   ```
3. 瀏覽器開啟 `http://127.0.0.1:8010`。

---

## 3. Windows 背景服務部署（開機自啟、登出仍運作）

### 3.1 使用免費開源 WinSW 封裝

專案已提供設定範本：[ims-service.winsw.xml](file:///c:/Users/a8057/Desktop/Project/IMS/scripts/ims-service.winsw.xml)

待使用者確認要安裝為系統服務時（**須以系統管理員開啟 PowerShell**）：

1. 從官方 GitHub 下載免費 MIT 授權之 `WinSW-x64.exe`，放置於專案目錄並命名為 `ims-service.exe`（與 `ims-service.winsw.xml` 同目錄，或複製 XML 為 `ims-service.xml`）。
2. 執行安裝與啟動：
   ```powershell
   .\ims-service.exe install
   .\ims-service.exe start
   ```
3. 服務設定 `<startmode>Automatic</startmode>` 與失敗自動重啟（10s / 30s / 60s），可於開機後與 Windows 登出後持續於背景運作。

### 3.2 解決 Windows Service Session 0 隔離（桌面 Toast 通知）

Windows Service 執行於 Session 0，無法直接於使用者桌面彈出 Windows Toast 通知。因此需於使用者登入後啟動輕量級桌面通知代理：[start-desktop-agent.ps1](file:///c:/Users/a8057/Desktop/Project/IMS/scripts/start-desktop-agent.ps1)

- 可透過「Windows 工作排程器（Task Scheduler）」設定「**使用者登入時觸發**」啟動上述腳本（不需系統管理員權限）。
- 代理程式僅連線至本機 `ws://127.0.0.1:8010/ws/v1/desktop-agent`，並透過 Windows Credential Manager 內部共享金鑰驗證。

---

## 4. Windows 實體電源與休眠限制說明

- **電腦關機、休眠（Hibernate）或睡眠（Sleep）期間**，本機背景服務無法連線網路或監控盤中行情。
- 若需於台股（09:00–13:30）及美股交易時段持續背景監控，請於 Windows 電源設定將「插電時進入睡眠」設為「永不」，或搭配停電／休眠喚醒後之斷線游標自動補回機制（`MOD-05` Outbox + `MOD-08` Cursor Backfill）。

---

## 5. 區網與行動裝置安全存取選項（對應待決策 `DEC-03`）

| 方案 | 費用 | 安全性 | 建議用途 |
| :--- | :--- | :--- | :--- |
| **僅本機（預設）** | NT$0 | 最高（僅 `127.0.0.1`） | 單機電腦監控 |
| **Tailscale 私人網狀網路（推薦）** | NT$0（個人免費版） | 高（WireGuard 端對端加密、零公網 Port 暴露） | 外出手機 PWA 安全查看與推播 |
| **Cloudflare Tunnel + Access** | NT$0（個人免費方案） | 高（HTTPS 自動憑證、零公網 IP 暴露） | iOS/Android 行動 PWA 需 HTTPS Web Push 時 |
| **區網 HTTPS 反向代理（Caddy）** | NT$0 | 中高（僅限家中 Wi-Fi，須開本機防火牆規則） | 僅在家中使用平板／手機查看 |

---

## 6. SQLite WAL 線上排程備份

- 使用腳本：[backup-ims.ps1](file:///c:/Users/a8057/Desktop/Project/IMS/scripts/backup-ims.ps1)
- 透過 SQLite Online Backup API 進行熱備份，自動產出 SHA-256 校驗碼，且**嚴格排除 Windows Credential Manager 機密金鑰**（`contains_secrets = 0`）。
- 建議透過 Windows 工作排程器設定每日收盤後執行備份，並將備份檔同步至獨立磁碟或加密備份空間。
