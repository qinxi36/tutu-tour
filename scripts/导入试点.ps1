# 导入试点：按拍摄时间顺序推 N 个文件到手机指定文件夹，供人工确认
# 用法：powershell -File 导入试点.ps1 -SrcDir D:\iPhoneMigration\build -RemoteDir /sdcard/DCIM/Camera/Pilot -Count 10
param(
    [Parameter(Mandatory = $true)][string]$SrcDir,
    [Parameter(Mandatory = $true)][string]$RemoteDir,
    [int]$Count = 10,
    [string]$Adb = 'adb'
)

$ErrorActionPreference = 'Continue'

# 只读文件头部判断是否含 XMP 的 MicroVideoOffset：
# 原实现用 [IO.File]::ReadAllBytes 整文件读入，扫描上万张大图时必然内存暴涨/极慢。
function Test-HasMicroVideoOffset([string]$Path) {
    $fs = $null
    try {
        $fs = [IO.File]::OpenRead($Path)
        $n = [int][Math]::Min(200000, $fs.Length)
        if ($n -le 0) { return $false }
        $buf = New-Object byte[] $n
        $read = $fs.Read($buf, 0, $n)
        $txt = [Text.Encoding]::UTF8.GetString($buf, 0, $read)
        return $txt.Contains('MicroVideoOffset')
    }
    catch { return $false }
    finally { if ($fs) { $fs.Dispose() } }
}

# 首选文件类型：动图(含 MicroVideoOffset) > 照片 > 视频，各按拍摄时间取
$files = @(Get-ChildItem $SrcDir -Recurse -File -ErrorAction SilentlyContinue | Where-Object { $_.Name -notlike '_*' })
$items = foreach ($f in $files) {
    $dt = $null
    $m = [regex]::Match($f.Name, '_(\d{8})_(\d{6})_')
    if ($m.Success) {
        try { $dt = [datetime]::ParseExact(($m.Groups[1].Value + $m.Groups[2].Value), 'yyyyMMddHHmmss', [Globalization.CultureInfo]::InvariantCulture) }
        catch { }
    }
    if (-not $dt) { $dt = $f.LastWriteTime }  # 文件名里没有时间的用文件时间（build 阶段已把 mtime 设为拍摄时间）
    $isMotion = $false
    if ($f.Extension -match '\.(jpg|jpeg)$') { $isMotion = Test-HasMicroVideoOffset $f.FullName }
    [pscustomobject]@{ Time = $dt; File = $f; IsMotion = $isMotion }
}
$sorted = @($items | Sort-Object Time)
# 采样：均匀覆盖时间范围，且至少一半是动图
$picked = New-Object System.Collections.Generic.List[object]
$motions = @($sorted | Where-Object { $_.IsMotion })
$step = [Math]::Max(1, [int]($motions.Count / [Math]::Max(1, [Math]::Ceiling($Count / 2))))
for ($k = 0; $k -lt $motions.Count -and $picked.Count -lt [Math]::Ceiling($Count / 2); $k += $step) { $picked.Add($motions[$k]) }
$step2 = [Math]::Max(1, [int]($sorted.Count / $Count))
for ($k = 0; $k -lt $sorted.Count -and $picked.Count -lt $Count; $k += $step2) {
    if (-not $picked.Contains($sorted[$k])) { $picked.Add($sorted[$k]) }
}
$picked = @($picked | Sort-Object Time | Select-Object -First $Count)

# 设备检查：无 adb 设备直接失败，绝不"假绿"
$devices = & $Adb devices 2>$null | Where-Object { $_ -match '\s+device$' }
if (-not $devices) { Write-Host '没有 adb 设备（请确认手机已连接并开启 USB 调试/安全模式）'; exit 1 }
$serial = ($devices[0] -split '\s+')[0]
Write-Host ("adb 设备: {0}" -f $serial)

& $Adb shell "mkdir -p '$RemoteDir'" 2>$null | Out-Null
$i = 0; $ok = 0; $bad = 0
foreach ($it in $picked) {
    $i++
    $remote = "$RemoteDir/$($it.File.Name)"
    & $Adb push $it.File.FullName $remote 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) {
        $ok++
        $t = $it.File.LastWriteTime.ToString('yyyyMMddHHmm.ss')
        & $Adb shell "touch -t $t '$remote'" 2>$null | Out-Null
        Write-Host ("[{0}/{1}] 已推送 {2}  {3}" -f $ok, $picked.Count, $it.Time.ToString('yyyy-MM-dd HH:mm:ss'), $it.File.Name)
    }
    else {
        $bad++
        Write-Host ("[{0}/{1}] 推送失败 {2}" -f $i, $picked.Count, $it.File.Name)
    }
}
Write-Host ''
Write-Host ("试点推送结束：成功 {0} 个，失败 {1} 个，目标 {2}" -f $ok, $bad, $RemoteDir)
if ($bad -gt 0) { Write-Host '存在推送失败，试点不通过，请排查后重跑'; exit 1 }

# 端侧实际数量核对：adb 报成功 ≠ 文件真的落在手机上（防假绿三重判定的第三条）
$remoteCount = ((& $Adb shell "find '$RemoteDir' -type f | wc -l" 2>$null) -join '').Trim()
Write-Host ("端侧文件数: {0}（试点 {1}）" -f $remoteCount, $picked.Count)
if ($remoteCount -ne [string]$picked.Count) {
    Write-Host '端侧数量与试点数不一致，试点不通过（不要继续全量导入）'
    exit 1
}

Write-Host '请在手机相册确认：① 动态照片能完整播放 ② 照片正常 ③ 时间/顺序正确'
