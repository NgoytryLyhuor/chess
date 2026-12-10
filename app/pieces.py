"""Generate and cache piece images from the system font (no assets to download).

Pieces are rendered once at 3x the requested size, with a soft drop shadow,
then downscaled. Two procedural looks are available: `Classic` and `Neo`.
Nothing is read from disk, so the app stays fully offline.
"""

from __future__ import annotations

import os

import chess
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageTk

from app.paths import ASSETS_DIR

PIECE_DIR = ASSETS_DIR / "pieces"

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
    # macOS / Linux fallbacks (the chess glyphs are in these fonts)
    "/System/Library/Fonts/Apple Symbols.ttf",
    "/Library/Fonts/Arial Unicode.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/TTF/DejaVuSans.ttf",
]

STYLES = {
    "Classic": {
        "font_frac": 0.760,
        "stroke": 0.018,
        "shadow": 0.12,
        "shadow_offset": 0.016,
        "fill_white": (250, 249, 246),
        "fill_black": (42, 41, 44),
        "outline_white": (24, 23, 26),
        "outline_black": (238, 236, 232),
    },
    "Neo": {
        "font_frac": 0.790,
        "stroke": 0.030,
        "shadow": 0.20,
        "shadow_offset": 0.022,
        "fill_white": (255, 255, 253),
        "fill_black": (28, 28, 31),
        "outline_white": (18, 17, 20),
        "outline_black": (247, 245, 240),
    },
}

# keys: (style, square_px) -> PIL pieces / Tk photos / fade frames
_PIL_CACHE: dict[tuple[str, int], dict[str, Image.Image]] = {}
_PHOTO_CACHE: dict[tuple[str, int], dict[str, ImageTk.PhotoImage]] = {}
_FADE_CACHE: dict[tuple[str, int], list[dict[str, ImageTk.PhotoImage]]] = {}

FADE_ALPHAS = (255, 190, 120, 60, 0)


def _font_file() -> str:
    for path in FONTS:
        if os.path.exists(path):
            return path
    raise FileNotFoundError("No usable font found for chess pieces.")


def _render(style: str, color: bool, piece_type: int, px: int) -> Image.Image:
    cfg = STYLES.get(style, STYLES["Classic"])
    render = max(72, px * 3)
    font = ImageFont.truetype(_font_file(), max(8, int(render * cfg["font_frac"])))
    glyph = GLYPHS[piece_type]
    stroke = max(2, int(render * cfg["stroke"]))

    fill = cfg["fill_white"] if color == chess.WHITE else cfg["fill_black"]
    outline = cfg["outline_white"] if color == chess.WHITE else cfg["outline_black"]

    art = Image.new("RGBA", (render, render), (0, 0, 0, 0))
    draw = ImageDraw.Draw(art)
    draw.text(
        (render / 2, render / 2),
        glyph,
        font=font,
        fill=fill + (255,),
        anchor="mm",
        stroke_width=stroke,
        stroke_fill=outline + (255,),
    )

    shadow_alpha = int(255 * cfg["shadow"])
    if shadow_alpha:
        shadow = Image.new("RGBA", (render, render), (0, 0, 0, 0))
        sdraw = ImageDraw.Draw(shadow)
        offset = int(render * cfg["shadow_offset"])
        sdraw.text(
            (render / 2, render / 2 + offset),
            glyph,
            font=font,
            fill=(0, 0, 0, shadow_alpha),
            anchor="mm",
            stroke_width=stroke,
            stroke_fill=(0, 0, 0, shadow_alpha),
        )
        shadow = shadow.filter(ImageFilter.GaussianBlur(max(1, render // 70)))
        art = Image.alpha_composite(shadow, art)

    return art.resize((px, px), Image.LANCZOS)


def _pieces_for(style: str, px: int) -> dict[str, Image.Image]:
    key = (style, px)
    cached = _PIL_CACHE.get(key)
    if cached is not None:
        return cached
    made: dict[str, Image.Image] = {}
    for color, prefix in ((chess.WHITE, "w"), (chess.BLACK, "b")):
        for piece_type, letter in LETTER.items():
            made[prefix + letter] = _render(style, color, piece_type, px)
    _PIL_CACHE[key] = made
    return made


def load(px: int, master=None, style: str = "Classic") -> dict[str, ImageTk.PhotoImage]:
    """Return {photo_key: PhotoImage} for a board square size of `px`."""
    key = (style, px)
    cached = _PHOTO_CACHE.get(key)
    if cached is not None:
        return cached
    images = {
        name: ImageTk.PhotoImage(image, master=master)
        for name, image in _pieces_for(style, px).items()
    }
    _PHOTO_CACHE[key] = images
    return images


def fade_frames(
    px: int, master=None, style: str = "Classic"
) -> list[dict[str, ImageTk.PhotoImage]]:
    """PhotoImage sets at decreasing opacity, used for capture animations."""
    key = (style, px)
    cached = _FADE_CACHE.get(key)
    if cached is not None:
        return cached
    base = _pieces_for(style, px)
    frames: list[dict[str, ImageTk.PhotoImage]] = []
    for alpha in FADE_ALPHAS:
        frame: dict[str, ImageTk.PhotoImage] = {}
        for name, image in base.items():
            copy = image.copy()
            channel = copy.getchannel("A").point(lambda value, a=alpha: value * a // 255)
            copy.putalpha(channel)
            frame[name] = ImageTk.PhotoImage(copy, master=master)
        frames.append(frame)
    _FADE_CACHE[key] = frames
    return frames


def avatar(px: int, colour: str, glyph: str, master=None) -> ImageTk.PhotoImage:
    """A round avatar with a glyph inside, generated at runtime."""
    render = max(64, px * 3)
    image = Image.new("RGBA", (render, render), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.ellipse((0, 0, render - 1, render - 1), fill=colour)
    try:
        font = ImageFont.truetype(_font_file(), int(render * 0.58))
        draw.text(
            (render / 2, render / 2), glyph, font=font,
            fill=(255, 255, 255, 255), anchor="mm",
        )
    except Exception:
        pass
    image = image.resize((px, px), Image.LANCZOS)
    return ImageTk.PhotoImage(image, master=master)


def key(piece: chess.Piece) -> str:
    return ("w" if piece.color == chess.WHITE else "b") + LETTER[piece.piece_type]
