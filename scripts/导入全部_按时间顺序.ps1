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

# 状态落盘：只追加、不覆盖。每次运行都必须保留历史批次记录（断点续跑的前提）。
# 注意 1：不能无条件 -Append。Export-Csv -Append 在"文件存在但 0 字节/只有表头"时行为不稳，
#         会写出重复表头。判据是"存在且 Length -gt 0"才追加，否则重写（含表头）。
# 注意 2：调用点必须放在 foreach 的 continue 之前 —— continue 会跳过本迭代后续语句，
#         一旦把落盘判定挂在 $i%50 之类的循环计数上，被跳过的条目会把整批状态吞掉。
${script:Flush-State} = {
    param([System.Collections.Generic.List[object]]$Rows)
    if ($null -eq $Rows -or $Rows.Count -eq 0) { return }
    $canAppend = $false
    if (Test-Path -LiteralPath $StateCsv) {
        $stateItem = Get-Item -LiteralPath $StateCsv -ErrorAction SilentlyContinue
        if ($stateItem -and $stateItem.Length -gt 0) { $canAppend = $true }
    }
    if ($canAppend) {
        $Rows | Export-Csv -LiteralPath $StateCsv -NoTypeInformation -Encoding UTF8 -Append
    }
    else {
        $Rows | Export-Csv -LiteralPath $StateCsv -NoTypeInformation -Encoding UTF8
    }
    $Rows.Clear()
}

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
    # 每约 50 条新增落盘一次。判定放在本轮所有 continue 之前，continue 不会吞掉落盘；
    # 判据是"待写记录数"而不是 $i % 50，跳过/失败的文件不会破坏落盘节奏。
    if ($stateWriter.Count -ge 50) { & ${script:Flush-State} $stateWriter }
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
    if ($i % 200 -eq 0 -or $i -eq $sorted.Count) {
        $rate = $i / [Math]::Max(1, $sw.Elapsed.TotalSeconds)
        $remain = [Math]::Round(($sorted.Count - $i) / [Math]::Max(0.001, $rate) / 60, 1)
        Log ("进度 {0}/{1}（已推 {2}，跳过 {3}，失败 {4}）速度 {5:N1} 个/秒，预计剩余 {6} 分钟" -f $i, $sorted.Count, $pushed, $skip, $fail, $rate, $remain)
    }
}
# 循环结束：补写余数（不足 50 条的那批）——旧版本这里不落盘，余数永远丢失
& ${script:Flush-State} $stateWriter
$sw.Stop()
Log ("推送结束：本次推送 {0}，跳过 {1}，失败 {2}，用时 {3:N1} 分钟" -f $pushed, $skip, $fail, $sw.Elapsed.TotalMinutes)

# 5) 手机端数量核对
Log '核对手机端文件数量...'
$remoteCount = (& $Adb shell "find '$RemoteRoot' -type f | wc -l" 2>$null) -join ''
Log ("手机端文件总数: {0}（本地 {1}）" -f $remoteCount.Trim(), $sorted.Count)

# 6) 触发媒体扫描
Log '触发媒体扫描...'
& $Adb shell 'content call --uri content://media/external --method scan_volume --arg external_primary' 2>$null | Out-Null
& $Adb shell 'am broadcast -a android.intent.action.MEDIA_MOUNTED -d file:///sdcard' 2>$null | Out-Null

# 7) 结果判定：有失败或端侧数量不符 → 明确报错并 exit 1（不许静默成功，否则会写假的完成标记）
if ($fail -gt 0 -or $remoteCount.Trim() -ne [string]$sorted.Count) {
    Log ("失败：本次推送失败 {0} 个；手机端 {1} 个 / 本地 {2} 个（修好后可重跑续传）" -f $fail, $remoteCount.Trim(), $sorted.Count)
    exit 1
}
Log '全部完成'
"完成于 {0}" -f (Get-Date).ToString('yyyy-MM-dd HH:mm:ss') | Set-Content -LiteralPath (Join-Path $ImportRoot '_导入完成.txt') -Encoding UTF8
