# Offline Chess

A small desktop chess app that runs fully offline: play against a ladder of bots
from beginner to Stockfish strength, get plain-English coaching while you play,
then review the game, take lessons, solve puzzles and track your rating.

No account, no internet, no telemetry. Everything runs on this computer.

![Offline Chess](docs/screenshot.png)

The interface borrows the comfortable parts of chess.com's interaction model -
drag or click pieces, short piece animations, player cards, a move list, a left
icon rail and an opponent that visibly thinks - while using its own name, piece
art, colours and locally generated sounds. No chess.com assets are bundled.

## Run it

Double-click **`run.bat`** (or from a terminal):

```bat
cd /d D:\1.me\chess
python -m app.main
```

The first start takes a couple of seconds while the engine wakes up.

## What works today (v3.0)

### Play

- **Drag and drop** or **click-click**: press a piece and drop it on a legal
  square, or click the piece and then the destination. Right-click draws arrows
  and marks squares; Esc cancels a selection.
- **Smooth movement**: a 90/150/240 ms ease-out tween (off/fast/normal/slow),
  capture fade, both pieces moving when castling, and a small snap-back on an
  illegal drop. Main board size adapts to the window.
- **15 bots** from ~250 to 2850 Elo (`Pip` ... `Stockfish`), each with a short
  description and its own thinking range. After the engine answers, the bot
  pauses for a realistic moment (Normal 0.7-1.4 s, with occasional deep thinks),
  so it never replies instantly. Fast / Normal / Slow / Instant are in Settings.
- **chess.com-style layout**: left icon rail, opponent card above the board and
  your card below, an optional evaluation bar and a right panel with
  **Moves / Coach / Info** tabs. Cards swap when the board is flipped and show
  captured material plus the material lead.
- **Move list**: SAN pairs with verdict icons, first/prev/next/last navigation,
  a "Return to live position" banner while previewing, and live auto-scroll.
- **Coach tab**: after each of your moves it tells you Best / Good / Inaccuracy /
  Mistake / Blunder, what was better, and which piece you left hanging. It also
  warns you about loose pieces.
- **Hint** button (arrow on the board), live evaluation bar, opening names.
- **Promotion** picker on the board itself (auto-queen by default), last-move and
  check highlights, coordinates, legal-move dots and board flip.
- **Game-over card** over the board with result, reason, rating change and
  Rematch / Review / Close buttons.
- **Keyboard**: arrows step through moves, Home/End jump, F flip, N new game,
  U undo, H hint, Esc cancel/live.
- Completed games are saved automatically as PGN in `games\`.
- Fully offline - Stockfish runs from `engine\stockfish.exe`.

### Study

- **Game review**: move-by-move table with coloured verdicts, accuracy score for
  both sides, a clickable evaluation graph, a list of your worst moves and
  click-to-replay positions. "Analyse game" re-checks every position at depth
  12, and "Practise my mistakes" adds positions from your blunders to the puzzle
  trainer.
- **Lessons**: 10 guided, data-driven lessons covering the board, check and
  mate, back-rank mate, knight forks, pins and skewers, king+queen mate,
  opening principles, hanging pieces, promotion and draws. Lessons accept drag
  or click moves and animate the correct answer.
- **Puzzles**: 13 starter tactics plus any positions saved from your own games.
  Drag or click a move; any move the engine rates within 30 centipawns of the
  best move is accepted.
- **Rating and stats**: local Elo (K=32), peak rating, W/L/D overall and per bot,
  a rating-history graph, puzzle and lesson progress, saved in
  `data\profile.json`.

### Polish

- **Board themes**: Green, Brown, Blue, Walnut and Slate, plus Classic and Neo
  procedural piece sets. Pieces are rendered locally at 3x supersampling.
- **Locally synthesised sounds**: move, capture, castle, check, promotion,
  illegal, start, win/lose/draw and lesson/puzzle feedback, in quiet /
  normal / loud volumes (Windows `winsound`). WAVs are generated on first use;
  nothing is downloaded.
- **Tabbed Settings**: General (bot speed, coach, eval bar, move ratings,
  shortcuts), Board (theme, piece set, animation speed and toggles) and Sound
  (volume and a test sound).
- One-click packaging into a standalone folder with `package.bat`.

## How to test

```bat
run.bat
python tools\validate_content.py  :: data files, openings, lessons, puzzles, rating, review
python tools\test_board.py        :: board geometry, click-click, drag, promotion, bot delay
python tools\smoke_test.py        :: real app: e4, bot reply, coach, hint, undo
python tools\test_more.py         :: bot ladder, playing as Black, mate + PGN
python tools\test_features.py     :: review, lessons, puzzles, stats, settings
python tools\test_audit_regressions.py :: preview, side, shortcuts, review reuse regressions
```

`test_board.py` and `validate_content.py` need no engine; the other end-to-end
tests need `engine\stockfish.exe`.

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
  main.py      Tk app, play screen, game flow, bot scheduler
  board.py     layered board widget: drag/click, dots, arrows, promotion, animation
  widgets.py   player cards, move list, eval bar, icon rail, graphs
  overlay.py   game-over result card
  animation.py easing helpers + 16 ms tween loop
  colours.py   colour blending helpers
  ui.py        compatibility re-exports (BoardView, flat_button, blend)
  engine.py    Stockfish wrapper + background worker (priority queue)
  coach.py     move description, hanging pieces, verdict rules
  bots.py      the 15-level ladder, including thinking-time ranges
  openings.py  opening recognition from data/openings.json
  review.py    game-review table, eval graph, accuracy and analysis
  learn.py     interactive lessons from data/lessons.json
  puzzles.py   tactics trainer from data/puzzles.json + saved mistakes
  profile.py   local Elo, per-bot stats, settings, progress
  stats.py     rating/stats window with rating graph
  settings.py  tabbed settings dialog
  sound.py     locally synthesised WAVs, played with winsound
  pieces.py    procedural piece PNGs with shadows and fade frames
  theme.py     palette, fonts, board themes, animation and bot speeds
  paths.py     read/write locations for normal and packaged runs
data\          lessons.json, openings.json, puzzles.json, profile.json (yours)
docs\          screenshot and UX/UI audit
engine\        stockfish.exe
games\         saved PGN games
tools\         validation, board unit tests and end-to-end tests
launcher.py    entry point for packaging
PLAN.md        roadmap and design notes
run.bat        launcher
package.bat    PyInstaller build
setup.ps1      first-time setup
```

## Credits

Engine: [Stockfish](https://stockfishchess.org/) (GPLv3).
Move generation and rules: [python-chess](https://python-chess.readthedocs.io/).
Piece glyphs and sounds are generated locally at first launch.
