"""Small settings dialog: board theme, coach and sound."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from app import theme
from app.profile import DEFAULT_SETTINGS
from app.ui import flat_button


class SettingsWindow(tk.Toplevel):
    def __init__(self, parent, profile, on_apply=None):
        super().__init__(parent)
        self.title("Settings")
        self.configure(bg=theme.PANEL)
        self.geometry("380x320")
        self.resizable(False, False)
        self.profile = profile
        self.on_apply = on_apply
        self.theme_var = tk.StringVar(
            value=profile.setting("board_theme", DEFAULT_SETTINGS["board_theme"])
        )
        self.coach_var = tk.BooleanVar(
            value=bool(profile.setting("coach", DEFAULT_SETTINGS["coach"]))
        )
        self.sound_var = tk.BooleanVar(
            value=bool(profile.setting("sound", DEFAULT_SETTINGS["sound"]))
        )
        self.eval_var = tk.BooleanVar(
            value=bool(profile.setting("show_eval", DEFAULT_SETTINGS["show_eval"]))
        )
        self._build_ui()

    def _build_ui(self) -> None:
        tk.Label(
            self, text="Settings", bg=theme.PANEL, fg=theme.TEXT, font=theme.FONT_TITLE
        ).pack(anchor="w", padx=18, pady=(16, 10))

        row = tk.Frame(self, bg=theme.PANEL)
        row.pack(fill="x", padx=18, pady=4)
        tk.Label(row, text="Board theme", bg=theme.PANEL, fg=theme.TEXT,
                 font=theme.FONT).pack(side="left")
        box = ttk.Combobox(
            row, textvariable=self.theme_var, state="readonly",
            values=list(theme.BOARD_THEMES), width=12,
        )
        box.pack(side="right")

        for text, var in (
            ("Coach after every move", self.coach_var),
            ("Move sounds", self.sound_var),
            ("Show evaluation bar", self.eval_var),
        ):
            tk.Checkbutton(
                self, text=text, variable=var, bg=theme.PANEL, fg=theme.TEXT,
                selectcolor=theme.PANEL_2, activebackground=theme.PANEL,
                activeforeground=theme.TEXT, font=theme.FONT, anchor="w",
            ).pack(fill="x", padx=14, pady=4)

        buttons = tk.Frame(self, bg=theme.PANEL)
        buttons.pack(fill="x", padx=18, pady=(16, 14))
        flat_button(buttons, "Cancel", self.destroy).pack(side="right")
        flat_button(buttons, "Save", self.save, accent=True).pack(side="right", padx=8)

    def save(self) -> None:
        self.profile.set_setting("board_theme", self.theme_var.get())
        self.profile.set_setting("coach", bool(self.coach_var.get()))
        self.profile.set_setting("sound", bool(self.sound_var.get()))
        self.profile.set_setting("show_eval", bool(self.eval_var.get()))
        if self.on_apply is not None:
            self.on_apply()
        self.destroy()
