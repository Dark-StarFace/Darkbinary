# Build Darkbinary release:
#   1) PyInstaller onedir
#   2) Portable ZIP (folder utuh + BACA_INI.txt)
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

# Prefer clean alternate dist if classic dist\ is locked by a running exe
$DistDir = Join-Path $Root "dist\Darkbinary"
$AltDist = Join-Path $Root "dist_build\Darkbinary"
$ReleaseDir = Join-Path $Root "release"
New-Item -ItemType Directory -Force -Path $ReleaseDir | Out-Null

function Stop-DarkbinaryProcs {
    Get-Process -Name "Darkbinary" -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 1
}

Write-Host "== Darkbinary release build v$Version ==" -ForegroundColor Cyan
Stop-DarkbinaryProcs

if (-not $SkipPyInstaller) {
    Write-Host "`n[1/2] PyInstaller onedir..." -ForegroundColor Yellow
    $distArg = "dist"
    try {
        if (Test-Path -LiteralPath $DistDir) {
            Remove-Item -LiteralPath $DistDir -Recurse -Force -ErrorAction Stop
        }
    } catch {
        Write-Host "  dist\ locked — building to dist_build\ instead" -ForegroundColor DarkYellow
        $distArg = "dist_build"
        New-Item -ItemType Directory -Force -Path (Join-Path $Root "dist_build") | Out-Null
    }

    if ($distArg -eq "dist_build") {
        python -m PyInstaller --noconfirm --distpath (Join-Path $Root "dist_build") --workpath (Join-Path $Root "build_tmp") (Join-Path $Root "Darkbinary.spec")
        $DistDir = $AltDist
    } else {
        python -m PyInstaller --noconfirm (Join-Path $Root "Darkbinary.spec")
        $DistDir = Join-Path $Root "dist\Darkbinary"
    }

    $ExePath = Join-Path $DistDir "Darkbinary.exe"
    if (-not (Test-Path -LiteralPath $ExePath)) {
        throw "Build failed — missing $ExePath"
    }
    foreach ($extra in @("VERSION", "LICENSE")) {
        $src = Join-Path $Root $extra
        if (Test-Path -LiteralPath $src) {
            Copy-Item -LiteralPath $src -Destination (Join-Path $DistDir $extra) -Force
        }
    }
    $readmeSrc = Join-Path $Root "scripts\portable_readme.txt"
    if (Test-Path -LiteralPath $readmeSrc) {
        Copy-Item -LiteralPath $readmeSrc -Destination (Join-Path $DistDir "BACA_INI.txt") -Force
    }
    Write-Host "  OK: $ExePath" -ForegroundColor Green
} else {
    Write-Host "`n[1/2] Skip PyInstaller" -ForegroundColor DarkYellow
    if (Test-Path -LiteralPath (Join-Path $DistDir "Darkbinary.exe")) {
        # keep
    } elseif (Test-Path -LiteralPath (Join-Path $AltDist "Darkbinary.exe")) {
        $DistDir = $AltDist
    } else {
        throw "Darkbinary.exe not found under dist\ or dist_build\"
    }
    $ExePath = Join-Path $DistDir "Darkbinary.exe"
}

# Sanity: encodings must exist in base_library.zip
$baseLib = Join-Path $DistDir "_internal\base_library.zip"
if (-not (Test-Path -LiteralPath $baseLib)) {
    throw "Missing $baseLib — PyInstaller package incomplete"
}
python -c "import zipfile,sys; z=zipfile.ZipFile(sys.argv[1]); ok=any(n.startswith('encodings/__init__') for n in z.namelist()); sys.exit(0 if ok else 1)" "$baseLib"
if ($LASTEXITCODE -ne 0) {
    throw "base_library.zip missing encodings — do not ship this build"
}
Write-Host "  encodings check OK" -ForegroundColor Green

$ZipPath = Join-Path $ReleaseDir "Darkbinary-Portable-$Version.zip"
if (-not $SkipZip) {
    Write-Host "`n[2/2] Portable ZIP (whole folder)..." -ForegroundColor Yellow
    if (Test-Path -LiteralPath $ZipPath) { Remove-Item -LiteralPath $ZipPath -Force }
    # Zip the folder itself so extract yields Darkbinary\Darkbinary.exe + _internal\
    $parent = Split-Path -Parent $DistDir
    $leaf = Split-Path -Leaf $DistDir
    Compress-Archive -Path (Join-Path $parent $leaf) -DestinationPath $ZipPath -CompressionLevel Optimal
    Write-Host "  OK: $ZipPath" -ForegroundColor Green
} else {
    Write-Host "`n[2/2] Skip ZIP" -ForegroundColor DarkYellow
}

Write-Host "`n== Done ==" -ForegroundColor Cyan
Write-Host "Run: $ExePath"
Write-Host "Portable: $ZipPath"
Write-Host @"

Extract ZIP fully first. Never run the .exe from inside the ZIP window.

Publish tip:
  gh release create v$Version ``
    `"$ZipPath`" ``
    --title `"Darkbinary v$Version`" ``
    --notes-file docs\CHANGELOG.md

"@
