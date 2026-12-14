# FileOrganizer 自動化檔案健檢與整理工具

這是一個零外部依賴的 PowerShell 自動化腳本，支援 **健檢分析**、**安全預覽整理（Dry-Run）**、**自動分類移動** 與 **一鍵還原（Undo）**。

## 安全機制

- **預設不移動、不刪除檔案**：`Analyze` 模式只讀取不修改；`Organize` 模式預設為 **Dry-Run 預覽模式**，必須加上 `-Execute` 才會真正移動檔案。
- **保留桌面捷徑與系統檔**：預設跳過 `.lnk`、`.url` 捷徑以及 `desktop.ini`、隱藏／系統檔。
- **檔名衝突保護**：目標資料夾若已有同名檔案，會自動加上 `_1`、`_2` 編號，絕不覆蓋既有檔案。
- **完整異動紀錄與還原**：每次執行 `-Execute` 都會在 `logs/` 產生 JSON 紀錄檔，可隨時用 `-UndoLog` 還原。

## 常用指令

### 0. 圖形化管理介面（最推薦）
直接雙擊 `啟動整理工具.bat`（或在終端機執行 `.\FileOrganizerGUI.ps1`），即可開啟 **Windows 管理介面**：
- **即時進度條與狀態列**：掃描、SHA-256 重複比對、移動與還原皆有即時百分比進度。
- **路徑選擇**：支援 `瀏覽...` 視窗選取，以及一鍵切換 `桌面`、`下載`、`文件`。
- **四大管理分頁**：
  1. `總覽與分類統計`：容量與各類型分布
  2. `大檔與舊檔`：可一鍵「開啟所在資料夾」或安全「移至資源回收筒」
  3. `重複檔案`：依組別顯示可釋放空間，並可開啟資料夾或移至資源回收筒
  4. `整理預覽與異動紀錄`：Dry-Run 預覽、實際移動結果與還原明細

若想在終端機使用互動式文字選單，執行：
```powershell
.\FileOrganizer.ps1
```
也可以直接搭配 `-PickFolder` 參數彈出選擇視窗（CLI 模式同樣內建 `Write-Progress` 進度條）：
```powershell
.\FileOrganizer.ps1 -PickFolder -Mode Analyze
.\FileOrganizer.ps1 -PickFolder -Mode Organize
```

### 1. 健檢分析（Analyze）
掃描檔案總數、各類型容量占比、大檔案（預設 `>= 100 MB`）、久未異動檔案（預設 `> 180 天`）、重複檔案（SHA-256 比對）與空資料夾，並將 Markdown 報告存至 `reports/`：

```powershell
# 健檢桌面（預設路徑）
.\FileOrganizer.ps1 -Mode Analyze

# 健檢「下載」資料夾（含子資料夾）
.\FileOrganizer.ps1 -Path "$env:USERPROFILE\Downloads" -Mode Analyze -Recurse

# 自訂大檔案門檻為 50 MB、舊檔為 90 天
.\FileOrganizer.ps1 -Path "$env:USERPROFILE\Downloads" -Mode Analyze -LargeFileMB 50 -OldDays 90
```

### 2. 分類整理（Organize）

```powershell
# 先預覽分類結果（Dry-Run，不會真的移動檔案）
.\FileOrganizer.ps1 -Path "$env:USERPROFILE\Downloads" -Mode Organize -Strategy Category

# 確認沒問題後，加上 -Execute 實際移動
.\FileOrganizer.ps1 -Path "$env:USERPROFILE\Downloads" -Mode Organize -Strategy Category -Execute

# 改用「年-月」資料夾分類（例如 2026-12）
.\FileOrganizer.ps1 -Path "$env:USERPROFILE\Downloads" -Mode Organize -Strategy Date -Execute
```

### 3. 還原上一次整理（Undo）

```powershell
.\FileOrganizer.ps1 -UndoLog ".\logs\move-log-YYYYMMDD-HHMMSS.json"
```
