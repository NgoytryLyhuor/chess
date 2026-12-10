# Offline Chess - one-time setup
# Usage:  powershell -ExecutionPolicy Bypass -File .\setup.ps1

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root
Write-Host ""
Write-Host "=== Offline Chess setup ===" -ForegroundColor Green

# 1. Python packages -------------------------------------------------------
Write-Host "[1/3] Installing Python packages..."
python -m pip install --upgrade --quiet -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "pip install failed. Is Python installed?" }

# 2. Stockfish -------------------------------------------------------------
$engine = Join-Path $root "engine\stockfish.exe"
New-Item -ItemType Directory -Force -Path (Join-Path $root "engine") | Out-Null

if (Test-Path $engine) {
    Write-Host "[2/3] Stockfish already present."
} else {
    Write-Host "[2/3] Downloading Stockfish (~78 MB, one time)..."
    $url = "https://github.com/official-stockfish/Stockfish/releases/latest/download/stockfish-windows-x86-64-universal.zip"
    $zip = Join-Path $root "engine\sf.zip"
    $tmp = Join-Path $root "engine\tmp"
    Invoke-WebRequest -Uri $url -OutFile $zip -UseBasicParsing
    Expand-Archive -Path $zip -DestinationPath $tmp -Force

    # Prefer the fastest binary this CPU can run.
    $exe = Get-ChildItem $tmp -Recurse -Filter *.exe |
        Sort-Object { if ($_.Name -match "avx2") { 0 } elseif ($_.Name -match "bmi2") { 1 } elseif ($_.Name -match "sse41") { 2 } else { 3 } } |
        Select-Object -First 1
    if (-not $exe) { throw "No engine executable found in the download." }
    Copy-Item $exe.FullName $engine -Force
    Remove-Item -Recurse -Force $tmp, $zip
}

# 3. Sanity check ----------------------------------------------------------
Write-Host "[3/3] Checking the engine..."
python -c "import chess.engine; e = chess.engine.SimpleEngine.popen_uci(r'engine\stockfish.exe'); print('   Engine:', e.id.get('name')); e.quit()"
python -c "from app import sound, pieces; sound.ensure_generated(); pieces._font_file(); print('   Sounds and piece font ready.')"

Write-Host ""
Write-Host "Done. Start the game with run.bat" -ForegroundColor Green
Write-Host ""
