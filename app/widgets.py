"""Reusable widgets for the chess.com-like interface."""

from __future__ import annotations

import tkinter as tk

import chess

from app import pieces, theme

CAPTURE_ORDER = (1, 2, 3, 4, 5)  # pawns first, then pieces


def flat_button(parent, text, command, accent: bool = False, **kwargs):
    options = dict(
        text=text, command=command, font=theme.FONT_B, relief="flat", bd=0,
        padx=12, pady=6, cursor="hand2", highlightthickness=0,
        bg=theme.ACCENT if accent else theme.PANEL_2,
        fg="#ffffff" if accent else theme.TEXT,
        activebackground=theme.ACCENT_DARK if accent else theme.BORDER,
        activeforeground="#ffffff" if accent else theme.TEXT,
    )
    options.update(kwargs)
    button = tk.Button(parent, **options)

    def on_enter(_event):
        if str(button.cget("state")) == "disabled":
            return
        button.configure(
            bg=theme.ACCENT_HOVER if accent else theme.BORDER_LIGHT
        )

    def on_leave(_event):
        button.configure(
            bg=theme.ACCENT if accent else theme.PANEL_2
        )

    button.bind("<Enter>", on_enter)
    button.bind("<Leave>", on_leave)
    return button


def card(master, **kwargs) -> tk.Frame:
    options = dict(
        bg=theme.PANEL, highlightbackground=theme.BORDER,
        highlightthickness=1, bd=0,
    )
    options.update(kwargs)
    return tk.Frame(master, **options)


class Avatar(tk.Label):
    """Round, locally generated avatar."""

    def __init__(self, master, glyph: str, colour: str = theme.ACCENT, size: int = 42):
        self._image = pieces.avatar(size, colour, glyph, master=master)
        super().__init__(master, image=self._image, bg=theme.PANEL, bd=0)


class PlayerCard(tk.Frame):
    """Name, rating, captured material and a thinking indicator."""

    def __init__(
        self,
        master,
        name: str,
        elo: int | None = None,
        glyph: str = "\u265f",
        colour: str = theme.ACCENT,
        you: bool = False,
        on_click=None,
        hint: str = "",
    ):
        super().__init__(master, bg=theme.PANEL)
        self.you = you
        self.name = name
        self.elo = elo
        self.side: bool | None = None
        self.on_click = on_click
        self.hint = hint

        self.avatar = Avatar(self, glyph, colour, size=36)
        self.avatar.pack(side="left", padx=(10, 8), pady=6)

        text = tk.Frame(self, bg=theme.PANEL)
        text.pack(side="left", fill="both", expand=True, pady=5)
        name_row = tk.Frame(text, bg=theme.PANEL)
        name_row.pack(fill="x")
        self.name_label = tk.Label(
            name_row, text=name, bg=theme.PANEL, fg=theme.TEXT,
            font=theme.FONT_B, anchor="w",
        )
        self.name_label.pack(side="left")
        self.hint_label = None
        if hint:
            self.hint_label = tk.Label(
                name_row, text=hint, bg=theme.PANEL_2, fg=theme.ACCENT,
                font=theme.FONT_XS, padx=6, pady=1,
            )
            self.hint_label.pack(side="left", padx=(8, 0))
        self.sub_label = tk.Label(
            text, text=self._subtitle(), bg=theme.PANEL, fg=theme.MUTED,
            font=theme.FONT_XS, anchor="w",
        )
        self.sub_label.pack(fill="x")

        self.captured = tk.Canvas(
            text, height=22, bg=theme.PANEL, highlightthickness=0, bd=0,
        )
        self.captured.pack(fill="x", pady=(1, 0))
        self._captured_images = pieces.load(18, master=self)

        right = tk.Frame(self, bg=theme.PANEL)
        right.pack(side="right", padx=(6, 12))
        self.clock = tk.Label(
            right, text="", bg=theme.PANEL, fg=theme.TEXT,
            font=("Segoe UI Semibold", 13),
        )
        self.clock.pack(anchor="e")
        self.thinking = tk.Label(
            right, text="", bg=theme.PANEL, fg=theme.ACCENT, font=theme.FONT_XS,
        )
        self.thinking.pack(anchor="e")
        self._dots_job = None
        self._dots_step = 0
        if on_click is not None:
            self._bind_click(self)

    def _bind_click(self, widget) -> None:
        try:
            widget.configure(cursor="hand2")
        except tk.TclError:
            pass
        widget.bind("<Button-1>", lambda _e: self.on_click())
        for child in widget.winfo_children():
            self._bind_click(child)

    def _subtitle(self) -> str:
        if self.you:
            return f"You  \u00b7  {self.elo}" if self.elo else "You"
        return f"{self.elo}" if self.elo else ""

    def set_thinking(self, thinking: bool) -> None:
        if self._dots_job is not None:
            try:
                self.after_cancel(self._dots_job)
            except Exception:
                pass
            self._dots_job = None
        if not thinking:
            self.thinking.config(text="")
            return
        self._dots_step = 0

        def tick():
            self._dots_step = (self._dots_step + 1) % 4
            self.thinking.config(text="thinking" + "." * self._dots_step)
            self._dots_job = self.after(420, tick)

        tick()

    def update_board(self, board: chess.Board, side: bool) -> None:
        """Show the pieces this player has captured, plus the material lead."""
        self.side = side
        opponent = not side
        current_opp = {}
        current_own = {}
        for piece in board.piece_map().values():
            target = current_opp if piece.color == opponent else current_own
            target[piece.piece_type] = target.get(piece.piece_type, 0) + 1

        captured: list[int] = []
        for piece_type in CAPTURE_ORDER:
            missing = theme.START_COUNTS[piece_type] - current_opp.get(piece_type, 0)
            captured.extend([piece_type] * max(0, missing))

        own_lost = 0
        opp_lost = 0
        for piece_type, total in theme.START_COUNTS.items():
            own_lost += theme.PIECE_VALUES[piece_type] * max(
                0, total - current_own.get(piece_type, 0)
            )
            opp_lost += theme.PIECE_VALUES[piece_type] * max(
                0, total - current_opp.get(piece_type, 0)
            )
        diff = opp_lost - own_lost

        self.captured.delete("all")
        prefix = "w" if opponent == chess.WHITE else "b"
        x = 2
        for piece_type in captured:
            letter = pieces.LETTER[piece_type]
            self.captured.create_image(
                x, 11, image=self._captured_images[prefix + letter], anchor="w"
            )
            x += 15
        text = f"+{diff}" if diff > 0 else ""
        if text:
            self.captured.create_text(
                x + 3, 11, text=text, anchor="w", fill=theme.MUTED,
                font=theme.FONT_XS,
            )
        self.sub_label.config(text=self._subtitle())


class MoveList(tk.Frame):
    """Clickable list of SAN moves with navigation buttons."""

    def __init__(self, master, on_select=None, on_live=None):
        super().__init__(master, bg=theme.PANEL)
        self.on_select = on_select
        self.on_live = on_live
        self._token_tags: list[str] = []
        self.sans: list[str] = []

        wrap = tk.Frame(self, bg=theme.PANEL)
        wrap.pack(fill="both", expand=True)
        self.text = tk.Text(
            wrap, bg=theme.PANEL, fg=theme.TEXT, font=theme.FONT_MONO,
            relief="flat", wrap="none", padx=8, pady=6, state="disabled",
            cursor="arrow", highlightthickness=0, bd=0,
        )
        scroll = tk.Scrollbar(
            wrap, command=self.text.yview, bg=theme.PANEL_2, troughcolor=theme.PANEL,
            bd=0, highlightthickness=0, width=10,
        )
        self.text.configure(yscrollcommand=scroll.set)
        self.text.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        self.text.tag_configure("head", foreground=theme.MUTED, font=theme.FONT_XS)
        self.text.tag_configure("num", foreground=theme.MUTED, font=theme.FONT_MONO)
        self.text.tag_configure(
            "cur", background=theme.ACCENT_DARK, foreground="#ffffff"
        )

        nav = tk.Frame(self, bg=theme.PANEL)
        nav.pack(fill="x", padx=8, pady=(2, 8))
        self._buttons = []
        for glyph, tip, delta in (
            ("\u23ee", "First move", "first"),
            ("\u25c0", "Previous move", -1),
            ("\u25b6", "Next move", 1),
            ("\u23ed", "Latest move", "last"),
        ):
            button = flat_button(
                nav, glyph, lambda d=delta: self._nav(d),
                padx=8, pady=2, font=("Segoe UI", 10),
            )
            button.pack(side="left", padx=1)
            self._buttons.append(button)
        self.live_btn = flat_button(
            nav, "Live", self._live, padx=8, pady=2, accent=True,
            font=theme.FONT_XS,
        )
        self.live_btn.pack(side="right")

    # ------------------------------------------------------------------
    def _nav(self, delta) -> None:
        if self.on_select is None:
            return
        if delta == "first":
            self.on_select(0)
        elif delta == "last":
            self.on_select(len(self.sans))
        else:
            current = getattr(self, "current", 0)
            self.on_select(max(0, min(len(self.sans), current + delta)))

    def _live(self) -> None:
        if self.on_live is not None:
            self.on_live()

    def set_moves(self, sans: list[str], current: int | None = None,
                  ratings: dict[int, tuple[str, str]] | None = None) -> None:
        self.sans = list(sans)
        if current is None:
            current = len(self.sans)
        self.current = current
        self.text.config(state="normal")
        self.text.delete("1.0", "end")
        for tag in self._token_tags:
            try:
                self.text.tag_delete(tag)
            except tk.TclError:
                pass
        self._token_tags.clear()

        index = 0
        for number in range(1, (len(self.sans) + 1) // 2 + 1):
            self.text.insert("end", f"{number:>3}. ", "num")
            for color in (chess.WHITE, chess.BLACK):
                if index >= len(self.sans):
                    break
                san = self.sans[index]
                ply = index + 1
                label, icon = "", ""
                if ratings and ply in ratings:
                    label, icon = ratings[ply]
                tag = f"ply{ply}"
                self._token_tags.append(tag)
                start = self.text.index("end-1c")
                text = f"{san:<7}"
                if icon:
                    text += f" {icon}"
                self.text.insert("end", text + " ")
                end = self.text.index("end-1c")
                self.text.tag_add(tag, start, end)
                self.text.tag_configure(
                    tag, foreground=theme.CLASS_COLORS.get(label, theme.TEXT)
                )
                self.text.tag_bind(
                    tag, "<Button-1>", lambda _e, p=ply: self._selected(p)
                )
                self.text.tag_bind(
                    tag, "<Enter>", lambda _e: self.text.configure(cursor="hand2")
                )
                self.text.tag_bind(
                    tag, "<Leave>", lambda _e: self.text.configure(cursor="arrow")
                )
                index += 1
            self.text.insert("end", "\n")

        if 0 < current <= len(self.sans):
            tag = f"ply{current}"
            try:
                ranges = self.text.tag_ranges(tag)
                if ranges:
                    self.text.tag_add("cur", ranges[0], ranges[1])
            except tk.TclError:
                pass
        elif self.sans:
            tag = f"ply{len(self.sans)}"
            try:
                ranges = self.text.tag_ranges(tag)
                if ranges:
                    self.text.tag_add("cur", ranges[0], ranges[1])
            except tk.TclError:
                pass
        self.text.config(state="disabled")
        self.text.see("end" if current >= len(self.sans) else "1.0")

    def _selected(self, ply: int) -> None:
        if self.on_select is not None:
            self.on_select(ply)


class EvalBar(tk.Canvas):
    """Thin vertical advantage bar with smooth changes."""

    def __init__(self, master, width: int = 18, height: int = 420):
        super().__init__(
            master, width=width, height=height, bg=theme.PANEL_2,
            highlightthickness=0, bd=0,
        )
        self.bar_width = width
        self.percent = 50.0
        self.text = "0.0"
        self._target = 50.0
        self._job = None
        self.bind("<Configure>", lambda _e: self._draw())
        self._draw()

    def set_value(self, percent: float, text: str, animate: bool = True) -> None:
        self._target = max(0.0, min(100.0, percent))
        self.text = text
        if self._job is not None:
            try:
                self.after_cancel(self._job)
            except Exception:
                pass
            self._job = None
        if not animate:
            self.percent = self._target
            self._draw()
            return
        self._step()

    def _step(self) -> None:
        delta = self._target - self.percent
        if abs(delta) < 0.4:
            self.percent = self._target
            self._job = None
            self._draw()
            return
        self.percent += delta * 0.28
        self._draw()
        self._job = self.after(24, self._step)

    def _draw(self) -> None:
        self.delete("all")
        height = self.winfo_height() or int(self.cget("height"))
        width = self.bar_width
        white_height = height * self.percent / 100.0
        self.create_rectangle(
            0, 0, width, height - white_height, fill="#403d39", outline=""
        )
        self.create_rectangle(
            0, height - white_height, width, height, fill="#f4f2ee", outline=""
        )
        self.create_text(
            width / 2, height - 10, text=self.text, fill="#262421",
            font=("Segoe UI Semibold", 8), angle=90,
        )


class IconRail(tk.Frame):
    """Left navigation rail with icon buttons."""

    def __init__(self, master, items):
        super().__init__(master, bg=theme.PANEL_3, width=theme.RAIL_W)
        self.pack_propagate(False)
        self.items: dict[str, dict] = {}
        for key, glyph, label, command in items:
            holder = tk.Frame(self, bg=theme.PANEL_3, cursor="hand2")
            holder.pack(fill="x", pady=(6, 0))
            icon = tk.Label(
                holder, text=glyph, bg=theme.PANEL_3, fg=theme.MUTED,
                font=theme.FONT_ICON,
            )
            icon.pack()
            caption = tk.Label(
                holder, text=label, bg=theme.PANEL_3, fg=theme.MUTED,
                font=theme.FONT_XS,
            )
            caption.pack(pady=(0, 2))
            for widget in (holder, icon, caption):
                widget.bind("<Button-1>", lambda _e, c=command: c())
                widget.bind(
                    "<Enter>",
                    lambda _e, h=holder, i=icon, c=caption: self._hover(h, i, c, True),
                )
                widget.bind(
                    "<Leave>",
                    lambda _e, h=holder, i=icon, c=caption: self._hover(h, i, c, False),
                )
            self.items[key] = {"holder": holder, "icon": icon, "caption": caption}

    def _hover(self, holder, icon, caption, on: bool) -> None:
        bg = theme.PANEL_2 if on else theme.PANEL_3
        fg = theme.TEXT if on else theme.MUTED
        for widget in (holder, icon, caption):
            widget.configure(bg=bg)
        icon.configure(fg=fg)


class EvalGraph(tk.Canvas):
    """Win-chance line chart used by the game review."""

    def __init__(self, master, on_select=None, height: int = 120):
        super().__init__(
            master, height=height, bg=theme.PANEL_2,
            highlightthickness=0, bd=0, cursor="hand2" if on_select else "arrow",
        )
        self.values: list[float | None] = []
        self.selected: int | None = None
        self.on_select = on_select
        self.bind("<Configure>", lambda _e: self._draw())
        self.bind("<Button-1>", self._click)

    def set_values(
        self, values: list[float | None], selected: int | None = None
    ) -> None:
        self.values = list(values)
        self.selected = selected
        self._draw()

    def set_selected(self, ply: int | None) -> None:
        self.selected = ply
        self._draw()

    def _geom(self) -> tuple[int, int, int]:
        width = max(1, self.winfo_width())
        height = max(1, self.winfo_height())
        return width, height, 12

    def _x(self, index: int, width: int, pad: int) -> float:
        count = max(1, len(self.values) - 1)
        return pad + (width - 2 * pad) * index / count

    def _y(self, value: float, height: int, pad: int) -> float:
        return pad + (height - 2 * pad) * (1 - max(0.0, min(100.0, value)) / 100.0)

    def _draw(self) -> None:
        self.delete("all")
        width, height, pad = self._geom()
        if width < 20 or height < 20:
            return
        mid = self._y(50, height, pad)
        self.create_line(
            pad, mid, width - pad, mid, fill=theme.BORDER, dash=(2, 4)
        )
        if not any(value is not None for value in self.values):
            self.create_text(
                width / 2, height / 2, text="No evaluation data yet",
                fill=theme.MUTED, font=theme.FONT_XS,
            )
            return
        runs: list[list[tuple[int, tuple[float, float]]]] = []
        current: list[tuple[int, tuple[float, float]]] = []
        for index, value in enumerate(self.values):
            if value is None:
                if current:
                    runs.append(current)
                    current = []
                continue
            current.append((index, (self._x(index, width, pad), self._y(value, height, pad))))
        if current:
            runs.append(current)

        selected_point = None
        for run in runs:
            points = [point for _, point in run]
            if len(points) >= 2:
                area = points + [(points[-1][0], mid), (points[0][0], mid)]
                self.create_polygon(
                    [coord for point in area for coord in point],
                    fill=theme.ACCENT_DARK, stipple="gray50", outline="",
                )
                self.create_line(
                    [coord for point in points for coord in point],
                    fill=theme.ACCENT, width=2, smooth=False,
                )
            for index, (x, y) in run:
                self.create_oval(
                    x - 2, y - 2, x + 2, y + 2,
                    fill=theme.ACCENT, outline="",
                )
                if index == self.selected:
                    selected_point = (x, y)

        if self.selected is not None and selected_point is not None:
            x = self._x(self.selected, width, pad)
            self.create_line(
                x, pad, x, height - pad, fill=theme.TEXT, width=1
            )
            self.create_oval(
                x - 4, selected_point[1] - 4,
                x + 4, selected_point[1] + 4,
                fill=theme.TEXT, outline="",
            )

    def _click(self, event) -> None:
        if self.on_select is None or not self.values:
            return
        width, _height, pad = self._geom()
        count = len(self.values) - 1
        if count <= 0:
            index = 0
        else:
            ratio = (event.x - pad) / max(1, width - 2 * pad)
            index = round(max(0.0, min(1.0, ratio)) * count)
        self.on_select(index)


class RatingGraph(tk.Canvas):
    """Simple rating-history line chart for the stats window."""

    def __init__(self, master, height: int = 150):
        super().__init__(
            master, height=height, bg=theme.PANEL_2,
            highlightthickness=0, bd=0,
        )
        self.values: list[int] = []
        self.bind("<Configure>", lambda _e: self._draw())

    def set_values(self, values: list[int]) -> None:
        self.values = [int(value) for value in values]
        self._draw()

    def _draw(self) -> None:
        self.delete("all")
        width = max(1, self.winfo_width())
        height = max(1, self.winfo_height())
        pad = 18
        if width < 40 or height < 40:
            return
        if len(self.values) < 2:
            self.create_text(
                width / 2, height / 2,
                text="Play a few games to see your rating graph",
                fill=theme.MUTED, font=theme.FONT_XS,
            )
            return
        low = min(self.values)
        high = max(self.values)
        span = max(1, high - low)
        count = len(self.values) - 1
        points = []
        for index, value in enumerate(self.values):
            x = pad + (width - 2 * pad) * index / count
            y = pad + (height - 2 * pad) * (1 - (value - low) / span)
            points.append((x, y))
        self.create_line(
            [coord for point in points for coord in point],
            fill=theme.ACCENT, width=2,
        )
        for x, y in points:
            self.create_oval(
                x - 2, y - 2, x + 2, y + 2, fill=theme.ACCENT, outline=""
            )
        self.create_text(
            pad, height - 4, text=str(low), anchor="sw",
            fill=theme.MUTED, font=theme.FONT_XS,
        )
        self.create_text(
            width - pad, height - 4, text=str(high), anchor="se",
            fill=theme.MUTED, font=theme.FONT_XS,
        )
        self.create_text(
            width - pad, 4, text=f"latest {self.values[-1]}", anchor="ne",
            fill=theme.TEXT, font=theme.FONT_XS,
        )
