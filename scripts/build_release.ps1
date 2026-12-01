# Build Darkbinary release:
#   1) PyInstaller onedir  -> dist\Darkbinary\
#   2) Portable ZIP         -> release\Darkbinary-Portable-<ver>.zip
#
# Usage:
#   powershell -ExecutionPolicy Bypass -File .\scripts\build_release.ps1

param(
    [switch]$SkipPyInstaller,
    [switch]$SkipZip
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Root = Resolve-Path (Join-Path $ScriptDir "..")
Set-Location $Root

$Version = "0.2.0"
$verFile = Join-Path $Root "VERSION"
if (Test-Path -LiteralPath $verFile) {
    $Version = (Get-Content -LiteralPath $verFile -Raw).Trim()
}

$DistDir = Join-Path $Root "dist\Darkbinary"
$ExePath = Join-Path $DistDir "Darkbinary.exe"
$ReleaseDir = Join-Path $Root "release"
New-Item -ItemType Directory -Force -Path $ReleaseDir | Out-Null

Write-Host "== Darkbinary release build v$Version ==" -ForegroundColor Cyan

if (-not $SkipPyInstaller) {
    Write-Host "`n[1/2] PyInstaller onedir..." -ForegroundColor Yellow
    python -m PyInstaller --noconfirm (Join-Path $Root "Darkbinary.spec")
    if (-not (Test-Path -LiteralPath $ExePath)) {
        throw "Build failed — missing $ExePath"
    }
    foreach ($extra in @("VERSION", "LICENSE")) {
        $src = Join-Path $Root $extra
        if (Test-Path -LiteralPath $src) {
            Copy-Item -LiteralPath $src -Destination (Join-Path $DistDir $extra) -Force
        }
    }
    Write-Host "  OK: $ExePath" -ForegroundColor Green
} else {
    Write-Host "`n[1/2] Skip PyInstaller" -ForegroundColor DarkYellow
    if (-not (Test-Path -LiteralPath $ExePath)) {
        throw "dist\Darkbinary\Darkbinary.exe not found."
    }
}

$ZipPath = Join-Path $ReleaseDir "Darkbinary-Portable-$Version.zip"
if (-not $SkipZip) {
    Write-Host "`n[2/2] Portable ZIP..." -ForegroundColor Yellow
    if (Test-Path -LiteralPath $ZipPath) { Remove-Item -LiteralPath $ZipPath -Force }
    Compress-Archive -Path (Join-Path $DistDir "*") -DestinationPath $ZipPath -CompressionLevel Optimal
    Write-Host "  OK: $ZipPath" -ForegroundColor Green
} else {
    Write-Host "`n[2/2] Skip ZIP" -ForegroundColor DarkYellow
}

Write-Host "`n== Done ==" -ForegroundColor Cyan
Write-Host "Run: $ExePath"
Write-Host "Portable: $ZipPath"
Write-Host @"

Publish tip:
  gh release create v$Version ``
    `"$ZipPath`" ``
    --title `"Darkbinary v$Version`" ``
    --notes `"MVP Manual + tema + in-app update`"

"@
