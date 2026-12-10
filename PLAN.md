# Roadmap & plan

This file is the plan for the project and the note of where we stopped.
Everything below is written so the next session can pick up without guessing.

## Where we are (v2.0 - feature complete)

The v1.0 playable game is finished, and the whole remaining roadmap from the
previous plan is now implemented:

| Feature | Status | What it adds |
|---|---|---|
| Game review | done | Move table, accuracy %, blunder list, replay positions, re-analysis |
| Interactive lessons | done | 10 guided lessons driven by `data/lessons.json` |
| Tactics trainer | done | 13 starter puzzles + positions saved from your own blunders |
| Opening names | done | Name + idea shown live while you play |
| Player rating + stats | done | Local Elo (K=32), W/L/D per bot, saved in `data/profile.json` |
| Polish | done | Sounds, settings, board themes, one-click packaging |
| Testing | done | Content validation + 3 end-to-end Tk/engine tests |

### Play

- Click-click board with legal-move dots, last-move highlight, check highlight,
  coordinates, flip board and a promotion picker.
- 15 bots from ~250 to 2850 Elo (`Pip` ... `Stockfish`).
- Play as White or Black, take back moves, resign, new game.
- Coach panel: Best / Good / Inaccuracy / Mistake / Blunder after each move,
  "better was ...", hanging-piece detection, mate warnings.
- Hint button (arrow), live evaluation bar.
- Opening name and idea shown live.
- Every finished game saved as PGN in `games\`.
- Fully offline: Stockfish runs from `engine\stockfish.exe`.

### Study

- **Game review** (`app/review.py`): one row per half-move, coloured verdicts,
  accuracy for both sides, your worst moves, click any move to replay the
  position and read the coach note. "Analyse game" re-evaluates every position
  at depth 12. "Practise my mistakes" writes the positions before your
  mistakes/blunders to `data/my_puzzles.json`.
- **Lessons** (`app/learn.py`, `data/lessons.json`): 10 lessons. Each step has
  a FEN, a prompt, expected move(s) (or `goal: no_hanging`), a hint and an
  explanation. Progress is stored per lesson in `data/profile.json`.
- **Puzzles** (`app/puzzles.py`, `data/puzzles.json`): "find the best move".
  The engine analyses the position; any move within 30 centipawns of the best
  move is accepted. Includes hint, show-solution, retry and next controls.
  Personal puzzles from game review are merged in automatically.
- **Rating/stats** (`app/profile.py`, `app/stats.py`): Elo starts at 800,
  K=32, expected score uses the bot Elo. Stores peak, overall W/L/D, per-bot
  W/L/D, puzzle count, completed lessons and the last 200 rating changes.
- **Openings** (`app/openings.py`, `data/openings.json`): 33 main lines,
  matched by the longest SAN prefix, with a one-line idea.

### Polish

- `app/sound.py`: built-in Windows sounds for move, capture, check, mate and
  game over (no asset files).
- `app/settings.py`: board theme, coach on/off, sound on/off, show/hide eval bar.
  Settings persist in `data/profile.json`.
- `package.bat`: PyInstaller build into `dist\OfflineChess`, with `data\` and
  `engine\` copied next to the exe.

## How to run / test

```bat
run.bat
python tools\validate_content.py   :: data + profile + review logic, no engine
python tools\smoke_test.py         :: plays e4, checks bot reply, coach, hint, undo
python tools\test_more.py          :: bot ladder, playing as Black, mate + PGN
python tools\test_features.py      :: review, lessons, puzzles, stats, settings
```

First-time setup on a new machine:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```

Packaging:

```bat
package.bat
```

`test_features.py` and the other end-to-end tests need `engine\stockfish.exe`.
`validate_content.py` needs only `chess` and standard Python.

## Data formats

`data/profile.json` (gitignored, per machine):

```json
{
  "rating": 800, "peak": 800,
  "games": 0, "wins": 0, "losses": 0, "draws": 0,
  "bots": {"Pawn": {"elo": 700, "w": 0, "l": 0, "d": 0}},
  "settings": {"board_theme": "Green", "coach": true,
               "sound": true, "show_eval": true},
  "puzzles_solved": 0,
  "lessons_done": ["board"],
  "history": [{"date": "...", "bot": "Pawn", "bot_elo": 700,
               "score": 1.0, "rating": 832, "delta": 32}]
}
```

`data/lessons.json`: `{ "lessons": [ { "id", "title", "blurb", "steps": [ ... ] } ] }`.
A step has `fen`, `prompt`, optional `moves` (list of UCI strings), optional
`goal` (`"no_hanging"`), `hint` and `explanation`. An empty `moves` with no
`goal` is an informational step with a "Next step" button.

`data/puzzles.json`: `{ "puzzles": [ { "id", "fen", "moves", "theme",
"difficulty", "hint", "source" } ] }`. `moves` is the solution line in UCI.

`data/openings.json`: `{ "openings": [ { "eco", "name", "moves", "idea" } ] }`.
`moves` is the line in SAN from the start.

`data/my_puzzles.json` (gitignored): written by game review, same puzzle shape.

## What is in git and what is not

Committed: all source code, data, docs, tests and `docs\screenshot.png`.

Not committed (on purpose):

- `engine\stockfish.exe` - about 98 MB. GitHub warns above 50 MB and the repo
  should stay small. `setup.ps1` downloads it in one step.
  If you really want it in git: `git add -f engine/stockfish.exe`.
- `assets\pieces\*.png` - generated from the Windows font on first launch.
- `games\*.pgn` - your personal games stay on your machine.
- `data\profile.json` and `data\my_puzzles.json` - your rating, settings and
  saved mistake positions stay on your machine.
- `build\`, `dist\`, `*.spec` - PyInstaller output.

## Code map (for the next session)

```
launcher.py      entry point used by PyInstaller
app\main.py      Tk app, board widget wiring, game flow, threads, PGN saving
app\ui.py        shared BoardView canvas, blend() and flat_button()
app\engine.py    Stockfish wrapper + background worker (priority queue)
app\coach.py     move description, hanging pieces, verdict rules, thresholds
app\bots.py      the 15-level ladder (skill/depth/random/uci_elo per bot)
app\openings.py  opening recognition; longest SAN prefix wins
app\review.py    move table, accuracy, re-analysis, mistake export
app\learn.py     lesson list + interactive step board
app\puzzles.py   puzzle trainer + save/load of personal puzzles
app\profile.py   Elo, per-bot stats, settings, progress, JSON persistence
app\stats.py     rating/stats window
app\settings.py  settings dialog
app\sound.py     built-in Windows sounds
app\pieces.py    generates piece PNGs from the system font
app\theme.py     colours, fonts, board themes, verdict colours
app\paths.py     ROOT/DATA/ENGINE/GAMES/ASSETS, normal and frozen
data\            lessons.json, openings.json, puzzles.json, profile.json
tools\           validate_content.py, smoke_test.py, test_more.py,
                 test_features.py
```

Useful design details:

- One engine process, serialized by a lock; jobs run on a worker thread with
  priorities (bot move = 0, hint = 1, review = 2, coach eval = 3).
- Every position is evaluated once at depth 10 and cached by ply, so the coach
  compares `eval[ply-1]` with `eval[ply]` to score your move.
- A `generation` counter invalidates stale results after undo / new game.
- Review and puzzle windows use their own `token` counters so late engine
  results are ignored after closing or moving to another position.
- Verdict thresholds: <25cp Good, <80cp Inaccuracy, <200cp Mistake, else Blunder.
- Low bots mix in random legal moves to be human-weak; bots 1320+ use
  Stockfish `UCI_LimitStrength` + `UCI_Elo`.
- Frozen paths: `app/paths.py` uses the folder that contains the exe, so a
  packaged copy writes profile/games/puzzles inside `dist\OfflineChess\data`.

## Ideas for later (not required)

- Save review reports to `docs\reviews\*.md` or export a PGN with comments.
- Add more puzzle packs generated from engine games, tagged by tactical motif.
- A small "daily puzzle" or spaced-repetition queue for saved mistakes.
- More lessons (endgames, rook endings, opening traps) as JSON only.
- Online play or puzzle import is deliberately out of scope: the app is offline.
