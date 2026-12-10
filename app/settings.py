"""Tabbed settings dialog: General, Board and Sound."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from app import sound, theme
from app.profile import DEFAULT_SETTINGS
from app.ui import flat_button

TABS = ("General", "Board", "Sound")


class SettingsWindow(tk.Toplevel):
    def __init__(self, parent, profile, on_apply=None):
        super().__init__(parent)
        self.title("Settings")
        self.configure(bg=theme.PANEL)
        self.geometry("560x540")
        self.minsize(520, 500)
        self.profile = profile
        self.on_apply = on_apply

        def value(key):
            return profile.setting(key, DEFAULT_SETTINGS[key])

        self.theme_var = tk.StringVar(value=value("board_theme"))
        self.piece_var = tk.StringVar(value=value("piece_set"))
        self.anim_var = tk.BooleanVar(value=bool(value("animations")))
        self.anim_speed_var = tk.StringVar(value=value("animation_speed"))
        self.bot_speed_var = tk.StringVar(value=value("bot_speed"))
        self.coach_var = tk.BooleanVar(value=bool(value("coach")))
        self.sound_var = tk.BooleanVar(value=bool(value("sound")))
        self.volume_var = tk.StringVar(value=value("sound_volume"))
        self.eval_var = tk.BooleanVar(value=bool(value("show_eval")))
        self.coords_var = tk.BooleanVar(value=bool(value("show_coords")))
        self.legal_var = tk.BooleanVar(value=bool(value("show_legal")))
        self.last_var = tk.BooleanVar(value=bool(value("highlight_last")))
        self.queen_var = tk.BooleanVar(value=bool(value("auto_queen")))
        self.ratings_var = tk.BooleanVar(value=bool(value("show_move_ratings")))
        self.keys_var = tk.BooleanVar(value=bool(value("keyboard_shortcuts")))

        self._install_style()
        self._build_ui()

    # ------------------------------------------------------------------ UI
    def _install_style(self) -> None:
        style = ttk.Style()
        style.theme_use("clam")
        for name in ("Settings.TCombobox",):
            style.configure(
                name, fieldbackground=theme.PANEL_2, background=theme.PANEL_2,
                foreground=theme.TEXT, arrowcolor=theme.TEXT,
                bordercolor=theme.BORDER, selectbackground=theme.PANEL_2,
                selectforeground=theme.TEXT,
            )
        self.option_add("*TCombobox*Listbox.background", theme.PANEL_2)
        self.option_add("*TCombobox*Listbox.foreground", theme.TEXT)
        self.option_add("*TCombobox*Listbox.selectBackground", theme.ACCENT)

    def _build_ui(self) -> None:
        tk.Label(
            self, text="Settings", bg=theme.PANEL, fg=theme.TEXT,
            font=theme.FONT_TITLE,
        ).pack(anchor="w", padx=18, pady=(16, 8))

        bar = tk.Frame(self, bg=theme.PANEL)
        bar.pack(fill="x", padx=18)
        self.tab_buttons: dict[str, tk.Label] = {}
        for name in TABS:
            button = tk.Label(
                bar, text=name, bg=theme.PANEL, fg=theme.MUTED,
                font=theme.FONT_B, padx=14, pady=6, cursor="hand2",
            )
            button.pack(side="left", padx=(0, 2))
            button.bind("<Button-1>", lambda _e, n=name: self._show_tab(n))
            self.tab_buttons[name] = button

        self.body = tk.Frame(self, bg=theme.PANEL_2)
        self.body.pack(fill="both", expand=True, padx=18, pady=10)

        self.tab_frames: dict[str, tk.Frame] = {
            "General": self._general_tab(),
            "Board": self._board_tab(),
            "Sound": self._sound_tab(),
        }
        self._show_tab("General")

        buttons = tk.Frame(self, bg=theme.PANEL)
        buttons.pack(fill="x", padx=18, pady=(4, 16))
        flat_button(buttons, "Cancel", self.destroy).pack(side="right")
        flat_button(buttons, "Save", self.save, accent=True).pack(side="right", padx=8)

    def _show_tab(self, name: str) -> None:
        for key, frame in self.tab_frames.items():
            if key == name:
                frame.pack(fill="both", expand=True)
            else:
                frame.pack_forget()
        for key, button in self.tab_buttons.items():
            if key == name:
                button.configure(fg=theme.TEXT, bg=theme.PANEL_2)
            else:
                button.configure(fg=theme.MUTED, bg=theme.PANEL)

    def _check(self, parent, text: str, var, row: int) -> None:
        tk.Checkbutton(
            parent, text=text, variable=var, bg=theme.PANEL_2, fg=theme.TEXT,
            selectcolor=theme.PANEL, activebackground=theme.PANEL_2,
            activeforeground=theme.TEXT, font=theme.FONT, anchor="w",
            padx=4,
        ).grid(row=row, column=0, columnspan=2, sticky="w", pady=3)

    def _combo(self, parent, label: str, var, values, row: int) -> None:
        tk.Label(
            parent, text=label, bg=theme.PANEL_2, fg=theme.MUTED,
            font=theme.FONT_SM, anchor="w",
        ).grid(row=row, column=0, sticky="w", padx=(4, 10), pady=6)
        ttk.Combobox(
            parent, textvariable=var, state="readonly", values=values,
            width=16, style="Settings.TCombobox",
        ).grid(row=row, column=1, sticky="e", pady=6)

    def _general_tab(self) -> tk.Frame:
        frame = tk.Frame(self.body, bg=theme.PANEL_2, padx=12, pady=10)
        frame.columnconfigure(1, weight=1)
        self._combo(
            frame, "Bot speed", self.bot_speed_var,
            ["instant", "fast", "normal", "slow"], 0,
        )
        self._check(frame, "Coach after every move", self.coach_var, 1)
        self._check(frame, "Show evaluation bar", self.eval_var, 2)
        self._check(frame, "Show move ratings in the list", self.ratings_var, 3)
        self._check(frame, "Keyboard shortcuts", self.keys_var, 4)
        tk.Label(
            frame,
            text=(
                "Bot speed controls how long the opponent waits before it "
                "replies. Instant is useful for testing."
            ),
            bg=theme.PANEL_2, fg=theme.MUTED, font=theme.FONT_XS,
            wraplength=470, justify="left", anchor="w",
        ).grid(row=5, column=0, columnspan=2, sticky="w", pady=(10, 0), padx=4)
        return frame

    def _board_tab(self) -> tk.Frame:
        frame = tk.Frame(self.body, bg=theme.PANEL_2, padx=12, pady=10)
        frame.columnconfigure(1, weight=1)
        self._combo(
            frame, "Board theme", self.theme_var, list(theme.BOARD_THEMES), 0
        )
        self._combo(frame, "Piece set", self.piece_var, list(theme.PIECE_SETS), 1)
        self._combo(
            frame, "Animation speed", self.anim_speed_var,
            ["fast", "normal", "slow"], 2,
        )
        self._check(frame, "Animate piece movement", self.anim_var, 3)
        self._check(frame, "Show coordinates", self.coords_var, 4)
        self._check(frame, "Show legal moves", self.legal_var, 5)
        self._check(frame, "Highlight the last move", self.last_var, 6)
        self._check(frame, "Always promote to queen", self.queen_var, 7)
        return frame

    def _sound_tab(self) -> tk.Frame:
        frame = tk.Frame(self.body, bg=theme.PANEL_2, padx=12, pady=10)
        frame.columnconfigure(1, weight=1)
        self._combo(frame, "Volume", self.volume_var, ["quiet", "normal", "loud"], 0)
        self._check(frame, "Move sounds", self.sound_var, 1)
        test = flat_button(
            frame, "Play a test sound",
            lambda: sound.play("move", True, self.volume_var.get()),
            padx=10, pady=4,
        )
        test.grid(row=2, column=0, columnspan=2, sticky="w", padx=4, pady=(10, 0))
        tk.Label(
            frame,
            text=(
                "Sounds are generated locally the first time they are used, "
                "so the app never needs a network connection."
            ),
            bg=theme.PANEL_2, fg=theme.MUTED, font=theme.FONT_XS,
            wraplength=470, justify="left", anchor="w",
        ).grid(row=3, column=0, columnspan=2, sticky="w", pady=(10, 0), padx=4)
        return frame

    # --------------------------------------------------------------- save
    def save(self) -> None:
        values = {
            "board_theme": self.theme_var.get(),
            "piece_set": self.piece_var.get(),
            "animations": bool(self.anim_var.get()),
            "animation_speed": self.anim_speed_var.get(),
            "bot_speed": self.bot_speed_var.get(),
            "coach": bool(self.coach_var.get()),
            "sound": bool(self.sound_var.get()),
            "sound_volume": self.volume_var.get(),
            "show_eval": bool(self.eval_var.get()),
            "show_coords": bool(self.coords_var.get()),
            "show_legal": bool(self.legal_var.get()),
            "highlight_last": bool(self.last_var.get()),
            "auto_queen": bool(self.queen_var.get()),
            "show_move_ratings": bool(self.ratings_var.get()),
            "keyboard_shortcuts": bool(self.keys_var.get()),
        }
        for key, value in values.items():
            self.profile.set_setting(key, value)
        if self.on_apply is not None:
            self.on_apply()
        self.destroy()
