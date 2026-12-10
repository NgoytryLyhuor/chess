"""Tactics trainer: curated puzzles plus positions taken from your own games."""

from __future__ import annotations

import json
import tkinter as tk
from pathlib import Path

import chess

from app import theme
from app.paths import DATA_DIR
from app.ui import BoardView, flat_button

PUZZLE_PATH = DATA_DIR / "puzzles.json"
MINE_PATH = DATA_DIR / "my_puzzles.json"


def _read(path: Path, key: str) -> list[dict]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return []
    if isinstance(raw, dict):
        raw = raw.get(key, [])
    return [item for item in raw if isinstance(item, dict) and item.get("fen")]


def load_puzzles(include_mine: bool = True) -> list[dict]:
    puzzles = _read(PUZZLE_PATH, "puzzles")
    if include_mine:
        puzzles = puzzles + load_my_puzzles()
    seen: set[str] = set()
    unique: list[dict] = []
    for puzzle in puzzles:
        fen = puzzle["fen"]
        if fen in seen:
            continue
        seen.add(fen)
        unique.append(puzzle)
    return unique


def load_my_puzzles() -> list[dict]:
    return _read(MINE_PATH, "puzzles")


def save_mistakes(rows: list[dict]) -> int:
    """Store positions before your mistakes so they can be trained later."""
    existing = load_my_puzzles()
    known = {p.get("fen") for p in existing}
    added = 0
    for row in rows:
        best = row.get("best")
        before = row.get("board_before")
        if best is None or before is None:
            continue
        fen = before.fen()
        if fen in known:
            continue
        existing.append(
            {
                "id": f"mine-{len(existing) + 1}",
                "fen": fen,
                "moves": [best.uci()],
                "theme": "Your mistake",
                "difficulty": 1,
                "source": "From your games",
                "hint": f"The engine preferred {before.san(best)} here.",
            }
        )
        known.add(fen)
        added += 1
    if added:
        try:
            MINE_PATH.parent.mkdir(parents=True, exist_ok=True)
            MINE_PATH.write_text(
                json.dumps({"puzzles": existing}, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
        except OSError:
            return 0
    return added


class PuzzleWindow(tk.Toplevel):
    def __init__(
        self,
        parent,
        worker,
        profile=None,
        on_solved=None,
        theme_name: str = "Green",
        engine_missing: bool = False,
    ):
        super().__init__(parent)
        self.title("Puzzles")
        self.configure(bg=theme.BG)
        self.geometry("980x660")
        self.minsize(780, 540)
        self._fit_job = None
        self.worker = worker
        self.profile = profile
        self.on_solved = on_solved
        self.theme_name = theme_name
        if profile is not None:
            self.piece_set = profile.setting("piece_set", "Classic")
            self.animate = bool(profile.setting("animations", True))
            self.animation_speed = profile.setting("animation_speed", "normal")
        else:
            self.piece_set = "Classic"
            self.animate = True
            self.animation_speed = "normal"
        self.engine_missing = engine_missing
        self.puzzles = load_puzzles(include_mine=True)
        self.index = 0
        self.token = 0
        self.closed = False
        self.board = chess.Board()
        self.selected: int | None = None
        self.targets: list[int] = []
        self.eval_before: dict | None = None
        self.best: chess.Move | None = None
        self.ready = False
        self.solved = False
        self.wrong = False
        self._solution: list[chess.Move] = []
        self.solved_count = 0
        self._build_ui()
        self.protocol("WM_DELETE_WINDOW", self._close)
        if self.puzzles:
            self.load_current()
        else:
            self.prompt.config(text="No puzzles installed.")
            self.info.config(state="normal")
            self.info.insert("end", "Add data/puzzles.json or save mistakes from a reviewed game.")
            self.info.config(state="disabled")

    # ------------------------------------------------------------------ UI
    def _build_ui(self) -> None:
        body = tk.Frame(self, bg=theme.BG)
        body.pack(fill="both", expand=True, padx=14, pady=14)

        left = tk.Frame(body, bg=theme.BG)
        left.pack(side="left", fill="y")
        self.board_view = BoardView(
            left, size=520, on_move=self._on_move, theme_name=self.theme_name,
            piece_set=self.piece_set, animate=self.animate,
            animation_speed=self.animation_speed,
        )
        self.board_view.pack()
        self._body = body
        body.bind("<Configure>", self._on_resize)

        right = tk.Frame(body, bg=theme.PANEL, width=400)
        right.pack(side="left", fill="both", expand=True, padx=(14, 0))
        right.pack_propagate(False)

        tk.Label(
            right, text="Tactics trainer", bg=theme.PANEL, fg=theme.TEXT,
            font=theme.FONT_TITLE,
        ).pack(anchor="w", padx=14, pady=(14, 2))

        self.counter = tk.Label(
            right, text="", bg=theme.PANEL, fg=theme.MUTED, font=theme.FONT_SM
        )
        self.counter.pack(anchor="w", padx=14)

        self.prompt = tk.Label(
            right, text="Find the best move.", bg=theme.PANEL, fg=theme.TEXT,
            font=theme.FONT_H, wraplength=360, justify="left", anchor="w",
        )
        self.prompt.pack(fill="x", padx=14, pady=(10, 2))

        self.meta = tk.Label(
            right, text="", bg=theme.PANEL, fg=theme.MUTED,
            font=theme.FONT_SM, wraplength=360, justify="left", anchor="w",
        )
        self.meta.pack(fill="x", padx=14)

        self.info = tk.Text(
            right, height=9, bg=theme.PANEL_2, fg=theme.TEXT,
            font=theme.FONT_SM, relief="flat", wrap="word", padx=8, pady=6,
            state="disabled",
        )
        self.info.pack(fill="both", expand=True, padx=14, pady=(10, 0))
        self.info.tag_configure("good", foreground=theme.GREEN)
        self.info.tag_configure("bad", foreground=theme.RED)
        self.info.tag_configure("hint", foreground=theme.BLUE)
        self.info.tag_configure("muted", foreground=theme.MUTED)

        buttons = tk.Frame(right, bg=theme.PANEL)
        buttons.pack(fill="x", padx=14, pady=8)
        flat_button(buttons, "Hint", self.hint).pack(side="left")
        flat_button(buttons, "Try again", self.retry).pack(side="left", padx=6)
        flat_button(buttons, "Solution", self.show_solution).pack(side="left")

        next_row = tk.Frame(right, bg=theme.PANEL)
        next_row.pack(fill="x", padx=14, pady=(0, 14))
        flat_button(next_row, "Next puzzle", self.next_puzzle, accent=True).pack(side="left")
        self.progress = tk.Label(
            next_row, text="", bg=theme.PANEL, fg=theme.MUTED, font=theme.FONT_SM
        )
        self.progress.pack(side="right")

    # ------------------------------------------------------------- helpers
    def _on_resize(self, _event=None) -> None:
        if self._fit_job is not None:
            try:
                self.after_cancel(self._fit_job)
            except Exception:
                pass
        self._fit_job = self.after(40, self._fit_board)

    def _fit_board(self) -> None:
        self._fit_job = None
        if self.closed or not self._body.winfo_exists():
            return
        w = self._body.winfo_width() - 340 - 36
        h = self._body.winfo_height() - 16
        if w < 100 or h < 100:
            return
        size = max(320, min(w, h, 640))
        size -= size % 8
        if abs(size - self.board_view.size) >= 8:
            self.board_view.set_size(size)

    def _close(self) -> None:
        self.destroy()

    def destroy(self) -> None:
        self.closed = True
        self.token += 1
        super().destroy()

    def _say(self, text: str, tag: str = "muted") -> None:
        self.info.config(state="normal")
        self.info.delete("1.0", "end")
        self.info.insert("end", text, tag)
        self.info.config(state="disabled")

    def _solution_moves(self) -> list[chess.Move]:
        out = []
        for uci in self.puzzle.get("moves", []):
            try:
                out.append(chess.Move.from_uci(uci))
            except ValueError:
                continue
        return out

    def _solution_san(self) -> str:
        board = chess.Board(self.puzzle["fen"])
        parts = []
        for move in self.solution:
            try:
                parts.append(board.san(move))
                board.push(move)
            except ValueError:
                break
        return " ".join(parts)

    # --------------------------------------------------------------- state
    def load_current(self) -> None:
        if not self.puzzles:
            return
        self.puzzle = self.puzzles[self.index]
        try:
            board = chess.Board(self.puzzle["fen"])
        except ValueError:
            self._say("This puzzle has an invalid position and was skipped.", "bad")
            self.puzzles.pop(self.index)
            if self.puzzles:
                self.index %= len(self.puzzles)
                self.load_current()
            return
        self.board = board
        self.solution = self._solution_moves()
        self.selected = None
        self.targets = []
        self.eval_before = None
        self.best = self.solution[0] if self.solution else None
        self.ready = False
        self.solved = False
        self.wrong = False
        self.token += 1
        token = self.token
        self.board_view.flipped = board.turn == chess.BLACK
        self.board_view.show(board, None)
        self.counter.config(
            text=f"Puzzle {self.index + 1} of {len(self.puzzles)}"
        )
        source = self.puzzle.get("source", "Starter pack")
        self.meta.config(
            text=f"{self.puzzle.get('theme', 'Tactics')}  \u00b7  "
            f"difficulty {self.puzzle.get('difficulty', 1)}/3  \u00b7  {source}"
        )
        self.prompt.config(text="Find the best move.")
        self._say("Looking at the position...", "muted")
        self._update_progress()
        if self.engine_missing or self.worker is None:
            self.ready = True
            self._say(
                "Engine unavailable: the solution move is accepted, other moves are marked wrong.",
                "muted",
            )
            return

        snapshot = board.copy()

        def job(engine):
            return engine.analyse(snapshot, depth=12)

        def done(result):
            if self.closed or token != self.token:
                return
            self.ready = True
            if isinstance(result, Exception):
                self._say("The engine could not analyse this puzzle.", "bad")
                return
            self.eval_before = result
            if result.get("best") is not None:
                self.best = result["best"]
            self._say("Find the best move. Any move within 30 centipawns of the engine's choice counts.", "muted")

        self.worker.submit(1 if self.engine_missing else 2, job, done)

    def _update_progress(self) -> None:
        solved = self.profile.data.get("puzzles_solved", 0) if self.profile else self.solved_count
        self.progress.config(text=f"Solved on this profile: {solved}")

    # --------------------------------------------------------------- moves
    def _on_move(self, frm: int, to: int, promotion=None) -> bool:
        if not self.ready or self.solved or self.wrong or self.closed:
            return False
        if not any(
            move.from_square == frm and move.to_square == to
            for move in self.board.legal_moves
        ):
            return False
        self._attempt(frm, to, promotion)
        return True

    def on_square(self, square: int) -> None:
        if not self.ready or self.solved or self.wrong or self.closed:
            return
        if self.selected is not None and square in self.targets:
            self._attempt(self.selected, square)
            return
        piece = self.board.piece_at(square)
        if piece and piece.color == self.board.turn:
            self.selected = square
            self.targets = sorted(
                {m.to_square for m in self.board.legal_moves if m.from_square == square}
            )
            self.board_view.selected = self.selected
            self.board_view.targets = self.targets
            self.board_view.redraw()
        else:
            self.selected = None
            self.targets = []
            self.board_view.clear_selection()

    def _attempt(self, frm: int, to: int, promotion=None) -> None:
        options = [
            m for m in self.board.legal_moves
            if m.from_square == frm and m.to_square == to
        ]
        if not options:
            return
        move = next(
            (m for m in options if m.promotion == promotion), None
        ) if promotion is not None else None
        if move is None and len(options) > 1 and any(m.promotion for m in options):
            first = self.solution[0] if self.solution else None
            move = next(
                (m for m in options if first is not None and m == first), None
            )
        if move is None:
            move = next(
                (m for m in options if m.promotion == chess.QUEEN), options[0]
            )
        san = self.board.san(move)
        before = self.board.copy()
        self.board.push(move)
        self.selected = None
        self.targets = []
        self.board_view.animate_move(before, move, self.board)
        self.ready = False
        self._say(f"You played {san}. Checking...", "muted")

        first = self.solution[0] if self.solution else None
        if first is not None and move == first:
            self._correct(move, san)
            return
        if self.engine_missing or self.best is None or self.eval_before is None:
            self._wrong(move, san, None)
            return

        token = self.token
        snapshot = self.board.copy()
        before = self.eval_before

        def job(engine):
            return engine.analyse(snapshot, depth=12)

        def done(result):
            if self.closed or token != self.token:
                return
            if isinstance(result, Exception):
                self._wrong(move, san, None)
                return
            before_cp = before.get("cp", 0)
            after_cp = result.get("cp", 0)
            if self.board.turn == chess.BLACK:
                # The side that just moved was White.
                loss = before_cp - after_cp
            else:
                loss = after_cp - before_cp
            loss = max(0, loss)
            if move == self.best or loss <= 30:
                self._correct(move, san)
            else:
                self._wrong(move, san, loss)

        self.worker.submit(2, job, done)

    def _correct(self, move: chess.Move, san: str) -> None:
        self.solved = True
        self.wrong = False
        self.ready = False
        self.solved_count += 1
        if self.profile is not None:
            self.profile.record_puzzle(True)
        if self.on_solved is not None:
            self.on_solved()
        self.board_view.arrow = (move.from_square, move.to_square, theme.GREEN)
        self.board_view.redraw()
        self.prompt.config(text="Correct!", fg=theme.GREEN)
        text = f"{san} is the move. Well done."
        line = self._solution_san()
        if self.solution and len(self.solution) > 1 and line:
            text += f" The full line is {line}."
        self._say(text, "good")
        self._update_progress()

    def _wrong(self, move: chess.Move, san: str, loss: int | None) -> None:
        self.wrong = True
        self.ready = False
        self.prompt.config(text="Not the best move.", fg=theme.RED)
        if loss is not None:
            text = f"{san} loses about {loss / 100:.1f} pawns compared with the best move. Try again."
        else:
            text = f"{san} is not the solution. Try again."
        if self.best is not None:
            text += " Hint: look for a forcing move."
        self._say(text, "bad")

    # ------------------------------------------------------------ buttons
    def hint(self) -> None:
        if self.closed or not self.puzzles:
            return
        if self.best is not None:
            self.board_view.arrow = (self.best.from_square, self.best.to_square, theme.BLUE)
            self.board_view.redraw()
        text = self.puzzle.get("hint") or self.puzzle.get("theme", "Look for checks and captures.")
        self._say(f"Hint: {text}", "hint")

    def show_solution(self) -> None:
        if self.closed or not self.puzzles:
            return
        move = self.solution[0] if self.solution else self.best
        if move is None:
            self._say("No solution stored for this puzzle.", "bad")
            return
        self.board_view.arrow = (move.from_square, move.to_square, theme.BLUE)
        self.board_view.redraw()
        line = self._solution_san() or move.uci()
        self._say(f"Solution: {line}", "hint")

    def retry(self) -> None:
        if self.closed or not self.puzzles:
            return
        self.load_current()

    def next_puzzle(self) -> None:
        if self.closed or not self.puzzles:
            return
        self.index = (self.index + 1) % len(self.puzzles)
        self.load_current()
