# Roadmap & plan

This file is the plan for the project and the note of where we stopped.
Everything below is written so the next session can pick up without guessing.

## Where we are (v3.0 - chess.com-style redesign)

The v2.0 feature set is finished and the whole approved UX/UI redesign is now
implemented:

| Feature | Status | What it adds |
|---|---|---|
| Drag + click moves | done | Press-and-drag or click-click on every board |
| Smooth animation | done | Ease-out tweens, capture fade, castle rook, snap-back |
| Bot thinking pause | done | Per-bot `think` ranges + delay scheduler + thinking dots |
| Play-screen layout | done | Icon rail, player cards, move list, coach/info tabs |
| Promotion picker | done | Inline board picker, auto-queen setting |
| Game-over card | done | Non-blocking overlay with Rematch / Review / Close |
| Sound set | done | Locally synthesised WAVs in three volumes |
| Tabbed settings | done | General / Board / Sound, live apply and persistence |
| Review/Stats polish | done | Clickable eval graph and rating-history graph |
| Testing | done | New board unit test + all end-to-end tests updated |
| Clocks / premove / puzzle rating | deferred (P2) | Not needed to finish the redesign |

### Play

- Drag-and-drop **and** click-click moves. Right-click arrows/squares, Esc
  cancels. A drop outside a legal target animates back and never reaches the
  move list.
- Board layers: squares, marks, pieces, legal dots, arrows and a floating piece,
  so animation moves one canvas item instead of redrawing the board.
- Animation durations 90 / 150 / 240 ms (fast / normal / slow) with cubic ease;
  `off` skips the tween. Captures fade, castling moves both pieces, promotion
  swaps to the chosen piece near the end.
- 15 bots from ~250 to 2850 Elo (`Pip` ... `Stockfish`). Each bot has a
  `think` range; the UI samples it, scales by the Bot speed setting, adds a 10 %
  "deep think" and caps the total at 3 s (`instant` = 0 for tests).
- Left icon rail: Play, Review, Learn, Puzzles, Stats, Settings. Opponent card
  above the board, your card below; they swap on flip. Both show avatar, name,
  rating, captured material and material lead; the opponent shows thinking dots.
- Right panel tabs: **Moves** (SAN pairs, verdict icons, nav, live banner),
  **Coach** (verdicts, threats, hints) and **Info** (opponent picker, side,
  keyboard help).
- Side/opening/action bar with status, opening name, New game, Flip, Undo, Hint
  and Resign.
- Eval bar, hint arrow, last-move/check highlights, coordinates, legal dots,
  flip, PGN copy and automatic PGN saving.
- Game-over card with result, reason and rating delta. Rating is recorded once.

### Study

- **Game review** (`app/review.py`): one row per half-move, coloured verdicts,
  accuracy for both sides, your worst moves, click any move (or a point on the
  evaluation graph) to replay the position and read the coach note. "Analyse
  game" re-evaluates every position at depth 12. "Practise my mistakes" writes
  the positions before your mistakes/blunders to `data/my_puzzles.json`.
- **Lessons** (`app/learn.py`, `data/lessons.json`): 10 lessons. Each step has
  a FEN, a prompt, expected move(s) (or `goal: no_hanging`), a hint and an
  explanation. Moves can be dragged or clicked and animate when correct.
  Progress is stored per lesson in `data/profile.json`.
- **Puzzles** (`app/puzzles.py`, `data/puzzles.json`): "find the best move".
  The engine analyses the position; any move within 30 centipawns of the best
  move is accepted. Drag or click. Includes hint, show-solution, retry and next.
  Personal puzzles from game review are merged in automatically.
- **Rating/stats** (`app/profile.py`, `app/stats.py`): Elo starts at 800,
  K=32, expected score uses the bot Elo. Stores peak, overall W/L/D, per-bot
  W/L/D, puzzle count, completed lessons and the last 200 rating changes.
  The stats window draws the rating history as a line chart.
- **Openings** (`app/openings.py`, `data/openings.json`): 33 main lines,
  matched by the longest SAN prefix, with a one-line idea.

### Polish

- `app/theme.py`: chess.com-like dark palette, five board themes (Green, Brown,
  Blue, Walnut, Slate), Classic/Neo piece sets, animation and bot-speed tables.
- `app/pieces.py`: procedural piece rendering at 3x supersampling with shadows,
  per-size caches, fade frames and locally generated avatars.
- `app/sound.py`: move/capture/castle/check/promote/illegal/start/game-over/
  win/lose/low-time/correct/wrong WAVs synthesised into `assets/sounds/` at
  quiet/normal/loud volumes; playback via `winsound`.
- `app/settings.py`: tabbed General / Board / Sound dialog. Settings persist in
  `data/profile.json` and apply live (theme, piece set, animation toggles,
  coords, legal dots, last-move highlight, auto-queen, coach, eval bar, move
  ratings, shortcuts, bot speed, sound and volume).
- `package.bat`: PyInstaller build into `dist\OfflineChess`, with `data\` and
  `engine\` copied next to the exe.

## How to run / test

```bat
run.bat
python tools\validate_content.py   :: data + profile + review logic, no engine
python tools\test_board.py         :: geometry, drag, click-click, promotion, delay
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

`test_board.py` and `validate_content.py` need no engine. The other end-to-end
tests need `engine\stockfish.exe`.

## Data formats

`data/profile.json` (gitignored, per machine):

```json
{
  "rating": 800, "peak": 800,
  "games": 0, "wins": 0, "losses": 0, "draws": 0,
  "bots": {"Pawn": {"elo": 700, "w": 0, "l": 0, "d": 0}},
  "settings": {"board_theme": "Green", "piece_set": "Classic",
               "animations": true, "animation_speed": "normal",
               "bot_speed": "normal", "coach": true, "sound": true,
               "sound_volume": "normal", "show_eval": true,
               "show_coords": true, "show_legal": true,
               "highlight_last": true, "auto_queen": true,
               "show_move_ratings": true, "confirm_moves": false,
               "keyboard_shortcuts": true},
  "puzzles_solved": 0,
  "lessons_done": ["board"],
  "history": [{"date": "...", "bot": "Pawn", "bot_elo": 700,
               "score": 1.0, "rating": 832, "delta": 32}]
}
```

Old profiles are merged with the defaults, so missing new settings get sensible
values automatically.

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
- `assets\sounds\*.wav` - synthesised on first use.
- `games\*.pgn` - your personal games stay on your machine.
- `data\profile.json` and `data\my_puzzles.json` - your rating, settings and
  saved mistake positions stay on your machine.
- `build\`, `dist\`, `*.spec` - PyInstaller output.

## Code map (for the next session)

```
launcher.py      entry point used by PyInstaller
app\main.py      play screen, game flow, bot delay scheduler, PGN saving
app\board.py     layered board: drag/click state machine, marks, promotion,
                 animation, resize, arrows
app\widgets.py   flat_button, card, Avatar, PlayerCard, MoveList, EvalBar,
                 IconRail, EvalGraph, RatingGraph
app\overlay.py   game-over ResultCard
app\animation.py linear/ease helpers + Tween (16 ms after loop)
app\colours.py   hex/rgb conversion, blend/lighten/darken/readable_on
app\ui.py        compatibility re-exports (BoardView, flat_button, blend)
app\engine.py    Stockfish wrapper + background worker (priority queue)
app\coach.py     move description, hanging pieces, verdict rules, thresholds
app\bots.py      the 15-level ladder + per-bot think ranges
app\openings.py  opening recognition; longest SAN prefix wins
app\review.py    move table, eval graph, accuracy, re-analysis, mistake export
app\learn.py     lesson list + interactive step board
app\puzzles.py   puzzle trainer + save/load of personal puzzles
app\profile.py   Elo, per-bot stats, settings defaults/migration, progress
app\stats.py     rating/stats window + rating graph
app\settings.py  tabbed General / Board / Sound dialog
app\sound.py     synthesised WAV set + winsound playback
app\pieces.py    procedural piece PNGs, fade frames, avatars
app\theme.py     palette, fonts, board themes, animation/bot speeds
app\paths.py     ROOT/DATA/ENGINE/GAMES/ASSETS, normal and frozen
data\            lessons.json, openings.json, puzzles.json, profile.json
tools\           validate_content.py, test_board.py, smoke_test.py,
                 test_more.py, test_features.py
```

Useful design details:

- One engine process, serialized by a lock; jobs run on a worker thread with
  priorities (bot move = 0, hint = 1, review = 2, coach eval = 3).
- Every position is evaluated once at depth 10 and cached by ply, so the coach
  compares `eval[ply-1]` with `eval[ply]` to score every move, and the move list
  derives its verdict icons from the same numbers.
- A `generation` counter invalidates stale bot/eval results after undo / new
  game / resign. The bot delay job is cancelled with `after_cancel`.
- Bot delay: sample `bot["think"]`, scale by `BOT_SPEEDS`, add a deep think with
  10 % probability, clamp to 450-3000 ms, return 0 for `instant`.
- Review and puzzle windows use their own `token` counters so late engine
  results are ignored after closing or moving to another position.
- Verdict thresholds: <25cp Good, <80cp Inaccuracy, <200cp Mistake, else Blunder.
- Low bots mix in random legal moves to be human-weak; bots 1320+ use
  Stockfish `UCI_LimitStrength` + `UCI_Elo`.
- Frozen paths: `app/paths.py` uses the folder that contains the exe, so a
  packaged copy writes profile/games/puzzles inside `dist\OfflineChess\data`.

## Ideas for later (not required)

- Clocks/time controls, premove queue, puzzle streak/rating (P2 from the design).
- Save review reports to `docs\reviews\*.md` or export a PGN with comments.
- Add more puzzle packs generated from engine games, tagged by tactical motif.
- A small "daily puzzle" or spaced-repetition queue for saved mistakes.
- More lessons (endgames, rook endings, opening traps) as JSON only.
- Online play or puzzle import is deliberately out of scope: the app is offline.
