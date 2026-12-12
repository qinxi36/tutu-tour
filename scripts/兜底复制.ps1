<#
.SYNOPSIS
    兜底复制：分小批 + 子进程硬超时，遇到 MTP 卡死的文件自动跳过，不再整轮卡住。

.DESCRIPTION
    问题：Windows 的 Shell CopyHere 在个别 iPhone 文件上会永久阻塞、且没有超时。
    做法：
      1) 父进程枚举每个文件夹还缺哪些文件
      2) 每次只把 10 个文件名交给一个子进程去复制
      3) 子进程超过规定时间没退出 → 直接杀掉
      4) 重扫目标目录，找出这一批里第一个没复制成功的文件 → 判定为"卡死文件"，写进跳过清单
      5) 剩下的继续，直到补完/只剩卡死文件

    跳过清单沿用 _copy_failed.csv（Folder,File），下次运行会自动跳过。

.PARAMETER Dest
    目标目录（必填，如 -Dest "D:\iPhoneMigration\master"）。

.PARAMETER OnlyFolders
    只处理这些文件夹；不给则处理所有未完整的。

.PARAMETER ChunkSize
    每批交给子进程的文件数，默认 10。

.PARAMETER ChunkTimeoutSec
    每批硬超时秒数，默认 300。

.EXAMPLE
    .\兜底复制.ps1 -Dest "D:\iPhoneMigration\master"
#>

[CmdletBinding()]
param(
    [string]$Dest = '',
    [string[]]$OnlyFolders,
    [int]$ChunkSize = 10,
    [int]$ChunkTimeoutSec = 300,
    # ---- 子进程模式（内部使用） ----
    [switch]$ChildMode,
    [string]$SourceFolder,
    [string]$CopyNames,
    [int]$ChildFileTimeoutSec = 60
)

$ErrorActionPreference = 'Stop'
if ($OnlyFolders) { $OnlyFolders = @($OnlyFolders | ForEach-Object { $_ -split ',' } | Where-Object { $_ }) }
$Dest = $Dest.TrimEnd('\')
$failedPath = Join-Path $Dest '_copy_failed.csv'
$logPath = Join-Path $Dest '_兜底日志.txt'

function Log([string]$m) {
    $line = "[{0}] {1}" -f (Get-Date).ToString('HH:mm:ss'), $m
    Add-Content -LiteralPath $logPath -Value $line -Encoding UTF8
    Write-Host $line
}

function Connect-Device {
    $shell = New-Object -ComObject Shell.Application
    $pc = $shell.Namespace(17)
    $dev = $pc.Items() | Where-Object { $_.Name -match 'iPhone|iPad' -and $_.IsFolder } | Select-Object -First 1
    if (-not $dev) { throw '没找到 iPhone（请确认已连接、解锁、点了信任）' }
    $root = $dev.GetFolder
    $st = $root.Items() | Where-Object { $_.IsFolder -and $_.Name -match 'Internal Storage|内部存储' } | Select-Object -First 1
    $lib = if ($st) { $st.GetFolder } else { $root }
    $dcim = $lib.Items() | Where-Object { $_.IsFolder -and $_.Name -eq 'DCIM' } | Select-Object -First 1
    if ($dcim) { $lib = $dcim.GetFolder }
    return @{ Shell = $shell; LibRoot = $lib }
}

function Get-NamesInFolder {
    param($LibRoot, [string]$Name)
    $f = $LibRoot.Items() | Where-Object { $_.IsFolder -and $_.Name -eq $Name } | Select-Object -First 1
    if (-not $f) { return @() }
    return @($f.GetFolder.Items() | Where-Object { -not $_.IsFolder } | ForEach-Object { $_.Name })
}

# ============ 子进程模式 ============
if ($ChildMode) {
    $dev = Connect-Device
    $f = $dev.LibRoot.Items() | Where-Object { $_.IsFolder -and $_.Name -eq $SourceFolder } | Select-Object -First 1
    if (-not $f) { exit 2 }
    $items = @($f.GetFolder.Items() | Where-Object { -not $_.IsFolder })
    $map = @{}
    foreach ($it in $items) { $map[$it.Name] = $it }
    $destDir = Join-Path $Dest $SourceFolder
    if (-not (Test-Path -LiteralPath $destDir)) { New-Item -ItemType Directory -Force -Path $destDir | Out-Null }
    $destNs = $dev.Shell.Namespace($destDir)

    foreach ($n in ($CopyNames -split ';')) {
        if (-not $n) { continue }
        $dp = Join-Path $destDir $n
        if ((Test-Path -LiteralPath $dp) -and (Get-Item -LiteralPath $dp).Length -gt 0) { continue }
        if (-not $map.ContainsKey($n)) { continue }
        try { $destNs.CopyHere($map[$n], 1556) } catch { }
        $sw = [Diagnostics.Stopwatch]::StartNew()
        while ($sw.Elapsed.TotalSeconds -lt $ChildFileTimeoutSec) {
            if (Test-Path -LiteralPath $dp) {
                if ((Get-Item -LiteralPath $dp).Length -gt 0) { break }
            }
            Start-Sleep -Milliseconds 400
        }
    }
    exit 0
}

# ============ 父进程模式 ============
if (-not $Dest) { throw '请用 -Dest 指定目标目录（如 -Dest "D:\iPhoneMigration\master"）' }
if (-not (Test-Path -LiteralPath $Dest)) { New-Item -ItemType Directory -Force -Path $Dest | Out-Null }

$skip = @{}
if (Test-Path -LiteralPath $failedPath) {
    Import-Csv -LiteralPath $failedPath | ForEach-Object {
        $skip[(($_.Folder + '|' + $_.File).ToUpperInvariant())] = $true
    }
}
function Save-Failed {
    # 把当前跳过清单落盘。任何提前退出的分支（尤其是连续 3 批超时的 exit 3）都必须先调它，
    # 否则本轮新判定的卡死文件会丢，下次重跑还会重新踩同样的卡死文件。
    $rows = New-Object System.Collections.Generic.List[object]
    foreach ($k in $skip.Keys) {
        $parts = $k -split '\|', 2
        $rows.Add([pscustomobject]@{ Folder = $parts[0]; File = $parts[1] })
    }
    $rows | Export-Csv -LiteralPath $failedPath -NoTypeInformation -Encoding UTF8
}

Log ("开始兜底复制；跳过清单里已有 {0} 个文件" -f $skip.Count)

$dev = Connect-Device
$months = @($dev.LibRoot.Items() | Where-Object { $_.IsFolder -and $_.Name -match '^\d{6}_' })
if ($OnlyFolders) { $months = @($months | Where-Object { $OnlyFolders -contains $_.Name }) }
$months = @($months | Sort-Object Name)
Log ("月份文件夹: {0} 个" -f $months.Count)

$self = $PSCommandPath
$totalCopied = 0
$totalHung = New-Object System.Collections.Generic.List[string]

foreach ($m in $months) {
    $folderName = $m.Name
    $destDir = Join-Path $Dest $folderName
    if (-not (Test-Path -LiteralPath $destDir)) { New-Item -ItemType Directory -Force -Path $destDir | Out-Null }

    $srcNames = @(Get-NamesInFolder -LibRoot $dev.LibRoot -Name $folderName)
    $destNames = @(Get-ChildItem -LiteralPath $destDir -File -ErrorAction SilentlyContinue | ForEach-Object { $_.Name })
    $destSet = @{}
    foreach ($d in $destNames) { $destSet[$d] = $true }
    $missing = @($srcNames | Where-Object { -not $destSet.ContainsKey($_) -and -not $skip.ContainsKey((($folderName + '|' + $_).ToUpperInvariant())) })

    if ($missing.Count -eq 0) {
        Log ("{0}: 已完整（源 {1} 项）" -f $folderName, $srcNames.Count)
        continue
    }
    Log ("{0}: 源 {1} 项，已有 {2} 项，缺 {3} 项，开始分批复制" -f $folderName, $srcNames.Count, $destNames.Count, $missing.Count)

    $queue = New-Object System.Collections.Generic.List[string]
    $attempts = @{}
    foreach ($x in $missing) { $queue.Add($x) }

    # 批次上限：按缺失数动态计算（至少 200 批）。旧版硬编码 200 会让缺文件很多的文件夹静默中止。
    # [int] 包一层，避免 [Math]::Ceiling 返回 double 在日志里留下 "200.0" 这类浮点噪音。
    $maxBatches = [int][Math]::Max(200, [Math]::Ceiling($missing.Count / $ChunkSize) * 4)
    $guard = 0
    $consecTimeouts = 0
    $lastStillMissing = @()
    $folderDone = $false
    try {
        while ($queue.Count -gt 0 -and $guard -lt $maxBatches) {
            $guard++
            $chunk = @()
            for ($i = 0; $i -lt [Math]::Min($ChunkSize, $queue.Count); $i++) { $chunk += $queue[$i] }

            $chunkLog = Join-Path $Dest ("_chunk_{0}.txt" -f $folderName)
            $args = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $self, '-ChildMode',
                '-SourceFolder', $folderName, '-CopyNames', ($chunk -join ';'), '-Dest', $Dest, '-ChildFileTimeoutSec', [string]$ChildFileTimeoutSec)
            $p = Start-Process powershell.exe -ArgumentList $args -WindowStyle Hidden -PassThru `
                -RedirectStandardOutput $chunkLog -RedirectStandardError ($chunkLog + '.err')

            $finished = $p.WaitForExit($ChunkTimeoutSec * 1000)
            if (-not $finished) {
                try { Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue } catch { }
                Log ("  批内超时，杀掉子进程（这一批 {0} 个）" -f $chunk.Count)
                $consecTimeouts++
                if ($consecTimeouts -ge 3) {
                    Log '连续 3 批超时：MTP 已降速，退出本轮（守护会重启服务后继续）'
                    Log ("完成：本次新复制 {0} 个文件" -f $totalCopied)
                    # 关键：exit 3 之前先把本轮已判定的卡死文件落盘，否则退出后清单全丢
                    try { Save-Failed } catch { Log ("  ⚠ 跳过清单落盘失败: {0}" -f $_) }
                    exit 3
                }
            }

            Start-Sleep -Milliseconds 800
            # 重扫，找出这一批里没成功的
            $nowNames = @(Get-ChildItem -LiteralPath $destDir -File -ErrorAction SilentlyContinue | ForEach-Object { $_.Name })
            $nowSet = @{}
            foreach ($n in $nowNames) { $nowSet[$n] = $true }

            $stillMissing = @($chunk | Where-Object { -not $nowSet.ContainsKey($_) })
            $lastStillMissing = $stillMissing
            $doneInChunk = $chunk.Count - $stillMissing.Count
            $totalCopied += $doneInChunk

            foreach ($n in $chunk) { [void]$queue.Remove($n) }

            if ($stillMissing.Count -gt 0) {
                if (-not $finished) {
                    # 超时：第一个没成功的就是卡死的那个；先重试一次，仍超时才判死（避免误杀）
                    $hung = $stillMissing[0]
                    if (-not $attempts.ContainsKey($hung)) { $attempts[$hung] = 0 }
                    $attempts[$hung]++
                    if ($attempts[$hung] -ge 2) {
                        Log ("  判定卡死文件（超时 2 次）: {0}" -f $hung)
                        $totalHung.Add($folderName + '\' + $hung)
                        $skip[(($folderName + '|' + $hung).ToUpperInvariant())] = $true
                    }
                    else {
                        Log ("  超时，重试一次: {0}" -f $hung)
                        $queue.Insert(0, $hung)
                    }
                    if ($stillMissing.Count -gt 1) {
                        foreach ($rest in @($stillMissing | Select-Object -Skip 1)) { $queue.Insert(0, $rest) }
                    }
                }
                else {
                    # 子进程正常退出但有的没成功：最多重试 2 次，仍失败就判为卡死并跳过
                    Log ("  {0} 个文件未成功，重试" -f $stillMissing.Count)
                    foreach ($rest in $stillMissing) {
                        if (-not $attempts.ContainsKey($rest)) { $attempts[$rest] = 0 }
                        $attempts[$rest]++
                        if ($attempts[$rest] -ge 3) {
                            Log ("  判定卡死文件（重试 3 次仍失败）: {0}" -f $rest)
                            $totalHung.Add($folderName + '\' + $rest)
                            $skip[(($folderName + '|' + $rest).ToUpperInvariant())] = $true
                        }
                        else {
                            $queue.Add($rest)
                        }
                    }
                }
            }
            else {
                Log ("  这一批 {0} 个完成" -f $chunk.Count)
                $consecTimeouts = 0
            }
        }

        if ($queue.Count -gt 0 -and $guard -ge $maxBatches) {
            Log ("  ⚠ 本文件夹达到批次上限 {0}，剩余 {1} 个未处理（可调大 -ChunkSize 或分批重跑）" -f $maxBatches, $queue.Count)
        }
        $folderDone = $true
    }
    finally {
        # 临时文件清理：仅当本文件夹正常跑完且最后一批没有未成功文件时才删；
        # 抛错或提前退出（exit 3）时保留 _chunk_*.txt / .err 供排查。
        $chunkLogPath = Join-Path $Dest ("_chunk_{0}.txt" -f $folderName)
        if ($folderDone -and $lastStillMissing.Count -eq 0) {
            foreach ($tmpFile in @($chunkLogPath, ($chunkLogPath + '.err'))) {
                if (Test-Path -LiteralPath $tmpFile) {
                    Remove-Item -LiteralPath $tmpFile -Force -ErrorAction SilentlyContinue
                }
            }
        }
        else {
            Log ("  保留临时文件供排查: {0}" -f $chunkLogPath)
        }
    }

    $finalCount = @(Get-ChildItem -LiteralPath $destDir -File -ErrorAction SilentlyContinue).Count
    Log ("{0}: 收尾 —— 现有 {1}/{2} 项" -f $folderName, $finalCount, $srcNames.Count)
}

# 更新跳过清单
Save-Failed

Log ("完成：本次新复制 {0} 个文件；卡死跳过 {1} 个" -f $totalCopied, $totalHung.Count)
if ($totalHung.Count -gt 0) {
    Log '卡死清单：'
    foreach ($h in $totalHung) { Log ("  " + $h) }
}
