"""Visual bot selector dialog (chess.com-style opponent picker)."""

from __future__ import annotations

import tkinter as tk

from app import theme
from app.bots import BOTS
from app.widgets import Avatar, flat_button

TIERS = (
    ("Beginner", 0, 750, theme.GREEN),
    ("Intermediate", 751, 1400, theme.BLUE),
    ("Club & Master", 1401, 2350, theme.ORANGE),
    ("Grandmaster & Engine", 2351, 9999, theme.RED),
)


class BotPickerWindow(tk.Toplevel):
    def __init__(
        self,
        parent,
        current_bot: dict,
        current_side: str = "White",
        on_select=None,
    ):
        super().__init__(parent)
        self.title("Choose opponent")
        self.configure(bg=theme.BG)
        self.geometry("560x660")
        self.minsize(460, 500)
        self.on_select = on_select
        self.selected_bot = current_bot
        self.side_var = tk.StringVar(value=current_side)
        self._rows: dict[str, tuple[tk.Frame, list[tk.Widget]]] = {}
        self._build_ui()
        self._highlight(current_bot["name"])

    def _build_ui(self) -> None:
        header = tk.Frame(self, bg=theme.PANEL, padx=16, pady=12)
        header.pack(fill="x")
        tk.Label(
            header, text="Choose an opponent", bg=theme.PANEL, fg=theme.TEXT,
            font=theme.FONT_TITLE, anchor="w",
        ).pack(fill="x")
        tk.Label(
            header,
            text="Pick a bot from beginner to Stockfish strength, then click Play.",
            bg=theme.PANEL, fg=theme.MUTED, font=theme.FONT_SM, anchor="w",
        ).pack(fill="x", pady=(2, 0))

        wrap = tk.Frame(self, bg=theme.BG)
        wrap.pack(fill="both", expand=True, padx=12, pady=(8, 8))

        canvas = tk.Canvas(wrap, bg=theme.BG, highlightthickness=0, bd=0)
        scroll = tk.Scrollbar(
            wrap, command=canvas.yview, bg=theme.PANEL,
            troughcolor=theme.BG, bd=0, highlightthickness=0, width=10,
        )
        inner = tk.Frame(canvas, bg=theme.BG)
        win_id = canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=scroll.set)
        canvas.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        def on_inner(_e):
            canvas.configure(scrollregion=canvas.bbox("all"))

        def on_canvas(e):
            canvas.itemconfigure(win_id, width=e.width)

        inner.bind("<Configure>", on_inner)
        canvas.bind("<Configure>", on_canvas)
        canvas.bind(
            "<MouseWheel>",
            lambda e: canvas.yview_scroll(-1 if e.delta > 0 else 1, "units"),
        )

        for tier_name, low, high, colour in TIERS:
            group = [b for b in BOTS if low <= int(b["elo"]) <= high]
            if not group:
                continue
            tk.Label(
                inner, text=tier_name.upper(), bg=theme.BG, fg=colour,
                font=theme.FONT_B, anchor="w",
            ).pack(fill="x", padx=4, pady=(10, 4))
            for bot in group:
                self._add_bot_row(inner, bot, colour)

        footer = tk.Frame(self, bg=theme.PANEL, padx=16, pady=12)
        footer.pack(fill="x", side="bottom")

        side_box = tk.Frame(footer, bg=theme.PANEL)
        side_box.pack(side="left")
        tk.Label(
            side_box, text="Play as:", bg=theme.PANEL, fg=theme.MUTED,
            font=theme.FONT_SM,
        ).pack(side="left", padx=(0, 6))
        for text in ("White", "Black", "Random"):
            tk.Radiobutton(
                side_box, text=text, value=text, variable=self.side_var,
                bg=theme.PANEL, fg=theme.TEXT, selectcolor=theme.PANEL_2,
                activebackground=theme.PANEL, activeforeground=theme.TEXT,
                font=theme.FONT_SM, cursor="hand2",
            ).pack(side="left", padx=(0, 6))

        flat_button(footer, "Cancel", self.destroy).pack(side="right", padx=(8, 0))
        flat_button(footer, "Play", self._confirm, accent=True).pack(side="right")

    def _add_bot_row(self, parent, bot: dict, colour: str) -> None:
        row = tk.Frame(
            parent, bg=theme.PANEL, highlightbackground=theme.BORDER,
            highlightthickness=1, cursor="hand2",
        )
        row.pack(fill="x", pady=3)
        avatar = Avatar(row, "\u265f", colour, size=34)
        avatar.pack(side="left", padx=(10, 10), pady=8)

        info = tk.Frame(row, bg=theme.PANEL)
        info.pack(side="left", fill="both", expand=True, pady=6, padx=(0, 10))
        top = tk.Frame(info, bg=theme.PANEL)
        top.pack(fill="x")
        name_lbl = tk.Label(
            top, text=bot["name"], bg=theme.PANEL, fg=theme.TEXT,
            font=theme.FONT_B, anchor="w",
        )
        name_lbl.pack(side="left")
        elo_lbl = tk.Label(
            top, text=f"{bot['elo']}", bg=theme.PANEL_2, fg=colour,
            font=theme.FONT_XS, padx=6, pady=1,
        )
        elo_lbl.pack(side="left", padx=(8, 0))
        blurb_lbl = tk.Label(
            info, text=bot["blurb"], bg=theme.PANEL, fg=theme.MUTED,
            font=theme.FONT_XS, anchor="w", justify="left", wraplength=420,
        )
        blurb_lbl.pack(fill="x", pady=(2, 0))

        bg_widgets = [row, info, top, name_lbl, blurb_lbl]
        self._rows[bot["name"]] = (row, bg_widgets)

        def pick(_e=None, b=bot):
            self.selected_bot = b
            self._highlight(b["name"])

        def pick_and_play(_e=None, b=bot):
            self.selected_bot = b
            self._confirm()

        for widget in (row, avatar, info, top, name_lbl, elo_lbl, blurb_lbl):
            widget.bind("<Button-1>", pick)
            widget.bind("<Double-Button-1>", pick_and_play)

    def _highlight(self, name: str) -> None:
        for bot_name, (row, widgets) in self._rows.items():
            active = bot_name == name
            bg = theme.PANEL_2 if active else theme.PANEL
            border = theme.ACCENT if active else theme.BORDER
            row.configure(highlightbackground=border, highlightthickness=2 if active else 1)
            for w in widgets:
                w.configure(bg=bg)

    def _confirm(self) -> None:
        if self.on_select is not None:
            self.on_select(self.selected_bot, self.side_var.get())
        self.destroy()
