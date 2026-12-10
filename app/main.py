"""Offline Chess - a small desktop app: play bots, get coached, learn.

Run with:  python -m app.main     (from the project folder)
"""

from __future__ import annotations

import datetime
import queue
import random

import tkinter as tk
from tkinter import messagebox, ttk

import chess
import chess.pgn

from app import coach, pieces, theme
from app.bots import BOTS, DEFAULT_INDEX, label as bot_label, profile as bot_profile
from app.engine import Worker, eval_text, win_percent
from app.learn import LessonWindow
from app.openings import OpeningBook
from app.paths import ENGINE_PATH, GAMES_DIR
from app.profile import DEFAULT_SETTINGS, Profile
from app.puzzles import PuzzleWindow, save_mistakes
from app.review import ReviewWindow
from app.settings import SettingsWindow
from app.sound import play as play_sound
from app.stats import StatsWindow
from app.ui import BoardView, flat_button


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title("Offline Chess")
        root.configure(bg=theme.BG)
        root.minsize(1000, 700)

        self.profile = Profile()
        self.board_theme = self.profile.setting(
            "board_theme", DEFAULT_SETTINGS["board_theme"]
        )
        self.coach_enabled = bool(
            self.profile.setting("coach", DEFAULT_SETTINGS["coach"])
        )
        self.sound_enabled = bool(
            self.profile.setting("sound", DEFAULT_SETTINGS["sound"])
        )
        self.show_eval = bool(
            self.profile.setting("show_eval", DEFAULT_SETTINGS["show_eval"])
        )
        self.openings = OpeningBook()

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
        self.recorded = True
        self.final_result = ""
        self.window_refs: dict[str, tk.Toplevel] = {}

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
        self.board_view = BoardView(
            left, on_click=self.on_square, theme_name=self.board_theme
        )
        self.board_view.pack(side="left")
        if not self.show_eval:
            self.evalbar.pack_forget()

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

        self.opening_label = tk.Label(
            right, text="", bg=theme.PANEL, fg=theme.MUTED,
            font=theme.FONT_SM, anchor="w", justify="left", wraplength=350,
        )
        self.opening_label.pack(fill="x", padx=14, pady=(0, 4))

        evalrow = tk.Frame(right, bg=theme.PANEL)
        evalrow.pack(fill="x", padx=14, pady=(0, 6))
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
            coach_frame, height=7, bg=theme.PANEL_2, fg=theme.TEXT,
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
        buttons.pack(fill="x", padx=14, pady=(8, 4))
        flat_button(buttons, "Hint", self.hint).pack(side="left")
        flat_button(buttons, "Undo", self.undo).pack(side="left", padx=6)
        flat_button(buttons, "Resign", self.resign).pack(side="left")

        study = tk.Frame(right, bg=theme.PANEL)
        study.pack(fill="x", padx=14, pady=(0, 8))
        flat_button(study, "Review", self.open_review, padx=8, pady=4).pack(side="left")
        flat_button(study, "Lessons", self.open_lessons, padx=8, pady=4).pack(side="left", padx=4)
        flat_button(study, "Puzzles", self.open_puzzles, padx=8, pady=4).pack(side="left")
        flat_button(study, "Stats", self.open_stats, padx=8, pady=4).pack(side="left", padx=4)
        flat_button(study, "Settings", self.open_settings, padx=8, pady=4).pack(side="left")

        tk.Label(right, text="Moves", bg=theme.PANEL, fg=theme.TEXT,
                 font=theme.FONT_B).pack(anchor="w", padx=14)
        self.moves_text = tk.Text(
            right, height=5, bg=theme.PANEL_2, fg=theme.TEXT, font=theme.FONT_MONO,
            relief="flat", wrap="none", padx=8, pady=6, state="disabled",
        )
        self.moves_text.pack(fill="x", padx=14, pady=(2, 14))

        self.evalbar.bind(
            "<Configure>",
            lambda _e: self.update_eval_bar(
                self.evals.get(len(self.board.move_stack))
            ),
        )
        self._refresh_coach_state()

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

    def _refresh_coach_state(self) -> None:
        self.coach_state.config(
            text="coach on" if self.coach_enabled else "coach off",
            fg=theme.MUTED,
        )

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

    def update_opening(self) -> None:
        self.opening_label.config(text=self.openings.label(self.moves_san))

    def _play(self, event: str) -> None:
        play_sound(event, self.sound_enabled)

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
        self.recorded = False
        self.final_result = ""
        self.human = chess.WHITE if self.side_var.get() == "White" else chess.BLACK
        self.board_view.flipped = self.human == chess.BLACK
        self.board_view.arrow = None
        self.board_view.theme_name = self.board_theme
        self.clear_coach()
        self.update_eval_bar(None)
        self.render_moves()
        self.update_opening()
        self._refresh_coach_state()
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
        capture = self.board.is_capture(move)
        san = self.board.san(move)
        self.board.push(move)
        if self.board.is_checkmate():
            self._play("checkmate")
        elif self.board.is_check():
            self._play("check")
        elif capture:
            self._play("capture")
        else:
            self._play("move")
        self.last_move = move
        self.moves_san.append(san)
        self.selected = None
        self.targets = []
        self.thinking = False
        self.board_view.arrow = None
        self.render_moves()
        self.update_opening()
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
            text, tag, score = "Draw", "info", 0.5
        elif outcome.winner == self.human:
            text, tag, score = "You win!", "good", 1.0
        else:
            text, tag, score = f"{self.bot['name']} wins", "bad", 0.0
        reason = outcome.termination.name.replace("_", " ").title()
        self.final_result = f"{text} ({reason})"
        self.set_status(
            f"{text}  ({reason})",
            theme.ACCENT if outcome.winner == self.human else theme.RED,
        )
        self.log(f"Game over - {text} by {reason.lower()}.", tag)
        self._play("win" if score == 1.0 else "gameover")
        self.save_pgn()
        self.record_game(score)
        self.log("Open Review to study the game move by move.", "info")
        return True

    def record_game(self, score: float) -> None:
        if self.recorded:
            return
        self.recorded = True
        result = self.profile.record_game(
            self.bot["name"], int(self.bot["elo"]), float(score)
        )
        delta = result["delta"]
        tag = "good" if delta >= 0 else "bad"
        self.log(
            f"Rating: {result['rating_before']} \u2192 {result['rating']} "
            f"({delta:+d}).",
            tag,
        )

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
            folder = GAMES_DIR
            folder.mkdir(parents=True, exist_ok=True)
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
            if self.coach_enabled:
                note = coach.threats(self.board)
                if note and self.board.turn == self.human:
                    self.log(note, "warn")
        self.maybe_comment(ply)

    def maybe_comment(self, ply: int) -> None:
        if not self.coach_enabled:
            return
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
        if self.game_over or not self.board.move_stack:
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
        self.update_opening()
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
        self.final_result = "You resigned"
        self.set_status("You resigned", theme.RED)
        self.log("You resigned - start a new game when you are ready.", "bad")
        self._play("gameover")
        self.save_pgn("0-1" if self.human == chess.WHITE else "1-0")
        self.record_game(0.0)

    def flip(self) -> None:
        self.board_view.flipped = not self.board_view.flipped
        self.board_view.redraw()

    # -------------------------------------------------------- study windows
    def _reuse(self, key: str) -> bool:
        window = self.window_refs.get(key)
        if window is not None and window.winfo_exists():
            window.lift()
            window.focus_force()
            return True
        return False

    def open_review(self) -> None:
        if not self.moves_san:
            self.log("Play at least one move before opening the review.", "info")
            return
        if self._reuse("review"):
            return
        window = ReviewWindow(
            self.root,
            self.board,
            dict(self.evals),
            self.human,
            self.bot,
            self.worker,
            profile=self.profile,
            on_practise=self.practise_mistakes,
            theme_name=self.board_theme,
            result_text=self.final_result or "Current game",
            engine_missing=self.engine_missing,
        )
        window.bind("<Destroy>", lambda _e, k="review": self.window_refs.pop(k, None))
        self.window_refs["review"] = window

    def practise_mistakes(self, rows: list[dict]) -> None:
        added = save_mistakes(rows)
        self.log(f"Added {added} position(s) from your mistakes to the puzzles.", "good")
        self.open_puzzles()

    def open_lessons(self) -> None:
        if self._reuse("lessons"):
            return
        window = LessonWindow(
            self.root,
            profile=self.profile,
            theme_name=self.board_theme,
        )
        window.bind("<Destroy>", lambda _e, k="lessons": self.window_refs.pop(k, None))
        self.window_refs["lessons"] = window

    def open_puzzles(self) -> None:
        if self._reuse("puzzles"):
            return
        window = PuzzleWindow(
            self.root,
            self.worker,
            profile=self.profile,
            theme_name=self.board_theme,
            engine_missing=self.engine_missing,
        )
        window.bind("<Destroy>", lambda _e, k="puzzles": self.window_refs.pop(k, None))
        self.window_refs["puzzles"] = window

    def open_stats(self) -> None:
        if self._reuse("stats"):
            return
        window = StatsWindow(self.root, self.profile)
        window.bind("<Destroy>", lambda _e, k="stats": self.window_refs.pop(k, None))
        self.window_refs["stats"] = window

    def open_settings(self) -> None:
        if self._reuse("settings"):
            return
        window = SettingsWindow(self.root, self.profile, on_apply=self.apply_settings)
        window.bind("<Destroy>", lambda _e, k="settings": self.window_refs.pop(k, None))
        self.window_refs["settings"] = window

    def apply_settings(self) -> None:
        self.board_theme = self.profile.setting(
            "board_theme", DEFAULT_SETTINGS["board_theme"]
        )
        self.coach_enabled = bool(
            self.profile.setting("coach", DEFAULT_SETTINGS["coach"])
        )
        self.sound_enabled = bool(
            self.profile.setting("sound", DEFAULT_SETTINGS["sound"])
        )
        self.show_eval = bool(
            self.profile.setting("show_eval", DEFAULT_SETTINGS["show_eval"])
        )
        self.board_view.set_theme(self.board_theme)
        if self.show_eval:
            self.evalbar.pack(side="left", padx=(0, 8), before=self.board_view)
        else:
            self.evalbar.pack_forget()
        self._refresh_coach_state()
        self.log("Settings saved.", "info")

    def on_close(self) -> None:
        for window in list(self.window_refs.values()):
            try:
                window.destroy()
            except tk.TclError:
                pass
        self.worker.stop()
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
