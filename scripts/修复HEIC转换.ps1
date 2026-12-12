# HEIC → JPEG 正确转换（避免 ffmpeg 默认选中 320x240 缩略图流）
# 用法：powershell -File 修复HEIC转换.ps1 -In a.HEIC -Out a.jpg [-Ffmpeg ffmpeg] [-Quality 2]
#       批量：-Dir D:\path [-Recurse]
param(
    [string]$In,
    [string]$Out,
    [string]$Dir,
    [switch]$Recurse,
    [string]$Ffmpeg = 'ffmpeg',
    [int]$Quality = 2
)

$ErrorActionPreference = 'Stop'

function Convert-One([string]$src, [string]$dst) {
    # 关键：不要加 -map 0:v:0，否则会取到 HEIC 内的缩略图流（得到 512x512 小图）
    & $Ffmpeg -y -hide_banner -loglevel error -i $src -q:v $Quality $dst
    if ($LASTEXITCODE -ne 0) { throw "转换失败: $src" }
    $size = (Get-Item $dst).Length
    Write-Host ("OK  {0}  ({1:N0} 字节)" -f (Split-Path $dst -Leaf), $size)
}

if ($In -and $Out) { Convert-One $In $Out; return }

if (-not $Dir) { throw '请指定 -In/-Out 或 -Dir' }
$gciArgs = @{ Path = $Dir; Filter = '*.heic'; File = $true }
if ($Recurse) { $gciArgs['Recurse'] = $true }
$files = @(Get-ChildItem @gciArgs)
if ($files.Count -eq 0) { Write-Host '没有找到 HEIC 文件'; return }
$i = 0
foreach ($f in $files) {
    $i++
    $dst = [IO.Path]::ChangeExtension($f.FullName, '.jpg')
    Convert-One $f.FullName $dst
    if ($i % 50 -eq 0) { Write-Host ("... {0}/{1}" -f $i, $files.Count) }
}
Write-Host ("完成：{0} 个" -f $files.Count)
