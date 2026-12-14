<#
.SYNOPSIS
    Automated PC file health-check (健檢分析) and organization (整理) script.

.DESCRIPTION
    Supports two main modes:
      - Analyze  : Scans target folder(s) for space usage, file type distribution,
                   large files, old/unused files, empty folders, and duplicate files.
      - Organize : Categorizes files by Type (Category) or Year-Month (Date).
                   Runs in Dry-Run preview mode by default; pass -Execute to move files.
                   Generates an undo log so moves can be reverted with -UndoLog.

.EXAMPLE
    .\FileOrganizer.ps1
    .\FileOrganizer.ps1 -PickFolder -Mode Analyze
    .\FileOrganizer.ps1 -Path "$env:USERPROFILE\Desktop" -Mode Analyze
    .\FileOrganizer.ps1 -Path "$env:USERPROFILE\Downloads" -Mode Organize
    .\FileOrganizer.ps1 -Path "$env:USERPROFILE\Downloads" -Mode Organize -Execute
    .\FileOrganizer.ps1 -UndoLog ".\logs\move-log-20261207-215500.json"
#>

[CmdletBinding()]
param(
    [string[]]$Path = @([Environment]::GetFolderPath('Desktop')),

    [ValidateSet('Analyze', 'Organize')]
    [string]$Mode = 'Analyze',

    [ValidateSet('Category', 'Date')]
    [string]$Strategy = 'Category',

    [switch]$Execute,

    [switch]$Recurse,

    [switch]$IncludeShortcuts,

    [switch]$IncludeFolders,

    [switch]$PickFolder,

    [switch]$Interactive,

    [int]$LargeFileMB = 100,

    [int]$OldDays = 180,

    [int]$TopN = 15,

    [string]$DestinationRoot,

    [string]$ReportPath,

    [string]$UndoLog
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Continue'

# Category mapping by file extension (lowercase, with leading dot)
$CategoryMap = @{
    'Images'      = @('.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp', '.svg', '.heic', '.ico', '.tiff', '.raw')
    'Documents'   = @('.pdf', '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx', '.txt', '.md', '.csv', '.rtf', '.odt', '.ods', '.odp')
    'Videos'      = @('.mp4', '.mkv', '.avi', '.mov', '.wmv', '.flv', '.webm', '.m4v')
    'Audio'       = @('.mp3', '.wav', '.flac', '.aac', '.ogg', '.m4a', '.wma')
    'Archives'    = @('.zip', '.rar', '.7z', '.tar', '.gz', '.bz2', '.xz', '.iso')
    'Installers'  = @('.exe', '.msi', '.msix', '.appx', '.dmg', '.pkg', '.deb')
    'Code'        = @('.py', '.js', '.ts', '.jsx', '.tsx', '.html', '.css', '.json', '.xml', '.yaml', '.yml', '.ps1', '.sh', '.bat', '.cmd', '.sql', '.c', '.cpp', '.h', '.java', '.go', '.rs')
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
        if ($CategoryMap[$cat] -contains $ext) {
            return $cat
        }
    }
    if ($ext -in @('.lnk', '.url')) {
        return 'Shortcuts'
    }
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
    if ($innerFiles.Count -eq 0) { return 'Folders' }
    $topCat = $innerFiles | Group-Object { Get-FileCategory $_.Extension } | Sort-Object Count -Descending | Select-Object -First 1
    if ($topCat -and ($topCat.Count / $innerFiles.Count) -ge 0.6 -and $topCat.Name -notin @('Others', 'Shortcuts')) {
        return $topCat.Name
    }
    return 'Folders'
}

function Get-UniqueDestinationPath {
    param([string]$TargetPath, [switch]$IsDirectory)
    if (-not (Test-Path -LiteralPath $TargetPath)) {
        return $TargetPath
    }
    $dir = Split-Path -Parent $TargetPath
    if ($IsDirectory) {
        $base = Split-Path -Leaf $TargetPath
        $ext = ''
    } else {
        $base = [System.IO.Path]::GetFileNameWithoutExtension($TargetPath)
        $ext = [System.IO.Path]::GetExtension($TargetPath)
    }
    $counter = 1
    while ($true) {
        $candidate = Join-Path $dir ("{0}_{1}{2}" -f $base, $counter, $ext)
        if (-not (Test-Path -LiteralPath $candidate)) {
            return $candidate
        }
        $counter++
    }
}

function Invoke-UndoMoves {
    param([string]$LogFile)
    if (-not (Test-Path -LiteralPath $LogFile)) {
        throw "Undo log not found: $LogFile"
    }
    $entries = Get-Content -LiteralPath $LogFile -Raw -Encoding UTF8 | ConvertFrom-Json
    if (-not $entries) {
        Write-Host 'No move entries found in undo log.' -ForegroundColor Yellow
        return
    }

    # Reverse order in case of nested operations
    $list = @($entries)
    [array]::Reverse($list)
    $restored = 0
    foreach ($item in $list) {
        if (Test-Path -LiteralPath $item.Destination) {
            $parentDir = Split-Path -Parent $item.Source
            if (-not (Test-Path -LiteralPath $parentDir)) {
                New-Item -ItemType Directory -Path $parentDir -Force | Out-Null
            }
            $target = Get-UniqueDestinationPath -TargetPath $item.Source
            Move-Item -LiteralPath $item.Destination -Destination $target
            $restored++
            Write-Host "[RESTORED] $($item.Destination) -> $target" -ForegroundColor Green
        } else {
            Write-Warning "Missing file, skipped: $($item.Destination)"
        }
    }
    Write-Host "`nUndo complete. Restored $restored file(s)." -ForegroundColor Cyan
}

function Get-TargetFiles {
    param(
        [string[]]$TargetPaths,
        [switch]$SearchRecurse,
        [switch]$KeepShortcuts
    )
    $allFiles = [System.Collections.Generic.List[System.IO.FileInfo]]::new()
    foreach ($p in $TargetPaths) {
        if (-not (Test-Path -LiteralPath $p)) {
            Write-Warning "Path not found, skipping: $p"
            continue
        }
        $gciParams = @{
            LiteralPath = $p
            File        = $true
            ErrorAction = 'SilentlyContinue'
        }
        if ($SearchRecurse) {
            $gciParams['Recurse'] = $true
        }
        $items = Get-ChildItem @gciParams
        foreach ($f in $items) {
            # Always skip hidden/system files like desktop.ini or thumbs.db
            if ($f.Attributes -band [System.IO.FileAttributes]::Hidden -or
                $f.Attributes -band [System.IO.FileAttributes]::System) {
                continue
            }
            if ($f.Name -in @('desktop.ini', 'Thumbs.db', '.DS_Store')) {
                continue
            }
            if (-not $KeepShortcuts -and $f.Extension.ToLowerInvariant() -in @('.lnk', '.url')) {
                continue
            }
            $allFiles.Add($f)
        }
    }
    return $allFiles
}

function Invoke-HealthCheck {
    param(
        [string[]]$TargetPaths,
        [System.Collections.Generic.List[System.IO.FileInfo]]$Files,
        [int]$LargeMB,
        [int]$StaleDays,
        [int]$Limit,
        [string]$OutReport
    )

    $totalBytes = ($Files | Measure-Object -Property Length -Sum).Sum
    if ($null -eq $totalBytes) { $totalBytes = 0 }

    $cutoffDate = (Get-Date).AddDays(-$StaleDays)
    $largeBytes = [long]$LargeMB * 1MB

    $largeFiles = $Files | Where-Object { $_.Length -ge $largeBytes } | Sort-Object Length -Descending
    $oldFiles = $Files | Where-Object { $_.LastWriteTime -lt $cutoffDate } | Sort-Object LastWriteTime

    # Category summary
    $byCategory = $Files | Group-Object { Get-FileCategory $_.Extension } | ForEach-Object {
        $sum = ($_.Group | Measure-Object -Property Length -Sum).Sum
        [PSCustomObject]@{
            Category = $_.Name
            Count    = $_.Count
            SizeBytes = [long]$sum
            Size     = Format-ByteSize $sum
        }
    } | Sort-Object SizeBytes -Descending

    # Duplicate detection: group by Length > 0 first, then compute SHA256 only for size collisions
    $sizeGroups = @($Files | Where-Object { $_.Length -gt 0 } | Group-Object Length | Where-Object { $_.Count -gt 1 })
    $duplicateGroups = [System.Collections.Generic.List[object]]::new()
    $totalHashCandidates = ($sizeGroups | ForEach-Object { $_.Count } | Measure-Object -Sum).Sum
    if ($null -eq $totalHashCandidates) { $totalHashCandidates = 0 }
    $hashedCount = 0
    foreach ($sg in $sizeGroups) {
        $hashed = foreach ($file in $sg.Group) {
            $hashedCount++
            if ($totalHashCandidates -gt 0) {
                $pct = [int](($hashedCount / $totalHashCandidates) * 100)
                Write-Progress -Activity '健檢分析：比對重複檔案 (SHA-256)' -Status "$hashedCount / $totalHashCandidates - $($file.Name)" -PercentComplete $pct
            }
            try {
                $h = (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash
                [PSCustomObject]@{ Hash = $h; File = $file }
            } catch {
                # Skip files locked by another process
            }
        }
        $hashGroups = $hashed | Group-Object Hash | Where-Object { $_.Count -gt 1 }
        foreach ($hg in $hashGroups) {
            $duplicateGroups.Add([PSCustomObject]@{
                Hash       = $hg.Name
                Count      = $hg.Count
                SizeEach   = $hg.Group[0].File.Length
                WastedSize = $hg.Group[0].File.Length * ($hg.Count - 1)
                Paths      = $hg.Group | ForEach-Object { $_.File.FullName }
            })
        }
    }
    Write-Progress -Activity '健檢分析：比對重複檔案 (SHA-256)' -Completed
    $duplicateGroups = $duplicateGroups | Sort-Object WastedSize -Descending

    # Empty folders
    $emptyFolders = [System.Collections.Generic.List[string]]::new()
    foreach ($p in $TargetPaths) {
        if (Test-Path -LiteralPath $p) {
            Get-ChildItem -LiteralPath $p -Directory -Recurse -ErrorAction SilentlyContinue | ForEach-Object {
                $children = @(Get-ChildItem -LiteralPath $_.FullName -Force -ErrorAction SilentlyContinue)
                if ($children.Count -eq 0) {
                    $emptyFolders.Add($_.FullName)
                }
            }
        }
    }

    # Console summary
    Write-Host "`n================ PC FILE HEALTH CHECK ================" -ForegroundColor Cyan
    Write-Host ("Scanned Paths : {0}" -f ($TargetPaths -join ', '))
    Write-Host ("Total Files   : {0}" -f $Files.Count)
    Write-Host ("Total Size    : {0}" -f (Format-ByteSize $totalBytes))
    Write-Host ("Large (>= {0} MB): {1}" -f $LargeMB, @($largeFiles).Count)
    Write-Host ("Old   (> {0} days): {1}" -f $StaleDays, @($oldFiles).Count)
    Write-Host ("Duplicate Sets: {0}" -f @($duplicateGroups).Count)
    Write-Host ("Empty Folders : {0}" -f $emptyFolders.Count)

    if ($byCategory) {
        Write-Host "`n--- Breakdown by Category ---" -ForegroundColor Yellow
        $byCategory | Format-Table Category, Count, Size -AutoSize | Out-String | Write-Host
    }

    if ($largeFiles) {
        Write-Host "--- Top Large Files (>= $LargeMB MB) ---" -ForegroundColor Yellow
        $largeFiles | Select-Object -First $Limit | ForEach-Object {
            [PSCustomObject]@{
                Size = Format-ByteSize $_.Length
                Modified = $_.LastWriteTime.ToString('yyyy-MM-dd')
                Path = $_.FullName
            }
        } | Format-Table -AutoSize | Out-String | Write-Host
    }

    if ($duplicateGroups) {
        Write-Host "--- Top Duplicate File Groups ---" -ForegroundColor Yellow
        $duplicateGroups | Select-Object -First $Limit | ForEach-Object {
            Write-Host ("[{0} copies, wasted {1}]" -f $_.Count, (Format-ByteSize $_.WastedSize)) -ForegroundColor Magenta
            foreach ($dp in $_.Paths) {
                Write-Host "  - $dp"
            }
        }
    }

    # Build Markdown report
    if (-not $OutReport) {
        $reportDir = Join-Path $PSScriptRoot 'reports'
        if (-not (Test-Path -LiteralPath $reportDir)) {
            New-Item -ItemType Directory -Path $reportDir -Force | Out-Null
        }
        $OutReport = Join-Path $reportDir ("health-check-{0}.md" -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
    }

    $md = [System.Text.StringBuilder]::new()
    [void]$md.AppendLine("# File Health Check Report")
    [void]$md.AppendLine("")
    [void]$md.AppendLine("- **Generated**: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')")
    [void]$md.AppendLine("- **Scanned Paths**: $($TargetPaths -join ', ')")
    [void]$md.AppendLine("- **Total Files**: $($Files.Count)")
    [void]$md.AppendLine("- **Total Size**: $(Format-ByteSize $totalBytes)")
    [void]$md.AppendLine("")
    [void]$md.AppendLine("## Category Breakdown")
    [void]$md.AppendLine("| Category | Files | Total Size |")
    [void]$md.AppendLine("| --- | ---: | ---: |")
    foreach ($c in $byCategory) {
        [void]$md.AppendLine("| $($c.Category) | $($c.Count) | $($c.Size) |")
    }
    [void]$md.AppendLine("")
    [void]$md.AppendLine("## Large Files (>= $LargeMB MB)")
    if (@($largeFiles).Count -eq 0) {
        [void]$md.AppendLine("None found.")
    } else {
        [void]$md.AppendLine("| Size | Last Modified | Path |")
        [void]$md.AppendLine("| --- | --- | --- |")
        foreach ($lf in ($largeFiles | Select-Object -First $Limit)) {
            [void]$md.AppendLine("| $(Format-ByteSize $lf.Length) | $($lf.LastWriteTime.ToString('yyyy-MM-dd')) | $($lf.FullName) |")
        }
    }
    [void]$md.AppendLine("")
    [void]$md.AppendLine("## Old / Unused Files (> $StaleDays days)")
    if (@($oldFiles).Count -eq 0) {
        [void]$md.AppendLine("None found.")
    } else {
        [void]$md.AppendLine("| Last Modified | Size | Path |")
        [void]$md.AppendLine("| --- | --- | --- |")
        foreach ($of in ($oldFiles | Select-Object -First $Limit)) {
            [void]$md.AppendLine("| $($of.LastWriteTime.ToString('yyyy-MM-dd')) | $(Format-ByteSize $of.Length) | $($of.FullName) |")
        }
    }
    [void]$md.AppendLine("")
    [void]$md.AppendLine("## Duplicate Files")
    if (@($duplicateGroups).Count -eq 0) {
        [void]$md.AppendLine("None found.")
    } else {
        foreach ($dg in ($duplicateGroups | Select-Object -First $Limit)) {
            [void]$md.AppendLine("- **$($dg.Count) copies** (each $(Format-ByteSize $dg.SizeEach), wasted $(Format-ByteSize $dg.WastedSize)):")
            foreach ($dp in $dg.Paths) {
                [void]$md.AppendLine("  - ``$dp``")
            }
        }
    }
    [void]$md.AppendLine("")
    [void]$md.AppendLine("## Empty Folders ($($emptyFolders.Count))")
    foreach ($ef in ($emptyFolders | Select-Object -First $Limit)) {
        [void]$md.AppendLine("- ``$ef``")
    }

    Set-Content -LiteralPath $OutReport -Value $md.ToString() -Encoding UTF8
    Write-Host "`nReport saved to: $OutReport" -ForegroundColor Green
}

function Invoke-OrganizeFiles {
    param(
        [string[]]$TargetPaths,
        [System.Collections.Generic.List[System.IO.FileInfo]]$Files,
        [string]$OrgStrategy,
        [switch]$DoExecute,
        [switch]$OrganizeFolders,
        [string]$DestRoot
    )

    $modeLabel = if ($DoExecute) { 'EXECUTE' } else { 'DRY-RUN (Preview Only)' }
    Write-Host "`n================ FILE ORGANIZATION [$modeLabel] ================" -ForegroundColor Cyan
    Write-Host "Strategy: $OrgStrategy"

    $plannedMoves = [System.Collections.Generic.List[object]]::new()

    foreach ($file in $Files) {
        $baseDest = if ($DestRoot) { $DestRoot } else { $file.DirectoryName }
        $subFolder = switch ($OrgStrategy) {
            'Category' { Get-FileCategory $file.Extension }
            'Date'     { $file.LastWriteTime.ToString('yyyy-MM') }
        }

        $targetDir = Join-Path $baseDest $subFolder
        # Skip if file is already inside its target folder
        if ($file.DirectoryName.TrimEnd('\') -eq $targetDir.TrimEnd('\')) {
            continue
        }

        $targetPath = Join-Path $targetDir $file.Name
        if ($DoExecute) {
            $targetPath = Get-UniqueDestinationPath -TargetPath $targetPath
        }

        $plannedMoves.Add([PSCustomObject]@{
            IsDirectory = $false
            Source      = $file.FullName
            Destination = $targetPath
            TargetDir   = $targetDir
            Category    = $subFolder
            SizeBytes   = $file.Length
        })
    }

    if ($OrganizeFolders) {
        foreach ($p in $TargetPaths) {
            if (-not (Test-Path -LiteralPath $p)) { continue }
            $dirs = @(Get-ChildItem -LiteralPath $p -Directory -ErrorAction SilentlyContinue)
            foreach ($d in $dirs) {
                if ($d.Attributes -band [System.IO.FileAttributes]::Hidden -or
                    $d.Attributes -band [System.IO.FileAttributes]::System) { continue }
                if ($d.Name.StartsWith('.') -or (Test-IsReservedFolder $d.Name)) { continue }
                $baseDest = if ($DestRoot) { $DestRoot } else { $d.Parent.FullName }
                $subFolder = Get-FolderCategory -Directory $d -Strategy $OrgStrategy
                $targetDir = Join-Path $baseDest $subFolder
                if ($d.FullName.TrimEnd('\') -eq $targetDir.TrimEnd('\')) { continue }
                $targetPath = Join-Path $targetDir $d.Name
                $plannedMoves.Add([PSCustomObject]@{
                    IsDirectory = $true
                    Source      = $d.FullName
                    Destination = $targetPath
                    TargetDir   = $targetDir
                    Category    = "[Folder] $subFolder"
                    SizeBytes   = 0
                })
            }
        }
    }

    if ($plannedMoves.Count -eq 0) {
        Write-Host 'No files need to be moved.' -ForegroundColor Yellow
        return
    }

    # Summary by target folder
    $plannedMoves | Group-Object Category | ForEach-Object {
        $sum = ($_.Group | Measure-Object -Property SizeBytes -Sum).Sum
        [PSCustomObject]@{
            TargetFolder = $_.Name
            FileCount    = $_.Count
            TotalSize    = Format-ByteSize $sum
        }
    } | Sort-Object FileCount -Descending | Format-Table -AutoSize | Out-String | Write-Host

    if (-not $DoExecute) {
        Write-Host "Previewing first 20 planned moves:" -ForegroundColor Yellow
        $plannedMoves | Select-Object -First 20 | ForEach-Object {
            Write-Host "  [DRY-RUN] $($_.Source)  -->  $($_.Destination)"
        }
        Write-Host "`nTotal planned moves: $($plannedMoves.Count)" -ForegroundColor Cyan
        Write-Host "Nothing was moved. Add -Execute to apply these changes." -ForegroundColor Green
        return
    }

    $executedMoves = [System.Collections.Generic.List[object]]::new()
    $totalMoves = $plannedMoves.Count
    $moveIndex = 0
    foreach ($move in $plannedMoves) {
        $moveIndex++
        $pct = [int](($moveIndex / $totalMoves) * 100)
        Write-Progress -Activity '正在整理檔案' -Status "$moveIndex / $totalMoves - $(Split-Path -Leaf $move.Source)" -PercentComplete $pct
        try {
            if (-not (Test-Path -LiteralPath $move.TargetDir)) {
                New-Item -ItemType Directory -Path $move.TargetDir -Force -ErrorAction Stop | Out-Null
            }
            $finalDest = Get-UniqueDestinationPath -TargetPath $move.Destination -IsDirectory:$move.IsDirectory
            Move-Item -LiteralPath $move.Source -Destination $finalDest -ErrorAction Stop
            $executedMoves.Add([PSCustomObject]@{
                Source      = $move.Source
                Destination = $finalDest
                Timestamp   = (Get-Date).ToString('o')
            })
            Write-Host "[MOVED] $($move.Source) -> $finalDest" -ForegroundColor Green
        } catch {
            Write-Warning "[SKIPPED] $($move.Source) : $($_.Exception.Message)"
        }
    }
    Write-Progress -Activity '正在整理檔案' -Completed

    $logDir = Join-Path $PSScriptRoot 'logs'
    if (-not (Test-Path -LiteralPath $logDir)) {
        New-Item -ItemType Directory -Path $logDir -Force | Out-Null
    }
    $logFile = Join-Path $logDir ("move-log-{0}.json" -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
    $executedMoves | ConvertTo-Json -Depth 3 | Set-Content -LiteralPath $logFile -Encoding UTF8
    Write-Host "`nOrganized $($executedMoves.Count) file(s)." -ForegroundColor Cyan
    Write-Host "Undo log saved to: $logFile" -ForegroundColor Green
}

function Show-FolderBrowserDialog {
    param([string]$Description = '請選擇要整理或健檢的資料夾')

    $dialogScript = @"
Add-Type -AssemblyName System.Windows.Forms
`$owner = New-Object System.Windows.Forms.Form
`$owner.TopMost = `$true
`$dialog = New-Object System.Windows.Forms.FolderBrowserDialog
`$dialog.Description = '$($Description -replace "'", "''")'
`$dialog.ShowNewFolderButton = `$false
if (`$dialog.ShowDialog(`$owner) -eq [System.Windows.Forms.DialogResult]::OK) {
    Write-Output `$dialog.SelectedPath
}
`$owner.Dispose()
"@

    if ([System.Threading.Thread]::CurrentThread.GetApartmentState() -eq 'STA') {
        $selected = Invoke-Expression $dialogScript
        return $selected
    }

    # FolderBrowserDialog requires STA; spawn a short-lived STA shell when called from MTA
    $shellExe = if (Get-Command pwsh -ErrorAction SilentlyContinue) { 'pwsh' } else { 'powershell' }
    $bytes = [System.Text.Encoding]::Unicode.GetBytes($dialogScript)
    $encoded = [Convert]::ToBase64String($bytes)
    $selected = & $shellExe -NoProfile -STA -EncodedCommand $encoded
    return ($selected | Select-Object -Last 1)
}

function Select-TargetFolder {
    Write-Host "`n請選擇目標資料夾：" -ForegroundColor Cyan
    Write-Host "  [1] 開啟資料夾選擇視窗 (瀏覽電腦)"
    Write-Host "  [2] 桌面 (Desktop)"
    Write-Host "  [3] 下載 (Downloads)"
    Write-Host "  [4] 文件 (Documents)"
    Write-Host "  [5] 手動輸入路徑"

    $choice = Read-Host '請輸入選項 (1-5，預設 1)'
    if ([string]::IsNullOrWhiteSpace($choice)) { $choice = '1' }

    switch ($choice.Trim()) {
        '1' {
            $picked = Show-FolderBrowserDialog
            if ([string]::IsNullOrWhiteSpace($picked)) {
                throw '未選擇任何資料夾，已取消操作。'
            }
            return $picked
        }
        '2' { return [Environment]::GetFolderPath('Desktop') }
        '3' { return (Join-Path $env:USERPROFILE 'Downloads') }
        '4' { return [Environment]::GetFolderPath('MyDocuments') }
        '5' {
            $manual = (Read-Host '請輸入資料夾完整路徑').Trim().Trim('"')
            if (-not (Test-Path -LiteralPath $manual)) {
                throw "找不到指定路徑：$manual"
            }
            return $manual
        }
        default {
            throw "無效的選項：$choice"
        }
    }
}

function Start-InteractiveWizard {
    $selectedPath = Select-TargetFolder
    Write-Host "`n已選擇資料夾：$selectedPath" -ForegroundColor Green

    Write-Host "`n請選擇要執行的功能：" -ForegroundColor Cyan
    Write-Host "  [1] 健檢分析 (Analyze - 統計容量、大檔、舊檔、重複檔)"
    Write-Host "  [2] 預覽整理 (Organize Dry-Run - 只預覽不移動)"
    Write-Host "  [3] 執行整理 (Organize Execute - 實際移動並產生還原紀錄)"
    Write-Host "  [4] 還原上一次整理 (Undo)"

    $action = (Read-Host '請輸入選項 (1-4，預設 1)').Trim()
    if ([string]::IsNullOrWhiteSpace($action)) { $action = '1' }

    if ($action -eq '4') {
        $logDir = Join-Path $PSScriptRoot 'logs'
        if (-not (Test-Path -LiteralPath $logDir)) {
            throw '找不到任何還原紀錄 (logs 資料夾不存在)。'
        }
        $latestLog = Get-ChildItem -LiteralPath $logDir -Filter 'move-log-*.json' | Sort-Object LastWriteTime -Descending | Select-Object -First 1
        if (-not $latestLog) {
            throw '找不到任何還原紀錄檔。'
        }
        Write-Host "即將使用最新紀錄還原：$($latestLog.FullName)" -ForegroundColor Yellow
        Invoke-UndoMoves -LogFile $latestLog.FullName
        return
    }

    $recInput = (Read-Host '是否包含子資料夾？(y/N，預設 N)').Trim().ToLowerInvariant()
    $useRecurse = ($recInput -eq 'y' -or $recInput -eq 'yes')

    $files = Get-TargetFiles -TargetPaths @($selectedPath) -SearchRecurse:$useRecurse -KeepShortcuts:$IncludeShortcuts

    if ($action -eq '1') {
        Invoke-HealthCheck -TargetPaths @($selectedPath) -Files $files -LargeMB $LargeFileMB -StaleDays $OldDays -Limit $TopN -OutReport $ReportPath
        return
    }

    Write-Host "`n請選擇分類方式：" -ForegroundColor Cyan
    Write-Host "  [1] 依檔案類型 (Images / Documents / Videos / Archives ...)"
    Write-Host "  [2] 依修改年份-月份 (例如 2026-12)"
    $stratInput = (Read-Host '請輸入選項 (1-2，預設 1)').Trim()
    $chosenStrategy = if ($stratInput -eq '2') { 'Date' } else { 'Category' }

    $doExec = ($action -eq '3')
    Invoke-OrganizeFiles -TargetPaths @($selectedPath) -Files $files -OrgStrategy $chosenStrategy -DoExecute:$doExec -DestRoot $DestinationRoot
}

# --- Entry Point ---
if ($UndoLog) {
    Invoke-UndoMoves -LogFile $UndoLog
    exit 0
}

if ($Interactive -or $PSBoundParameters.Count -eq 0) {
    Start-InteractiveWizard
    exit 0
}

if ($PickFolder) {
    $pickedPath = Show-FolderBrowserDialog
    if ([string]::IsNullOrWhiteSpace($pickedPath)) {
        Write-Host '未選擇任何資料夾，已取消。' -ForegroundColor Yellow
        exit 0
    }
    $Path = @($pickedPath)
}

$effectiveRecurse = $Recurse -and (-not $IncludeFolders)
$files = Get-TargetFiles -TargetPaths $Path -SearchRecurse:$effectiveRecurse -KeepShortcuts:$IncludeShortcuts

if ($Mode -eq 'Analyze') {
    Invoke-HealthCheck -TargetPaths $Path -Files $files -LargeMB $LargeFileMB -StaleDays $OldDays -Limit $TopN -OutReport $ReportPath
} else {
    Invoke-OrganizeFiles -TargetPaths $Path -Files $files -OrgStrategy $Strategy -DoExecute:$Execute -OrganizeFolders:$IncludeFolders -DestRoot $DestinationRoot
}
