"""Offline Chess - a small desktop app: play bots, get coached, learn.

The interface follows the chess.com interaction model: drag or click pieces,
smooth piece animation, player cards, a move list, a left icon rail and a bot
that visibly "thinks" before it answers.  Everything still runs locally.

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

from app import coach, theme
from app.bot_picker import BotPickerWindow
from app.bots import (
    BOTS,
    DEFAULT_INDEX,
    DEFAULT_THINK,
    label as bot_label,
    profile as bot_profile,
)
from app.engine import Worker, eval_text, win_percent
from app.learn import LessonWindow
from app.openings import OpeningBook
from app.overlay import ResultCard
from app.paths import ENGINE_PATH, GAMES_DIR
from app.profile import DEFAULT_SETTINGS, Profile
from app.puzzles import PuzzleWindow, save_mistakes
from app.review import ReviewWindow
from app.settings import SettingsWindow
from app.sound import play as play_sound
from app.stats import StatsWindow
from app.ui import BoardView
from app.widgets import (
    EvalBar,
    IconRail,
    MoveList,
    PlayerCard,
    card,
    flat_button,
)


class App:
    def __init__(
        self,
        root: tk.Tk,
        animate: bool | None = None,
        bot_speed: str | None = None,
    ):
        self.root = root
        root.title("Offline Chess")
        root.configure(bg=theme.BG)
        root.geometry("1280x860")
        root.minsize(900, 620)

        self._animate_override = animate
        self._bot_speed_override = bot_speed

        self.profile = Profile()
        self.board_theme = self.profile.setting(
            "board_theme", DEFAULT_SETTINGS["board_theme"]
        )
        self.piece_set = self.profile.setting(
            "piece_set", DEFAULT_SETTINGS["piece_set"]
        )
        self.coach_enabled = bool(
            self.profile.setting("coach", DEFAULT_SETTINGS["coach"])
        )
        self.sound_enabled = bool(
            self.profile.setting("sound", DEFAULT_SETTINGS["sound"])
        )
        self.sound_volume = self.profile.setting(
            "sound_volume", DEFAULT_SETTINGS["sound_volume"]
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
        self.final_result = ""
        self.final_status_color = theme.TEXT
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
        self.final_status_color = theme.TEXT
        self.last_delta = 0
        self.last_rating: tuple[int, int] = (self.profile.rating, self.profile.rating)
        self.window_refs: dict[str, tk.Toplevel] = {}
        self._review_generation: int | None = None
        self.preview_ply: int | None = None
        self._bot_after = None
        self._fit_job = None

        self.worker = Worker(ENGINE_PATH)
        self.worker.name = "Stockfish"
        self.worker.start()

        self._build_ui()
        self.root.after(40, self.poll)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.new_game()

    # ---------------------------------------------------------------- UI
    def _build_ui(self) -> None:
        header = tk.Frame(self.root, bg=theme.PANEL, height=50)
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

        self._build_bottom_bar()

        body = tk.Frame(self.root, bg=theme.BG)
        body.pack(fill="both", expand=True, padx=10, pady=(8, 8))

        self.rail = IconRail(body, [
            ("play", "\u265e", "Play", lambda: self._show_tab("moves")),
            ("review", "\u2315", "Review", self.open_review),
            ("lessons", "\u25a4", "Learn", self.open_lessons),
            ("puzzles", "\u25c8", "Puzzles", self.open_puzzles),
            ("stats", "\u25e9", "Stats", self.open_stats),
            ("settings", "\u2699", "Settings", self.open_settings),
        ])
        self.rail.pack(side="left", fill="y", padx=(0, 10))

        centre = tk.Frame(body, bg=theme.BG)
        centre.pack(side="left", fill="both", expand=True)
        centre.rowconfigure(1, weight=1)
        centre.columnconfigure(0, weight=1)

        self.opp_card = PlayerCard(
            centre, name=self.bot["name"], elo=self.bot["elo"],
            glyph="\u265f", colour=theme.RED,
            on_click=self.open_bot_picker, hint="Change \u25be",
        )
        self.you_card = PlayerCard(
            centre, name="You", elo=self.profile.rating,
            glyph="\u265f", colour=theme.ACCENT, you=True,
        )

        self.board_area = tk.Frame(centre, bg=theme.BG)
        self.board_area.grid(row=1, column=0, sticky="nsew")

        self.board_row = tk.Frame(self.board_area, bg=theme.BG)
        self.board_row.pack(expand=True)

        self.evalbar = EvalBar(self.board_row, width=16, height=640)
        self.evalbar.pack(side="left", padx=(0, 8))

        board_animate = (
            bool(self.profile.setting("animations", DEFAULT_SETTINGS["animations"]))
            if self._animate_override is None
            else bool(self._animate_override)
        )
        self.board_view = BoardView(
            self.board_row,
            size=640,
            on_move=self.on_move,
            theme_name=self.board_theme,
            piece_set=self.piece_set,
            animate=board_animate,
            animation_speed=self.profile.setting(
                "animation_speed", DEFAULT_SETTINGS["animation_speed"]
            ),
            human_color=self.human,
            auto_queen=bool(
                self.profile.setting("auto_queen", DEFAULT_SETTINGS["auto_queen"])
            ),
            show_coords=bool(
                self.profile.setting("show_coords", DEFAULT_SETTINGS["show_coords"])
            ),
            show_legal=bool(
                self.profile.setting("show_legal", DEFAULT_SETTINGS["show_legal"])
            ),
            highlight_last=bool(
                self.profile.setting(
                    "highlight_last", DEFAULT_SETTINGS["highlight_last"]
                )
            ),
        )
        self.board_view.pack(side="left")

        self.result_card = ResultCard(
            self.board_area,
            on_rematch=self.new_game,
            on_review=self.open_review,
            on_close=self.hide_result,
        )
        self.live_banner = tk.Label(
            self.board_area, text="\u21ba  Return to live position",
            bg=theme.ACCENT, fg="#ffffff", font=theme.FONT_B,
            padx=14, pady=6, cursor="hand2",
        )
        self.live_banner.bind("<Button-1>", lambda _e: self.go_live())

        self.board_area.bind("<Configure>", self._on_board_area)
        self._arrange_cards()

        self._build_side_panel(body)
        self._bind_keys()
        if not self.show_eval:
            self.evalbar.pack_forget()

    def _build_bottom_bar(self) -> None:
        bar = tk.Frame(self.root, bg=theme.PANEL, height=74)
        bar.pack(side="bottom", fill="x")
        bar.pack_propagate(False)

        left = tk.Frame(bar, bg=theme.PANEL)
        left.pack(side="left", fill="both", expand=True, padx=14, pady=8)
        self.status = tk.Label(
            left, text="Your move", bg=theme.PANEL, fg=theme.ACCENT,
            font=theme.FONT_H, anchor="w",
        )
        self.status.pack(fill="x")
        self.opening_label = tk.Label(
            left, text="", bg=theme.PANEL, fg=theme.MUTED,
            font=theme.FONT_SM, anchor="w", justify="left",
        )
        self.opening_label.pack(fill="x")

        buttons = tk.Frame(bar, bg=theme.PANEL)
        buttons.pack(side="right", padx=12)
        flat_button(buttons, "New game", self.new_game, accent=True).pack(side="left")
        flat_button(buttons, "Bots", self.open_bot_picker).pack(side="left", padx=(5, 0))
        flat_button(buttons, "Flip", self.flip).pack(side="left", padx=5)
        flat_button(buttons, "Undo", self.undo).pack(side="left", padx=5)
        flat_button(buttons, "Hint", self.hint).pack(side="left", padx=5)
        flat_button(buttons, "Resign", self.resign).pack(side="left", padx=(5, 0))

    def _build_side_panel(self, body) -> None:
        side = tk.Frame(body, bg=theme.PANEL, width=theme.SIDE_PANEL_W)
        self.side_panel = side
        side.pack(side="right", fill="y", padx=(10, 0))
        side.pack_propagate(False)

        tabbar = tk.Frame(side, bg=theme.PANEL)
        tabbar.pack(fill="x", padx=10, pady=(10, 0))

        self.tab_frames: dict[str, tk.Frame] = {}
        self.tab_buttons: dict[str, tk.Label] = {}
        for key, label in (("moves", "Moves"), ("coach", "Coach"), ("info", "Info")):
            button = tk.Label(
                tabbar, text=label, bg=theme.PANEL, fg=theme.MUTED,
                font=theme.FONT_B, padx=12, pady=6, cursor="hand2",
            )
            button.pack(side="left", padx=(0, 2))
            button.bind("<Button-1>", lambda _e, k=key: self._show_tab(k))
            self.tab_buttons[key] = button

        self.tab_body = tk.Frame(side, bg=theme.PANEL)
        self.tab_body.pack(fill="both", expand=True, padx=10, pady=10)

        self.tab_frames["moves"] = self._build_moves_tab(self.tab_body)
        self.tab_frames["coach"] = self._build_coach_tab(self.tab_body)
        self.tab_frames["info"] = self._build_info_tab(self.tab_body)
        self._show_tab("moves")

    def _build_moves_tab(self, parent) -> tk.Frame:
        frame = tk.Frame(parent, bg=theme.PANEL)
        head = tk.Frame(frame, bg=theme.PANEL)
        head.pack(fill="x", padx=2, pady=(0, 6))
        tk.Label(
            head, text="Moves", bg=theme.PANEL, fg=theme.TEXT,
            font=theme.FONT_B,
        ).pack(side="left")
        flat_button(head, "Copy PGN", self.copy_pgn, padx=8, pady=2).pack(side="right")
        self.move_list = MoveList(frame, on_select=self.preview_move, on_live=self.go_live)
        self.move_list.pack(fill="both", expand=True)
        return frame

    def _build_coach_tab(self, parent) -> tk.Frame:
        frame = tk.Frame(parent, bg=theme.PANEL)
        head = tk.Frame(frame, bg=theme.PANEL)
        head.pack(fill="x", padx=2, pady=(0, 6))
        tk.Label(
            head, text="Coach", bg=theme.PANEL, fg=theme.TEXT,
            font=theme.FONT_B,
        ).pack(side="left")
        self.coach_state = tk.Label(
            head, text="coach on", bg=theme.PANEL, fg=theme.MUTED,
            font=theme.FONT_XS,
        )
        self.coach_state.pack(side="right")

        wrap = tk.Frame(frame, bg=theme.PANEL_2)
        wrap.pack(fill="both", expand=True)
        self.coach_text = tk.Text(
            wrap, bg=theme.PANEL_2, fg=theme.TEXT, font=theme.FONT_SM,
            relief="flat", wrap="word", padx=8, pady=6,
            insertbackground=theme.TEXT, state="disabled", bd=0,
            highlightthickness=0,
        )
        scroll = tk.Scrollbar(
            wrap, command=self.coach_text.yview, bg=theme.PANEL_2,
            troughcolor=theme.PANEL, bd=0, highlightthickness=0, width=10,
        )
        self.coach_text.configure(yscrollcommand=scroll.set)
        self.coach_text.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.coach_text.tag_configure("good", foreground=theme.GREEN)
        self.coach_text.tag_configure("bad", foreground=theme.RED)
        self.coach_text.tag_configure("warn", foreground=theme.ORANGE)
        self.coach_text.tag_configure("hint", foreground=theme.BLUE)
        self.coach_text.tag_configure("info", foreground=theme.MUTED)
        return frame

    def _build_info_tab(self, parent) -> tk.Frame:
        frame = tk.Frame(parent, bg=theme.PANEL)
        tk.Label(
            frame, text="Opponent", bg=theme.PANEL, fg=theme.MUTED,
            font=theme.FONT_SM, anchor="w",
        ).pack(fill="x", padx=2)
        self.bot_var = tk.StringVar(value=bot_label(self.bot))
        self.bot_box = ttk.Combobox(
            frame, textvariable=self.bot_var, state="readonly",
            values=[bot_label(b) for b in BOTS], style="Bot.TCombobox",
        )
        self.bot_box.pack(fill="x", pady=(2, 6))
        self.bot_box.bind("<<ComboboxSelected>>", self.on_bot_changed)

        self.blurb = tk.Label(
            frame, text=self.bot["blurb"], bg=theme.PANEL, fg=theme.MUTED,
            font=theme.FONT_SM, wraplength=300, justify="left", anchor="w",
        )
        self.blurb.pack(fill="x", pady=(0, 10))

        self._install_combobox_style()
        self.root.option_add("*TCombobox*Listbox.background", theme.PANEL_2)
        self.root.option_add("*TCombobox*Listbox.foreground", theme.TEXT)
        self.root.option_add("*TCombobox*Listbox.selectBackground", theme.ACCENT)

        tk.Label(
            frame, text="Play as", bg=theme.PANEL, fg=theme.MUTED,
            font=theme.FONT_SM, anchor="w",
        ).pack(fill="x", padx=2, pady=(0, 2))
        self.side_var = tk.StringVar(value="White")
        side = tk.Frame(frame, bg=theme.PANEL)
        side.pack(fill="x")
        for text in ("White", "Black"):
            tk.Radiobutton(
                side, text=text, value=text, variable=self.side_var,
                command=self.on_side_changed,
                bg=theme.PANEL, fg=theme.TEXT, selectcolor=theme.PANEL_2,
                activebackground=theme.PANEL, activeforeground=theme.TEXT,
                font=theme.FONT_SM,
            ).pack(side="left", padx=(0, 8))

        card_row = card(frame, bg=theme.PANEL)
        card_row.pack(fill="x", pady=(14, 0))
        inner = tk.Frame(card_row, bg=theme.PANEL)
        inner.pack(fill="x", padx=10, pady=8)
        tk.Label(
            inner, text="Keyboard", bg=theme.PANEL, fg=theme.TEXT,
            font=theme.FONT_B, anchor="w",
        ).pack(fill="x")
        tk.Label(
            inner,
            text=(
                "\u2190 / \u2192  step through moves\n"
                "Home / End  jump to the start / live\n"
                "F  flip board\n"
                "N  new game      U  undo\n"
                "H  hint            Esc  cancel"
            ),
            bg=theme.PANEL, fg=theme.MUTED, font=theme.FONT_XS,
            justify="left", anchor="w",
        ).pack(fill="x", pady=(2, 0))
        return frame

    def _install_combobox_style(self) -> None:
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Bot.TCombobox", fieldbackground=theme.PANEL_2,
            background=theme.PANEL_2, foreground=theme.TEXT,
            arrowcolor=theme.TEXT, bordercolor=theme.BORDER,
            selectbackground=theme.PANEL_2, selectforeground=theme.TEXT,
        )

    def _show_tab(self, key: str) -> None:
        for name, frame in self.tab_frames.items():
            if name == key:
                frame.pack(fill="both", expand=True)
            else:
                frame.pack_forget()
        for name, button in self.tab_buttons.items():
            if name == key:
                button.configure(fg=theme.TEXT, bg=theme.PANEL_2)
            else:
                button.configure(fg=theme.MUTED, bg=theme.PANEL)

    def _arrange_cards(self) -> None:
        flipped = getattr(self.board_view, "flipped", False)
        top, bottom = (
            (self.you_card, self.opp_card)
            if flipped
            else (self.opp_card, self.you_card)
        )
        self.opp_card.grid_forget()
        self.you_card.grid_forget()
        top.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        bottom.grid(row=2, column=0, sticky="ew", pady=(8, 0))

    def _on_board_area(self, _event=None) -> None:
        if self._fit_job is not None:
            try:
                self.root.after_cancel(self._fit_job)
            except Exception:
                pass
        self._fit_job = self.root.after(40, self._fit_board)

    def _fit_board(self) -> None:
        self._fit_job = None
        if not self.board_area.winfo_exists():
            return
        win_w = self.root.winfo_width()
        if win_w > 200 and hasattr(self, "side_panel"):
            side_w = max(280, min(380, int(win_w * 0.27)))
            self.side_panel.configure(width=side_w)
            self.blurb.configure(wraplength=max(220, side_w - 40))
        width = self.board_area.winfo_width()
        height = self.board_area.winfo_height()
        if width < 100 or height < 100:
            return
        eval_w = 24 if self.evalbar.winfo_ismapped() else 0
        size = min(width - eval_w - 16, max(100, height - 4), 760)
        size = max(320, size)
        size -= size % 8
        if abs(size - self.board_view.size) < 8:
            return
        self.board_view.set_size(size)
        self.evalbar.configure(height=size)
        self.update_eval_bar(self.evals.get(len(self.board.move_stack)))

    _KEY_SEQUENCES = (
        "<Left>", "<Right>", "<Home>", "<End>",
        "<Key-f>", "<Key-F>", "<Key-n>", "<Key-N>",
        "<Key-u>", "<Key-U>", "<Key-h>", "<Key-H>",
        "<Escape>",
    )

    def _bind_keys(self) -> None:
        for seq in self._KEY_SEQUENCES:
            self.root.unbind(seq)
        if not bool(
            self.profile.setting(
                "keyboard_shortcuts", DEFAULT_SETTINGS["keyboard_shortcuts"]
            )
        ):
            return

        def key(_event, action):
            action()
            return "break"

        self.root.bind("<Left>", lambda e: key(e, lambda: self._nav(-1)))
        self.root.bind("<Right>", lambda e: key(e, lambda: self._nav(1)))
        self.root.bind("<Home>", lambda e: key(e, lambda: self.preview_move(0)))
        self.root.bind("<End>", lambda e: key(e, self.go_live))
        self.root.bind("<Key-f>", lambda e: key(e, self.flip))
        self.root.bind("<Key-F>", lambda e: key(e, self.flip))
        self.root.bind("<Key-n>", lambda e: key(e, self.new_game))
        self.root.bind("<Key-N>", lambda e: key(e, self.new_game))
        self.root.bind("<Key-u>", lambda e: key(e, self.undo))
        self.root.bind("<Key-U>", lambda e: key(e, self.undo))
        self.root.bind("<Key-h>", lambda e: key(e, self.hint))
        self.root.bind("<Key-H>", lambda e: key(e, self.hint))
        self.root.bind(
            "<Escape>",
            lambda e: key(e, self.go_live) if self.preview_ply is not None else None,
        )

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
        current = (
            self.preview_ply
            if self.preview_ply is not None
            else len(self.moves_san)
        )
        ratings = None
        if bool(
            self.profile.setting(
                "show_move_ratings", DEFAULT_SETTINGS["show_move_ratings"]
            )
        ):
            ratings = self._move_ratings()
        self.move_list.set_moves(self.moves_san, current, ratings)

    def _move_ratings(self) -> dict[int, tuple[str, str]]:
        """Verdict icon per half-move, using the evaluations collected so far."""
        if not self.evals:
            return {}
        ratings: dict[int, tuple[str, str]] = {}
        replay = chess.Board()
        for ply, move in enumerate(self.board.move_stack, 1):
            before_eval = self.evals.get(ply - 1)
            after_eval = self.evals.get(ply)
            if before_eval and after_eval:
                before_cp = before_eval.get("cp", 0)
                after_cp = after_eval.get("cp", 0)
                loss = (
                    before_cp - after_cp
                    if replay.turn == chess.WHITE
                    else after_cp - before_cp
                )
                best = before_eval.get("best")
                label = coach.classify(max(0, int(loss)), move == best)
                ratings[ply] = (label, theme.CLASS_ICONS.get(label, ""))
            replay.push(move)
        return ratings

    def update_eval_bar(self, ev: dict | None) -> None:
        if ev is None:
            self.evalbar.set_value(50.0, "0.0", animate=False)
            return
        pct = win_percent(ev["cp"])
        text = eval_text(ev["cp"], ev["mate"])
        self.evalbar.set_value(pct, text)

    def update_cards(self) -> None:
        self.opp_card.elo = self.bot["elo"]
        self.you_card.elo = self.profile.rating
        self.opp_card.update_board(self.board, not self.human)
        self.you_card.update_board(self.board, self.human)

    def refresh(self) -> None:
        self.board_view.board = self.board
        self.board_view.selected = self.selected
        self.board_view.targets = self.targets
        self.board_view.last_move = self.last_move
        self.board_view.redraw()

    def update_opening(self) -> None:
        self.opening_label.config(text=self.openings.label(self.moves_san))

    def _play(self, event: str) -> None:
        play_sound(event, self.sound_enabled, self.sound_volume)

    def _sync_lock(self) -> None:
        active = (
            not self.game_over
            and not self.thinking
            and not self.engine_missing
            and self.preview_ply is None
            and self.board.turn == self.human
        )
        view = self.board_view
        view.human_color = self.human
        view.interactive = active
        try:
            view.configure(cursor="hand2" if active else "arrow")
        except tk.TclError:
            pass

    def _base_status(self) -> None:
        if self.game_over:
            return
        if self.thinking:
            self.set_status(f"{self.bot['name']} is thinking...", theme.MUTED)
        elif self.board.turn == self.human:
            self.set_status("Your move")
        else:
            self.set_status(f"{self.bot['name']} to move", theme.MUTED)

    # -------------------------------------------------------------- game
    def new_game(self) -> None:
        self.generation += 1
        self._cancel_bot()
        self.board = chess.Board()
        self.last_move = None
        self.selected = None
        self.targets = []
        self.game_over = False
        self.final_result = ""
        self.final_status_color = theme.TEXT
        self.thinking = False
        self.preview_ply = None
        self.moves_san = []
        self.evals = {}
        self.commented = set()
        self.recorded = False
        self.final_result = ""
        self.final_status_color = theme.TEXT
        self.last_delta = 0
        self.last_rating = (self.profile.rating, self.profile.rating)
        self.human = chess.WHITE if self.side_var.get() == "White" else chess.BLACK
        self.board_view.flipped = self.human == chess.BLACK
        self.board_view.auto_queen = bool(
            self.profile.setting("auto_queen", DEFAULT_SETTINGS["auto_queen"])
        )
        self.hide_result()
        self.live_banner.place_forget()
        self.clear_coach()
        self.update_eval_bar(None)
        self.render_moves()
        self.update_opening()
        self._refresh_coach_state()
        self._arrange_cards()
        self.board_view.human_color = self.human
        self.board_view.show(self.board, None)
        self.update_cards()
        self.you_card.set_thinking(False)
        self.opp_card.set_thinking(False)
        self._sync_lock()

        if self.human == chess.WHITE:
            self.set_status("Your move")
            self.log(
                f"New game against {self.bot['name']} ({self.bot['elo']}). "
                "You are White.",
                "info",
            )
            self.ensure_eval()
        else:
            self.set_status(f"{self.bot['name']} starts...")
            self.log(
                f"New game against {self.bot['name']} ({self.bot['elo']}). "
                "You are Black.",
                "info",
            )
            self.bot_turn()
        self._play("start")

    def on_side_changed(self) -> None:
        side = self.side_var.get()
        if not self.moves_san and not self.game_over:
            desired = chess.WHITE if side == "White" else chess.BLACK
            if desired != self.human:
                self.new_game()
            return
        self.log(f"Side set to {side}. Press New game to start.", "info")

    def on_bot_changed(self, _event=None) -> None:
        name = self.bot_var.get()
        for bot in BOTS:
            if bot_label(bot) == name:
                self.bot = bot
                break
        self.blurb.config(text=self.bot["blurb"])
        self.opp_card.name_label.config(text=self.bot["name"])
        self.opp_card.elo = self.bot["elo"]
        self.update_cards()
        self.log(
            f"Opponent set to {self.bot['name']} ({self.bot['elo']}). "
            "Press New game to start.",
            "info",
        )

    # ---------------------------------------------------------- move input
    def on_square(self, square: int) -> None:
        """Legacy click-click entry point (also used by the automated tests)."""
        if (
            self.game_over
            or self.thinking
            or self.engine_missing
            or self.preview_ply is not None
        ):
            return
        if self.board.turn != self.human:
            return
        if self.selected is not None and square in self.targets:
            self.play_move(self.selected, square)
            return
        piece = self.board.piece_at(square)
        if piece and piece.color == self.human:
            self.selected = square
            self.targets = sorted({
                move.to_square
                for move in self.board.legal_moves
                if move.from_square == square
            })
            self.board_view.selected = self.selected
            self.board_view.targets = self.targets
            self.board_view.redraw()
        else:
            self.selected = None
            self.targets = []
            self.board_view.clear_selection()

    def on_move(self, frm: int, to: int, promotion=None) -> bool:
        """Called by the board widget for drag and click-click moves."""
        if self.game_over or self.thinking or self.engine_missing:
            return False
        if self.board.turn != self.human:
            return False
        options = [
            move
            for move in self.board.legal_moves
            if move.from_square == frm and move.to_square == to
        ]
        if not options:
            return False
        self.play_move(frm, to, promotion)
        return True

    def play_move(self, frm: int, to: int, promotion=None) -> None:
        options = [
            move
            for move in self.board.legal_moves
            if move.from_square == frm and move.to_square == to
        ]
        if not options:
            return
        if promotion is not None:
            move = next(
                (m for m in options if m.promotion == promotion), options[0]
            )
        else:
            move = next(
                (m for m in options if m.promotion == chess.QUEEN), options[0]
            )
        self.selected = None
        self.targets = []
        self.board_view.arrow = None
        self.push(move)

    def push(self, move: chess.Move) -> None:
        if self.game_over or move not in self.board.legal_moves:
            return
        before = self.board.copy()
        capture = self.board.is_capture(move)
        castle = self.board.is_castling(move)
        promotion = bool(move.promotion)
        san = self.board.san(move)
        self.board.push(move)

        if self.board.is_check():
            self._play("check")
        elif capture:
            self._play("capture")
        elif castle:
            self._play("castle")
        elif promotion:
            self._play("promote")
        else:
            self._play("move")

        self.last_move = move
        self.moves_san.append(san)
        self.selected = None
        self.targets = []
        self.thinking = False
        self.preview_ply = None
        self.live_banner.place_forget()
        self.board_view.arrow = None
        self.opp_card.set_thinking(False)
        self.render_moves()
        self.update_opening()
        self.update_cards()
        self.board_view.animate_move(before, move, self.board)

        if self.check_game_over():
            return
        self.ensure_eval()
        if self.board.turn == self.human:
            self.set_status("Your move")
            self._sync_lock()
        else:
            self.bot_turn()

    # --------------------------------------------------------------- bot
    def _think_delay(self) -> int:
        speed = self._bot_speed_override or self.profile.setting(
            "bot_speed", DEFAULT_SETTINGS["bot_speed"]
        )
        factor = theme.BOT_SPEEDS.get(speed, 1.0)
        if factor <= 0:
            return 0
        low, high = self.bot.get("think", DEFAULT_THINK)
        delay = self.rng.uniform(low, high) * factor
        if self.rng.random() < 0.10:
            delay += self.rng.uniform(800, 1500)
        return int(max(450.0, min(3000.0, delay)))

    def _cancel_bot(self) -> None:
        if self._bot_after is not None:
            try:
                self.root.after_cancel(self._bot_after)
            except Exception:
                pass
            self._bot_after = None
        self.thinking = False
        try:
            self.opp_card.set_thinking(False)
        except AttributeError:
            pass

    def bot_turn(self) -> None:
        if self.game_over or self.engine_missing:
            return
        self.thinking = True
        self.opp_card.set_thinking(True)
        self._sync_lock()
        self.set_status(f"{self.bot['name']} is thinking...", theme.MUTED)
        generation = self.generation
        board_copy = self.board.copy()
        config = bot_profile(self.bot)

        def job(engine):
            return engine.move(board_copy, config, self.rng)

        self.worker.submit(
            0, job, lambda result: self._bot_ready(result, generation)
        )

    def _bot_ready(self, result, generation: int) -> None:
        if generation != self.generation:
            return
        if isinstance(result, Exception):
            self.thinking = False
            self.opp_card.set_thinking(False)
            self._sync_lock()
            self.set_status("Engine error", theme.RED)
            self.log(
                "The engine had a problem. Try starting a new game.", "bad"
            )
            return
        if not isinstance(result, chess.Move):
            return
        delay = self._think_delay()
        if delay <= 0:
            self.apply_bot_move(result, generation)
            return
        self._bot_after = self.root.after(
            delay, lambda: self.apply_bot_move(result, generation)
        )

    def apply_bot_move(self, result, generation: int) -> None:
        self._bot_after = None
        if generation != self.generation:
            return
        self.thinking = False
        self.opp_card.set_thinking(False)
        if result not in self.board.legal_moves:
            self._sync_lock()
            return
        self.push(result)

    def check_game_over(self) -> bool:
        outcome = self.board.outcome(claim_draw=True)
        if outcome is None:
            return False
        self.game_over = True
        self.thinking = False
        self.opp_card.set_thinking(False)
        self._show_live(restore_status=False)
        outcome_win = outcome.winner
        if outcome_win is None:
            title, tag, score = "Draw", "info", 0.5
        elif outcome_win == self.human:
            title, tag, score = "You won!", "good", 1.0
        else:
            title, tag, score = f"{self.bot['name']} won", "bad", 0.0
        reason = outcome.termination.name.replace("_", " ").title()
        self.final_result = f"{title}  ({reason})"
        self.final_status_color = (
            theme.ACCENT if outcome_win == self.human else theme.RED
        )
        self.set_status(self.final_result, self.final_status_color)
        self.log(f"Game over - {title} by {reason.lower()}.", tag)
        pgn_result = (
            "1/2-1/2"
            if outcome_win is None
            else "1-0" if outcome_win == chess.WHITE else "0-1"
        )
        self.save_pgn(pgn_result)
        self.record_game(score)
        before, after = self.last_rating
        detail = f"Rating {before} \u2192 {after} ({self.last_delta:+d})"
        self.hide_result()
        self.result_card.show(title, reason, detail, good=score >= 0.5)
        if score == 1.0:
            self._play("win")
        elif score == 0.0:
            self._play("lose")
        else:
            self._play("gameover")
        self.log("Open Review to study the game move by move.", "info")
        return True

    def record_game(self, score: float) -> None:
        if self.recorded:
            return
        self.recorded = True
        result = self.profile.record_game(
            self.bot["name"], int(self.bot["elo"]), float(score)
        )
        self.last_delta = result["delta"]
        self.last_rating = (result["rating_before"], result["rating"])
        tag = "good" if result["delta"] >= 0 else "bad"
        self.log(
            f"Rating: {result['rating_before']} \u2192 {result['rating']} "
            f"({result['delta']:+d}).",
            tag,
        )
        self.you_card.elo = self.profile.rating
        self.you_card.update_board(self.board, self.human)

    def hide_result(self) -> None:
        self.result_card.place_forget()

    def save_pgn(self, result: str | None = None) -> None:
        try:
            game = chess.pgn.Game.from_board(self.board)
            game.headers["Event"] = "Offline Chess"
            game.headers["Site"] = "Local"
            game.headers["Date"] = datetime.date.today().strftime("%Y.%m.%d")
            game.headers["White"] = (
                "You" if self.human == chess.WHITE else self.bot["name"]
            )
            game.headers["Black"] = (
                "You" if self.human == chess.BLACK else self.bot["name"]
            )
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
        self.render_moves()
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
        tag = (
            "good"
            if label in ("Best", "Good")
            else "bad"
            if label in ("Mistake", "Blunder")
            else "warn"
        )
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
        self._cancel_bot()
        self.board.pop()
        if self.board.move_stack and self.board.turn != self.human:
            self.board.pop()
        self.game_over = False
        self.final_result = ""
        self.final_status_color = theme.TEXT
        self.thinking = False
        self.preview_ply = None
        self.selected = None
        self.targets = []
        self.board_view.arrow = None
        self.hide_result()
        self.live_banner.place_forget()
        self.last_move = self.board.peek() if self.board.move_stack else None
        # rebuild move list from the actual position
        replay = chess.Board()
        self.moves_san = []
        for move in self.board.move_stack:
            self.moves_san.append(replay.san(move))
            replay.push(move)
        self.render_moves()
        self.update_opening()
        self.update_cards()
        self.evals = {
            key: value
            for key, value in self.evals.items()
            if key <= len(self.board.move_stack)
        }
        self.commented = {
            key for key in self.commented if key <= len(self.board.move_stack)
        }
        self.board_view.show(self.board, self.last_move)
        self._sync_lock()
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
        self._cancel_bot()
        self.game_over = True
        self.final_result = "You resigned"
        self.final_status_color = theme.RED
        self._show_live(restore_status=False)
        self.set_status(self.final_result, self.final_status_color)
        self.log("You resigned - start a new game when you are ready.", "bad")
        self.save_pgn("0-1" if self.human == chess.WHITE else "1-0")
        self.record_game(0.0)
        before, after = self.last_rating
        detail = f"Rating {before} \u2192 {after} ({self.last_delta:+d})"
        self.result_card.show("You resigned", self.bot["name"], detail, good=False)
        self._sync_lock()
        self._play("gameover")

    def flip(self) -> None:
        self.board_view.flip()
        self._arrange_cards()

    # ------------------------------------------------------------- preview
    def preview_move(self, ply: int) -> None:
        if self.thinking and not self.game_over:
            return
        total = len(self.moves_san)
        ply = max(0, min(total, int(ply)))
        if ply == total:
            self.go_live()
            return
        replay = chess.Board()
        last = None
        for move in self.board.move_stack[:ply]:
            last = move
            replay.push(move)
        self.preview_ply = ply
        self.board_view.show(replay, last)
        self.board_view.interactive = False
        try:
            self.board_view.configure(cursor="arrow")
        except tk.TclError:
            pass
        self.live_banner.place(relx=0.5, rely=0.985, anchor="s")
        self.live_banner.lift()
        self.set_status(
            f"Reviewing move {ply} of {total} - press End or Live to resume",
            theme.MUTED,
        )
        self.render_moves()

    def _show_live(self, restore_status: bool = True) -> None:
        self.preview_ply = None
        self.live_banner.place_forget()
        self.board_view.show(self.board, self.last_move)
        self._sync_lock()
        self.render_moves()
        if restore_status:
            if self.game_over:
                self.set_status(self.final_result, self.final_status_color)
            else:
                self._base_status()

    def go_live(self) -> None:
        if self.preview_ply is None:
            return
        self._show_live(restore_status=True)

    def _nav(self, delta: int) -> None:
        total = len(self.moves_san)
        current = self.preview_ply if self.preview_ply is not None else total
        target = max(0, min(total, current + delta))
        if target == total:
            if self.preview_ply is not None:
                self.go_live()
            return
        self.preview_move(target)

    def copy_pgn(self) -> None:
        try:
            game = chess.pgn.Game.from_board(self.board)
            self.root.clipboard_clear()
            self.root.clipboard_append(str(game))
            self.set_status("Game copied to the clipboard as PGN")
        except Exception:
            self.set_status("Could not copy the game", theme.RED)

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
        existing = self.window_refs.get("review")
        if existing is not None and existing.winfo_exists():
            if self._review_generation == self.generation:
                existing.lift()
                existing.focus_force()
                return
            self.window_refs.pop("review", None)
            try:
                existing.destroy()
            except tk.TclError:
                pass
        opening = self.openings.identify(self.moves_san)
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
            opening_name=opening["name"] if opening else "",
            opening_idea=opening["idea"] if opening else "",
        )
        window.bind("<Destroy>", lambda _e, k="review": self.window_refs.pop(k, None))
        self.window_refs["review"] = window
        self._review_generation = self.generation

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

    def open_bot_picker(self) -> None:
        if self._reuse("bot_picker"):
            return
        window = BotPickerWindow(
            self.root,
            current_bot=self.bot,
            current_side=self.side_var.get(),
            on_select=self._apply_bot_choice,
        )
        window.bind("<Destroy>", lambda _e, k="bot_picker": self.window_refs.pop(k, None))
        self.window_refs["bot_picker"] = window

    def _apply_bot_choice(self, bot: dict, side: str) -> None:
        self.bot = bot
        self.bot_var.set(bot_label(bot))
        self.blurb.config(text=bot["blurb"])
        self.opp_card.name_label.config(text=bot["name"])
        self.opp_card.elo = bot["elo"]
        self.opp_card.sub_label.config(text=self.opp_card._subtitle())
        chosen_side = (
            self.rng.choice(("White", "Black")) if side == "Random" else side
        )
        self.side_var.set(chosen_side)
        self.new_game()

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
        self.piece_set = self.profile.setting(
            "piece_set", DEFAULT_SETTINGS["piece_set"]
        )
        self.coach_enabled = bool(
            self.profile.setting("coach", DEFAULT_SETTINGS["coach"])
        )
        self.sound_enabled = bool(
            self.profile.setting("sound", DEFAULT_SETTINGS["sound"])
        )
        self.sound_volume = self.profile.setting(
            "sound_volume", DEFAULT_SETTINGS["sound_volume"]
        )
        self.show_eval = bool(
            self.profile.setting("show_eval", DEFAULT_SETTINGS["show_eval"])
        )

        view = self.board_view
        view.animate = (
            bool(self.profile.setting("animations", DEFAULT_SETTINGS["animations"]))
            if self._animate_override is None
            else bool(self._animate_override)
        )
        view.animation_speed = self.profile.setting(
            "animation_speed", DEFAULT_SETTINGS["animation_speed"]
        )
        view.show_coords = bool(
            self.profile.setting("show_coords", DEFAULT_SETTINGS["show_coords"])
        )
        view.show_legal = bool(
            self.profile.setting("show_legal", DEFAULT_SETTINGS["show_legal"])
        )
        view.highlight_last = bool(
            self.profile.setting("highlight_last", DEFAULT_SETTINGS["highlight_last"])
        )
        view.auto_queen = bool(
            self.profile.setting("auto_queen", DEFAULT_SETTINGS["auto_queen"])
        )
        view.set_theme(self.board_theme)
        view.set_piece_set(self.piece_set)

        if self.show_eval:
            if not self.evalbar.winfo_ismapped():
                self.evalbar.pack(
                    side="left", padx=(0, 8), before=self.board_view
                )
        else:
            self.evalbar.pack_forget()
        self._refresh_coach_state()
        self._bind_keys()
        self.log("Settings saved.", "info")

    def on_close(self) -> None:
        self._cancel_bot()
        if self._fit_job is not None:
            try:
                self.root.after_cancel(self._fit_job)
            except Exception:
                pass
            self._fit_job = None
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
