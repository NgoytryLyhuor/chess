"""Interactive, data-driven lessons loaded from data/lessons.json."""

from __future__ import annotations

import json
import tkinter as tk

import chess

from app import coach, theme
from app.paths import DATA_DIR
from app.ui import BoardView, flat_button

LESSONS_PATH = DATA_DIR / "lessons.json"


def load_lessons() -> list[dict]:
    try:
        raw = json.loads(LESSONS_PATH.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return []
    if isinstance(raw, dict):
        raw = raw.get("lessons", [])
    lessons = []
    for lesson in raw:
        if isinstance(lesson, dict) and lesson.get("id") and lesson.get("steps"):
            lesson = dict(lesson)
            lesson["steps"] = [s for s in lesson["steps"] if isinstance(s, dict)]
            if lesson["steps"]:
                lessons.append(lesson)
    return lessons


class LessonWindow(tk.Toplevel):
    def __init__(
        self,
        parent,
        profile=None,
        theme_name: str = "Green",
        on_progress=None,
    ):
        super().__init__(parent)
        self.title("Lessons")
        self.configure(bg=theme.BG)
        self.geometry("1190x750")
        self.minsize(880, 580)
        self._fit_job = None
        self.profile = profile
        self.on_progress = on_progress
        self.theme_name = theme_name
        if profile is not None:
            self.piece_set = profile.setting("piece_set", "Classic")
            self.animate = bool(profile.setting("animations", True))
            self.animation_speed = profile.setting("animation_speed", "normal")
        else:
            self.piece_set = "Classic"
            self.animate = True
            self.animation_speed = "normal"
        self.lessons = load_lessons()
        self.lesson_index = 0
        self.step_index = 0
        self.board = chess.Board()
        self.selected: int | None = None
        self.targets: list[int] = []
        self.expected: list[chess.Move] = []
        self.step_solved = False
        self.finishing = False
        self.closed = False
        self._auto_advance_after = None
        self._build_ui()
        self.protocol("WM_DELETE_WINDOW", self._close)
        if self.lessons:
            self._fill_lesson_list()
            self.open_lesson(0)
        else:
            self.prompt.config(text="No lessons found in data/lessons.json.")

    # ------------------------------------------------------------------ UI
    def _build_ui(self) -> None:
        body = tk.Frame(self, bg=theme.BG)
        body.pack(fill="both", expand=True, padx=14, pady=14)

        sidebar = tk.Frame(body, bg=theme.PANEL, width=245)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        tk.Label(
            sidebar, text="Lessons", bg=theme.PANEL, fg=theme.TEXT,
            font=theme.FONT_TITLE,
        ).pack(anchor="w", padx=14, pady=(14, 6))
        self.lesson_list = tk.Listbox(
            sidebar, bg=theme.PANEL_2, fg=theme.TEXT, font=theme.FONT_SM,
            relief="flat", selectbackground=theme.ACCENT_DARK,
            selectforeground="#ffffff", activestyle="none",
            highlightthickness=0, bd=0,
        )
        self.lesson_list.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.lesson_list.bind("<<ListboxSelect>>", self._lesson_selected)
        self.sidebar_progress = tk.Label(
            sidebar, text="", bg=theme.PANEL, fg=theme.MUTED,
            font=theme.FONT_SM, wraplength=220, justify="left",
        )
        self.sidebar_progress.pack(fill="x", padx=14, pady=(0, 14))

        middle = tk.Frame(body, bg=theme.BG)
        middle.pack(side="left", fill="y", padx=14)
        self.board_view = BoardView(
            middle, size=520, on_move=self._on_move, theme_name=self.theme_name,
            piece_set=self.piece_set, animate=self.animate,
            animation_speed=self.animation_speed,
        )
        self.board_view.pack()
        self.position_note = tk.Label(
            middle, text="", bg=theme.BG, fg=theme.MUTED,
            font=theme.FONT_SM, wraplength=520, justify="left",
        )
        self.position_note.pack(fill="x", pady=(6, 0))
        self._body = body
        body.bind("<Configure>", self._on_resize)

        right = tk.Frame(body, bg=theme.PANEL, width=360)
        right.pack(side="left", fill="both", expand=True)
        right.pack_propagate(False)
        self.lesson_title = tk.Label(
            right, text="", bg=theme.PANEL, fg=theme.TEXT, font=theme.FONT_H,
            wraplength=330, justify="left", anchor="w",
        )
        self.lesson_title.pack(fill="x", padx=14, pady=(14, 2))
        self.progress = tk.Label(
            right, text="", bg=theme.PANEL, fg=theme.MUTED, font=theme.FONT_SM,
        )
        self.progress.pack(anchor="w", padx=14)
        self.prompt = tk.Label(
            right, text="", bg=theme.PANEL, fg=theme.TEXT, font=theme.FONT,
            wraplength=330, justify="left", anchor="w",
        )
        self.prompt.pack(fill="x", padx=14, pady=(12, 6))
        self.hint = tk.Label(
            right, text="", bg=theme.PANEL, fg=theme.BLUE, font=theme.FONT_SM,
            wraplength=330, justify="left", anchor="w",
        )
        self.hint.pack(fill="x", padx=14)
        self.explain = tk.Text(
            right, height=9, bg=theme.PANEL_2, fg=theme.TEXT, font=theme.FONT_SM,
            relief="flat", wrap="word", padx=8, pady=6, state="disabled",
        )
        self.explain.pack(fill="both", expand=True, padx=14, pady=(10, 0))
        self.explain.tag_configure("good", foreground=theme.GREEN)
        self.explain.tag_configure("bad", foreground=theme.RED)
        self.explain.tag_configure("muted", foreground=theme.MUTED)

        buttons = tk.Frame(right, bg=theme.PANEL)
        buttons.pack(fill="x", padx=14, pady=10)
        flat_button(buttons, "Hint", self.show_hint).pack(side="left")
        flat_button(buttons, "Reset step", self.reset_step).pack(side="left", padx=6)
        self.next_btn = flat_button(buttons, "Next step", self.next_step, accent=True)
        self.next_btn.pack(side="right")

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
        w = self._body.winfo_width() - 245 - 320 - 48
        h = self._body.winfo_height() - 44
        if w < 100 or h < 100:
            return
        size = max(320, min(w, h, 640))
        size -= size % 8
        if abs(size - self.board_view.size) >= 8:
            self.board_view.set_size(size)
            self.position_note.configure(wraplength=size)

    def _close(self) -> None:
        self.destroy()

    def destroy(self) -> None:
        self.closed = True
        self._cancel_auto_advance()
        super().destroy()

    def _cancel_auto_advance(self) -> None:
        if self._auto_advance_after is not None:
            try:
                self.after_cancel(self._auto_advance_after)
            except Exception:
                pass
            self._auto_advance_after = None

    # --------------------------------------------------------------- list
    def _fill_lesson_list(self) -> None:
        self.lesson_list.delete(0, "end")
        done = set(self.profile.data.get("lessons_done", [])) if self.profile else set()
        for lesson in self.lessons:
            mark = "\u2713 " if lesson["id"] in done else "   "
            self.lesson_list.insert("end", f"{mark}{lesson['title']}")
        if self.profile:
            self.sidebar_progress.config(
                text=f"{len(done & {l['id'] for l in self.lessons})} of "
                f"{len(self.lessons)} lessons complete."
            )

    def _lesson_selected(self, _event=None) -> None:
        selection = self.lesson_list.curselection()
        if selection and selection[0] != self.lesson_index:
            self.open_lesson(selection[0])

    def open_lesson(self, index: int) -> None:
        if not self.lessons:
            return
        self._cancel_auto_advance()
        self.lesson_index = index % len(self.lessons)
        self.step_index = 0
        self.finishing = False
        self.lesson_list.selection_clear(0, "end")
        self.lesson_list.selection_set(self.lesson_index)
        lesson = self.lessons[self.lesson_index]
        self.lesson_title.config(text=lesson["title"])
        self.position_note.config(text=lesson.get("blurb", ""))
        self._load_step()

    # --------------------------------------------------------------- steps
    def _load_step(self) -> None:
        lesson = self.lessons[self.lesson_index]
        steps = lesson["steps"]
        self.step_index %= len(steps)
        step = steps[self.step_index]
        try:
            board = chess.Board(step.get("fen", chess.STARTING_FEN))
        except ValueError:
            self._set_explain("This step has an invalid position and was skipped.", "bad")
            return
        self.board = board
        self.selected = None
        self.targets = []
        self.step_solved = False
        self.expected = []
        for uci in step.get("moves", []):
            try:
                self.expected.append(chess.Move.from_uci(uci))
            except ValueError:
                pass
        self.board_view.flipped = board.turn == chess.BLACK
        self.board_view.show(board, None)
        self.progress.config(
            text=f"Lesson {self.lesson_index + 1} of {len(self.lessons)}  \u00b7  "
            f"Step {self.step_index + 1} of {len(steps)}"
        )
        self.prompt.config(text=step.get("prompt", "Look at the position."))
        self.hint.config(text="")
        info_step = not self.expected and not step.get("goal")
        self.next_btn.config(
            text="Next step", state="normal" if info_step else "disabled"
        )
        if info_step:
            self._set_explain(step.get("explanation", "Read the idea, then continue."), "muted")
        else:
            self._set_explain("Make your move on the board.", "muted")

    def _set_explain(self, text: str, tag: str = "muted") -> None:
        self.explain.config(state="normal")
        self.explain.delete("1.0", "end")
        self.explain.insert("end", text, tag)
        self.explain.config(state="disabled")

    # --------------------------------------------------------------- moves
    def _on_move(self, frm: int, to: int, promotion=None) -> bool:
        if self.closed or self.step_solved:
            return False
        if not any(
            move.from_square == frm and move.to_square == to
            for move in self.board.legal_moves
        ):
            return False
        self._attempt(frm, to, promotion)
        return True

    def on_square(self, square: int) -> None:
        if self.closed or self.step_solved:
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
        expected_uci = {m.uci() for m in self.expected}
        move = next(
            (m for m in options if m.promotion == promotion), None
        ) if promotion is not None else None
        if move is None:
            move = next((m for m in options if m.uci() in expected_uci), None)
        if move is None:
            move = next(
                (m for m in options if m.promotion == chess.QUEEN), options[0]
            )
        san = self.board.san(move)
        step = self.lessons[self.lesson_index]["steps"][self.step_index]

        if self.expected and move.uci() not in expected_uci:
            self.hint.config(text=f"Not quite. {step.get('hint', 'Look for a better move.')}")
            self._set_explain(
                f"{san} is legal, but there is a stronger move here.", "bad"
            )
            self.board_view.clear_selection()
            self.selected = None
            self.targets = []
            return

        if step.get("goal") == "no_hanging":
            after = self.board.copy()
            after.push(move)
            if coach.hanging(after, self.board.turn):
                self.hint.config(text=step.get("hint", "That piece is still attacked."))
                self._set_explain(f"{san} leaves a piece hanging. Try again.", "bad")
                self.board_view.clear_selection()
                self.selected = None
                self.targets = []
                return

        before = self.board.copy()
        self.board.push(move)
        self.selected = None
        self.targets = []
        self.step_solved = True
        self.board_view.animate_move(
            before, move, self.board,
            on_done=lambda: self._mark_correct(move),
        )
        self._set_explain(step.get("explanation", f"{san} is correct."), "good")
        self.next_btn.config(state="normal")
        if self.step_index + 1 >= len(self.lessons[self.lesson_index]["steps"]):
            self.next_btn.config(text="Finish lesson")
        else:
            self.next_btn.config(text="Next step")

    def _mark_correct(self, move: chess.Move) -> None:
        self.board_view.arrow = (move.from_square, move.to_square, theme.GREEN)
        self.board_view.redraw()

    # ------------------------------------------------------------ buttons
    def show_hint(self) -> None:
        if self.closed:
            return
        step = self.lessons[self.lesson_index]["steps"][self.step_index]
        self.hint.config(text=step.get("hint", "Look at checks, captures and threats."))
        if self.expected:
            move = self.expected[0]
            self.board_view.arrow = (move.from_square, move.to_square, theme.BLUE)
            self.board_view.redraw()

    def reset_step(self) -> None:
        if not self.closed:
            self._load_step()

    def next_step(self) -> None:
        if self.closed or not self.lessons:
            return
        lesson = self.lessons[self.lesson_index]
        if self.step_index + 1 >= len(lesson["steps"]):
            if self.finishing:
                return
            self.finishing = True
            if self.profile is not None:
                self.profile.mark_lesson(lesson["id"])
            if self.on_progress is not None:
                self.on_progress()
            self._fill_lesson_list()
            self._set_explain(
                f"Lesson complete: {lesson['title']}. Pick another lesson on the left.",
                "good",
            )
            self.prompt.config(text="Lesson complete!")
            self.next_btn.config(text="Next lesson")
            if self.lesson_index + 1 < len(self.lessons):
                completed_index = self.lesson_index
                self._auto_advance_after = self.after(
                    600,
                    lambda: self.open_lesson(completed_index + 1)
                    if not self.closed and self.finishing
                    and self.lesson_index == completed_index
                    else None,
                )
            return
        self.step_index += 1
        self._load_step()
