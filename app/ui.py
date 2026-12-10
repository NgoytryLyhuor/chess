"""Reusable Tk widgets: the chess board canvas and small helpers.

Keeping these here lets every screen (play, review, lessons, puzzles) use the
same board without importing the main window.
"""

from __future__ import annotations

import math

import tkinter as tk

import chess

from app import pieces, theme


def blend(colour_a: str, colour_b: str, t: float) -> str:
    """Mix two #rrggbb colours. t=0 -> a, t=1 -> b."""
    a = tuple(int(colour_a[i : i + 2], 16) for i in (1, 3, 5))
    b = tuple(int(colour_b[i : i + 2], 16) for i in (1, 3, 5))
    mix = tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))
    return "#%02x%02x%02x" % mix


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


class BoardView(tk.Canvas):
    """A clickable chess board.

    `on_click` receives a square index.  Screens that only replay a game can
    pass a theme and leave the callback empty.
    """

    def __init__(
        self,
        master,
        size: int = theme.BOARD_PX,
        on_click=None,
        theme_name: str = "Green",
        interactive: bool = True,
        show_coords: bool = True,
    ):
        super().__init__(
            master, width=size, height=size, bg=theme.BG,
            highlightthickness=0, bd=0,
            cursor="hand2" if interactive else "arrow",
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
        self.theme_name = theme_name
        self.active_theme = theme_name
        self.on_click = on_click
        self.interactive = interactive
        self.show_coords = show_coords
        if interactive:
            self.bind("<Button-1>", self._clicked)

    # ---- coordinates -------------------------------------------------
    @property
    def colours(self) -> dict:
        return theme.BOARD_THEMES.get(self.theme_name, theme.BOARD_THEMES["Green"])

    def set_theme(self, name: str) -> None:
        if name in theme.BOARD_THEMES:
            self.theme_name = name
        self.redraw()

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
                    fill = blend(theme.HIGHLIGHT, base, 0.45)
                if square == self.selected:
                    fill = blend(theme.HIGHLIGHT, base, 0.7)
                self.create_rectangle(
                    col * self.sq, row * self.sq,
                    (col + 1) * self.sq, (row + 1) * self.sq,
                    fill=fill, outline="",
                )

        if self.show_coords:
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
        self.selected = None
        self.targets = []
        self.arrow = None
        self.redraw()

    def clear_selection(self) -> None:
        self.selected = None
        self.targets = []
        self.redraw()
