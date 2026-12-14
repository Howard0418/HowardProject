# Telegram 私人頻道 / 群組影片下載工具

使用 Python 與 [Telethon](https://docs.telethon.dev/) 製作的批次影片下載工具，支援搜尋自己已加入的私人頻道或群組、依名稱選擇目標、自動去重與斷點保護。

## 事前準備

1. 前往 [my.telegram.org](https://my.telegram.org) 並使用你的 Telegram 手機號碼登入。
2. 點選 **API development tools**，建立一個應用程式，取得 **`api_id`** 與 **`api_hash`**。
3. 將本資料夾中的 `.env.example` 複製為 `.env`，並填入你的憑證：

```ini
TG_API_ID=你的數字ID
TG_API_HASH=你的API_HASH
DOWNLOAD_DIR=downloads
DOWNLOAD_DELAY=1.5
```

## 執行方式

### 1. 網頁管理介面（最推薦）

直接雙擊資料夾中的 `start_ui.bat`，或在終端機執行：

```powershell
.\.venv\Scripts\python.exe web_app.py
```

接著在瀏覽器打開 `http://127.0.0.1:8766`，即可在網頁上完成：
- 設定 `TG_API_ID` / `TG_API_HASH`（自動寫入 `.env`）
- 輸入手機號碼與驗證碼登入 Telegram
- 搜尋與選擇已加入的私人頻道/群組
- 控制下載全部 / 最新 N 支影片、即時查看進度條與日誌
- 管理已下載影片、刪除或一鍵開啟資料夾

### 2. 命令列互動模式

在終端機執行：

```powershell
.\.venv\Scripts\python.exe downloader.py
```

1. **首次執行**：會要求輸入手機號碼（含國碼，例如 `+886912345678`）、Telegram 收到的驗證碼（若有設定兩步驟驗證則需輸入密碼）。登入成功後會在本機產生 `tg_downloader.session`，之後執行不需重複登入。
2. **搜尋頻道/群組**：輸入名稱關鍵字（或直接按 Enter 列出全部已加入的頻道與群組），輸入編號選擇目標。
3. **選擇下載範圍**：
   - `1`：下載全部尚未下載的影片
   - `2`：只下載最新 N 支影片

### 命令列參數（進階）

```powershell
# 搜尋名稱包含「健身」的頻道並下載最新 5 支影片
.\.venv\Scripts\python.exe downloader.py -c 健身 -n 5

# 下載指定頻道全部未下載的影片
.\.venv\Scripts\python.exe downloader.py -c 頻道名稱 --all

# 忽略已下載紀錄強制重新下載
.\.venv\Scripts\python.exe downloader.py -c 頻道名稱 -n 3 --force
```

## 注意事項

- 每個頻道會在 `downloads/<頻道名稱>/` 底下建立 `.downloaded.json` 記錄已下載的訊息 ID，重複執行時會自動跳過舊影片，只抓新影片。
- 若頻道/群組開啟了「禁止儲存內容（Protected Content）」，程式會提示並停止下載，以尊重內容保護設定。
- 下載中的檔案會先存為 `.part`，完成後才改名為正式檔名，避免中斷造成損毀檔案被誤判為已完成。
