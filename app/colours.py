"""Small colour helpers shared by the board, widgets and themes."""

from __future__ import annotations


def hex_to_rgb(colour: str) -> tuple[int, int, int]:
    return tuple(int(colour[i : i + 2], 16) for i in (1, 3, 5))


def rgb_to_hex(rgb) -> str:
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(v))) for v in rgb)


def blend(colour_a: str, colour_b: str, t: float) -> str:
    """Mix two #rrggbb colours. t=0 -> a, t=1 -> b."""
    a = hex_to_rgb(colour_a)
    b = hex_to_rgb(colour_b)
    return rgb_to_hex(a[i] + (b[i] - a[i]) * t for i in range(3))


def lighten(colour: str, t: float) -> str:
    return blend(colour, "#ffffff", t)


def darken(colour: str, t: float) -> str:
    return blend(colour, "#000000", t)


def readable_on(colour: str) -> str:
    """Return near-black or near-white depending on the background brightness."""
    r, g, b = hex_to_rgb(colour)
    return "#1b1a18" if (r * 299 + g * 587 + b * 114) / 1000 > 150 else "#f4f2ef"
