<#
.SYNOPSIS
    Windows GUI Management Interface (管理介面) for FileOrganizer.
    Includes real-time progress bar, folder picker, health-check tabs,
    safe Recycle Bin cleanup, Dry-Run preview, Execute, and Undo.
#>

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Continue'

# Ensure STA mode for WinForms & FolderBrowserDialog
if ([System.Threading.Thread]::CurrentThread.GetApartmentState() -ne 'STA') {
    $shellExe = if (Get-Command pwsh -ErrorAction SilentlyContinue) { 'pwsh' } else { 'powershell' }
    Start-Process -FilePath $shellExe -ArgumentList @('-NoProfile', '-STA', '-ExecutionPolicy', 'Bypass', '-File', "`"$PSCommandPath`"")
    exit 0
}

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
Add-Type -AssemblyName Microsoft.VisualBasic

[System.Windows.Forms.Application]::EnableVisualStyles()

$ScriptRoot = $PSScriptRoot

$CategoryMap = @{
    'Images'     = @('.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp', '.svg', '.heic', '.ico', '.tiff', '.raw')
    'Documents'  = @('.pdf', '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx', '.txt', '.md', '.csv', '.rtf', '.odt', '.ods', '.odp')
    'Videos'     = @('.mp4', '.mkv', '.avi', '.mov', '.wmv', '.flv', '.webm', '.m4v')
    'Audio'      = @('.mp3', '.wav', '.flac', '.aac', '.ogg', '.m4a', '.wma')
    'Archives'   = @('.zip', '.rar', '.7z', '.tar', '.gz', '.bz2', '.xz', '.iso')
    'Installers' = @('.exe', '.msi', '.msix', '.appx', '.dmg', '.pkg', '.deb')
    'Code'       = @('.py', '.js', '.ts', '.jsx', '.tsx', '.html', '.css', '.json', '.xml', '.yaml', '.yml', '.ps1', '.sh', '.bat', '.cmd', '.sql', '.c', '.cpp', '.h', '.java', '.go', '.rs')
}

function Format-ByteSize {
    param([long]$Bytes)
    if ($Bytes -ge 1GB) { return '{0:N2} GB' -f ($Bytes / 1GB) }
    if ($Bytes -ge 1MB) { return '{0:N2} MB' -f ($Bytes / 1MB) }
    if ($Bytes -ge 1KB) { return '{0:N2} KB' -f ($Bytes / 1KB) }
    return "$Bytes B"
}

function Get-FileCategory {
    param([string]$Extension)
    $ext = $Extension.ToLowerInvariant()
    foreach ($cat in $CategoryMap.Keys) {
        if ($CategoryMap[$cat] -contains $ext) { return $cat }
    }
    if ($ext -in @('.lnk', '.url')) { return 'Shortcuts' }
    return 'Others'
}

$ReservedCategoryFolders = @('Images', 'Documents', 'Videos', 'Audio', 'Archives', 'Installers', 'Code', 'Others', 'Folders', 'Shortcuts')

function Test-IsReservedFolder {
    param([string]$FolderName)
    if ($ReservedCategoryFolders -contains $FolderName) { return $true }
    if ($FolderName -match '^\d{4}-\d{2}$') { return $true }
    return $false
}

function Get-FolderCategory {
    param([System.IO.DirectoryInfo]$Directory, [string]$Strategy)
    if ($Strategy -eq 'Date') {
        return $Directory.LastWriteTime.ToString('yyyy-MM')
    }
    $innerFiles = @(Get-ChildItem -LiteralPath $Directory.FullName -File -Recurse -ErrorAction SilentlyContinue)
    if ($innerFiles.Count -eq 0) {
        return 'Folders'
    }
    $topCat = $innerFiles | Group-Object { Get-FileCategory $_.Extension } | Sort-Object Count -Descending | Select-Object -First 1
    if ($topCat -and ($topCat.Count / $innerFiles.Count) -ge 0.6 -and $topCat.Name -notin @('Others', 'Shortcuts')) {
        return $topCat.Name
    }
    return 'Folders'
}

function Get-UniqueDestinationPath {
    param([string]$TargetPath, [switch]$IsDirectory)
    if (-not (Test-Path -LiteralPath $TargetPath)) { return $TargetPath }
    $dir = Split-Path -Parent $TargetPath
    $leaf = Split-Path -Leaf $TargetPath
    if ($IsDirectory) {
        $base = $leaf
        $ext = ''
    } else {
        $base = [System.IO.Path]::GetFileNameWithoutExtension($TargetPath)
        $ext = [System.IO.Path]::GetExtension($TargetPath)
    }
    $counter = 1
    while ($true) {
        $candidate = Join-Path $dir ("{0}_{1}{2}" -f $base, $counter, $ext)
        if (-not (Test-Path -LiteralPath $candidate)) { return $candidate }
        $counter++
    }
}

# --- Build Form ---
$form = New-Object System.Windows.Forms.Form
$form.Text = '電腦檔案健檢與整理管理介面 (FileOrganizer)'
$form.Size = New-Object System.Drawing.Size(1020, 720)
$form.MinimumSize = New-Object System.Drawing.Size(860, 600)
$form.StartPosition = 'CenterScreen'
$form.Font = New-Object System.Drawing.Font('Microsoft JhengHei UI', 9.5)
$form.BackColor = [System.Drawing.Color]::FromArgb(245, 247, 250)

# --- Top Panel: Path & Options ---
$topPanel = New-Object System.Windows.Forms.Panel
$topPanel.Location = New-Object System.Drawing.Point(12, 12)
$topPanel.Size = New-Object System.Drawing.Size(980, 130)
$topPanel.Anchor = 'Top, Left, Right'
$topPanel.BackColor = [System.Drawing.Color]::White
$topPanel.BorderStyle = 'FixedSingle'
$form.Controls.Add($topPanel)

$lblPath = New-Object System.Windows.Forms.Label
$lblPath.Text = '目標資料夾：'
$lblPath.Location = New-Object System.Drawing.Point(14, 16)
$lblPath.AutoSize = $true
$topPanel.Controls.Add($lblPath)

$txtPath = New-Object System.Windows.Forms.TextBox
$txtPath.Text = [Environment]::GetFolderPath('Desktop')
$txtPath.Location = New-Object System.Drawing.Point(110, 12)
$txtPath.Size = New-Object System.Drawing.Size(540, 26)
$txtPath.Anchor = 'Top, Left, Right'
$topPanel.Controls.Add($txtPath)

$btnBrowse = New-Object System.Windows.Forms.Button
$btnBrowse.Text = '瀏覽...'
$btnBrowse.Location = New-Object System.Drawing.Point(658, 11)
$btnBrowse.Size = New-Object System.Drawing.Size(78, 28)
$btnBrowse.Anchor = 'Top, Right'
$topPanel.Controls.Add($btnBrowse)

$btnDesktop = New-Object System.Windows.Forms.Button
$btnDesktop.Text = '桌面'
$btnDesktop.Location = New-Object System.Drawing.Point(744, 11)
$btnDesktop.Size = New-Object System.Drawing.Size(70, 28)
$btnDesktop.Anchor = 'Top, Right'
$topPanel.Controls.Add($btnDesktop)

$btnDownloads = New-Object System.Windows.Forms.Button
$btnDownloads.Text = '下載'
$btnDownloads.Location = New-Object System.Drawing.Point(820, 11)
$btnDownloads.Size = New-Object System.Drawing.Size(70, 28)
$btnDownloads.Anchor = 'Top, Right'
$topPanel.Controls.Add($btnDownloads)

$btnDocs = New-Object System.Windows.Forms.Button
$btnDocs.Text = '文件'
$btnDocs.Location = New-Object System.Drawing.Point(896, 11)
$btnDocs.Size = New-Object System.Drawing.Size(70, 28)
$btnDocs.Anchor = 'Top, Right'
$topPanel.Controls.Add($btnDocs)

# Row 2: Options
$chkRecurse = New-Object System.Windows.Forms.CheckBox
$chkRecurse.Text = '含子資料夾'
$chkRecurse.Location = New-Object System.Drawing.Point(16, 52)
$chkRecurse.AutoSize = $true
$topPanel.Controls.Add($chkRecurse)

$chkIncludeFolders = New-Object System.Windows.Forms.CheckBox
$chkIncludeFolders.Text = '資料夾也分類'
$chkIncludeFolders.Checked = $true
$chkIncludeFolders.Location = New-Object System.Drawing.Point(118, 52)
$chkIncludeFolders.AutoSize = $true
$topPanel.Controls.Add($chkIncludeFolders)

$lblStrategy = New-Object System.Windows.Forms.Label
$lblStrategy.Text = '分類方式：'
$lblStrategy.Location = New-Object System.Drawing.Point(240, 54)
$lblStrategy.AutoSize = $true
$topPanel.Controls.Add($lblStrategy)

$cmbStrategy = New-Object System.Windows.Forms.ComboBox
$cmbStrategy.DropDownStyle = 'DropDownList'
$cmbStrategy.Location = New-Object System.Drawing.Point(312, 50)
$cmbStrategy.Size = New-Object System.Drawing.Size(175, 26)
[void]$cmbStrategy.Items.Add('依檔案類型 (Category)')
[void]$cmbStrategy.Items.Add('依修改年-月 (Date)')
$cmbStrategy.SelectedIndex = 0
$topPanel.Controls.Add($cmbStrategy)

$lblLarge = New-Object System.Windows.Forms.Label
$lblLarge.Text = '大檔門檻(MB)：'
$lblLarge.Location = New-Object System.Drawing.Point(502, 54)
$lblLarge.AutoSize = $true
$topPanel.Controls.Add($lblLarge)

$numLarge = New-Object System.Windows.Forms.NumericUpDown
$numLarge.Minimum = 1
$numLarge.Maximum = 100000
$numLarge.Value = 100
$numLarge.Location = New-Object System.Drawing.Point(606, 51)
$numLarge.Size = New-Object System.Drawing.Size(72, 26)
$topPanel.Controls.Add($numLarge)

$lblOld = New-Object System.Windows.Forms.Label
$lblOld.Text = '舊檔天數：'
$lblOld.Location = New-Object System.Drawing.Point(692, 54)
$lblOld.AutoSize = $true
$topPanel.Controls.Add($lblOld)

$numOld = New-Object System.Windows.Forms.NumericUpDown
$numOld.Minimum = 1
$numOld.Maximum = 3650
$numOld.Value = 180
$numOld.Location = New-Object System.Drawing.Point(768, 51)
$numOld.Size = New-Object System.Drawing.Size(72, 26)
$topPanel.Controls.Add($numOld)

# Row 3: Action Buttons
$btnAnalyze = New-Object System.Windows.Forms.Button
$btnAnalyze.Text = '🔍 健檢分析'
$btnAnalyze.Location = New-Object System.Drawing.Point(16, 88)
$btnAnalyze.Size = New-Object System.Drawing.Size(140, 32)
$btnAnalyze.BackColor = [System.Drawing.Color]::FromArgb(37, 99, 235)
$btnAnalyze.ForeColor = [System.Drawing.Color]::White
$btnAnalyze.FlatStyle = 'Flat'
$topPanel.Controls.Add($btnAnalyze)

$btnPreview = New-Object System.Windows.Forms.Button
$btnPreview.Text = '👁️ 預覽整理 (Dry-Run)'
$btnPreview.Location = New-Object System.Drawing.Point(168, 88)
$btnPreview.Size = New-Object System.Drawing.Size(170, 32)
$btnPreview.BackColor = [System.Drawing.Color]::FromArgb(234, 179, 8)
$btnPreview.ForeColor = [System.Drawing.Color]::Black
$btnPreview.FlatStyle = 'Flat'
$topPanel.Controls.Add($btnPreview)

$btnExecute = New-Object System.Windows.Forms.Button
$btnExecute.Text = '🚀 執行整理'
$btnExecute.Location = New-Object System.Drawing.Point(350, 88)
$btnExecute.Size = New-Object System.Drawing.Size(140, 32)
$btnExecute.BackColor = [System.Drawing.Color]::FromArgb(22, 163, 74)
$btnExecute.ForeColor = [System.Drawing.Color]::White
$btnExecute.FlatStyle = 'Flat'
$topPanel.Controls.Add($btnExecute)

$btnUndo = New-Object System.Windows.Forms.Button
$btnUndo.Text = '↩️ 還原上次整理'
$btnUndo.Location = New-Object System.Drawing.Point(502, 88)
$btnUndo.Size = New-Object System.Drawing.Size(150, 32)
$btnUndo.BackColor = [System.Drawing.Color]::FromArgb(100, 116, 139)
$btnUndo.ForeColor = [System.Drawing.Color]::White
$btnUndo.FlatStyle = 'Flat'
$topPanel.Controls.Add($btnUndo)

# --- Progress Panel ---
$progressPanel = New-Object System.Windows.Forms.Panel
$progressPanel.Location = New-Object System.Drawing.Point(12, 150)
$progressPanel.Size = New-Object System.Drawing.Size(980, 48)
$progressPanel.Anchor = 'Top, Left, Right'
$progressPanel.BackColor = [System.Drawing.Color]::White
$progressPanel.BorderStyle = 'FixedSingle'
$form.Controls.Add($progressPanel)

$lblStatus = New-Object System.Windows.Forms.Label
$lblStatus.Text = '就緒 — 請選擇資料夾並點擊「健檢分析」或「預覽整理」。'
$lblStatus.Location = New-Object System.Drawing.Point(12, 5)
$lblStatus.Size = New-Object System.Drawing.Size(880, 18)
$lblStatus.Anchor = 'Top, Left, Right'
$progressPanel.Controls.Add($lblStatus)

$lblPercent = New-Object System.Windows.Forms.Label
$lblPercent.Text = '0%'
$lblPercent.Location = New-Object System.Drawing.Point(910, 5)
$lblPercent.Size = New-Object System.Drawing.Size(58, 18)
$lblPercent.TextAlign = 'MiddleRight'
$lblPercent.Anchor = 'Top, Right'
$progressPanel.Controls.Add($lblPercent)

$progressBar = New-Object System.Windows.Forms.ProgressBar
$progressBar.Location = New-Object System.Drawing.Point(12, 25)
$progressBar.Size = New-Object System.Drawing.Size(954, 16)
$progressBar.Minimum = 0
$progressBar.Maximum = 100
$progressBar.Style = 'Continuous'
$progressBar.Anchor = 'Top, Left, Right'
$progressPanel.Controls.Add($progressBar)

# --- TabControl ---
$tabs = New-Object System.Windows.Forms.TabControl
$tabs.Location = New-Object System.Drawing.Point(12, 206)
$tabs.Size = New-Object System.Drawing.Size(980, 462)
$tabs.Anchor = 'Top, Bottom, Left, Right'
$form.Controls.Add($tabs)

function New-StyledGrid {
    $grid = New-Object System.Windows.Forms.DataGridView
    $grid.AllowUserToAddRows = $false
    $grid.AllowUserToDeleteRows = $false
    $grid.ReadOnly = $true
    $grid.SelectionMode = 'FullRowSelect'
    $grid.MultiSelect = $false
    $grid.AutoSizeColumnsMode = 'Fill'
    $grid.RowHeadersVisible = $false
    $grid.BackgroundColor = [System.Drawing.Color]::White
    $grid.BorderStyle = 'None'
    return $grid
}

# Tab 1: Overview & Categories
$tabOverview = New-Object System.Windows.Forms.TabPage
$tabOverview.Text = '總覽與分類統計'
$tabs.TabPages.Add($tabOverview)

$lblSummary = New-Object System.Windows.Forms.Label
$lblSummary.Text = '尚未掃描。'
$lblSummary.Location = New-Object System.Drawing.Point(12, 12)
$lblSummary.Size = New-Object System.Drawing.Size(940, 44)
$lblSummary.Anchor = 'Top, Left, Right'
$lblSummary.Font = New-Object System.Drawing.Font('Microsoft JhengHei UI', 10, [System.Drawing.FontStyle]::Bold)
$tabOverview.Controls.Add($lblSummary)

$gridCategory = New-StyledGrid
$gridCategory.Location = New-Object System.Drawing.Point(12, 62)
$gridCategory.Size = New-Object System.Drawing.Size(946, 360)
$gridCategory.Anchor = 'Top, Bottom, Left, Right'
[void]$gridCategory.Columns.Add('Category', '檔案類別')
[void]$gridCategory.Columns.Add('Count', '檔案數量')
[void]$gridCategory.Columns.Add('Size', '總容量')
$tabOverview.Controls.Add($gridCategory)

# Tab 2: Large & Old Files
$tabLargeOld = New-Object System.Windows.Forms.TabPage
$tabLargeOld.Text = '大檔與舊檔'
$tabs.TabPages.Add($tabLargeOld)

$gridLargeOld = New-StyledGrid
$gridLargeOld.Location = New-Object System.Drawing.Point(12, 12)
$gridLargeOld.Size = New-Object System.Drawing.Size(946, 372)
$gridLargeOld.Anchor = 'Top, Bottom, Left, Right'
[void]$gridLargeOld.Columns.Add('Tag', '類型')
[void]$gridLargeOld.Columns.Add('Name', '檔案名稱')
[void]$gridLargeOld.Columns.Add('Size', '容量')
[void]$gridLargeOld.Columns.Add('Modified', '最後修改')
[void]$gridLargeOld.Columns.Add('Path', '完整路徑')
$tabLargeOld.Controls.Add($gridLargeOld)

$btnOpenLargeOld = New-Object System.Windows.Forms.Button
$btnOpenLargeOld.Text = '📂 開啟所在資料夾'
$btnOpenLargeOld.Location = New-Object System.Drawing.Point(12, 392)
$btnOpenLargeOld.Size = New-Object System.Drawing.Size(150, 30)
$btnOpenLargeOld.Anchor = 'Bottom, Left'
$tabLargeOld.Controls.Add($btnOpenLargeOld)

$btnTrashLargeOld = New-Object System.Windows.Forms.Button
$btnTrashLargeOld.Text = '🗑️ 移至資源回收筒'
$btnTrashLargeOld.Location = New-Object System.Drawing.Point(172, 392)
$btnTrashLargeOld.Size = New-Object System.Drawing.Size(150, 30)
$btnTrashLargeOld.Anchor = 'Bottom, Left'
$tabLargeOld.Controls.Add($btnTrashLargeOld)

# Tab 3: Duplicates
$tabDuplicates = New-Object System.Windows.Forms.TabPage
$tabDuplicates.Text = '重複檔案'
$tabs.TabPages.Add($tabDuplicates)

$gridDuplicates = New-StyledGrid
$gridDuplicates.Location = New-Object System.Drawing.Point(12, 12)
$gridDuplicates.Size = New-Object System.Drawing.Size(946, 372)
$gridDuplicates.Anchor = 'Top, Bottom, Left, Right'
[void]$gridDuplicates.Columns.Add('Group', '組別')
[void]$gridDuplicates.Columns.Add('Wasted', '可釋放空間')
[void]$gridDuplicates.Columns.Add('Name', '檔案名稱')
[void]$gridDuplicates.Columns.Add('Path', '完整路徑')
$tabDuplicates.Controls.Add($gridDuplicates)

$btnOpenDup = New-Object System.Windows.Forms.Button
$btnOpenDup.Text = '📂 開啟所在資料夾'
$btnOpenDup.Location = New-Object System.Drawing.Point(12, 392)
$btnOpenDup.Size = New-Object System.Drawing.Size(150, 30)
$btnOpenDup.Anchor = 'Bottom, Left'
$tabDuplicates.Controls.Add($btnOpenDup)

$btnTrashDup = New-Object System.Windows.Forms.Button
$btnTrashDup.Text = '🗑️ 移至資源回收筒'
$btnTrashDup.Location = New-Object System.Drawing.Point(172, 392)
$btnTrashDup.Size = New-Object System.Drawing.Size(150, 30)
$btnTrashDup.Anchor = 'Bottom, Left'
$tabDuplicates.Controls.Add($btnTrashDup)

# Tab 4: Organize Preview / Moves
$tabOrganize = New-Object System.Windows.Forms.TabPage
$tabOrganize.Text = '整理預覽與異動紀錄'
$tabs.TabPages.Add($tabOrganize)

$gridOrganize = New-StyledGrid
$gridOrganize.Location = New-Object System.Drawing.Point(12, 12)
$gridOrganize.Size = New-Object System.Drawing.Size(946, 410)
$gridOrganize.Anchor = 'Top, Bottom, Left, Right'
[void]$gridOrganize.Columns.Add('Status', '狀態')
[void]$gridOrganize.Columns.Add('Category', '目標分類')
[void]$gridOrganize.Columns.Add('Source', '來源路徑')
[void]$gridOrganize.Columns.Add('Destination', '目標路徑')
$tabOrganize.Controls.Add($gridOrganize)

# --- Helper Functions for UI ---
function Set-Progress {
    param([int]$Percent, [string]$Text)
    $clamped = [Math]::Max(0, [Math]::Min(100, $Percent))
    $progressBar.Value = $clamped
    $lblPercent.Text = "$clamped%"
    $lblStatus.Text = $Text
    [System.Windows.Forms.Application]::DoEvents()
}

function Set-ButtonsEnabled {
    param([bool]$Enabled)
    $btnAnalyze.Enabled = $Enabled
    $btnPreview.Enabled = $Enabled
    $btnExecute.Enabled = $Enabled
    $btnUndo.Enabled = $Enabled
    [System.Windows.Forms.Application]::DoEvents()
}

function Get-GuiTargetFiles {
    param([string]$TargetPath, [bool]$Recurse)
    if (-not (Test-Path -LiteralPath $TargetPath)) {
        [System.Windows.Forms.MessageBox]::Show("找不到資料夾：$TargetPath", '錯誤', 'OK', 'Error') | Out-Null
        return $null
    }
    Set-Progress -Percent 5 -Text "正在掃描資料夾：$TargetPath ..."
    $gciParams = @{
        LiteralPath = $TargetPath
        File        = $true
        ErrorAction = 'SilentlyContinue'
    }
    if ($Recurse) { $gciParams['Recurse'] = $true }
    $raw = @(Get-ChildItem @gciParams)
    $list = [System.Collections.Generic.List[System.IO.FileInfo]]::new()
    foreach ($f in $raw) {
        try {
            if ($f.Attributes -band [System.IO.FileAttributes]::Hidden -or
                $f.Attributes -band [System.IO.FileAttributes]::System) { continue }
            if ($f.Name -in @('desktop.ini', 'Thumbs.db', '.DS_Store')) { continue }
            if ($f.Extension.ToLowerInvariant() -in @('.lnk', '.url')) { continue }
            $list.Add($f)
        } catch {}
    }
    return $list
}

function Get-GuiTargetFolders {
    param([string]$TargetPath)
    $raw = @(Get-ChildItem -LiteralPath $TargetPath -Directory -ErrorAction SilentlyContinue)
    $list = [System.Collections.Generic.List[System.IO.DirectoryInfo]]::new()
    foreach ($d in $raw) {
        try {
            if ($d.Attributes -band [System.IO.FileAttributes]::Hidden -or
                $d.Attributes -band [System.IO.FileAttributes]::System) { continue }
            if ($d.Name.StartsWith('.')) { continue }
            if (Test-IsReservedFolder $d.Name) { continue }
            $list.Add($d)
        } catch {}
    }
    return $list
}

function Open-SelectedFolder {
    param([System.Windows.Forms.DataGridView]$Grid, [string]$PathColName)
    if ($Grid.SelectedRows.Count -eq 0) { return }
    $filePath = $Grid.SelectedRows[0].Cells[$PathColName].Value
    if ($filePath -and (Test-Path -LiteralPath $filePath)) {
        Start-Process 'explorer.exe' -ArgumentList "/select,`"$filePath`""
    }
}

function Send-SelectedToRecycleBin {
    param([System.Windows.Forms.DataGridView]$Grid, [string]$PathColName)
    if ($Grid.SelectedRows.Count -eq 0) { return }
    $row = $Grid.SelectedRows[0]
    $filePath = $row.Cells[$PathColName].Value
    if (-not $filePath -or -not (Test-Path -LiteralPath $filePath)) { return }

    $confirm = [System.Windows.Forms.MessageBox]::Show(
        "確定要將以下檔案移至資源回收筒嗎？`n`n$filePath",
        '確認刪除至資源回收筒',
        'YesNo',
        'Warning'
    )
    if ($confirm -eq 'Yes') {
        [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteFile(
            $filePath,
            [Microsoft.VisualBasic.FileIO.UIOption]::OnlyErrorDialogs,
            [Microsoft.VisualBasic.FileIO.RecycleOption]::SendToRecycleBin
        )
        $Grid.Rows.Remove($row)
        Set-Progress -Percent 100 -Text "已移至資源回收筒：$filePath"
    }
}

# --- Event Handlers ---
$btnBrowse.Add_Click({
    $dlg = New-Object System.Windows.Forms.FolderBrowserDialog
    $dlg.Description = '請選擇要整理或健檢的資料夾'
    if (Test-Path -LiteralPath $txtPath.Text) { $dlg.SelectedPath = $txtPath.Text }
    if ($dlg.ShowDialog($form) -eq 'OK') {
        $txtPath.Text = $dlg.SelectedPath
    }
})

$btnDesktop.Add_Click({ $txtPath.Text = [Environment]::GetFolderPath('Desktop') })
$btnDownloads.Add_Click({ $txtPath.Text = Join-Path $env:USERPROFILE 'Downloads' })
$btnDocs.Add_Click({ $txtPath.Text = [Environment]::GetFolderPath('MyDocuments') })

$btnOpenLargeOld.Add_Click({ Open-SelectedFolder -Grid $gridLargeOld -PathColName 'Path' })
$btnTrashLargeOld.Add_Click({ Send-SelectedToRecycleBin -Grid $gridLargeOld -PathColName 'Path' })
$btnOpenDup.Add_Click({ Open-SelectedFolder -Grid $gridDuplicates -PathColName 'Path' })
$btnTrashDup.Add_Click({ Send-SelectedToRecycleBin -Grid $gridDuplicates -PathColName 'Path' })

$btnAnalyze.Add_Click({
    Set-ButtonsEnabled $false
    try {
        $target = $txtPath.Text.Trim().Trim('"')
        $files = Get-GuiTargetFiles -TargetPath $target -Recurse $chkRecurse.Checked
        if ($null -eq $files) { return }

        $gridCategory.Rows.Clear()
        $gridLargeOld.Rows.Clear()
        $gridDuplicates.Rows.Clear()

        $totalBytes = ($files | Measure-Object -Property Length -Sum).Sum
        if ($null -eq $totalBytes) { $totalBytes = 0 }

        Set-Progress -Percent 20 -Text "正在統計檔案類型 ($($files.Count) 個檔案)..."
        $byCat = $files | Group-Object { Get-FileCategory $_.Extension } | ForEach-Object {
            $sum = ($_.Group | Measure-Object -Property Length -Sum).Sum
            [PSCustomObject]@{ Category = $_.Name; Count = $_.Count; Bytes = [long]$sum }
        } | Sort-Object Bytes -Descending

        foreach ($c in $byCat) {
            [void]$gridCategory.Rows.Add($c.Category, $c.Count, (Format-ByteSize $c.Bytes))
        }

        Set-Progress -Percent 40 -Text '正在篩選大檔案與久未修改檔案...'
        $largeBytes = [long]$numLarge.Value * 1MB
        $cutoff = (Get-Date).AddDays(-[int]$numOld.Value)

        $largeCount = 0
        $oldCount = 0
        foreach ($f in ($files | Sort-Object Length -Descending)) {
            $isLarge = $f.Length -ge $largeBytes
            $isOld = $f.LastWriteTime -lt $cutoff
            if ($isLarge -or $isOld) {
                if ($isLarge) { $largeCount++ }
                if ($isOld) { $oldCount++ }
                $tag = if ($isLarge -and $isOld) { '大檔 + 舊檔' } elseif ($isLarge) { '大檔' } else { '舊檔' }
                [void]$gridLargeOld.Rows.Add($tag, $f.Name, (Format-ByteSize $f.Length), $f.LastWriteTime.ToString('yyyy-MM-dd'), $f.FullName)
            }
        }

        # Duplicate detection with live progress
        $sizeGroups = @($files | Where-Object { $_.Length -gt 0 } | Group-Object Length | Where-Object { $_.Count -gt 1 })
        $totalCandidates = ($sizeGroups | ForEach-Object { $_.Count } | Measure-Object -Sum).Sum
        if ($null -eq $totalCandidates) { $totalCandidates = 0 }

        $dupGroupCount = 0
        $processed = 0
        foreach ($sg in $sizeGroups) {
            $hashed = foreach ($file in $sg.Group) {
                $processed++
                if ($totalCandidates -gt 0) {
                    $pct = 45 + [int](($processed / $totalCandidates) * 50)
                    Set-Progress -Percent $pct -Text "正在比對重複檔案 ($processed / $totalCandidates)：$($file.Name)"
                }
                try {
                    $h = (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash
                    [PSCustomObject]@{ Hash = $h; File = $file }
                } catch {}
            }
            $hashGroups = $hashed | Group-Object Hash | Where-Object { $_.Count -gt 1 }
            foreach ($hg in $hashGroups) {
                $dupGroupCount++
                $wasted = Format-ByteSize ($hg.Group[0].File.Length * ($hg.Count - 1))
                foreach ($item in $hg.Group) {
                    [void]$gridDuplicates.Rows.Add("組 #$dupGroupCount", $wasted, $item.File.Name, $item.File.FullName)
                }
            }
        }

        $lblSummary.Text = "掃描路徑：$target`n總檔案數：$($files.Count) 個  |  總容量：$(Format-ByteSize $totalBytes)  |  大檔：$largeCount 個  |  舊檔：$oldCount 個  |  重複組數：$dupGroupCount 組"
        $tabs.SelectedTab = $tabOverview
        Set-Progress -Percent 100 -Text "健檢分析完成！共掃描 $($files.Count) 個檔案。"
    } catch {
        Set-Progress -Percent 0 -Text "分析時發生錯誤：$($_.Exception.Message)"
        [System.Windows.Forms.MessageBox]::Show("健檢分析發生錯誤：`n$($_.Exception.Message)", '錯誤', 'OK', 'Error') | Out-Null
    } finally {
        Set-ButtonsEnabled $true
    }
})

function Invoke-GuiOrganize {
    param([bool]$DoExecute)
    Set-ButtonsEnabled $false
    try {
        $target = $txtPath.Text.Trim().Trim('"')
        $includeFolders = $chkIncludeFolders.Checked
        # When organizing folders too, scan top-level files so nested files inside moved folders don't conflict
        $scanRecurse = $chkRecurse.Checked -and (-not $includeFolders)
        $files = Get-GuiTargetFiles -TargetPath $target -Recurse $scanRecurse
        if ($null -eq $files) { return }

        $folders = if ($includeFolders) { Get-GuiTargetFolders -TargetPath $target } else { [System.Collections.Generic.List[System.IO.DirectoryInfo]]::new() }

        $strategy = if ($cmbStrategy.SelectedIndex -eq 1) { 'Date' } else { 'Category' }
        $gridOrganize.Rows.Clear()
        $planned = [System.Collections.Generic.List[object]]::new()

        Set-Progress -Percent 15 -Text '正在規劃檔案與資料夾分類路徑...'
        foreach ($f in $files) {
            $sub = if ($strategy -eq 'Date') { $f.LastWriteTime.ToString('yyyy-MM') } else { Get-FileCategory $f.Extension }
            $destDir = Join-Path $f.DirectoryName $sub
            if ($f.DirectoryName.TrimEnd('\') -eq $destDir.TrimEnd('\')) { continue }
            $planned.Add([PSCustomObject]@{
                IsDirectory = $false
                Source      = $f.FullName
                DestDir     = $destDir
                DestPath    = (Join-Path $destDir $f.Name)
                Category    = $sub
            })
        }

        foreach ($d in $folders) {
            $sub = Get-FolderCategory -Directory $d -Strategy $strategy
            $destDir = Join-Path $d.Parent.FullName $sub
            if ($d.FullName.TrimEnd('\') -eq $destDir.TrimEnd('\')) { continue }
            $planned.Add([PSCustomObject]@{
                IsDirectory = $true
                Source      = $d.FullName
                DestDir     = $destDir
                DestPath    = (Join-Path $destDir $d.Name)
                Category    = "[資料夾] $sub"
            })
        }

        if ($planned.Count -eq 0) {
            $tabs.SelectedTab = $tabOrganize
            Set-Progress -Percent 100 -Text '沒有需要移動的檔案或資料夾。'
            return
        }

        if (-not $DoExecute) {
            $i = 0
            foreach ($m in $planned) {
                $i++
                if ($i % 10 -eq 0 -or $i -eq $planned.Count) {
                    $pct = 20 + [int](($i / $planned.Count) * 80)
                    Set-Progress -Percent $pct -Text "正在產生預覽 ($i / $($planned.Count))..."
                }
                [void]$gridOrganize.Rows.Add('預覽 (Dry-Run)', $m.Category, $m.Source, $m.DestPath)
            }
            $tabs.SelectedTab = $tabOrganize
            Set-Progress -Percent 100 -Text "預覽完成：共 $($planned.Count) 個項目待整理（尚未移動）。"
            return
        }

        $confirm = [System.Windows.Forms.MessageBox]::Show(
            "即將移動 $($planned.Count) 個項目（含檔案與資料夾）到對應分類資料夾，並產生還原紀錄。確定要執行嗎？",
            '確認執行整理',
            'YesNo',
            'Question'
        )
        if ($confirm -ne 'Yes') {
            Set-Progress -Percent 0 -Text '已取消執行整理。'
            return
        }

        $executed = [System.Collections.Generic.List[object]]::new()
        $skipped = 0
        $i = 0
        foreach ($m in $planned) {
            $i++
            $pct = 20 + [int](($i / $planned.Count) * 80)
            Set-Progress -Percent $pct -Text "正在移動 ($i / $($planned.Count))：$(Split-Path -Leaf $m.Source)"
            try {
                if (-not (Test-Path -LiteralPath $m.DestDir)) {
                    New-Item -ItemType Directory -Path $m.DestDir -Force -ErrorAction Stop | Out-Null
                }
                $finalDest = Get-UniqueDestinationPath -TargetPath $m.DestPath -IsDirectory:$m.IsDirectory
                Move-Item -LiteralPath $m.Source -Destination $finalDest -ErrorAction Stop
                $executed.Add([PSCustomObject]@{
                    Source      = $m.Source
                    Destination = $finalDest
                    Timestamp   = (Get-Date).ToString('o')
                })
                [void]$gridOrganize.Rows.Add('已移動', $m.Category, $m.Source, $finalDest)
            } catch {
                $skipped++
                [void]$gridOrganize.Rows.Add("跳過 ($($_.Exception.Message))", $m.Category, $m.Source, $m.DestPath)
            }
        }

        if ($executed.Count -gt 0) {
            $logDir = Join-Path $ScriptRoot 'logs'
            if (-not (Test-Path -LiteralPath $logDir)) {
                New-Item -ItemType Directory -Path $logDir -Force | Out-Null
            }
            $logFile = Join-Path $logDir ("move-log-{0}.json" -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
            $executed | ConvertTo-Json -Depth 3 | Set-Content -LiteralPath $logFile -Encoding UTF8
        }

        $tabs.SelectedTab = $tabOrganize
        $skipMsg = if ($skipped -gt 0) { "，跳過 $skipped 個（無權限或使用中）" } else { '' }
        Set-Progress -Percent 100 -Text "整理完成！已移動 $($executed.Count) 個項目${skipMsg}。"
    } catch {
        Set-Progress -Percent 0 -Text "整理時發生錯誤：$($_.Exception.Message)"
        [System.Windows.Forms.MessageBox]::Show("整理時發生錯誤：`n$($_.Exception.Message)", '錯誤', 'OK', 'Error') | Out-Null
    } finally {
        Set-ButtonsEnabled $true
    }
}

$btnPreview.Add_Click({ Invoke-GuiOrganize -DoExecute $false })
$btnExecute.Add_Click({ Invoke-GuiOrganize -DoExecute $true })

$btnUndo.Add_Click({
    $logDir = Join-Path $ScriptRoot 'logs'
    if (-not (Test-Path -LiteralPath $logDir)) {
        [System.Windows.Forms.MessageBox]::Show('找不到任何還原紀錄 (logs 資料夾不存在)。', '提示', 'OK', 'Information') | Out-Null
        return
    }
    $latestLog = Get-ChildItem -LiteralPath $logDir -Filter 'move-log-*.json' | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if (-not $latestLog) {
        [System.Windows.Forms.MessageBox]::Show('找不到任何還原紀錄檔。', '提示', 'OK', 'Information') | Out-Null
        return
    }

    $confirm = [System.Windows.Forms.MessageBox]::Show(
        "確定要使用以下紀錄還原上次整理的檔案嗎？`n`n$($latestLog.Name)",
        '確認還原',
        'YesNo',
        'Question'
    )
    if ($confirm -ne 'Yes') { return }

    Set-ButtonsEnabled $false
    try {
        $entries = @(Get-Content -LiteralPath $latestLog.FullName -Raw -Encoding UTF8 | ConvertFrom-Json)
        [array]::Reverse($entries)
        $gridOrganize.Rows.Clear()
        $restored = 0
        $i = 0
        foreach ($item in $entries) {
            $i++
            $pct = [int](($i / [Math]::Max(1, $entries.Count)) * 100)
            Set-Progress -Percent $pct -Text "正在還原 ($i / $($entries.Count))..."
            if (Test-Path -LiteralPath $item.Destination) {
                try {
                    $isDir = Test-Path -LiteralPath $item.Destination -PathType Container
                    $parent = Split-Path -Parent $item.Source
                    if (-not (Test-Path -LiteralPath $parent)) { New-Item -ItemType Directory -Path $parent -Force -ErrorAction Stop | Out-Null }
                    $target = Get-UniqueDestinationPath -TargetPath $item.Source -IsDirectory:$isDir
                    Move-Item -LiteralPath $item.Destination -Destination $target -ErrorAction Stop
                    $restored++
                    [void]$gridOrganize.Rows.Add('已還原', '-', $item.Destination, $target)
                } catch {
                    [void]$gridOrganize.Rows.Add("還原失敗 ($($_.Exception.Message))", '-', $item.Destination, $item.Source)
                }
            }
        }
        $tabs.SelectedTab = $tabOrganize
        Set-Progress -Percent 100 -Text "還原完成！共還原 $restored 個項目。"
    } catch {
        Set-Progress -Percent 0 -Text "還原時發生錯誤：$($_.Exception.Message)"
        [System.Windows.Forms.MessageBox]::Show("還原時發生錯誤：`n$($_.Exception.Message)", '錯誤', 'OK', 'Error') | Out-Null
    } finally {
        Set-ButtonsEnabled $true
    }
})

[void]$form.ShowDialog()
