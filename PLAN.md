# Roadmap & plan

This file is the plan for the project and the note of where we stopped.
Everything below is written so the next session can pick up without guessing.

## Where we are (v1.0 - playable)

Working today:

- Offline board with click-click moves, legal-move dots, last-move highlight,
  check highlight, coordinates, flip board and a promotion picker.
- 15 bots from ~250 to 2850 Elo (`Pip` ... `Stockfish`).
- Play as White or Black, take back moves, resign, new game.
- Coach panel: Best / Good / Inaccuracy / Mistake / Blunder after each move,
  "better was ...", hanging-piece detection, mate warnings.
- Hint button (arrow), live evaluation bar.
- Every finished game saved as PGN in `games\`.
- Fully offline: Stockfish runs from `engine\stockfish.exe`.

## Time to finish the whole app

About **8-10 hours** of focused building, i.e. **one full day** or **two short
sessions**. You can play after every session because each one ends with a
working commit.

| Feature | Time | What it adds |
|---|---|---|
| Game review | 1.5-2 h | Move-by-move table, accuracy %, blunder list, replay positions |
| Interactive lessons | 2-3 h | 8-10 guided lessons: mates, forks, pins, opening principles |
| Tactics trainer | 1.5 h | Puzzles, including positions taken from your own mistakes |
| Opening names | 1 h | Name + idea shown live while you play |
| Player rating + stats | 45 min | Your Elo, W/L/D per bot, saved between sessions |
| Polish | 1-2 h | Sounds, settings, board themes, one-click packaging |
| Testing and fixes | 1 h | Automated checks for every new feature |

## Build order for the next sessions

1. **Game review** - biggest teacher upgrade. After each game: table of moves
   with colours, accuracy score for both sides, click a move to see the board
   and the coach note, button "practise my mistakes".
2. **Lessons** - data-driven JSON (`data/lessons.json`): each lesson has steps
   with a FEN, a prompt, the expected move(s), a hint and an explanation.
   Planned lessons: the board, check/mate in one, back-rank mate, knight fork,
   pin and skewer, king+queen mate, opening principles, don't hang pieces.
3. **Puzzles** - "find the best move" trainer. Accept any move the engine rates
   within ~30cp of the best. Puzzle pack generated offline from engine games,
   plus positions saved from your own blunders.
4. **Openings** - `data/openings.json` with ~30 main lines (name + one-line
   idea), matched against the moves played.
5. **Rating** - local Elo (K=32) updated after each game, stored in
   `data/profile.json`, with a small stats tab.
6. **Polish** - move sounds, settings (board theme, coach on/off), and a
   single launcher.

## How to run / test

```bat
run.bat                          :: start the game
python tools\smoke_test.py       :: plays e4, checks bot reply, coach, hint, undo
python tools\test_more.py        :: bot ladder, playing as Black, mate + PGN
```

First-time setup on a new machine:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```

## What is in git and what is not

Committed: all source code, data, docs, tests and `docs\screenshot.png`.

Not committed (on purpose):

- `engine\stockfish.exe` - about 98 MB. GitHub warns above 50 MB and the repo
  should stay small. `setup.ps1` downloads it in one step.
  If you really want it in git: `git add -f engine/stockfish.exe`.
- `assets\pieces\*.png` - generated from the Windows font on first launch.
- `games\*.pgn` - your personal games stay on your machine.
- `data\profile.json` - your rating and settings stay on your machine.

## Code map (for the next session)

```
app\main.py      Tk app, board widget, game flow, threads, PGN saving
app\engine.py    Stockfish wrapper + background worker (priority queue)
app\coach.py     move description, hanging pieces, verdict rules, thresholds
app\bots.py      the 15-level ladder (skill/depth/random/uci_elo per bot)
app\pieces.py    generates piece PNGs from the system font
app\theme.py     colours, fonts, board themes, verdict colours
data\            future: lessons.json, openings.json, puzzles.json, profile.json
tools\           smoke tests
```

Useful design details:

- One engine process, serialized by a lock; jobs run on a worker thread with
  priorities (bot move = 0, hint = 1, coach eval = 3).
- Every position is evaluated once at depth 10 and cached by ply, so the coach
  compares `eval[ply-1]` with `eval[ply]` to score your move.
- A `generation` counter invalidates stale results after undo / new game.
- Verdict thresholds: <25cp Good, <80cp Inaccuracy, <200cp Mistake, else Blunder.
- Low bots mix in random legal moves to be human-weak; bots 1320+ use
  Stockfish `UCI_LimitStrength` + `UCI_Elo`.
