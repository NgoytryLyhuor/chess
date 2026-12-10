"""Board overlays: the game-over result card."""

from __future__ import annotations

import tkinter as tk

from app import theme
from app.widgets import flat_button


class ResultCard(tk.Frame):
    """Small panel shown over the board when a game ends."""

    def __init__(self, master, on_rematch, on_review, on_close):
        super().__init__(
            master, bg=theme.PANEL, highlightbackground=theme.BORDER_LIGHT,
            highlightthickness=1, bd=0,
        )
        inner = tk.Frame(self, bg=theme.PANEL)
        inner.pack(padx=26, pady=20)

        self.glyph = tk.Label(
            inner, text="\u265a", bg=theme.PANEL, fg=theme.ACCENT,
            font=("Segoe UI Symbol", 34),
        )
        self.glyph.pack()
        self.title_label = tk.Label(
            inner, text="", bg=theme.PANEL, fg=theme.TEXT,
            font=theme.FONT_TITLE,
        )
        self.title_label.pack(pady=(4, 0))
        self.subtitle_label = tk.Label(
            inner, text="", bg=theme.PANEL, fg=theme.MUTED,
            font=theme.FONT_SM,
        )
        self.subtitle_label.pack(pady=(2, 0))
        self.detail_label = tk.Label(
            inner, text="", bg=theme.PANEL, fg=theme.GREEN,
            font=theme.FONT_B,
        )
        self.detail_label.pack(pady=(6, 0))

        buttons = tk.Frame(inner, bg=theme.PANEL)
        buttons.pack(pady=(16, 0))
        flat_button(buttons, "Rematch", on_rematch, accent=True).pack(side="left")
        flat_button(buttons, "Review", on_review, padx=10).pack(side="left", padx=6)
        flat_button(buttons, "Close", on_close, padx=10).pack(side="left")

    def show(self, title: str, subtitle: str = "", detail: str = "",
             good: bool = True) -> None:
        self.title_label.config(text=title)
        self.subtitle_label.config(text=subtitle)
        self.detail_label.config(
            text=detail, fg=theme.GREEN if good else theme.RED
        )
        self.place(relx=0.5, rely=0.5, anchor="center")
        self.lift()

    def hide(self) -> None:
        self.place_forget()
