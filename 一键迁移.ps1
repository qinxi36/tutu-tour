# 一键迁移入口：iPhone 相册（实况照片）→ 小米动态照片
# 用法：
#   powershell -ExecutionPolicy Bypass -File 一键迁移.ps1 -Phase all
#   powershell -ExecutionPolicy Bypass -File 一键迁移.ps1 -Phase build
#   powershell -ExecutionPolicy Bypass -File 一键迁移.ps1 -Phase fix-video
# 支持阶段：check / copy / check-src / build / fix-video / verify / pilot / import / verify-phone / all
# 各阶段说明：
#   build      : rebuild_all 重建动图/照片/视频，随后自动跑 heic_exif.py batch 把母版 HEIC 的 EXIF/GPS 注入 build 里的 JPEG
#   fix-video  : 对 build 目录里的独立视频做"流复制重封装"，只给缺安卓通用 udta 式 ©xyz 的视频补位置标签（零转码，mtime 不变）。
#                它要逐个读取并重写视频文件，所以纳入 all 后整体耗时会明显增加；只想快速重建（不修视频位置）时，
#                请单独跑 -Phase build（或跳过该阶段），不要跑 all。
#   all        : check → copy → check-src → build → fix-video → verify → pilot → import → verify-phone
param(
    [string]$Config = (Join-Path $PSScriptRoot 'config.json'),
    [ValidateSet('check', 'copy', 'check-src', 'build', 'fix-video', 'verify', 'pilot', 'import', 'verify-phone', 'all')]
    [string]$Phase = 'all',
    [switch]$SkipPilotConfirm
)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$logFile = Join-Path $root '迁移日志.txt'

function Log([string]$m) {
    $line = "[{0}] {1}" -f (Get-Date).ToString('HH:mm:ss'), $m
    Add-Content -LiteralPath $logFile -Value $line -Encoding UTF8
    Write-Host $line
}
function Step([string]$name, [scriptblock]$body) {
    Log ("===== 开始: {0} =====" -f $name)
    $sw = [Diagnostics.Stopwatch]::StartNew()
    & $body
    $sw.Stop()
    if ($LASTEXITCODE -ne 0 -and $null -ne $LASTEXITCODE) { throw ("阶段失败(exit $LASTEXITCODE): " + $name) }
    Log ("===== 完成: {0}  用时 {1:N1}s =====" -f $name, $sw.Elapsed.TotalSeconds)
}

if (-not (Test-Path $Config)) { throw "找不到配置文件: $Config（请复制 config.example.json 为 config.json）" }
# 必须显式指定 UTF8：config.json 是无 BOM 的 UTF-8，Windows PowerShell 5.1 下
# Get-Content 默认按 ANSI(如 cp936) 解码，会把中文路径读成乱码（如「全部照片」→「鍏ㄩ儴鐓х墖」）
$cfg = Get-Content -LiteralPath $Config -Raw -Encoding UTF8 | ConvertFrom-Json
$global:EXITCODE_OK = $true

$master = $cfg.masterDir
$build = $cfg.buildDir
$phone = $cfg.phoneDir
$adb = if ($cfg.adb) { $cfg.adb } else { 'adb' }
$ffmpeg = if ($cfg.ffmpeg) { $cfg.ffmpeg } else { 'ffmpeg' }
$python = if ($cfg.python) { $cfg.python } else { 'python' }
$timeCsv = if ($cfg.timeCsv) { $cfg.timeCsv } else { '' }

# adb 依赖 TEMP 可写；部分机器需要重定向
$adbTmp = Join-Path $root 'tmp'
New-Item -ItemType Directory -Force -Path $adbTmp | Out-Null
$env:TEMP = $adbTmp; $env:TMP = $adbTmp

Log ("配置: master={0} build={1} phone={2}" -f $master, $build, $phone)

$script:checks = {
    foreach ($cmd in @(@{N = 'ffmpeg'; C = $ffmpeg; A = '-version' }, @{N = 'python'; C = $python; A = '--version' }, @{N = 'adb'; C = $adb; A = 'devices' })) {
        try { $out = & $cmd.C $cmd.A 2>&1; Log ("  {0}: {1}" -f $cmd.N, (($out | Select-Object -First 1) -join ' ')) }
        catch { throw ("缺少依赖: " + $cmd.N) }
    }
    $devs = & $adb devices 2>$null | Where-Object { $_ -match '\s+device$' }
    if (-not $devs) { Log '  ⚠ 未检测到 adb 设备（小米未连接或未开启 USB 调试/安全模式）；copy/build 阶段仍可先跑' }
    else { Log ("  adb 设备: {0}" -f (($devs[0] -split '\s+')[0])) }
    $iphone = Get-PnpDevice -Class WPD -PresentOnly -ErrorAction SilentlyContinue | Where-Object { $_.FriendlyName -match 'iPhone|iPad' }
    Log ("  iPhone: " + $(if ($iphone) { '已连接' } else { '未连接（copy 阶段需要）' }))
    if ($master) { New-Item -ItemType Directory -Force -Path $master | Out-Null }
    if ($build) { New-Item -ItemType Directory -Force -Path $build | Out-Null }
}

$script:doCopy = {
    & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $root 'scripts\兜底复制.ps1') -Dest $master
}
$script:doCheckSrc = {
    & $python (Join-Path $root 'tools\verify_src.py') --src $master --ffmpeg $ffmpeg
    if ($LASTEXITCODE -ne 0) { throw "源片校验未通过，见 $master\_坏片清单.csv" }
}
$script:doBuild = {
    $args = @((Join-Path $root 'tools\rebuild_all.py'), '--src', $master, '--out', $build, '--ffmpeg', $ffmpeg)
    if ($timeCsv) { $args += @('--time-csv', $timeCsv) }
    & $python @args
    if ($LASTEXITCODE -ne 0) { throw '重建失败，见 _重建失败清单.csv' }
    # HEIC→JPEG 会丢 EXIF（GPS/拍摄时间）。必须在 rebuild_all 之后（读母版 HEIC 注入 build 里的 JPEG）。
    # heic_exif.py 自己会保留 mtime（导入顺序依赖它）并把 Orientation 置 1（ffmpeg 已把旋转烘焙进像素）。
    & $python (Join-Path $root 'tools\heic_exif.py') batch --src-master $master --build $build
    if ($LASTEXITCODE -ne 0) { throw 'HEIC EXIF/GPS 注入失败（heic_exif.py batch），见上方输出' }
}
$script:doFixVideo = {
    # 独立视频补位置标签：只处理缺安卓通用 udta 式 ©xyz 的视频，流复制重封装（零转码、mtime 不变、幂等）。
    # 单独成阶段是为了不改变 build 的语义（build 只做幂等重建，不每次重封装视频）。
    # 纯照片相册（没有独立视频）时 video_gps_bridge 会返回 1，这里必须先判空并跳过，否则全流程被误判失败。
    $vids = @(Get-ChildItem -LiteralPath $build -Recurse -File -ErrorAction SilentlyContinue |
              Where-Object { $_.Extension.ToLower() -in '.mp4', '.mov', '.m4v' })
    if ($vids.Count -eq 0) {
        Log 'fix-video：build 目录没有独立视频（纯照片相册），跳过该阶段（属正常，不算失败）'
        return
    }
    Log ("fix-video：发现 {0} 个独立视频，开始补位置标签" -f $vids.Count)
    & $python (Join-Path $root 'tools\video_gps_bridge.py') --root $build --ffmpeg $ffmpeg
    if ($LASTEXITCODE -ne 0) { throw '视频位置修复失败（video_gps_bridge.py），见上方输出' }
}
$script:doVerify = {
    & $python (Join-Path $root 'tools\verify_all.py') --out $build --ffmpeg $ffmpeg
    if ($LASTEXITCODE -ne 0) { throw '动图校验存在异常，见 _最终校验.csv' }
}
$script:doPilot = {
    & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $root 'scripts\导入试点.ps1') -SrcDir $build -RemoteDir "$phone/Pilot" -Count 10 -Adb $adb
}
$script:doImport = {
    & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $root 'scripts\导入全部_按时间顺序.ps1') -ImportRoot $build -RemoteRoot $phone -Adb $adb -Flat
    if ($LASTEXITCODE -ne 0) { throw '导入失败，可重跑续传' }
}
$script:doVerifyPhone = {
    $remoteCount = (& $adb shell "find '$phone' -type f | wc -l" 2>$null) -join ''
    $localCount = @(Get-ChildItem $build -Recurse -File | Where-Object { $_.Name -notlike '_*' }).Count
    $zero = (& $adb shell "find '$phone' -type f -size 0 | wc -l" 2>$null) -join ''
    Log ("  手机端: {0} 个（本地 {1}），0 字节 {2}" -f $remoteCount.Trim(), $localCount, $zero.Trim())
    & $adb shell 'content call --uri content://media/external --method scan_volume --arg external_primary' 2>$null | Out-Null
    & $adb shell 'am broadcast -a android.intent.action.MEDIA_MOUNTED -d file:///sdcard' 2>$null | Out-Null
    if ($zero.Trim() -ne '0') { throw '手机端存在 0 字节文件' }
    if ($remoteCount.Trim() -ne [string]$localCount) { throw '手机端文件数与本地不一致' }
}

$plan = switch ($Phase) {
    'all' { @('check', 'copy', 'check-src', 'build', 'fix-video', 'verify', 'pilot', 'import', 'verify-phone') }
    default { @($Phase) }
}
foreach ($p in $plan) {
    switch ($p) {
        'check' { Step 'check' $script:checks }
        'copy' { Step 'copy' $script:doCopy }
        'check-src' { Step 'check-src' $script:doCheckSrc }
        'build' { Step 'build' $script:doBuild }
        'fix-video' { Step 'fix-video' $script:doFixVideo }
        'verify' { Step 'verify' $script:doVerify }
        'pilot' {
            Step 'pilot' $script:doPilot
            if (-not $SkipPilotConfirm) {
                Log '试点文件已推送到手机，请在相册确认：动态照片能完整播放、照片正常、时间顺序正确。'
                Read-Host '确认无误后按回车继续全量导入（Ctrl+C 中止）'
            }
            Log '清理手机端试点文件夹（避免与全量导入重复计数）...'
            & $adb shell "rm -rf '$phone/Pilot'" 2>$null | Out-Null
        }
        'import' { Step 'import' $script:doImport }
        'verify-phone' { Step 'verify-phone' $script:doVerifyPhone }
    }
}
Log '全部阶段完成 ✅'
