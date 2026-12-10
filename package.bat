@echo off
rem Build a self-contained OfflineChess folder in dist\OfflineChess.
setlocal
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found. Install Python 3.10+ and try again.
  pause
  exit /b 1
)

echo [1/3] Installing PyInstaller...
python -m pip install --upgrade --quiet pyinstaller
if errorlevel 1 (
  echo Could not install PyInstaller.
  pause
  exit /b 1
)

echo [2/3] Building OfflineChess.exe...
python -m PyInstaller --noconfirm --clean --windowed --name OfflineChess launcher.py
if errorlevel 1 (
  echo Build failed.
  pause
  exit /b 1
)

echo [3/3] Copying data and Stockfish next to the exe...
if not exist "dist\OfflineChess\data" mkdir "dist\OfflineChess\data"
if not exist "dist\OfflineChess\engine" mkdir "dist\OfflineChess\engine"
copy /Y "data\lessons.json" "dist\OfflineChess\data\lessons.json" >nul
copy /Y "data\openings.json" "dist\OfflineChess\data\openings.json" >nul
copy /Y "data\puzzles.json" "dist\OfflineChess\data\puzzles.json" >nul
if exist "engine\stockfish.exe" (
  copy /Y "engine\stockfish.exe" "dist\OfflineChess\engine\stockfish.exe" >nul
) else (
  echo WARNING: engine\stockfish.exe is missing. Run setup.ps1 before packaging.
)

echo.
echo Done. Run: dist\OfflineChess\OfflineChess.exe
echo Your games, rating and saved puzzles are stored in dist\OfflineChess\data.
echo.
pause
