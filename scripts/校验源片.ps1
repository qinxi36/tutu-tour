# 校验源片：调用 tools/verify_src.py（0 字节 / 视频帧数 / 文件头）
# 用法：powershell -File 校验源片.ps1 -Src D:\iPhoneMigration\master [-Ffmpeg ffmpeg] [-Python python]
param(
    [Parameter(Mandatory = $true)][string]$Src,
    [string]$Ffmpeg = 'ffmpeg',
    [string]$Python = 'python'
)

$ErrorActionPreference = 'Stop'
$tool = Join-Path (Split-Path $PSScriptRoot -Parent) 'tools\verify_src.py'
if (-not (Test-Path $tool)) { throw "找不到 $tool" }

& $Python $tool --src $Src --ffmpeg $Ffmpeg
if ($LASTEXITCODE -ne 0) {
    Write-Host ''
    Write-Host ('源片存在问题，明细见: ' + (Join-Path $Src '_坏片清单.csv')) -ForegroundColor Yellow
    Write-Host '处理建议：对清单里的视频重新从 iPhone 拷贝（确认设置→照片→传输到 Mac 或 PC = 保留原片）'
    exit 1
}
Write-Host '源片校验通过 ✅' -ForegroundColor Green
