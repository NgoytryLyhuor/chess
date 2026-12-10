"""The chess board widget used by every screen.

It supports both ways of moving a piece:

* click a piece, then click its destination;
* press and drag a piece to where you want it (chess.com style).

Moves are animated with a short ease-out tween, captures fade out, castles move
both pieces, and promotion shows a picker on the board itself.

Drawing is split into layers (squares, marks, pieces, dots, arrows, floating
piece) so an animation only has to move one canvas item per frame instead of
redrawing the whole board.
"""

from __future__ import annotations

import math

import tkinter as tk

import chess

from app import pieces, theme
from app.animation import Tween, ease_in_out, lerp
from app.colours import blend, lighten

DRAG_THRESHOLD = 4
PROMOTION_PIECES = (chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT)


class BoardView(tk.Canvas):
    """An interactive chess board.

    Interaction contract
    --------------------
    `on_move(from_square, to_square, promotion)` is called when the player tries
    to move.  Return a truthy value when the move was accepted (the caller is
    then responsible for updating the board and calling `animate_move` or
    `show`); return falsy to have the piece snap back.

    `on_click(square)` is the old single-square callback.  When it is supplied
    without `on_move`, drags are turned into two clicks so older screens keep
    working unchanged.
    """

    def __init__(
        self,
        master,
        size: int = theme.BOARD_PX,
        on_click=None,
        on_move=None,
        theme_name: str = "Green",
        interactive: bool = True,
        show_coords: bool = True,
        animate: bool = True,
        piece_set: str = "Classic",
        human_color: bool | None = None,
        auto_queen: bool = True,
        show_legal: bool = True,
        highlight_last: bool = True,
        animation_speed: str = "normal",
    ):
        super().__init__(
            master, width=size, height=size, bg=theme.BG,
            highlightthickness=0, bd=0,
            cursor="hand2" if interactive else "arrow",
        )
        self.size = size
        self.sq = size // 8
        self.images = pieces.load(self.sq, master=self, style=piece_set)
        self.board = chess.Board()
        self.flipped = False
        self.selected: int | None = None
        self.targets: list[int] = []
        self.last_move: chess.Move | None = None
        self.arrow: tuple[int, int, str] | None = None
        self.marks: dict[int, str] = {}
        self.theme_name = theme_name
        self.piece_set = piece_set
        self.on_click = on_click
        self.on_move = on_move
        self.interactive = interactive
        self.show_coords = show_coords
        self.animate = animate
        self.human_color = human_color
        self.auto_queen = auto_queen
        self.show_legal = show_legal
        self.highlight_last = highlight_last
        self.animation_speed = animation_speed

        self.tween = Tween(self)
        self._drag: dict | None = None
        self._rarrow: dict | None = None
        self._arrows: list[tuple[int, int, str]] = []
        self._hover: int | None = None
        self._animating = False
        self._anim_state: tuple[chess.Board, chess.Move | None, object] | None = None
        self._skip: set[int] = set()
        self._piece_items: dict[int, int] = {}
        self._promo: dict | None = None
        self._pending_start_xy: tuple[float, float] | None = None
        self._fade: list[dict] | None = None

        if interactive:
            self.bind("<Button-1>", self._on_press)
            self.bind("<B1-Motion>", self._on_motion)
            self.bind("<ButtonRelease-1>", self._on_release)
            self.bind("<Button-3>", self._on_right_press)
            self.bind("<B3-Motion>", self._on_right_motion)
            self.bind("<ButtonRelease-3>", self._on_right_release)
            self.bind("<Leave>", self._on_leave)
            self.bind("<Escape>", lambda _e: self.cancel())

    # ----------------------------------------------------------- geometry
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

    def _center(self, square: int) -> tuple[float, float]:
        x, y = self.xy(square)
        return x + self.sq / 2, y + self.sq / 2

    def _base_colour(self, square: int) -> str:
        light = self.colours["light"]
        dark = self.colours["dark"]
        if (chess.square_file(square) + chess.square_rank(square)) % 2 == 0:
            return dark
        return light

    # ------------------------------------------------------------ options
    def set_theme(self, name: str) -> None:
        if name in theme.BOARD_THEMES:
            self.theme_name = name
        self.redraw()

    def set_piece_set(self, name: str) -> None:
        self.piece_set = name if name in theme.PIECE_SETS else "Classic"
        self.images = pieces.load(self.sq, master=self, style=self.piece_set)
        self._fade = None
        self.redraw()

    def set_size(self, px: int) -> None:
        px = max(320, int(px))
        px -= px % 8
        if px == self.size:
            return
        self._flush_animation()
        self.cancel()
        self.size = px
        self.sq = px // 8
        self.configure(width=px, height=px)
        self.images = pieces.load(self.sq, master=self, style=self.piece_set)
        self._fade = None
        self.redraw()

    def set_interactive(self, value: bool) -> None:
        self.interactive = bool(value)
        try:
            self.configure(cursor="hand2" if value else "arrow")
        except tk.TclError:
            pass
        if not value:
            self.cancel()

    def set_orientation(self, white_bottom: bool) -> None:
        self.flipped = not white_bottom
        self.redraw()

    def flip(self) -> None:
        self.flipped = not self.flipped
        self.redraw()

    def set_animation_speed(self, speed: str) -> None:
        self.animation_speed = speed

    def _duration(self) -> int:
        if not self.animate:
            return 0
        return theme.ANIM_SPEEDS.get(self.animation_speed, theme.ANIM_SPEEDS["normal"])

    # ------------------------------------------------------------ display
    def show(self, board: chess.Board, last_move=None) -> None:
        self.tween.cancel()
        self._animating = False
        self._anim_state = None
        self._skip = set()
        self._drag = None
        self._hover = None
        self._close_promotion()
        self.delete("float")
        self.board = board
        self.last_move = last_move
        self.selected = None
        self.targets = []
        self.arrow = None
        self._arrows = []
        self.marks = {}
        self.redraw()

    def redraw(self) -> None:
        for tag in ("square", "mark", "piece", "dot", "arrow"):
            self.delete(tag)
        self._draw_squares()
        self._draw_marks()
        self._draw_pieces(skip=self._skip)
        if self.show_legal:
            self._draw_dots()
        self._draw_arrows()
        self.tag_raise("float")
        self.tag_raise("promo")

    def _draw_squares(self) -> None:
        light = self.colours["light"]
        dark = self.colours["dark"]
        for col in range(8):
            for row in range(8):
                x0, y0 = col * self.sq, row * self.sq
                fill = light if (col + row) % 2 == 0 else dark
                self.create_rectangle(
                    x0, y0, x0 + self.sq, y0 + self.sq,
                    fill=fill, outline="", tags="square",
                )

        if not self.show_coords:
            return
        for col in range(8):
            square = self.square_at(col * self.sq + 1, 7 * self.sq + 1)
            base = self._base_colour(square)
            fg = blend("#000000", base, 0.55) if base == light else blend("#ffffff", base, 0.55)
            self.create_text(
                (col + 1) * self.sq - 4, 8 * self.sq - 3,
                text="abcdefgh"[chess.square_file(square)],
                anchor="se", fill=fg, font=("Segoe UI", max(7, self.sq // 9), "bold"),
                tags="square",
            )
        for row in range(8):
            square = self.square_at(1, row * self.sq + 1)
            base = self._base_colour(square)
            fg = blend("#000000", base, 0.55) if base == light else blend("#ffffff", base, 0.55)
            self.create_text(
                3, row * self.sq + 2,
                text=str(chess.square_rank(square) + 1),
                anchor="nw", fill=fg, font=("Segoe UI", max(7, self.sq // 9), "bold"),
                tags="square",
            )

    def _draw_marks(self) -> None:
        self.delete("mark")
        for square in self.marks:
            if 0 <= square < 64:
                x, y = self.xy(square)
                self.create_rectangle(
                    x, y, x + self.sq, y + self.sq,
                    fill=blend(self._base_colour(square), self.marks[square], 0.45),
                    outline="", tags="mark",
                )
        if self.highlight_last and self.last_move is not None:
            for square in (self.last_move.from_square, self.last_move.to_square):
                x, y = self.xy(square)
                self.create_rectangle(
                    x, y, x + self.sq, y + self.sq,
                    fill=blend(self._base_colour(square), theme.HIGHLIGHT, 0.42),
                    outline="", tags="mark",
                )
        if self.selected is not None:
            x, y = self.xy(self.selected)
            self.create_rectangle(
                x, y, x + self.sq, y + self.sq,
                fill=blend(self._base_colour(self.selected), theme.HIGHLIGHT, 0.58),
                outline="", tags="mark",
            )
        if self._hover is not None and self._drag is not None:
            x, y = self.xy(self._hover)
            self.create_rectangle(
                x + 1, y + 1, x + self.sq - 1, y + self.sq - 1,
                outline=lighten(self._base_colour(self._hover), 0.45),
                width=3, tags="mark",
            )
        if self.board.is_check():
            king = self.board.king(self.board.turn)
            if king is not None:
                x, y = self.xy(king)
                inset = self.sq * 0.05
                self.create_oval(
                    x + inset, y + inset, x + self.sq - inset, y + self.sq - inset,
                    outline="#ff5a5a", width=max(3, int(self.sq * 0.07)), tags="mark",
                )

    def _draw_pieces(self, board: chess.Board | None = None, skip=()) -> None:
        self.delete("piece")
        self._piece_items = {}
        board = board if board is not None else self.board
        for square, piece in board.piece_map().items():
            if square in skip:
                continue
            x, y = self.xy(square)
            item = self.create_image(
                x + self.sq / 2, y + self.sq / 2,
                image=self.images[pieces.key(piece)], tags="piece",
            )
            self._piece_items[square] = item

    def _draw_dots(self) -> None:
        self.delete("dot")
        if not self.targets:
            return
        for square in self.targets:
            x, y = self.xy(square)
            base = self._base_colour(square)
            if self.board.piece_at(square):
                inset = self.sq * 0.055
                self.create_oval(
                    x + inset, y + inset, x + self.sq - inset, y + self.sq - inset,
                    outline=blend(base, "#000000", 0.16),
                    width=max(3, int(self.sq * 0.085)), tags="dot",
                )
            else:
                r = self.sq * 0.115
                cx, cy = x + self.sq / 2, y + self.sq / 2
                self.create_oval(
                    cx - r, cy - r, cx + r, cy + r,
                    fill=blend(base, "#000000", 0.17), outline="", tags="dot",
                )

    def _draw_arrows(self) -> None:
        self.delete("arrow")
        if self.arrow is not None:
            self._arrow(*self.arrow)
        for arrow in self._arrows:
            self._arrow(*arrow, tags="arrow")
        if self._rarrow is not None and self._rarrow["from"] != self._rarrow["to"]:
            self._arrow(
                self._rarrow["from"], self._rarrow["to"], theme.RED, tags="arrow"
            )

    def _arrow(self, frm: int, to: int, colour: str, tags: str = "arrow") -> None:
        x1, y1 = self._center(frm)
        x2, y2 = self._center(to)
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy) or 1
        ux, uy = dx / length, dy / length
        x2 -= ux * self.sq * 0.38
        y2 -= uy * self.sq * 0.38
        width = max(4, int(self.sq * 0.10))
        self.create_line(
            x1, y1, x2, y2, fill=colour, width=width,
            capstyle="round", tags=tags,
        )
        size = self.sq * 0.30
        px, py = -uy, ux
        tip = (x2 + ux * size * 0.8, y2 + uy * size * 0.8)
        self.create_polygon(
            tip[0], tip[1],
            x2 + px * size * 0.5, y2 + py * size * 0.5,
            x2 - px * size * 0.5, y2 - py * size * 0.5,
            fill=colour, outline=colour, tags=tags,
        )

    # -------------------------------------------------------- interaction
    def _movable_colour(self) -> bool:
        return self.human_color if self.human_color is not None else self.board.turn

    def _can_touch(self) -> bool:
        return self.interactive and not self._animating and self._promo is None

    def _legal_targets(self, square: int) -> list[int]:
        return sorted(
            {move.to_square for move in self.board.legal_moves if move.from_square == square}
        )

    def _flush_animation(self) -> None:
        if not self._animating and self._anim_state is None:
            return
        self.tween.cancel()
        state = self._anim_state
        self._anim_state = None
        self._animating = False
        self._skip = set()
        self.delete("float")
        if state is not None:
            after, move, on_done = state
            self.board = after
            self.last_move = move
            self.redraw()
            if on_done is not None:
                on_done()
        else:
            self.redraw()

    def _on_press(self, event) -> None:
        self.focus_set()
        if self._promo is not None:
            self._promotion_click(event)
            return
        if self.interactive and self._animating:
            self._flush_animation()
        if not self._can_touch():
            return
        square = self.square_at(event.x, event.y)
        if square is None:
            return
        piece = self.board.piece_at(square)

        if (
            piece is not None
            and piece.color == self._movable_colour()
            and self.board.turn == piece.color
        ):
            self.selected = square
            self.targets = self._legal_targets(square)
            self._drag = {
                "square": square,
                "x": event.x,
                "y": event.y,
                "active": False,
                "float": None,
                "extra": [],
            }
            self.redraw()
            return

        if self.selected is not None and square in self.targets:
            frm = self.selected
            self._drag = None
            self._commit(frm, square)
            return

        self.selected = None
        self.targets = []
        self._drag = None
        self.redraw()

    def _on_motion(self, event) -> None:
        if self._drag is None or not self.interactive or self._promo is not None:
            return
        drag = self._drag
        if not drag["active"]:
            if abs(event.x - drag["x"]) + abs(event.y - drag["y"]) < DRAG_THRESHOLD:
                return
            self._begin_drag(event.x, event.y)
            drag = self._drag
            if drag is None or not drag["active"]:
                return
        item = drag["float"]
        if item is not None:
            self.coords(item, event.x, event.y)
            self.tag_raise("float")
        for extra_item, ox, oy in drag["extra"]:
            self.coords(extra_item, event.x + ox, event.y + oy)
            self.tag_raise("float")
        hover = self.square_at(event.x, event.y)
        if hover != self._hover:
            self._hover = hover
            self._draw_marks()
            self.tag_raise("float")

    def _begin_drag(self, x: float, y: float) -> None:
        drag = self._drag
        if drag is None:
            return
        square = drag["square"]
        piece = self.board.piece_at(square)
        if piece is None:
            return
        drag["active"] = True
        self.selected = square
        self.targets = self._legal_targets(square)
        self._hover = self.square_at(x, y)
        self._draw_pieces(skip={square})
        try:
            self.configure(cursor="fleur")
        except tk.TclError:
            pass
        item = self.create_image(
            x, y, image=self.images[pieces.key(piece)], tags="float"
        )
        drag["float"] = item
        # For a castle, pick up the rook as well once the king starts moving.
        self._draw_marks()
        self._draw_dots()
        self.tag_raise("float")

    def _on_release(self, event) -> None:
        if self._promo is not None:
            return
        drag = self._drag
        self._drag = None
        if drag is None:
            return
        try:
            self.configure(cursor="hand2" if self.interactive else "arrow")
        except tk.TclError:
            pass
        self._hover = None

        if not drag["active"]:
            # A plain click: keep the selection made on press.
            self._draw_marks()
            return

        target = self.square_at(event.x, event.y)
        if target is not None and target in self.targets:
            self._pending_start_xy = (event.x, event.y)
            frm = drag["square"]
            self._clear_float()
            self.selected = None
            self.targets = []
            if not self._commit(frm, target):
                self._pending_start_xy = None
                self.selected = frm
                self.targets = self._legal_targets(frm)
                self.redraw()
        else:
            self._pending_start_xy = None
            self._snap_back(drag)

    def _on_leave(self, _event) -> None:
        if self._drag is not None and self._drag["active"]:
            self._hover = None
            self._draw_marks()

    def _clear_float(self) -> None:
        self.delete("float")
        self._drag = None

    def _snap_back(self, drag: dict) -> None:
        item = drag["float"]
        target = self._center(drag["square"])
        if item is None:
            self.selected = None
            self.targets = []
            self.redraw()
            return
        start = self.coords(item)
        if len(start) < 2:
            self._clear_float()
            self.redraw()
            return
        start = (start[0], start[1])
        duration = self._duration()
        if duration <= 0:
            self.selected = None
            self.targets = []
            self._clear_float()
            self.redraw()
            return
        self._animating = True
        self._anim_state = None

        def frame(_t, raw):
            t = ease_in_out(raw)
            self.coords(
                item,
                lerp(start[0], target[0], t),
                lerp(start[1], target[1], t),
            )

        def done():
            self._animating = False
            self.selected = None
            self.targets = []
            self._clear_float()
            self.redraw()

        self.tween.run(min(140, duration), frame, done)

    def _commit(self, frm: int, to: int, promotion=None) -> bool:
        options = [
            move for move in self.board.legal_moves
            if move.from_square == frm and move.to_square == to
        ]
        if not options:
            return False
        promo_options = [move for move in options if move.promotion]
        if promo_options and promotion is None and not self.auto_queen:
            self._open_promotion(frm, to)
            return True
        if promo_options:
            promotion = promotion or chess.QUEEN
            move = next(
                (m for m in promo_options if m.promotion == promotion), promo_options[0]
            )
        else:
            move = options[0]

        self._arrows = []
        self.marks = {}
        if self.on_move is not None:
            return bool(self.on_move(frm, to, move.promotion))
        if self.on_click is not None:
            # Legacy screens: emulate the two clicks a drag would have made.
            self.on_click(frm)
            self.on_click(to)
            return True
        return False

    def cancel(self) -> str | None:
        had_active = (
            self._promo is not None
            or self._drag is not None
            or self.selected is not None
        )
        self._flush_animation()
        self._pending_start_xy = None
        if self._promo is not None:
            self._close_promotion()
        if self._drag is not None:
            self._drag = None
            self._clear_float()
        self.selected = None
        self.targets = []
        self._hover = None
        self.redraw()
        return "break" if had_active else None

    def clear_selection(self) -> None:
        """Compatibility helper used by the lesson and puzzle screens."""
        self.selected = None
        self.targets = []
        self._hover = None
        self.redraw()

    # ----------------------------------------------------------- promotion
    def _open_promotion(self, frm: int, to: int) -> None:
        self._drag = None
        self._clear_float()
        self.selected = None
        self.targets = []
        self.redraw()
        colour = self.board.turn
        prefix = "w" if colour == chess.WHITE else "b"
        _, y = self.xy(to)
        x, _ = self.xy(to)
        target_row = int(y // self.sq)
        start_row = 0 if target_row <= 3 else 4
        self._promo = {
            "from": frm,
            "to": to,
            "x": x,
            "start_row": start_row,
            "pieces": list(PROMOTION_PIECES),
        }
        self.create_rectangle(
            x, start_row * self.sq, x + self.sq, (start_row + 4) * self.sq,
            fill=theme.PANEL, outline=theme.BORDER_LIGHT, width=1, tags="promo",
        )
        for index, piece_type in enumerate(PROMOTION_PIECES):
            cy = (start_row + index + 0.5) * self.sq
            letter = pieces.LETTER[piece_type]
            self.create_image(
                x + self.sq / 2, cy,
                image=self.images[prefix + letter], tags="promo",
            )
        self.tag_raise("promo")

    def _promotion_click(self, event) -> None:
        promo = self._promo
        if promo is None:
            return
        if not (promo["x"] <= event.x < promo["x"] + self.sq):
            self._close_promotion()
            self.redraw()
            return
        row = int(event.y // self.sq)
        index = row - promo["start_row"]
        frm, to = promo["from"], promo["to"]
        if not (0 <= index < len(promo["pieces"])):
            self._close_promotion()
            self.redraw()
            return
        piece = promo["pieces"][index]
        self._close_promotion()
        if not self._commit(frm, to, piece):
            self.redraw()

    def _close_promotion(self) -> None:
        if self._promo is not None:
            self._promo = None
            self.delete("promo")

    # ------------------------------------------------------- right button
    def _on_right_press(self, event) -> None:
        if not self._can_touch():
            return
        square = self.square_at(event.x, event.y)
        if square is None:
            return
        self._rarrow = {"from": square, "to": square, "x": event.x, "y": event.y}
        self._draw_arrows()

    def _on_right_motion(self, event) -> None:
        if self._rarrow is None:
            return
        square = self.square_at(event.x, event.y)
        if square is None:
            return
        if square != self._rarrow["to"]:
            self._rarrow["to"] = square
            self._draw_arrows()

    def _on_right_release(self, event) -> None:
        arrow = self._rarrow
        self._rarrow = None
        if arrow is None:
            return
        square = self.square_at(event.x, event.y)
        if square is None:
            square = arrow["from"]
        if square == arrow["from"]:
            if square in self.marks:
                del self.marks[square]
            else:
                self.marks[square] = theme.RED
        else:
            self._arrows.append((arrow["from"], square, theme.RED))
        self.redraw()

    # ------------------------------------------------------------ animation
    def animate_move(
        self,
        before: chess.Board,
        move: chess.Move,
        after: chess.Board,
        on_done=None,
        start_xy: tuple[float, float] | None = None,
    ) -> None:
        self.tween.cancel()
        self._close_promotion()
        self._drag = None
        self._hover = None
        self.selected = None
        self.targets = []
        self.arrow = None
        self.marks = {}
        self._arrows = []

        duration = self._duration()
        if duration <= 0 or self.sq < 16:
            self._animating = False
            self._skip = set()
            self.delete("float")
            self.board = after
            self.last_move = move
            self.redraw()
            if on_done is not None:
                on_done()
            return

        start_xy = start_xy or self._pending_start_xy
        self._pending_start_xy = None
        self._animating = True
        self._anim_state = (after, move, on_done)
        self.board = before
        self.last_move = None

        skip = {move.from_square}
        extra: list[tuple[chess.Move, int, int]] = []
        if before.is_castling(move):
            rank = chess.square_rank(move.from_square)
            kingside = chess.square_file(move.to_square) > chess.square_file(move.from_square)
            rook_from = chess.square(7 if kingside else 0, rank)
            rook_to = chess.square(5 if kingside else 3, rank)
            if before.piece_at(rook_from) is not None:
                skip.add(rook_from)
                extra.append((rook_from, rook_to, rank))
        self._skip = skip
        self.redraw()

        moved_piece = before.piece_at(move.from_square)
        if moved_piece is None:
            self._finish_animation(after, move, on_done)
            return

        start = start_xy or self._center(move.from_square)
        end = self._center(move.to_square)
        item = self.create_image(
            start[0], start[1],
            image=self.images[pieces.key(moved_piece)], tags="float",
        )
        extra_items: list[tuple[int, tuple[float, float], tuple[float, float]]] = []
        for rook_from, rook_to, _rank in extra:
            rook = before.piece_at(rook_from)
            if rook is None:
                continue
            r_start = self._center(rook_from)
            r_end = self._center(rook_to)
            r_item = self.create_image(
                r_start[0], r_start[1],
                image=self.images[pieces.key(rook)], tags="float",
            )
            extra_items.append((r_item, r_start, r_end))

        victim_square = None
        victim_piece = None
        if before.is_en_passant(move):
            victim_square = chess.square(
                chess.square_file(move.to_square), chess.square_rank(move.from_square)
            )
            victim_piece = before.piece_at(victim_square)
        elif before.is_capture(move):
            victim_square = move.to_square
            victim_piece = before.piece_at(victim_square)

        victim_item = self._piece_items.get(victim_square) if victim_square is not None else None
        fade = None
        if victim_item is not None and victim_piece is not None:
            if self._fade is None:
                self._fade = pieces.fade_frames(
                    self.sq, master=self, style=self.piece_set
                )
            fade = self._fade

        promotion_image = None
        if move.promotion:
            promoted = after.piece_at(move.to_square)
            if promoted is not None:
                promotion_image = self.images[pieces.key(promoted)]

        def frame(_eased, raw):
            t = _eased
            self.coords(
                item,
                lerp(start[0], end[0], t),
                lerp(start[1], end[1], t),
            )
            for r_item, r_start, r_end in extra_items:
                self.coords(
                    r_item,
                    lerp(r_start[0], r_end[0], t),
                    lerp(r_start[1], r_end[1], t),
                )
            if fade is not None and victim_item is not None and victim_piece is not None:
                index = min(len(fade) - 1, int(raw * len(fade)))
                self.itemconfig(victim_item, image=fade[index][pieces.key(victim_piece)])
            if promotion_image is not None and raw > 0.7:
                self.itemconfig(item, image=promotion_image)
            self.tag_raise("float")

        def done():
            self._finish_animation(after, move, on_done)

        self.tween.run(duration, frame, done)

    def _finish_animation(self, after, move, on_done) -> None:
        self._animating = False
        self._anim_state = None
        self._skip = set()
        self.delete("float")
        self.board = after
        self.last_move = move
        self.redraw()
        if on_done is not None:
            on_done()

    # ------------------------------------------------------------- helpers
    def piece_count(self) -> int:
        return len(self.board.piece_map())
