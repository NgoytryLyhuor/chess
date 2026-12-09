"""Offline Chess - a small desktop app: play bots, get coached, learn.

Run with:  python -m app.main     (from the project folder)
"""

from __future__ import annotations

import datetime
import math
import queue
import random
import sys
from pathlib import Path

import tkinter as tk
from tkinter import messagebox, ttk

import chess
import chess.pgn

from app import coach, pieces, theme
from app.bots import BOTS, DEFAULT_INDEX, label as bot_label, profile as bot_profile
from app.engine import Worker, eval_text, win_percent

ROOT = Path(__file__).resolve().parent.parent
ENGINE_PATH = ROOT / "engine" / "stockfish.exe"


def blend(colour_a: str, colour_b: str, t: float) -> str:
    """Mix two #rrggbb colours. t=0 -> a, t=1 -> b."""
    a = tuple(int(colour_a[i : i + 2], 16) for i in (1, 3, 5))
    b = tuple(int(colour_b[i : i + 2], 16) for i in (1, 3, 5))
    mix = tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))
    return "#%02x%02x%02x" % mix


class BoardView(tk.Canvas):
    def __init__(self, master, size: int = theme.BOARD_PX, on_click=None):
        super().__init__(
            master, width=size, height=size, bg=theme.BG,
            highlightthickness=0, bd=0, cursor="hand2",
        )
        self.size = size
        self.sq = size // 8
        self.images = pieces.load(self.sq, master=master)
        self.board = chess.Board()
        self.flipped = False
        self.selected: int | None = None
        self.targets: list[int] = []
        self.last_move: chess.Move | None = None
        self.arrow: tuple[int, int, str] | None = None
        self.theme_name = "Green"
        self.on_click = on_click
        self.bind("<Button-1>", self._clicked)

    # ---- coordinates -------------------------------------------------
    @property
    def colours(self) -> dict:
        return theme.BOARD_THEMES.get(self.theme_name, theme.BOARD_THEMES["Green"])

    def xy(self, square: int) -> tuple[float, float]:
        file = chess.square_file(square)
        rank = chess.square_rank(square)
        if self.flipped:
            file, rank = 7 - file, 7 - rank
        return file * self.sq, (7 - rank) * self.sq

    def square_at(self, x: int, y: int) -> int | None:
        col, row = int(x // self.sq), int(y // self.sq)
        if not (0 <= col < 8 and 0 <= row < 8):
            return None
        if self.flipped:
            return chess.square(7 - col, row)
        return chess.square(col, 7 - row)

    # ---- events ------------------------------------------------------
    def _clicked(self, event) -> None:
        square = self.square_at(event.x, event.y)
        if square is not None and self.on_click:
            self.on_click(square)

    # ---- drawing -----------------------------------------------------
    def redraw(self) -> None:
        self.delete("all")
        light, dark = self.colours["light"], self.colours["dark"]
        last = self.last_move
        for col in range(8):
            for row in range(8):
                base = light if (col + row) % 2 == 0 else dark
                fill = base
                square = self.square_at(col * self.sq + 1, row * self.sq + 1)
                if last and square in (last.from_square, last.to_square):
                    fill = blend("#f6f669", base, 0.45)
                if square == self.selected:
                    fill = blend("#f6f669", base, 0.7)
                self.create_rectangle(
                    col * self.sq, row * self.sq,
                    (col + 1) * self.sq, (row + 1) * self.sq,
                    fill=fill, outline="",
                )

        # coordinates
        for col in range(8):
            base = light if (col + 7) % 2 == 0 else dark
            fg = dark if base == light else light
            square = self.square_at(col * self.sq + 1, 7 * self.sq + 1)
            self.create_text(
                col * self.sq + self.sq - 5, 8 * self.sq - 3,
                text="abcdefgh"[chess.square_file(square)],
                anchor="se", fill=fg, font=("Segoe UI", 8, "bold"),
            )
        for row in range(8):
            base = light if row % 2 == 0 else dark
            fg = dark if base == light else light
            square = self.square_at(1, row * self.sq + 1)
            self.create_text(
                3, row * self.sq + 3,
                text=str(chess.square_rank(square) + 1),
                anchor="nw", fill=fg, font=("Segoe UI", 8, "bold"),
            )

        if self.board.is_check():
            king = self.board.king(self.board.turn)
            if king is not None:
                x, y = self.xy(king)
                self.create_oval(
                    x + 2, y + 2, x + self.sq - 2, y + self.sq - 2,
                    outline="#ff4d4d", width=4,
                )

        for square, piece in self.board.piece_map().items():
            x, y = self.xy(square)
            self.create_image(
                x + self.sq / 2, y + self.sq / 2,
                image=self.images[pieces.key(piece)],
            )

        for square in self.targets:
            x, y = self.xy(square)
            if self.board.piece_at(square):
                self.create_oval(
                    x + 4, y + 4, x + self.sq - 4, y + self.sq - 4,
                    outline="#303030", width=4,
                )
            else:
                r = self.sq * 0.14
                self.create_oval(
                    x + self.sq / 2 - r, y + self.sq / 2 - r,
                    x + self.sq / 2 + r, y + self.sq / 2 + r,
                    fill="#303030", outline="",
                )

        if self.arrow:
            self._arrow(*self.arrow)

    def _arrow(self, frm: int, to: int, colour: str) -> None:
        x1, y1 = self.xy(frm)
        x2, y2 = self.xy(to)
        x1 += self.sq / 2
        y1 += self.sq / 2
        x2 += self.sq / 2
        y2 += self.sq / 2
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy) or 1
        ux, uy = dx / length, dy / length
        x2 -= ux * self.sq * 0.35
        y2 -= uy * self.sq * 0.35
        width = max(4, int(self.sq * 0.10))
        self.create_line(x1, y1, x2, y2, fill=colour, width=width, capstyle="round")
        size = self.sq * 0.32
        px, py = -uy, ux
        tip = (x2 + ux * size * 0.8, y2 + uy * size * 0.8)
        self.create_polygon(
            tip[0], tip[1],
            x2 + px * size * 0.5, y2 + py * size * 0.5,
            x2 - px * size * 0.5, y2 - py * size * 0.5,
            fill=colour, outline=colour,
        )

    def show(self, board: chess.Board, last_move=None) -> None:
        self.board = board
        self.last_move = last_move
        self.redraw()


def flat_button(parent, text, command, accent: bool = False, **kwargs):
    options = dict(
        text=text, command=command, font=theme.FONT_B, relief="flat", bd=0,
        padx=12, pady=6, cursor="hand2",
        bg=theme.ACCENT if accent else theme.PANEL_2,
        fg="#ffffff" if accent else theme.TEXT,
        activebackground=theme.ACCENT_DARK if accent else theme.BORDER,
        activeforeground="#ffffff" if accent else theme.TEXT,
    )
    options.update(kwargs)
    return tk.Button(parent, **options)


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title("Offline Chess")
        root.configure(bg=theme.BG)
        root.minsize(1000, 700)

        self.board = chess.Board()
        self.human = chess.WHITE
        self.bot = BOTS[DEFAULT_INDEX]
        self.last_move: chess.Move | None = None
        self.selected: int | None = None
        self.targets: list[int] = []
        self.game_over = False
        self.thinking = False
        self.generation = 0
        self.moves_san: list[str] = []
        self.evals: dict[int, dict] = {}
        self.commented: set[int] = set()
        self.rng = random.Random()
        self.engine_missing = False
        self._error_shown = False

        self.worker = Worker(ENGINE_PATH)
        self.worker.name = "Stockfish"
        self.worker.start()

        self._build_ui()
        self.root.after(40, self.poll)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.new_game()

    # ---------------------------------------------------------------- UI
    def _build_ui(self) -> None:
        header = tk.Frame(self.root, bg=theme.PANEL, height=52)
        header.pack(fill="x")
        header.pack_propagate(False)
        tk.Label(
            header, text="\u265e  Offline Chess", bg=theme.PANEL,
            fg=theme.TEXT, font=theme.FONT_TITLE,
        ).pack(side="left", padx=16)
        self.engine_label = tk.Label(
            header, text="Starting engine...", bg=theme.PANEL,
            fg=theme.MUTED, font=theme.FONT_SM,
        )
        self.engine_label.pack(side="right", padx=16)

        body = tk.Frame(self.root, bg=theme.BG)
        body.pack(fill="both", expand=True, padx=12, pady=12)

        left = tk.Frame(body, bg=theme.BG)
        left.pack(side="left", fill="y")
        self.evalbar = tk.Canvas(
            left, width=16, height=theme.BOARD_PX, bg=theme.PANEL_2,
            highlightthickness=0,
        )
        self.evalbar.pack(side="left", padx=(0, 8))
        self.board_view = BoardView(left, on_click=self.on_square)
        self.board_view.pack(side="left")

        right = tk.Frame(body, bg=theme.PANEL, width=390)
        right.pack(side="left", fill="both", expand=True, padx=(14, 0))
        right.pack_propagate(False)

        top = tk.Frame(right, bg=theme.PANEL)
        top.pack(fill="x", padx=14, pady=(14, 4))
        tk.Label(top, text="Opponent", bg=theme.PANEL, fg=theme.MUTED,
                 font=theme.FONT_SM).pack(anchor="w")
        row = tk.Frame(top, bg=theme.PANEL)
        row.pack(fill="x", pady=(2, 0))

        ttk.Style().theme_use("clam")
        ttk.Style().configure(
            "Bot.TCombobox", fieldbackground=theme.PANEL_2, background=theme.PANEL_2,
            foreground=theme.TEXT, arrowcolor=theme.TEXT, bordercolor=theme.BORDER,
            selectbackground=theme.PANEL_2, selectforeground=theme.TEXT,
        )
        self.root.option_add("*TCombobox*Listbox.background", theme.PANEL_2)
        self.root.option_add("*TCombobox*Listbox.foreground", theme.TEXT)
        self.root.option_add("*TCombobox*Listbox.selectBackground", theme.ACCENT)
        self.bot_var = tk.StringVar(value=bot_label(self.bot))
        self.bot_box = ttk.Combobox(
            row, textvariable=self.bot_var, state="readonly",
            values=[bot_label(b) for b in BOTS], style="Bot.TCombobox",
        )
        self.bot_box.pack(side="left", fill="x", expand=True)
        self.bot_box.bind("<<ComboboxSelected>>", self.on_bot_changed)

        flat_button(row, "New game", self.new_game, accent=True).pack(side="left", padx=(8, 0))

        self.blurb = tk.Label(
            right, text=self.bot["blurb"], bg=theme.PANEL, fg=theme.MUTED,
            font=theme.FONT_SM, wraplength=350, justify="left",
        )
        self.blurb.pack(fill="x", padx=14, pady=(2, 8))

        side = tk.Frame(right, bg=theme.PANEL)
        side.pack(fill="x", padx=14, pady=(0, 6))
        tk.Label(side, text="Play as", bg=theme.PANEL, fg=theme.MUTED,
                 font=theme.FONT_SM).pack(side="left")
        self.side_var = tk.StringVar(value="White")
        for text in ("White", "Black"):
            tk.Radiobutton(
                side, text=text, value=text, variable=self.side_var,
                bg=theme.PANEL, fg=theme.TEXT, selectcolor=theme.PANEL_2,
                activebackground=theme.PANEL, font=theme.FONT_SM,
            ).pack(side="left", padx=(6, 0))
        flat_button(side, "Flip board", self.flip, padx=8, pady=2).pack(side="right")

        self.status = tk.Label(
            right, text="Your move", bg=theme.PANEL, fg=theme.ACCENT,
            font=theme.FONT_H, anchor="w",
        )
        self.status.pack(fill="x", padx=14, pady=(6, 0))

        evalrow = tk.Frame(right, bg=theme.PANEL)
        evalrow.pack(fill="x", padx=14, pady=(0, 8))
        self.eval_label = tk.Label(
            evalrow, text="0.0", bg=theme.PANEL, fg=theme.MUTED, font=theme.FONT_MONO,
        )
        self.eval_label.pack(side="left")
        self.coach_state = tk.Label(
            evalrow, text="coach on", bg=theme.PANEL, fg=theme.MUTED, font=theme.FONT_SM,
        )
        self.coach_state.pack(side="right")

        coach_frame = tk.Frame(right, bg=theme.PANEL)
        coach_frame.pack(fill="both", expand=True, padx=14)
        tk.Label(coach_frame, text="Coach", bg=theme.PANEL, fg=theme.TEXT,
                 font=theme.FONT_B).pack(anchor="w")
        self.coach_text = tk.Text(
            coach_frame, height=8, bg=theme.PANEL_2, fg=theme.TEXT,
            font=theme.FONT_SM, relief="flat", wrap="word", padx=8, pady=6,
            insertbackground=theme.TEXT, state="disabled",
        )
        self.coach_text.pack(fill="both", expand=True, pady=(2, 0))
        self.coach_text.tag_configure("good", foreground=theme.GREEN)
        self.coach_text.tag_configure("bad", foreground=theme.RED)
        self.coach_text.tag_configure("warn", foreground=theme.ORANGE)
        self.coach_text.tag_configure("hint", foreground=theme.BLUE)
        self.coach_text.tag_configure("info", foreground=theme.MUTED)

        buttons = tk.Frame(right, bg=theme.PANEL)
        buttons.pack(fill="x", padx=14, pady=8)
        flat_button(buttons, "Hint", self.hint).pack(side="left")
        flat_button(buttons, "Undo", self.undo).pack(side="left", padx=6)
        flat_button(buttons, "Resign", self.resign).pack(side="left")

        tk.Label(right, text="Moves", bg=theme.PANEL, fg=theme.TEXT,
                 font=theme.FONT_B).pack(anchor="w", padx=14)
        self.moves_text = tk.Text(
            right, height=6, bg=theme.PANEL_2, fg=theme.TEXT, font=theme.FONT_MONO,
            relief="flat", wrap="none", padx=8, pady=6, state="disabled",
        )
        self.moves_text.pack(fill="x", padx=14, pady=(2, 14))

        self.evalbar.bind("<Configure>", lambda _e: self.update_eval_bar(self.evals.get(len(self.board.move_stack))))

    # ------------------------------------------------------------ helpers
    def poll(self) -> None:
        try:
            while True:
                done, result = self.worker.results.get_nowait()
                if done:
                    done(result)
        except queue.Empty:
            pass

        if self.worker.error is not None:
            if not self._error_shown:
                self._error_shown = True
                self.engine_missing = True
                self.engine_label.config(text="Engine not found", fg=theme.RED)
                messagebox.showerror(
                    "Stockfish not found",
                    "Could not start the engine at:\n\n"
                    f"{ENGINE_PATH}\n\n"
                    "Put stockfish.exe in the engine folder, then restart the app.",
                )
        elif self.worker.ready.is_set():
            name = getattr(self.worker, "name", "Stockfish")
            self.engine_label.config(text=f"{name} ready", fg=theme.MUTED)

        self.root.after(40, self.poll)

    def set_status(self, text: str, colour: str = theme.ACCENT) -> None:
        self.status.config(text=text, fg=colour)

    def log(self, text: str, tag: str = "info") -> None:
        self.coach_text.config(state="normal")
        self.coach_text.insert("end", f"\u25b8 {text}\n\n", tag)
        self.coach_text.see("end")
        self.coach_text.config(state="disabled")

    def clear_coach(self) -> None:
        self.coach_text.config(state="normal")
        self.coach_text.delete("1.0", "end")
        self.coach_text.config(state="disabled")

    def render_moves(self) -> None:
        self.moves_text.config(state="normal")
        self.moves_text.delete("1.0", "end")
        for i in range(0, len(self.moves_san), 2):
            line = f"{i // 2 + 1:>2}. {self.moves_san[i]}"
            if i + 1 < len(self.moves_san):
                line += f"   {self.moves_san[i + 1]}"
            self.moves_text.insert("end", line + "\n")
        self.moves_text.see("end")
        self.moves_text.config(state="disabled")

    def update_eval_bar(self, ev: dict | None) -> None:
        self.evalbar.delete("all")
        height = self.evalbar.winfo_height() or theme.BOARD_PX
        width = 16
        if ev is None:
            pct = 50.0
            text = "0.0"
        else:
            pct = win_percent(ev["cp"])
            text = eval_text(ev["cp"], ev["mate"])
        white_height = height * pct / 100.0
        self.evalbar.create_rectangle(0, 0, width, height - white_height, fill="#2f2f2f", outline="")
        self.evalbar.create_rectangle(0, height - white_height, width, height, fill="#f2f2f2", outline="")
        self.eval_label.config(text=text)

    def refresh(self) -> None:
        self.board_view.board = self.board
        self.board_view.selected = self.selected
        self.board_view.targets = self.targets
        self.board_view.last_move = self.last_move
        self.board_view.redraw()

    # -------------------------------------------------------------- game
    def new_game(self) -> None:
        self.generation += 1
        self.board = chess.Board()
        self.last_move = None
        self.selected = None
        self.targets = []
        self.game_over = False
        self.thinking = False
        self.moves_san = []
        self.evals = {}
        self.commented = set()
        self.human = chess.WHITE if self.side_var.get() == "White" else chess.BLACK
        self.board_view.flipped = self.human == chess.BLACK
        self.board_view.arrow = None
        self.clear_coach()
        self.update_eval_bar(None)
        self.render_moves()
        self.refresh()

        if self.human == chess.WHITE:
            self.set_status("Your move")
            self.log(f"New game against {self.bot['name']} ({self.bot['elo']}). You are White.", "info")
            self.ensure_eval()
        else:
            self.set_status(f"{self.bot['name']} starts...")
            self.log(f"New game against {self.bot['name']} ({self.bot['elo']}). You are Black.", "info")
            self.bot_turn()

    def on_bot_changed(self, _event=None) -> None:
        name = self.bot_var.get()
        for bot in BOTS:
            if bot_label(bot) == name:
                self.bot = bot
                break
        self.blurb.config(text=self.bot["blurb"])
        self.log(f"Opponent set to {self.bot['name']} ({self.bot['elo']}). Press New game to start.", "info")

    def on_square(self, square: int) -> None:
        if self.game_over or self.thinking or self.engine_missing:
            return
        if self.board.turn != self.human:
            return
        if self.selected is not None and square in self.targets:
            self.play_move(self.selected, square)
            return
        piece = self.board.piece_at(square)
        if piece and piece.color == self.human:
            self.selected = square
            self.targets = sorted({m.to_square for m in self.board.legal_moves if m.from_square == square})
            self.refresh()
        else:
            self.selected = None
            self.targets = []
            self.refresh()

    def play_move(self, frm: int, to: int) -> None:
        options = [m for m in self.board.legal_moves if m.from_square == frm and m.to_square == to]
        if not options:
            return
        move = options[0]
        if len(options) > 1 and any(m.promotion for m in options):
            choice = self.ask_promotion()
            if choice is None:
                return
            move = next((m for m in options if m.promotion == choice), options[0])
        self.selected = None
        self.targets = []
        self.board_view.arrow = None
        self.push(move)

    def ask_promotion(self):
        top = tk.Toplevel(self.root)
        top.title("Promote to")
        top.configure(bg=theme.PANEL)
        top.transient(self.root)
        top.grab_set()
        frame = tk.Frame(top, bg=theme.PANEL)
        frame.pack(padx=12, pady=12)
        images = pieces.load(self.board_view.sq, master=top)
        choice: dict = {"piece": None}
        prefix = "w" if self.human == chess.WHITE else "b"

        def choose(piece):
            choice["piece"] = piece
            top.destroy()

        for piece_type, letter in (
            (chess.QUEEN, "Q"), (chess.ROOK, "R"),
            (chess.BISHOP, "B"), (chess.KNIGHT, "N"),
        ):
            tk.Button(
                frame, image=images[prefix + letter], bg=theme.PANEL_2, bd=0,
                activebackground=theme.BORDER, cursor="hand2",
                command=lambda p=piece_type: choose(p),
            ).pack(side="left", padx=4)
        top.wait_window()
        return choice["piece"]

    def push(self, move: chess.Move) -> None:
        if self.game_over or move not in self.board.legal_moves:
            return
        san = self.board.san(move)
        self.board.push(move)
        self.last_move = move
        self.moves_san.append(san)
        self.selected = None
        self.targets = []
        self.thinking = False
        self.board_view.arrow = None
        self.render_moves()
        self.refresh()
        self.ensure_eval()

        if self.check_game_over():
            return
        if self.board.turn == self.human:
            self.set_status("Your move")
        else:
            self.bot_turn()

    def bot_turn(self) -> None:
        if self.game_over or self.engine_missing:
            return
        self.thinking = True
        self.set_status(f"{self.bot['name']} is thinking...", theme.MUTED)
        generation = self.generation
        board_copy = self.board.copy()
        config = bot_profile(self.bot)

        def job(engine):
            return engine.move(board_copy, config, self.rng)

        self.worker.submit(0, job, lambda result: self.apply_bot_move(result, generation))

    def apply_bot_move(self, result, generation: int) -> None:
        if generation != self.generation:
            return
        self.thinking = False
        if isinstance(result, Exception):
            self.set_status("Engine error", theme.RED)
            self.log("The engine had a problem. Try starting a new game.", "bad")
            return
        if isinstance(result, chess.Move):
            self.push(result)

    def check_game_over(self) -> bool:
        outcome = self.board.outcome()
        if outcome is None:
            return False
        self.game_over = True
        if outcome.winner is None:
            text = "Draw"
            tag = "info"
        elif outcome.winner == self.human:
            text = "You win!"
            tag = "good"
        else:
            text = f"{self.bot['name']} wins"
            tag = "bad"
        reason = outcome.termination.name.replace("_", " ").title()
        self.set_status(f"{text}  ({reason})", theme.ACCENT if outcome.winner == self.human else theme.RED)
        self.log(f"Game over - {text} by {reason.lower()}.", tag)
        self.save_pgn()
        return True

    def save_pgn(self, result: str | None = None) -> None:
        try:
            game = chess.pgn.Game.from_board(self.board)
            game.headers["Event"] = "Offline Chess"
            game.headers["Site"] = "Local"
            game.headers["Date"] = datetime.date.today().strftime("%Y.%m.%d")
            game.headers["White"] = "You" if self.human == chess.WHITE else self.bot["name"]
            game.headers["Black"] = "You" if self.human == chess.BLACK else self.bot["name"]
            game.headers["BotElo"] = str(self.bot["elo"])
            if result:
                game.headers["Result"] = result
            folder = ROOT / "games"
            folder.mkdir(exist_ok=True)
            stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
            path = folder / f"{stamp}-vs-{self.bot['name']}.pgn"
            path.write_text(str(game), encoding="utf-8")
        except Exception:
            pass

    # ------------------------------------------------------------- engine
    def ensure_eval(self) -> None:
        if self.engine_missing:
            return
        ply = len(self.board.move_stack)
        if ply in self.evals:
            self.update_eval_bar(self.evals[ply])
            return
        generation = self.generation
        board_copy = self.board.copy()

        def job(engine):
            return engine.analyse(board_copy, depth=10)

        def done(result):
            self.on_eval(result, ply, generation)

        self.worker.submit(3, job, done)

    def on_eval(self, result, ply: int, generation: int) -> None:
        if generation != self.generation or isinstance(result, Exception):
            return
        self.evals[ply] = result
        if ply == len(self.board.move_stack):
            self.update_eval_bar(result)
            note = coach.threats(self.board)
            if note and self.board.turn == self.human:
                self.log(note, "warn")
        self.maybe_comment(ply)

    def maybe_comment(self, ply: int) -> None:
        if ply in self.commented or ply == 0:
            return
        if ply - 1 not in self.evals or ply not in self.evals:
            return
        if ply > len(self.board.move_stack):
            return
        # Rebuild the position after move `ply`, whatever the board shows now.
        work = self.board.copy()
        while len(work.move_stack) > ply:
            work.pop()
        if work.turn == self.human:  # the human did not make that move
            return
        self.commented.add(ply)
        move = work.peek()
        before_board = work.copy()
        before_board.pop()
        label, text = coach.verdict(
            before_board, move, self.evals[ply - 1], self.evals[ply], self.human
        )
        tag = "good" if label in ("Best", "Good") else "bad" if label in ("Mistake", "Blunder") else "warn"
        self.log(f"{label}: {text}", tag)

    def hint(self) -> None:
        if self.game_over or self.thinking or self.board.turn != self.human:
            return
        generation = self.generation
        board_copy = self.board.copy()

        def job(engine):
            return engine.analyse(board_copy, depth=14)

        def done(result):
            if generation != self.generation or isinstance(result, Exception):
                return
            move = result.get("best")
            if move is None:
                return
            self.board_view.arrow = (move.from_square, move.to_square, theme.BLUE)
            self.board_view.redraw()
            self.log(f"Hint: {self.board.san(move)}", "hint")

        self.worker.submit(1, job, done)

    def undo(self) -> None:
        if not self.board.move_stack:
            return
        self.generation += 1
        self.board.pop()
        if self.board.move_stack and self.board.turn != self.human:
            self.board.pop()
        self.game_over = False
        self.thinking = False
        self.selected = None
        self.targets = []
        self.board_view.arrow = None
        self.last_move = self.board.peek() if self.board.move_stack else None
        # rebuild move list from the actual position
        replay = chess.Board()
        self.moves_san = []
        for move in self.board.move_stack:
            self.moves_san.append(replay.san(move))
            replay.push(move)
        self.render_moves()
        self.refresh()
        self.evals = {k: v for k, v in self.evals.items() if k <= len(self.board.move_stack)}
        self.commented = {k for k in self.commented if k <= len(self.board.move_stack)}
        self.set_status("Your move")
        self.log("Move taken back.", "info")
        if self.board.turn != self.human:
            self.bot_turn()
        else:
            self.ensure_eval()

    def resign(self) -> None:
        if self.game_over:
            return
        self.generation += 1
        self.game_over = True
        self.set_status("You resigned", theme.RED)
        self.log("You resigned - start a new game when you are ready.", "bad")
        self.save_pgn("0-1" if self.human == chess.WHITE else "1-0")

    def flip(self) -> None:
        self.board_view.flipped = not self.board_view.flipped
        self.board_view.redraw()

    def on_close(self) -> None:
        self.worker.stop()
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
