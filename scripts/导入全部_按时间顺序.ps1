# 全量导入到安卓设备（adb）：严格按拍摄时间从早到晚逐个推送，保证 MediaStore 添加顺序 = 拍摄顺序
# 用法：
#   powershell -File scripts\导入全部_按时间顺序.ps1 -ImportRoot "D:\iPhoneMigration\build" -RemoteRoot "/sdcard/DCIM/Camera/全部照片" [-Adb adb] [-Flat]
# 说明：
#   - 临时目录默认用仓库根目录下的 tmp\（部分机器 adb 需要可写 TEMP），可用 -Tmp 覆盖
param(
    [string]$ImportRoot = '',
    [string]$RemoteRoot = '/sdcard/DCIM/Camera',
    [string]$Adb = 'adb',
    [string]$Tmp = '',
    [string]$StateCsv = '',
    [string]$Log = '',
    [switch]$Flat
)

$ErrorActionPreference = 'Continue'
if (-not $ImportRoot) { throw '请用 -ImportRoot 指定导入目录（如 -ImportRoot "D:\iPhoneMigration\build"）' }
if (-not $StateCsv) { $StateCsv = Join-Path $ImportRoot '_导入状态.csv' }
if (-not $Log) { $Log = Join-Path $ImportRoot '_导入日志.txt' }
$tmp = Join-Path (Split-Path $PSScriptRoot -Parent) 'tmp'
if ($Tmp) { $tmp = $Tmp }
New-Item -ItemType Directory -Force -Path $tmp | Out-Null
$env:TEMP = $tmp; $env:TMP = $tmp

function Log([string]$m) {
    $line = "[{0}] {1}" -f (Get-Date).ToString('HH:mm:ss'), $m
    Add-Content -LiteralPath $Log -Value $line -Encoding UTF8
    Write-Host $line
}

if (Test-Path $Log) { Remove-Item $Log -Force }

# 1) 建立按拍摄时间排序的文件清单
Log '正在扫描导入目录并排序...'
$files = @(Get-ChildItem $ImportRoot -Recurse -File -ErrorAction SilentlyContinue | Where-Object { $_.Name -notlike '_*' })
$list = foreach ($f in $files) {
    $dt = $null
    $m = [regex]::Match($f.Name, '_(\d{8})_(\d{6})_')
    if ($m.Success) {
        try {
            $dt = [datetime]::ParseExact(($m.Groups[1].Value + $m.Groups[2].Value), 'yyyyMMddHHmmss', [Globalization.CultureInfo]::InvariantCulture)
        }
        catch { }
    }
    if (-not $dt) { $dt = $f.LastWriteTime }  # 文件名里没有时间的用文件时间（build 阶段已把 mtime 设为拍摄时间）
    [pscustomobject]@{ Time = $dt; Folder = $f.Directory.Name; Name = $f.Name; Full = $f.FullName; Size = $f.Length }
}
$sorted = @($list | Sort-Object Time, Full)
Log ("待导入 {0} 个文件（按拍摄时间排序）" -f $sorted.Count)

# 2) 断点续跑状态
$done = @{}
if (Test-Path $StateCsv) {
    foreach ($r in (Import-Csv -LiteralPath $StateCsv)) { $done[$r.Remote] = $true }
    Log ("发现续跑状态，已完成 {0} 个" -f $done.Count)
}
$stateWriter = New-Object System.Collections.Generic.List[object]

# 3) 设备检查 + 空间
$devices = & $Adb devices 2>$null | Where-Object { $_ -match '\s+device$' }
if (-not $devices) { Log '没有 adb 设备，退出'; exit 1 }
$serial = ($devices[0] -split '\s+')[0]
Log ("adb 设备: {0}" -f $serial)
$dfLine = (& $Adb shell "df -h /sdcard" 2>$null) -join ' '
Log ("手机存储: " + $dfLine)

# 4) 按顺序推送
$i = 0; $pushed = 0; $skip = 0; $fail = 0
$sw = [Diagnostics.Stopwatch]::StartNew()
$madeDirs = @{}
foreach ($it in $sorted) {
    $i++
    $remoteDir = if ($Flat) { $RemoteRoot } else { "$RemoteRoot/$($it.Folder)" }
    $remotePath = "$remoteDir/$($it.Name)"
    if ($done.ContainsKey($remotePath)) { $skip++; continue }
    if (-not $madeDirs.ContainsKey($remoteDir)) {
        & $Adb shell "mkdir -p '$remoteDir'" 2>$null | Out-Null
        $madeDirs[$remoteDir] = $true
    }
    $out = & $Adb push $it.Full $remotePath 2>&1
    if ($LASTEXITCODE -eq 0) {
        $pushed++
        $t = $it.Time.ToString('yyyyMMddHHmm.ss')
        & $Adb shell "touch -t $t '$remotePath'" 2>$null | Out-Null
        $stateWriter.Add([pscustomobject]@{ Remote = $remotePath; Name = $it.Name; Time = $it.Time.ToString('yyyy-MM-dd HH:mm:ss'); Size = $it.Size })
        $done[$remotePath] = $true
    }
    else {
        $fail++
        Log ("推送失败: {0}  {1}" -f $it.Name, ($out -join ' '))
    }
    if ($i % 50 -eq 0) {
        $stateWriter | Export-Csv -LiteralPath $StateCsv -NoTypeInformation -Encoding UTF8
        $stateWriter.Clear()
    }
    if ($i % 200 -eq 0 -or $i -eq $sorted.Count) {
        $rate = $i / [Math]::Max(1, $sw.Elapsed.TotalSeconds)
        $remain = [Math]::Round(($sorted.Count - $i) / [Math]::Max(0.001, $rate) / 60, 1)
        Log ("进度 {0}/{1}（已推 {2}，跳过 {3}，失败 {4}）速度 {5:N1} 个/秒，预计剩余 {6} 分钟" -f $i, $sorted.Count, $pushed, $skip, $fail, $rate, $remain)
    }
}
$sw.Stop()
Log ("推送结束：本次推送 {0}，跳过 {1}，失败 {2}，用时 {3:N1} 分钟" -f $pushed, $skip, $fail, $sw.Elapsed.TotalMinutes)

# 5) 手机端数量核对
Log '核对手机端文件数量...'
$remoteCount = (& $Adb shell "find $RemoteRoot -type f | wc -l" 2>$null) -join ''
Log ("手机端文件总数: {0}（本地 {1}）" -f $remoteCount.Trim(), $sorted.Count)

# 6) 触发媒体扫描
Log '触发媒体扫描...'
& $Adb shell 'content call --uri content://media/external --method scan_volume --arg external_primary' 2>$null | Out-Null
& $Adb shell 'am broadcast -a android.intent.action.MEDIA_MOUNTED -d file:///sdcard' 2>$null | Out-Null
Log '全部完成'
"完成于 {0}" -f (Get-Date).ToString('yyyy-MM-dd HH:mm:ss') | Set-Content -LiteralPath (Join-Path $ImportRoot '_导入完成.txt') -Encoding UTF8
