# Offline Chess

A small desktop chess app that runs fully offline: play against a ladder of bots
from beginner to Stockfish strength, get plain-English coaching while you play,
then review the game, take lessons, solve puzzles and track your rating.

No account, no internet, no telemetry. Everything runs on this computer.

![Offline Chess](docs/screenshot.png)

## Run it

Double-click **`run.bat`** (or from a terminal):

```bat
cd /d D:\1.me\chess
python -m app.main
```

The first start takes a couple of seconds while the engine wakes up.

## What works today (v2.0)

### Play

- Click-click board with legal-move dots, last-move highlight, check highlight,
  coordinates, flip board and a promotion picker.
- **15 bots** from ~250 to 2850 Elo (`Pip` ... `Stockfish`), each with a short
  description. Low levels make deliberate human-like mistakes; high levels use
  Stockfish's `UCI_Elo` limiter.
- Play as White or Black, take back moves, resign, new game.
- **Coach panel**: after each of your moves it tells you Best / Good /
  Inaccuracy / Mistake / Blunder, what was better, and which piece you left
  hanging. It also warns you about loose pieces.
- **Hint** button (arrow on the board), live evaluation bar.
- **Opening names**: the current opening and its idea are shown as you play.
- Games are saved automatically as PGN in `games\`.
- Fully offline - Stockfish runs from `engine\stockfish.exe`.

### Study

- **Game review**: move-by-move table with coloured verdicts, accuracy score
  for both sides, a list of your worst moves and click-to-replay positions.
  "Analyse game" re-checks every position at depth 12, and "Practise my
  mistakes" adds positions from your blunders to the puzzle trainer.
- **Lessons**: 10 guided, data-driven lessons covering the board, check and
  mate, back-rank mate, knight forks, pins and skewers, king+queen mate,
  opening principles, hanging pieces, promotion and draws.
- **Puzzles**: 13 starter tactics plus any positions saved from your own games.
  Any move the engine rates within 30 centipawns of the best move is accepted.
- **Rating and stats**: local Elo (K=32), peak rating, W/L/D overall and per
  bot, puzzle and lesson progress, saved in `data\profile.json`.

### Polish

- Move, capture, check and game-over sounds (built-in Windows sounds, no files).
- Settings for board theme (Green, Blue, Wood, Slate), coach on/off, sound
  on/off and hiding the evaluation bar.
- One-click packaging into a standalone folder with `package.bat`.

## How to test

```bat
run.bat
python tools\validate_content.py  :: data files, openings, lessons, puzzles, rating, review
python tools\smoke_test.py        :: real app: e4, bot reply, coach, hint, undo
python tools\test_more.py         :: bot ladder, playing as Black, mate + PGN
python tools\test_features.py     :: review, lessons, puzzles, stats, settings
```

`test_features.py` needs the engine, like the other end-to-end tests.

## Setup on a new machine

Only needed if you move the project somewhere else:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```

It installs `chess` + `Pillow` and downloads the Stockfish binary into `engine\`.
The ~98 MB engine binary is not stored in git; run `setup.ps1` once per machine.

## Package a standalone copy

```bat
package.bat
```

This uses PyInstaller to build `dist\OfflineChess\OfflineChess.exe`, then copies
`data\` and `engine\` next to it. The packaged app keeps your rating, games and
saved puzzles inside `dist\OfflineChess\data`.

## Layout

```
app\
  main.py      Tk app, game flow, board and play screen
  ui.py        shared board widget and small UI helpers
  engine.py    Stockfish wrapper + background worker (priority queue)
  coach.py     move description, hanging pieces, verdict rules
  bots.py      the 15-level ladder
  openings.py  opening recognition from data/openings.json
  review.py    game-review table, accuracy and analysis
  learn.py     interactive lessons from data/lessons.json
  puzzles.py   tactics trainer from data/puzzles.json + saved mistakes
  profile.py   local Elo, per-bot stats, settings, progress
  stats.py     rating/stats window
  settings.py  settings dialog
  sound.py     built-in Windows sounds
  pieces.py    generates piece PNGs from the system font
  theme.py     colours, fonts, board themes, verdict colours
  paths.py     read/write locations for normal and packaged runs
data\          lessons.json, openings.json, puzzles.json, profile.json (yours)
docs\          screenshot
engine\        stockfish.exe
games\         saved PGN games
tools\         validation and end-to-end tests
launcher.py    entry point for packaging
PLAN.md        roadmap and design notes
run.bat        launcher
package.bat    PyInstaller build
setup.ps1      first-time setup
```

## Credits

Engine: [Stockfish](https://stockfishchess.org/) (GPLv3).
Move generation and rules: [python-chess](https://python-chess.readthedocs.io/).
Piece glyphs are rendered from the system font at first launch.
