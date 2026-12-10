"""One place that decides where the app reads and writes files.

Normal run: the project folder.  Packaged with PyInstaller: the folder that
contains OfflineChess.exe, so `data`, `games`, `assets` and `engine` stay next
to the program and are writable.
"""

from __future__ import annotations

import sys
from pathlib import Path

if getattr(sys, "frozen", False):
    ROOT = Path(sys.executable).resolve().parent
else:
    ROOT = Path(__file__).resolve().parent.parent

DATA_DIR = ROOT / "data"
ENGINE_DIR = ROOT / "engine"
GAMES_DIR = ROOT / "games"
ASSETS_DIR = ROOT / "assets"
ENGINE_PATH = ENGINE_DIR / "stockfish.exe"
