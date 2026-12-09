"""Generate and cache piece images from the system font (no assets to download)."""

from __future__ import annotations

import os
from pathlib import Path

import chess
from PIL import Image, ImageDraw, ImageFont, ImageTk

ROOT = Path(__file__).resolve().parent.parent
PIECE_DIR = ROOT / "assets" / "pieces"

GLYPHS = {
    chess.PAWN: "\u265F",
    chess.KNIGHT: "\u265E",
    chess.BISHOP: "\u265D",
    chess.ROOK: "\u265C",
    chess.QUEEN: "\u265B",
    chess.KING: "\u265A",
}
LETTER = {
    chess.PAWN: "P",
    chess.KNIGHT: "N",
    chess.BISHOP: "B",
    chess.ROOK: "R",
    chess.QUEEN: "Q",
    chess.KING: "K",
}

FONTS = [
    r"C:\Windows\Fonts\seguisym.ttf",
    r"C:\Windows\Fonts\segoeuisl.ttf",
    r"C:\Windows\Fonts\arial.ttf",
]

_cache: dict[int, dict[str, ImageTk.PhotoImage]] = {}


def _font_file() -> str:
    for path in FONTS:
        if os.path.exists(path):
            return path
    raise FileNotFoundError("No usable font found for chess pieces.")


def ensure_generated(size: int = 192) -> None:
    """Render the 12 piece PNGs once, then reuse them."""
    PIECE_DIR.mkdir(parents=True, exist_ok=True)
    if all((PIECE_DIR / f"{c}{n}.png").exists() for c in "wb" for n in "KQRBNP"):
        return
    font = ImageFont.truetype(_font_file(), int(size * 0.74))
    stroke = max(2, size // 30)
    for color, prefix in ((chess.WHITE, "w"), (chess.BLACK, "b")):
        fill = (250, 250, 250) if color == chess.WHITE else (32, 32, 34)
        outline = (26, 26, 30) if color == chess.WHITE else (242, 242, 244)
        for piece_type, glyph in GLYPHS.items():
            img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
            draw = ImageDraw.Draw(img)
            draw.text(
                (size / 2, size / 2),
                glyph,
                font=font,
                fill=fill,
                anchor="mm",
                stroke_width=stroke,
                stroke_fill=outline,
            )
            img.save(PIECE_DIR / f"{prefix}{LETTER[piece_type]}.png")


def load(px: int, master=None) -> dict[str, ImageTk.PhotoImage]:
    """Return {photo_key: PhotoImage} for a board square size of `px`."""
    if px in _cache:
        return _cache[px]
    ensure_generated()
    images: dict[str, ImageTk.PhotoImage] = {}
    for color in "wb":
        for letter in "KQRBNP":
            img = Image.open(PIECE_DIR / f"{color}{letter}.png").convert("RGBA")
            img = img.resize((px, px), Image.LANCZOS)
            images[color + letter] = ImageTk.PhotoImage(img, master=master)
    _cache[px] = images
    return images


def key(piece: chess.Piece) -> str:
    return ("w" if piece.color == chess.WHITE else "b") + LETTER[piece.piece_type]
