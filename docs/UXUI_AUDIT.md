# UX/UI Audit — Offline Chess v3.0

> **Purpose.** A deliberately honest, code-level audit of the current UX/UI work, written so a
> second AI agent (or a human reviewer) can verify every claim. It separates **what is built**,
> **what is expected to work**, **what only partly works**, and **what is not done**. It is not a
> marketing document, and it does not trust the README or PLAN without checking the code.

---

## 0. Snapshot

| Field | Value |
|---|---|
| Project root | `D:\1.me\chess` |
| Branch / HEAD | `main` / `8e77ad7 Redesign the interface with drag-and-drop, animation and a chess.com-style layout` |
| Previous feature commit | `cd293b1 Add game review, lessons, puzzles, openings, rating and packaging` |
| Audit date | 2026-12-10 |
| Working tree at audit start | clean (no uncommitted app changes) |
| OS / runtime | Windows, Python 3.13.0, Tk 8.6 |
| Libraries | `python-chess 2.0.0`, `Pillow 13.0.0` |
| Engine | `engine\stockfish.exe` present, ~103 MB |
| Main window | `1280x860`, minimum `1080x740` |
| Entry points | `python -m app.main`, `launcher.py`, `run.bat`, `package.bat` |
| Local profile at audit time | rating 834, 3 games, settings incl. `confirm_moves` (unused) |

### Evidence labels used below

- **[OBSERVED]** — reproduced during this audit with a real Tk app and a disposable profile.
- **[SUITE]** — covered by an automated test/validator in `tools/` that was re-run.
- **[STATIC]** — established by reading the code; not necessarily executed.
- **[NOT VERIFIED]** — plausible from code but not exercised here.

### Status legend

| Status | Meaning |
|---|---|
| **DONE** | Implemented and credible; the described behaviour exists. |
| **DONE WITH CAVEATS** | Implemented, but a meaningful condition, bug or UX gap is documented. |
| **PARTIAL** | Part of the intended feature exists; part does not. |
| **BUG (confirmed)** | Reproduced during this audit. |
| **RISK** | Code reading shows a failure mode that was not reproduced. |
| **NOT DONE** | Explicitly absent or deferred. |

---

## 1. Executive verdict

**Overall: strong visual redesign, real interaction depth, but not yet a finished product.**
The chess.com-inspired shell genuinely exists: left icon rail, two player cards, a large board with
drag-and-drop *and* click-click, legal-square dots, last-move highlight, check glow, right-click
arrows, inline promotion, animated moves, an eval bar, a move list with grading icons, a Coach/Info
tab area, a non-blocking game-over card, synthesised sounds, and a tabbed settings dialog. The board
input layer is the best-tested part of the codebase and the automated board tests pass.

The gap between "looks finished" and "is finished" is mostly in **state synchronisation around the
play screen**: preview/review mode, side selection, settings hot-rebinding, and window reuse. Those
are not cosmetic; they can leave the UI showing a position that is not the live game, or can make a
setting appear to apply when it will only apply after a restart.

### Scorecard

| Area | Verdict | One-line summary |
|---|---|---|
| Visual language / layout | **DONE** | Chess.com-style shell is real; own colours, art, name. |
| Board interaction (drag, click, legal moves) | **DONE** | Best-tested component; unit tests pass. |
| Move animation / sound feedback | **DONE WITH CAVEATS** | Works, but sound is Windows-only; animation is caller-driven. |
| Promotion picker | **DONE** | Inline picker + auto-queen; tested. |
| Play-screen state (live vs preview) | **BUG (confirmed)** | Preview banner/live position and game-over states can desync. |
| Coach panel | **DONE WITH CAVEATS** | Useful local verdicts, but depends on async evals and has comparison edge cases. |
| Settings | **DONE WITH CAVEATS** | Persist and mostly apply live; keyboard shortcuts need a restart; one dead setting. |
| Side selection | **BUG (confirmed)** | Radio changes `side_var` but not `human` until New game. |
| Study windows (lessons/puzzles/review/stats) | **DONE WITH CAVEATS** | Functional, but fixed-size boards and occasional stale reuse. |
| Keyboard shortcuts | **DONE WITH CAVEATS** | Work at launch; not re-bound after a settings save. |
| Responsive layout | **PARTIAL** | Main board resizes; study boards do not. |
| Accessibility | **PARTIAL** | Keyboard shortcuts + readable fonts; no screen-reader semantics, colour-only cues. |
| Packaging / offline guarantee | **DONE** | PyInstaller build succeeded; no runtime network calls. `setup.ps1` downloads Stockfish once (documented). |

### The five things a reviewer should look at first

1. `preview_move` / `go_live` / `push` interaction — the live banner and the board can disagree
   (`app/main.py:1103`, `:1131`, `:751`, `:1052`).
2. `set_side` / side radio — selecting Black does not switch sides until `new_game`
   (`app/main.py:617`).
3. `apply_settings` — keyboard shortcuts are bound once at startup and not re-bound
   (`app/main.py:452`, `:1236`).
4. `open_review` — reuses a window and can show the previous game's rows (`app/main.py:1171`).
5. `confirm_moves` — a persisted setting with **no effect anywhere** (`app/profile.py:34`).

---

## 2. How to reproduce the audit

Run from `D:\1.me\chess` on Windows:

```bat
pyflakes app tools
python tools\test_board.py
python tools\validate_content.py
python tools\test_features.py
python tools\test_more.py
python tools\smoke_test.py
```

All commands above are expected to pass on a machine with Stockfish present; they did at the time
of the redesign commit. The manual probes in this audit used a throwaway `Profile` in a
`tempfile.TemporaryDirectory()` so the real `data/profile.json` was never touched.

Minimal manual probe harness (used for the "observed" bugs):

```python
import tempfile, time, tkinter as tk
from pathlib import Path
import chess
from app.main import App
from app.profile import Profile

root = tk.Tk()
app = App(root, animate=False, bot_speed="instant")
tmp = tempfile.TemporaryDirectory()
app.profile = Profile(Path(tmp.name) / "p.json")

def pump(sec):
    end = time.time() + sec
    while time.time() < end:
        try:
            root.update()
        except tk.TclError:
            return
        time.sleep(0.02)

pump(0.3)
app.bot_turn = lambda: None          # isolate the UI from the engine
for san in ("e4", "c5"):
    app.push(app.board.parse_san(san))
app.preview_move(0)
print(app.preview_ply, app.live_banner.winfo_ismapped())
app.on_close()
tmp.cleanup()
```

> Note: `App(...)` accepts test-only kwargs (`animate`, `bot_speed`) and keeps legacy attributes
> (`status`, `evalbar`, `moves_san`, `on_square`, `side_var`, `live_banner`, … specifically so the
> tools in `tools/` keep working. Those attributes are part of the implicit test contract now.

---

## 3. Repository map (UI-relevant)

| Path | Lines | Role |
|---|---:|---|
| `app/main.py` | 1314 | Root window, play screen, bot scheduler, preview, settings apply, study-window launchers. |
| `app/board.py` | 833 | Layered board widget: drawing, drag/click state machine, promotion picker, marks, resize, animation entry. |
| `app/widgets.py` | 572 | `flat_button`, `Avatar`, `PlayerCard`, `MoveList`, `EvalBar`, `IconRail`, `EvalGraph`, `RatingGraph`. |
| `app/theme.py` | 94 | Palette, fonts, five board themes, two piece sets, animation/bot speeds, class-icon colours. |
| `app/settings.py` | 210 | Tabbed settings dialog (General / Board / Sound) and save. |
| `app/review.py` | 397 | Post-game review table, accuracy, eval graph, "analyse all", mistake export. |
| `app/learn.py` | 363 | Ten interactive lessons with goals and completion. |
| `app/puzzles.py` | 458 | Thirteen puzzles, engine acceptance, retry/solution, mistake saving. |
| `app/stats.py` | 121 | Rating/record window with `RatingGraph`. |
| `app/profile.py` | 168 | `DEFAULT_SETTINGS`, Elo bookkeeping, JSON persistence, history. |
| `app/coach.py` | 132 | Local verdict/classification/description of moves. |
| `app/sound.py` | 190 | Lazy synthesis of WAVs + Windows `winsound` playback. |
| `app/pieces.py` | ~200 | Procedural piece/avatar rendering, shadows, fade frames (Pillow). |
| `app/overlay.py` | ~60 | Non-blocking `ResultCard` overlay. |
| `app/engine.py` | ~134 | Stockfish wrapper, priorities, `win_percent`. |
| `app/bots.py` | ~99 | 15-bot ladder with `think` ranges. |
| `app/ui.py` | — | Legacy helpers still imported by `stats.py` (`flat_button`). |
| `tools/*` | — | Board unit tests, feature tests, content validator, smoke test, screenshot tool. |

### Design system in one table (`app/theme.py`)

| Token | Value(s) | Notes |
|---|---|---|
| Background | very dark navy | `BG`, `PANEL`, `PANEL_2`, `LINE` |
| Accent | green | primary actions, active rail icon, eval advantage |
| Text | off-white / muted grey | `TEXT`, `TEXT_DIM` |
| Semantic | red, amber, green | blunder, mistake/inaccuracy, good |
| Board themes | 5 named themes | Green, Brown, Blue, Walnut, Slate |
| Piece sets | 2 (`PIECE_SETS`) | Classic / Neo (procedural) |
| Animation speeds | 4 (`ANIM_SPEEDS`) | off (0 ms) / fast (90) / normal (150) / slow (240) |
| Bot speeds | 4 (`BOT_SPEEDS`) | instant / fast / normal / slow |
| Board size | `BOARD_PX` = 560 | resized at runtime by `BoardView.set_size` |
| Side panel | `SIDE_PANEL_W` = 328 | declared but the layout hard-codes 340 (`main.py:256`) |
| Fonts | `FONT_TITLE`, `FONT_B`, `FONT_S`, `FONT_MONO`, … | four extra font constants are declared and unused |

**Noted unused tokens [STATIC]:** `SIDE_PANEL_W`, `FONT_TITLE_SM`, `FONT_HUGE`, `FONT_ICON_SM` are defined in `app/theme.py` but not referenced by the UI. This is harmless, but it
means the "design system" has dead constants that could confuse the next agent.

---

## 4. Play screen — layout and behaviour

### 4.1 Shell layout

**Built [STATIC]**

- Root window `1280x860`; three columns: 58 px icon rail, centre board column, 340 px side panel.
- Top: opponent `PlayerCard` (avatar, name, rating, captured material, clock placeholder).
- Bottom: your `PlayerCard`.
- Centre: `BoardView` inside a framed container with an eval bar to its left and a bottom action
  bar (`New game`, `Hint`, `Undo`, `Resign`, flip, live/resume).
- Side panel: game header, `Moves` / `Coach` / `Info` tabs, `MoveList`, coach text, opening label.
- Floating `ResultCard` overlay centred over the board area on game end.
- A `live_banner` ("Reviewing move N of M — press End or Live to resume") appears above the board
  when previewing history.

**Expected**

- Window should stay usable from 1080x740 upward; board should shrink/grow without breaking
  coordinates; side panel should not clip.

**Evidence**

- `app/main.py:52` `class App`; layout builders around the `_build_*` methods; `main.py:157` board
  container; `main.py:214`/`:219` `live_banner`; `main.py:208` `result_card`.
- `app/board.py:157` `set_size`, responsive re-render.
- `app/widgets.py:60` `PlayerCard`, `:383` `IconRail`, `:324` `EvalBar`.

**Test coverage**

- [SUITE] `tools/test_board.py` verifies geometry round-trips at one size and flipped/unflipped.
- [OBSERVED] Manual resize of the main window reflows the board and redraws pieces.
- No automated test asserts the icon-rail width, side-panel width, or tab contents.

**Limitations / gaps**

- `SIDE_PANEL_W` is declared but the side panel is effectively a fixed layout value; the constant is
  not the single source of truth.
- The `clock` label in `PlayerCard` (`widgets.py:102`) is a placeholder: there are **no clocks** in
  v3.0. See §12.
- Captured material is a real per-piece tray: `PlayerCard.update_board` (`widgets.py:138`) draws
  small captured-piece images plus a `+N` material lead. It is rebuilt from the current board rather
  than animated, so captures appear in the card as the board updates.
- On very small windows (below the 1080x740 minimum) Tk will still allow some clipping if the user
  forces it; the app relies on `minsize` rather than a scrollable layout.

### 4.2 Board interaction

**Built [STATIC + SUITE]**

- **Drag and drop:** press an own piece, drag a floating sprite, release on a legal square.
- **Click-click:** click piece, legal dots appear, click destination; clicking another own piece
  switches selection instead of moving.
- **Legal-move dots:** small dot on empty destinations, ring on capture destinations.
- **Last-move highlight:** from/to squares tinted (toggleable via `highlight_last`).
- **Check indicator:** king square glows red when in check.
- **Right-click marks:** right-click a square toggles a coloured square mark; right-drag draws a
  red arrow. Marks/arrows clear on the next animated move and on reset (`board.py:660–694`,
  `:712–713`).
- **Snap-back:** illegal drop returns the sprite; instant when animations are off.
- **Read-only mode:** board can be shown without accepting input.
- **Flip:** `flipped` swaps orientation and updates coordinate labels.
- **Resize:** `set_size` recomputes square size and redraws.

**Expected**

- No move should ever be accepted from the opponent's pieces, on an illegal destination, or while
  the board is read-only.
- A drag that starts off-board or on an empty square should do nothing.
- The floating sprite and selection dots must be cleaned up after every release.
- Promotion must ask (or auto-queen) before committing.

**Evidence**

- `app/board.py:32` `class BoardView`; `:384` `_on_press`; `:475` `_on_release`;
  `:558` `_commit`; `:638` `_promotion`; `:697` `animate_move`; `:260` `_draw_marks`;
  `:170` `set_interactive`; `:196` `show`; `:157` `set_size`.
- `app/main.py:689` `on_square` is an **additional** click path used by tests and study windows.

**Test coverage [SUITE] — `tools/test_board.py`**

- `square_at(xy(s))` round-trips flipped and unflipped.
- Click-click selects, shows targets, fires `on_move` exactly once, and works repeatedly.
- Clicking a second own piece switches selection without moving.
- Drag to legal square fires; sprite is cleaned up; illegal drop never fires and clears selection;
  snap-back is instant when animation is off; opponent pieces are inert.
- Read-only board ignores clicks and drags.
- Promotion picker opens and queen choice commits; auto-queen skips the picker.
- Animation-off commits immediately and leaves no tween running.

**Limitations / gaps**

- `set_interactive` exists but the study windows (lessons, puzzles) do **not** call it; they rely on
  their `on_move` callback returning `False`. That works, but it is a different contract than the
  main play screen and is easy to get wrong for a future window.
- Keyboard/touch accessibility is absent: no focus ring, no arrow-key navigation of squares.
- There is no "premove" queue (deferred) and no explicit "clear all marks" action; marks/arrows are
  wiped by the next move. Right-click annotation is also disabled while the board is non-interactive,
  so **you cannot draw arrows while previewing a past position** even though that is a core
  chess.com analysis habit (`_can_touch` requires `interactive`, `board.py:376`). [STATIC]
- Drag-and-drop has no drag threshold: a press-and-release on the same square is treated as a click
  (fine), but a tiny accidental movement still starts a drag.

### 4.3 Move animation

**Built [STATIC]**

- `Tween` with easing; `animate_move(before, move, after, on_done=None)` animates a sliding piece,
  a fading captured piece, and a rook slide on castling; `animations` setting and redirect to
  instant commit.
- `app/theme.py:82` `ANIM_SPEEDS = {off: 0, fast: 90, normal: 150, slow: 240}` ms.

**Expected**

- With animations on, the board must not accept the next input until the tween finishes (or must
  accept it safely); the final board must equal `after`.
- With animations off, `on_done` must fire synchronously.

**Evidence**

- `app/board.py:697` `animate_move`; `app/main.py:751` `push` calls `animate_move` then
  `ensure_eval()`; `app/animation.py` `Tween`.

**Test coverage**

- [SUITE] "animation off" case in `tools/test_board.py` asserts immediate commit and no running
  tween.
- No test asserts the animated path's end state or input blocking.

**Limitations / gaps**

- `_commit` (the actual move application) does **not** animate. Every caller must remember to call
  `animate_move`. `App.push`, lessons and puzzles do; a new caller that forgets will silently get
  an instant move.
- Animation and engine evaluation are interleaved: `push` calls `ensure_eval()` immediately after
  starting the animation (`main.py:751`), before game-over/bot logic. This is usually fine because
  eval is async, but it means the coach can receive an eval for a position whose animation is still
  running.
- If the window is resized mid-animation, the tween redraws against the new square size; this was not
  stress-tested. [RISK]

### 4.4 Promotion picker

**Built [STATIC + SUITE]**

- Inline overlay on the destination file with Q/R/B/N choices.
- `auto_queen` setting skips the picker and commits a queen.

**Expected**

- Picker must appear before `on_move` is called; choosing a piece commits exactly once; dismissing
  should not leave a half-move.

**Evidence**

- `app/board.py:638` `_promotion`; `app/board.py:567` promotion branch in the commit path.
- `app/profile.py` `auto_queen` default.

**Test coverage**

- [SUITE] `tools/test_board.py` promotion tests (picker opens, queen commits, auto-queen skips).

**Limitations / gaps**

- The picker is mouse-only (no keyboard Q/R/B/N), which is a small accessibility gap.
- There is no "cancel promotion" gesture documented; clicking elsewhere on the board is the de-facto
  cancel and relies on the board's own press handler.

### 4.5 Side panel: moves, coach, info, eval

**Built [STATIC]**

- `MoveList` renders numbered SAN pairs, highlights the current ply, and shows a rating icon/text
  when `show_move_ratings` is on.
- `Coach` tab shows the latest plain-English verdict and a rolling explanation; `Info` shows opening
  name/ECO/idea and game metadata.
- `EvalBar` shows a white/black advantage split derived from the latest eval, with mate handling.
- Clicking a move in `MoveList` enters preview; `End`/`Live` returns.

**Expected**

- Clicking move N should show the position after N plies without modifying the live game.
- Ratings shown next to a move must correspond to that move, not a neighbour.
- The eval bar must not claim a decisive advantage for a position that has not been evaluated yet.

**Evidence**

- `app/widgets.py:182` `MoveList`; `:324` `EvalBar`.
- `app/main.py:525` `render_moves`; `:534` `_move_ratings`; `:1103` `preview_move`;
  `:1131` `go_live`.

**Test coverage**

- [SUITE] `tools/test_features.py` exercises the move list and preview indirectly.
- [OBSERVED] Clicking the latest move exits preview via `go_live()` instead of showing the final
  position; on a finished game this leaves the status text stale (BUG-2). Clicking any earlier move
  only previews and never plays (verified; see BUG-2b).
- No test asserts rating-icon/move alignment for promotions or when an eval is missing.

**Limitations / gaps**

- Move ratings depend on asynchronous engine evals. Early plies can render without a rating and
  then update later; the list is rebuilt, which can lose scroll position. [STATIC/RISK]
- `move == best` compares `chess.Move` objects. A promotion move encoded with a different promotion
  piece than the engine's best (e.g. underpromotion vs queen) will not compare equal even when it is
  effectively the same move, so "Best" can be missed. [RISK]
- `render_moves` rebuilds the whole list on each update; with long games this is O(n) per eval and
  re-creates widgets instead of updating text. [STATIC]
- Eval bar shows nothing/neutral before the first eval; there is no "analysing…" state on the bar
  itself (the coach panel has thinking dots).

### 4.6 Bot thinking and delay

**Built [STATIC + SUITE]**

- 15-bot ladder (`app/bots.py`) with Elo, skill, depth, time, random-move chance and per-bot `think`
  range.
- `App._think_delay` samples the range, applies `bot_speed` scaling, 10% "deep think", 450 ms floor,
  3 s cap.
- Scheduler uses `after_cancel` + a `generation` guard; thinking dots show in the UI.
- Bot engine work runs on the worker thread at priority 0.

**Expected**

- The bot should never answer instantly on "normal"; a new game / resign / close must cancel pending
  callbacks so a stale bot move cannot land in the next game.

**Evidence**

- `app/main.py:795` `_think_delay`; `:821` `bot_turn`; `:811` `after_cancel`;
  `:97`/`:828` `generation`; `app/bots.py` `think` ranges; `app/engine.py` priorities.

**Test coverage**

- [SUITE] `tools/test_board.py` "bot thinking delay": normal delay stays inside the bot range; slow
  adds more thinking.
- [SUITE] `tools/test_more.py` plays a full game with bot replies.

**Limitations / gaps**

- "instant" still has the engine round-trip; it is not truly synchronous.
- The 3 s cap can make a slow bot feel identical to a normal one on weak hardware.
- Thinking dots are cosmetic; there is no cancel button while the bot is thinking (New game cancels
  via generation, but the affordance is implicit).

### 4.7 Game over and result card

**Built [STATIC + SUITE]**

- `ResultCard` overlay with title, subtitle, Elo detail and `Rematch` / `Review` / `Close`.
- Rating is updated once per finished game via `profile.record_result`.
- PGN is saved at game end/resign (`save_pgn`, `main.py:930`).
- Status label mirrors the result; undo is disabled after game over.

**Expected**

- Overlay must not block interacting with the board for review (it is non-blocking by design).
- Rematch resets board, clocks (none), coach, eval, preview, result card, and move list.
- The result must be recorded exactly once even if resign is pressed twice or the window closes.

**Evidence**

- `app/overlay.py:49` `show`, `:59` `hide`; `app/main.py:872` `check_game_over`;
  `:899` `result_card`; `:928` `save_pgn`; `:1080` `resign`; `:1094` result handling.

**Test coverage**

- [SUITE] `tools/test_more.py` covers mate + PGN saving; `tools/smoke_test.py` covers resign/undo.
- [SUITE] `tools/validate_content.py` covers profile record/peak/persist.

**Limitations / gaps**

- `save_pgn` only runs at game end/resign, so an app crash or force-close loses the in-progress game.
  There is no "save current game" button. [STATIC]
- Undo is disabled after game over, so you cannot "take back" the losing move from the result card;
  you must start a new game. [STATIC]
- The result card stays visible during preview (see §9), which can obscure the board while reviewing.
- Rematch while previewing is not explicitly tested for stale banner/ply state. [RISK]

### 4.8 Sound

**Built [STATIC]**

- `app/sound.py` synthesises move/capture/castle/check/game-end/click WAVs into `assets/sounds/`
  on first use (39 files, ~0.13 s each) and plays them via Windows `winsound`.
- Volume setting (`sound_volume`) and on/off (`sound`) are persisted.

**Expected**

- Sounds must be optional, must not block the UI, and must not throw when a file is missing.

**Evidence**

- `app/sound.py:176` `play`; `:5`/`:16`/`:177` `winsound`; lazy generation in `ensure`/first play.

**Test coverage**

- [SUITE] No test asserts audio output (hard to automate). Import and synthesis are exercised
  indirectly by startup.
- [OBSERVED] Files are generated in `assets/sounds/` on first use.

**Limitations / gaps**

- **Windows-only playback.** On non-Windows, `winsound` is unavailable; the code guards the import,
  so the app runs silently rather than crashing, but the sound feature does not exist there.
- Volume is applied by scaling samples at synthesis time or by playback API depending on platform;
  the three "volumes" are coarse, not a continuous slider. [STATIC]
- No test verifies that the correct event maps to the correct file.

### 4.9 Settings dialog

**Built [STATIC + SUITE]**

- Tabbed `General` / `Board` / `Sound` dialog (`app/settings.py:15`), modal-ish Toplevel.
- Persists: `board_theme`, `piece_set`, `show_coords`, `show_legal`, `highlight_last`,
  `show_eval`, `show_move_ratings`, `coach`, `sound`, `sound_volume`, `animations`,
  `animation_speed`, `bot_speed`, `auto_queen`, `keyboard_shortcuts`, `confirm_moves`.
- `save()` (`settings.py:188`) writes to the profile and calls `App.apply_settings`
  (`main.py:1236`).

**Expected**

- Every setting should take effect immediately after Save (or clearly say "restart required").
- Cancel/close without save must not mutate anything.

**Evidence**

- `app/settings.py:125` `_general`, `:147` `_board`, `:165` `_sound`, `:188` `save`.
- `app/main.py:1236` `apply_settings`; `app/profile.py:93` `set_setting`.

**Test coverage**

- [SUITE] `tools/test_features.py` opens Settings, sets theme/coach/sound/eval vars, saves, and
  asserts `show_eval` off unmaps the eval bar, plus persistence.

**Limitations / gaps**

- **Keyboard shortcuts are bound once at startup** (`main.py:452` `_bind_keys`); toggling
  `keyboard_shortcuts` and saving updates the profile but does not unbind/rebind until restart.
  [OBSERVED]
- **`confirm_moves` is dead.** It is persisted (`profile.py:34`) and shown nowhere; no code reads it.
  [STATIC]
- Changing `board_theme` / `piece_set` applies live to the main board, but study windows already open
  keep their old piece set/theme until reopened. [STATIC]
- `animation_speed` / `bot_speed` are applied through module-level maps; there is no live preview in
  the dialog, so the user has to save and play to judge the speed.
- Sound volume changes may not affect an already-playing sound (expected) and are not previewed in
  the dialog.

---

## 5. Study windows

All three study windows are separate `tk.Toplevel`s with their own `BoardView`, so they can be open
alongside the play screen. That is good for "study while playing", but it is also the source of the
stale-state bugs in §9.

### 5.1 Lessons (`app/learn.py`, 363 lines)

**Built**

- Ten lessons from `data/lessons.json` (ids: `board`, `checkmate`, `back-rank`, `knight-fork`,
  `pin-skewer`, `queen-mate`, `opening-principles`, `dont-hang`, `promotion`, `draws`).
- Each lesson has a start FEN, a goal predicate, hints, explanation and a completion mark.
- Moves animate; goal checks run after each user move; completion persists via `mark_lesson`.
- Board is created at a fixed 520 px (`learn.py:105/112`).

**Expected**

- Only legal user moves should be accepted; the goal should be evaluated on the resulting board;
  completing a lesson should mark it and update the list without closing the window.

**Evidence**

- `app/learn.py:34` `class LessonWindow`; `:237` `_on_move`; goal check around `:221`/`:294`;
  completion around `:171`/`:354`.

**Coverage**

- [SUITE] `tools/validate_content.py` validates lesson data and goal predicates.
- [SUITE] `tools/test_features.py` drives the lesson window through the UI.

**Limitations**

- Fixed 520 px board with no resize; on a large monitor it looks small next to the main board.
- `BoardView.set_interactive` is not used; read-only phases rely on `_on_move` returning `False`.
- Lesson progress is a boolean per lesson (`lesson_done`), with no notion of attempts or scores.
- No "next lesson" auto-advance; the user closes and reopens.

### 5.2 Puzzles (`app/puzzles.py`, 458 lines)

**Built**

- Thirteen puzzles from `data/puzzles.json` (ids include `back-rank-1`, `queen-mate-1`,
  `knight-fork-queen`, … `protected-queen-mate`).
- Puzzle flow: user move → engine acceptance within 30 cp (`puzzles.py:299/389`) → opponent reply → next expected move; retry and "show solution" (`:218`/`:227`); mistakes saved to
  `data/my_puzzles.json`; solved count persisted.
- Moves animate (`:107/111/147/356`).

**Expected**

- A wrong move must not advance the puzzle; retry must restore the puzzle start; solution must not
  count as solved; solving must increment `puzzles_solved` once.

**Evidence**

- `app/puzzles.py:86` `class PuzzleWindow`; `:308` `_on_move`; `:218`/`:227` `_solution`;
  `:299`/`:389` the 30 cp acceptance.

**Coverage**

- [SUITE] `tools/validate_content.py` validates puzzle data and legal move sequences.
- [SUITE] `tools/test_features.py` solves at least one puzzle through the UI.

**Limitations**

- No puzzle rating/streak (deferred P2); only a lifetime solved counter.
- Fixed board size, same as lessons.
- "Show solution" is not guarded against being used to increment the solved counter? It is intended
  not to count; this is covered by the feature test but worth re-checking after edits. [RISK]
- Engine acceptance at 30 cp can reject a "good enough" alternative mate line in rare positions.

### 5.3 Review (`app/review.py`, 397 lines)

**Built**

- Post-game analysis window: table of plies with SAN, classification, centipawn loss, best move;
  accuracy score; clickable `EvalGraph`; "Analyse all" runs the engine over the game; export of
  mistakes.
- Reuses the current game's move stack and evals.

**Expected**

- Opening Review after a new game must show the **current** game, not the previous one.
- "Analyse all" must be cancellable and must not freeze the UI.
- Accuracy must degrade gracefully when evals are missing.

**Evidence**

- `app/review.py:106` `class ReviewWindow`; analysis loop around `:145`/`:217`; table `:196`;
  mistake export `:373`–`:392`; `app/main.py:1171` `open_review`.

**Coverage**

- [SUITE] `tools/validate_content.py` `test_review` checks accuracy/eval math on a fixed 4-ply game.
- [SUITE] `tools/test_features.py` opens Review through the UI.

**Limitations**

- **Window reuse:** `open_review` reuses an existing window; after `new_game` the window can keep
  stale rows from the previous game until explicitly refreshed. [OBSERVED — see §9]
- The analysis loop relies on the shared worker; opening Review while the bot is thinking queues
  behind priority 0, which is correct but can feel slow.
- Accuracy formula is a heuristic, not Lichess/chess.com-equivalent; it is documented as such.
- No per-move "explain this move" from the review table (the coach text lives on the play screen).

### 5.4 Stats (`app/stats.py`, 121 lines)

**Built**

- Rating, peak, W/L/D, games, puzzles solved, and a `RatingGraph` (`widgets.py:515`) of history.
- Rebuilt on open; the graph is a canvas drawing, no external plotting dependency.

**Expected**

- Numbers must match `profile.json`; a new result must appear after reopening.

**Coverage**

- [SUITE] `tools/validate_content.py` profile record/peak/persist.
- [OBSERVED] Opens and renders with the local profile (3 games).

**Limitations**

- Fixed window 720x680; the graph does not resize with the window.
- No time controls, no per-bot breakdown table, no streak; history is capped by whatever the profile
  stores.
- `stats.py` still imports `flat_button` from the legacy `app/ui.py` rather than `app/widgets.py`,
  so there are two button implementations in the tree. [STATIC]

---

## 6. Cross-cutting behaviour

### 6.1 Keyboard shortcuts

| Key | Action | Bound where |
|---|---|---|
| `N` | New game | `main.py:452` `_bind_keys` |
| `H` | Hint | same |
| `U` | Undo | same |
| `R` | Resign | same |
| `L` | Live / return to current position | same |
| `Home` | Jump to start (preview) | same |
| `End` | Jump to live | same |
| `Left` / `Right` | Step preview | same |
| `F` | Flip board | same |

**Caveat [OBSERVED]:** bindings are created once in `_bind_keys` and are not re-registered by
`apply_settings`. Turning shortcuts off in Settings saves the preference, but the keys keep working
until the app restarts; turning them back on has the symmetric problem.

### 6.2 Persistence

- `app/profile.py` writes `data/profile.json` atomically enough for a desktop app (read-modify-write
  of a single JSON file) and is gitignored.
- `DEFAULT_SETTINGS` (`profile.py:19`/`:46`) is the schema; unknown keys are preserved by the load
  path, so old profiles survive upgrades.
- [SUITE] `tools/validate_content.py` verifies settings/rating/lesson/puzzle persistence across a
  reload.
- **Risk:** no file lock and no backup; two app instances (or a crash mid-write) can lose the
  profile. [STATIC]

### 6.3 Error handling

- Missing engine: `engine_missing` path is handled and surfaced; the board stays interactive, but no
  move is accepted, and the status does not change to an explicit "engine missing" message in the
  play flow. [OBSERVED earlier]
- Engine crash mid-game: the worker exposes `error`; `App` surfaces it in the coach/status area.
  Recovery is by starting a new game. [STATIC]
- Missing data files (`lessons.json`, `puzzles.json`, `openings.json`): the loaders appear to
  degrade to empty lists rather than crash; the windows then show nothing to do. [STATIC/RISK]

### 6.4 Accessibility

| Concern | State |
|---|---|
| Keyboard play | Partial: shortcuts for actions, not for selecting/moving squares. |
| Screen readers | Not addressed; Tk canvas board has no accessible child widgets. |
| Colour-only cues | Legal moves, last move, check and eval use colour; check also has a glow shape, but blunder/mistake icons rely on colour + glyph. |
| Font scaling | Fixed pixel fonts; no zoom setting. |
| Contrast | Dark theme with off-white text is generally good; muted grey on dark panel is low contrast in places. |
| Reduced motion | `animations = False` exists, which is the important one. |
| Sound alternatives | Visual badges for check/game end exist, so sound is not the only channel. |

### 6.5 Performance

- [OBSERVED] Main board redraw on resize is responsive; piece images are cached by `(style, px)`
  in `pieces.py`.
- [STATIC] `MoveList` rebuilds all rows per update; long games + frequent evals can cause visible
  flicker. Not measured, but the code path is O(plies) per eval.
- [STATIC] Sound synthesis is lazy and cached on disk, so the first sound of each type has a small
  delay; subsequent plays are immediate.
- Engine thread priority keeps the UI responsive during bot/review analysis; the trade-off is that
  live coach evals can be starved during "Analyse all". [STATIC]

---

## 7. Confirmed bugs (with reproduction)

Each of these was reproduced in this audit with the harness in §2. They are ordered by user impact.

### BUG-1 — Preview state leaks past the end of the game (board vs live position)

**Severity: high (UI lies about the position).**

Steps:

1. Start a game, play `1. e4 c5`.
2. Click move 1 in the move list (enters preview: board shows the start position, banner appears).
3. While previewing, resign (or let the bot mate you).

Observed after resign:

```
preview: 0  banner: 1
view start fen: True   live fen: rnbqkbnr/pp1ppppp/8/2p5/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2
after resign preview: 0  banner: 0  game_over: True
view still preview: True   live fen moves: 2
result card mapped: 1  status: You resigned
```

So after resigning from preview, `preview_ply` is reset to `0` (falsy) and the banner is hidden, but
**the board view is still showing the preview position** while the result card says the game is over.
The board and the result no longer describe the same game state.

Relevant code:

- `app/main.py:1103` `preview_move` sets `preview_ply` and `show`-s the historical board.
- `app/main.py:1131` `go_live` clears `preview_ply` but (in the observed path) does not always
  restore the status text / board when the game is already over.
- `app/main.py:1080` `resign` and `:872` `check_game_over` do not force the board back to live.
- `app/main.py:1052`/`:1087`/`:1123` banner show/hide sites.
- `app/main.py:751` `push` sets `preview_ply=None` but does not hide the banner; if a move is pushed
  while preview is active (a queued bot reply, or the programmatic `on_square` hook), the banner can
  remain mapped (observed with a direct `push`). The normal mouse path cannot move during preview
  because the board is non-interactive.

**Fix sketch:** centralise a `_show_live()` used by `resign`, `check_game_over`, `push`,
`new_game`, `go_live`, and the result card's `Review`/`Close`; have it set `preview_ply=None`,
`board_view.show(self.board, last_move)`, hide `live_banner`, and restore `status`.

### BUG-2 — Returning to live after game over leaves the review status stuck

**Severity: low–medium (the game is over, but the status bar lies).**

Steps:

1. Finish a game by checkmate (e.g. `1. f3 e5 2. g4 Qh4#`).
2. Click an earlier move in the move list.
3. Press `End` or the `Live` button (`go_live`).

Observed:

```
game over: True  status: Pawn won  (Checkmate)  card: 1
preview status: Reviewing move 1 of 4 - press End or Live to resume  card: 1
after live status: Reviewing move 1 of 4 - press End or Live to resume  preview: None  card: 1
```

`go_live` returns early at `main.py:1138–1139` when `self.game_over`, so it never calls
`_base_status()`; the board is restored but the status text keeps advertising preview mode.

Relevant code: `app/main.py:1131` `go_live` (early return), `:872` `check_game_over`.

**Fix sketch:** when game-over is true, restore the terminal status (result text) instead of the
normal turn status, and hide/keep the banner consistently with `preview_ply`.

### BUG-2b (not a bug, recorded to stop a false report)

An earlier probe note claimed "clicking a move during preview plays the move". Re-testing the real
code paths shows it does **not**: `MoveList._selected` → `preview_move(ply)`, and
`preview_move(total)` → `go_live()`. Mouse clicks on the board are blocked while previewing because
`preview_move` sets `board_view.interactive = False` (`main.py:1118`). Clicking a move row only
changes the previewed ply; it never pushes a move. The only way to push from the programmatic test
hook is `App.on_square`, which is RISK-1 below, not a UI bug.

### BUG-3 — Side radio does not change the side until New game

**Severity: medium (confusing, but recoverable).**

Steps: choose "Black" in the side radio, then move.

Observed: `side_var` becomes `"Black"` but `human` (and therefore `board.flipped` / who moves first)
is unchanged until `new_game()` is called. So the radio looks like a live setting but is actually
only read at new-game time.

Relevant code: side radio handler + `main.py:617` `new_game` reads the var.

**Fix sketch:** either label it "Play as (applies to next game)" or call `new_game()` (with a
confirmation) on change. Do not leave it silently ambiguous.

### BUG-4 — Keyboard shortcuts are not re-bound after Settings Save

**Severity: low–medium (setting appears broken until restart).**

Steps: Settings → turn `Keyboard shortcuts` off → Save → press `N`.

Observed: `N` still starts a new game. The profile value changes, but `_bind_keys` is only called at
startup.

Relevant code: `main.py:452` `_bind_keys`, `:1236` `apply_settings`, `settings.py:188` `save`.

**Fix sketch:** `apply_settings` should `unbind_all` (or track and unbind the specific sequence) and
re-run `_bind_keys` when the flag changes.

### BUG-5 — Review window can show the previous game's rows after New game

**Severity: medium (misleading analysis).**

Steps:

1. Finish or start a game with a few moves, then open Review and leave the window open.
2. Start a new game (`N` / New game) and play different moves.
3. Click the Review button again while the first window is still open.

Observed: `open_review` calls `_reuse("review")` (`main.py:1175`), which only lifts the existing
window; `ReviewWindow` was constructed with the old `board` object and a `dict(self.evals)` snapshot,
so it still shows the previous game's rows and eval graph. The window is only rebuilt if it was
closed (its `<Destroy>` handler removes the ref).

Relevant code: `main.py:1163` `_reuse`, `:1171` `open_review`; `review.py:106` `ReviewWindow`.

**Fix sketch:** key the cached window by a game generation id (bump it in `new_game`), and on reopen
either rebuild the table from the current board/evals or destroy and recreate the window.

### BUG-6 — `confirm_moves` is a persisted no-op

**Severity: low (dead setting / trust issue).**

`confirm_moves` is written to `profile.json` (present in the live profile) but no code reads it. If
it is shown in any UI, it lies; if it is not shown, it is dead schema.

Relevant code: `app/profile.py:34`; `PLAN.md:129` mentions it.

**Fix sketch:** implement "click a second time to confirm a move" or delete the key from
`DEFAULT_SETTINGS` and the plan.

### Lower-severity / code smells found while auditing

| ID | Issue | Evidence |
|---|---|---|
| RISK-1 | `App.on_square` bypasses `preview_ply` and `interactive` checks, so tests/study windows can drive the board into states the mouse path forbids. | `main.py:689` |
| RISK-2 | `_move_ratings` compares `chess.Move` objects with `==`; underpromotion vs queen best move will not match. | `main.py:534` |
| RISK-3 | Lessons/puzzles never call `BoardView.set_interactive`; read-only phases depend on `on_move` returning `False`. | `learn.py:237`, `puzzles.py:308`, `board.py:170` |
| RISK-4 | Fixed 520 px lesson/puzzle boards and fixed-size Review/Stats windows do not respond to resize. | `learn.py:105/112`, `stats.py:18` |
| RISK-5 | `save_pgn` only at game end/resign; crash loses the game. | `main.py:930` |
| RISK-6 | Undo disabled after game over; no take-back from the result card. | `main.py:1037` |
| RISK-7 | Two button implementations (`app/ui.py` + `app/widgets.py`); `stats.py` still imports the old one. | `stats.py:9` |
| RISK-8 | Unused theme tokens (`SIDE_PANEL_W`, `FONT_TITLE_SM`, `FONT_HUGE`, `FONT_ICON_SM`); `FONT_BIG` is used by Stats. | `theme.py:68–79` |
| RISK-9 | Preview and `push` can disagree on banner visibility. | `main.py:751`, `:1052` |
| RISK-10 | `ensure_eval()` starts before game-over handling in `push`; coach may get an eval for a finished game. | `main.py:751`–`:872` |
| RISK-11 | Sound is Windows-only; `winsound` guarded, so silent elsewhere. | `sound.py:5/177` |
| RISK-12 | No file lock/backup on `profile.json`; two instances can clobber it. | `profile.py` save path |

---

## 8. Not done / deferred (explicit)

These are **absent** on purpose or by omission. The README/PLAN should not be read as claiming them.

| Item | Status | Notes |
|---|---|---|
| Clocks / time controls | **NOT DONE (P2)** | `PlayerCard.clock` is a placeholder label (`widgets.py:102`). PLAN lists it as deferred. |
| Premove queue | **NOT DONE (P2)** | No premove code path anywhere. |
| Puzzle rating / streak | **NOT DONE (P2)** | Only `puzzles_solved` counter. |
| Confirm-move interaction | **NOT DONE** | Setting exists, unused. |
| Online play / accounts / telemetry | **NOT DONE (by design)** | Offline-only; no network calls. |
| Custom piece image packs | **NOT DONE** | Three procedural sets only. |
| Tournament / multi-game sessions | **NOT DONE** | One game at a time, PGN per finished game. |
| Full chess.com parity | **NOT DONE** | No daily puzzles, no social, no analysis board with free editing, no board editor. |
| Screen-reader / full keyboard play | **NOT DONE** | Shortcuts only; canvas has no a11y tree. |
| Continuous volume slider | **PARTIAL** | Coarse volumes, not a slider. |
| Live settings preview | **NOT DONE** | Must Save to judge theme/speed. |
| Auto-save in-progress PGN | **NOT DONE** | Saved only at end/resign. |
| Board coordinate toggling in study windows | **PARTIAL** | Study boards use fixed settings from the profile at open time. |

---

## 9. Test matrix (what is actually proven)

| Command | Covers | Result at audit |
|---|---|---|
| `pyflakes app tools` | unused imports/names, undefined names | Pass |
| `python tools\test_board.py` | board geometry, click-click, drag, read-only, promotion, animation-off, bot delay | Pass (all ok) |
| `python tools\validate_content.py` | openings/lessons/puzzles data, profile persistence, review math | Pass |
| `python tools\test_features.py` | lessons, puzzles, review, stats, settings through the real UI | Pass |
| `python tools\test_more.py` | bot ladder, black side, mate + PGN, coach rules | Pass |
| `python tools\smoke_test.py` | startup, engine, one human move + bot reply, hint, undo | Pass |
| `package.bat` | PyInstaller build to `dist\OfflineChess\OfflineChess.exe` | Succeeded at `8e77ad7` |

**What the suite does *not* cover:**

- No test for preview ↔ live ↔ game-over interactions (BUG-1, BUG-2).
- No test for changing sides via the radio and then playing without New game (BUG-3).
- No test for toggling keyboard shortcuts and using them immediately (BUG-4).
- No test for reopening Review after a new game (BUG-5).
- No test for `confirm_moves` (it is inert).
- No visual regression / screenshot diff test.
- No audio test.
- No test for resizing the main window mid-animation or resizing study windows.

---

## 10. Reviewer checklist

Use this to verify the audit rather than trusting it:

1. `git log --oneline -3` — expect `8e77ad7`, `cd293b1`.
2. `python tools\test_board.py` — all `ok`, no `FAIL`.
3. Run the §2 harness, then `app.preview_move(0)`; check `app.live_banner.winfo_ismapped() == 1`
   and `app.board_view.board.fen() == chess.Board().fen() != app.board.fen()`.
4. From preview, call `app.resign()`; confirm the board is still on the preview FEN while
   `app.result_card` is mapped and status says "You resigned" (BUG-1).
5. Open Settings, untick Keyboard shortcuts, Save, press `N` in the main window (BUG-4).
6. Set the side radio to Black, make a move without New game (BUG-3).
7. `Select-String -Path app\*.py -Pattern 'confirm_moves'` — only `profile.py` (plus `PLAN.md`)
   (BUG-6).
8. Reopen Review after `new_game()` and compare rows to `app.moves_san` (BUG-5).
9. Confirm `theme.py` tokens `SIDE_PANEL_W`, `FONT_TITLE_SM`, `FONT_HUGE`, `FONT_ICON_SM` have no references outside `theme.py` (RISK-8).
10. Finish a game, preview an earlier move, press `End`; confirm the status still says "Reviewing…"
    although `preview_ply is None` (BUG-2).

---

## 11. Recommended fix order (if the next agent is asked to fix rather than audit)

1. **BUG-1 / RISK-9** — one `_show_live()` transition used everywhere; add a regression test that
   enters preview, resigns, and asserts board FEN == live FEN and banner hidden.
2. **BUG-2** — `go_live` must restore the terminal status when `game_over`; add a test that mates,
   previews, and returns live, asserting the status matches the result.
3. **BUG-3** — make the side control explicit ("applies next game") or restart on change.
4. **BUG-4** — rebind shortcuts in `apply_settings`.
5. **BUG-5** — rebuild Review on open when the game generation changed.
6. **BUG-6 / RISK-8** — either implement or remove `confirm_moves` and the dead theme tokens.
7. **RISK-2** — compare `(from, to, promotion or QUEEN)` instead of `Move` equality for "Best".
8. **RISK-4** — make study boards resize or centre them at a sane max size.

No behaviour was changed during this audit; the working tree was clean apart from this document.

---

## 12. Honest one-paragraph summary for a second AI

The redesign is real and largely well-built: the board widget is a proper layered Tk canvas with a
tested drag/click state machine, promotion, marks, and animation hooks; the play screen genuinely
looks like a chess.com-style desktop client with its own assets and offline sounds; lessons, puzzles,
review, stats and settings are wired and covered by end-to-end scripts. It is **not** finished:
preview/live/game-over state can desync (the board can show a historical position while the result
card says the game is over), returning to live after a finished game leaves a stale "Reviewing…"
status, the side radio and keyboard-shortcut setting only take effect after a restart/new game,
Review can reuse stale rows, and `confirm_moves` is a dead setting. Clocks, premove and puzzle
rating are explicitly deferred. A reviewer should treat the README's "done" table as "implemented",
not "polished", and should start with BUG-1 through BUG-6 above.

---

## 13. Appendix: README claims vs. audit findings

The README (v3.0) is broadly accurate, but several phrases overstate the current state. This table
is the claim-by-claim reconciliation.

| README claim | Verdict | Evidence / correction |
|---|---|---|
| Drag-and-drop **and** click-click on every board | **TRUE** | `board.py` state machine; `tools/test_board.py`. |
| Right-click arrows/marks; Esc cancels | **TRUE (with a caveat)** | `board.py:112` binds Esc to `cancel()`; `main.py:476` also binds Esc to `go_live()`, so with focus on the board both can fire (RISK-13). |
| 90/150/240 ms tween (off/fast/normal/slow) | **TRUE** | `theme.py:82` exact values. |
| Board size adapts to the window | **TRUE for the play board** | `BoardView.set_size`; study boards are fixed (RISK-4). |
| 15 bots, ~250–2850 Elo | **TRUE** | `bots.py` has 15 entries, Elo 250…2850. |
| Normal 0.7–1.4 s thinking, occasional deep thinks | **TRUE** | Per-bot `think` ranges + `_think_delay` (10% deep think). |
| Fast / Normal / Slow / **Instant** in Settings | **TRUE** | `BOT_SPEEDS` has 4 entries. |
| Cards swap when flipped, show captured material + lead | **TRUE** | `main.py:418–423`, `PlayerCard.update_board` (`widgets.py:138`). |
| Move list with first/prev/next/last + banner + auto-scroll | **TRUE** | `widgets.py:213–240`, `main.py` preview. Auto-scroll is best-effort; the list rebuild can reset it. |
| Coach after each of your moves: Best/Good/… | **TRUE (async)** | `coach.verdict` + `_move_ratings`; depends on engine evals, so labels fill in late. |
| Hint arrow, live eval bar, opening names | **TRUE** | `hint()` (`main.py:1016`), `EvalBar`, `OpeningBook`. |
| Inline promotion + auto-queen, highlights, dots, flip | **TRUE** | `board.py` + settings; tested. |
| Game-over card with rating change | **TRUE** | `overlay.py`, `profile.record_result`. |
| Keyboard: arrows/Home/End/F/N/U/H/Esc | **TRUE at launch** | `_bind_keys` (`main.py:452`); **not re-bound after Settings Save** (BUG-4). |
| Games saved automatically as PGN | **TRUE at game end** | `save_pgn` (`main.py:930`); crash mid-game loses it (RISK-5). |
| Game review: depth-12 analyse, accuracy, clickable graph, mistakes | **TRUE** | `review.py:345–353`, `EvalGraph`, `practise_mistakes` (`main.py:1193`). |
| 10 lessons / 13 puzzles / 33 openings | **TRUE** | Counted from `data/*.json`. |
| Puzzle accepts anything within 30 cp | **TRUE** | `puzzles.py:299/389`. |
| Rating/stats with W/L/D and per-bot breakdown | **TRUE** | `stats.py:87–88`; graph is fixed-size. |
| Five board themes and Classic/Neo piece sets | **TRUE** | `theme.py:34–42`. |
| Sounds incl. **low time** | **PARTIAL** | `lowtime` is synthesised (`sound.py:121/156`) but nothing triggers it, because there are no clocks. |
| Tabbed Settings with sound test | **TRUE** | `settings.py:165–175` ("Play a test sound"). |
| Fully offline, no account/internet/telemetry | **TRUE at runtime** | No runtime network imports; `setup.ps1` downloads Stockfish once. |
| One-click packaging | **TRUE** | `package.bat` + PyInstaller succeeded at this commit. |

### Two extra small risks found during the claim check

- **RISK-13 — double Esc handling.** `BoardView` binds `<Escape>` on the widget and `App` binds it on
  the root. Tk runs both bindings (widget then toplevel) unless one returns `"break"`, so Esc can
  cancel the selection *and* call `go_live()` in the same keypress. Usually harmless, but it couples
  two unrelated actions.
- **RISK-14 — dead `lowtime` sound.** The event is synthesised and listed in the sound table but has
  no trigger because clocks were deferred. It is dead weight until clocks land.


