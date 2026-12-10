"""Colours, fonts and layout constants for the whole app.

The palette follows the dark chess.com look: warm charcoal surfaces, a soft
off-white text colour and the signature green for actions.
"""

BG = "#302e2b"
PANEL = "#262421"
PANEL_2 = "#21201d"
PANEL_3 = "#1b1a18"
BORDER = "#3d3a37"
BORDER_LIGHT = "#4b4743"

TEXT = "#e8e6e3"
TEXT_DIM = "#cfccc7"
MUTED = "#b0aca7"

ACCENT = "#81b64c"
ACCENT_HOVER = "#9dd05f"
ACCENT_DARK = "#6a9a3d"

RED = "#e05a5a"
DANGER = "#ca3431"
YELLOW = "#f0c419"
ORANGE = "#f08a24"
GREEN = "#95bb4a"
BLUE = "#6b9bd1"
PURPLE = "#9d8df1"

WHITE_SQ = "#ebecd0"
BLACK_SQ = "#739552"
HIGHLIGHT = "#f7f769"

BOARD_THEMES = {
    "Green": {"light": "#ebecd0", "dark": "#739552"},
    "Brown": {"light": "#f0d9b5", "dark": "#b58863"},
    "Blue": {"light": "#dee3e6", "dark": "#8ca2ad"},
    "Walnut": {"light": "#e8d3b0", "dark": "#a97c50"},
    "Slate": {"light": "#d6d6d6", "dark": "#7c7c7c"},
}

PIECE_SETS = ("Classic", "Neo")

# Verdict colours for the coach / review table.
CLASS_COLORS = {
    "Best": "#81b64c",
    "Good": "#95bb4a",
    "Book": "#9d8df1",
    "Inaccuracy": "#f7c631",
    "Mistake": "#ffa459",
    "Blunder": "#fa412d",
}
CLASS_ICONS = {
    "Best": "\u2605",
    "Good": "\u2713",
    "Book": "\u265e",
    "Inaccuracy": "?!",
    "Mistake": "?",
    "Blunder": "??",
}

FONT = ("Segoe UI", 10)
FONT_SM = ("Segoe UI", 9)
FONT_XS = ("Segoe UI", 8)
FONT_B = ("Segoe UI Semibold", 10)
FONT_H = ("Segoe UI Semibold", 12)
FONT_TITLE = ("Segoe UI", 16, "bold")
FONT_TITLE_SM = ("Segoe UI Semibold", 13)
FONT_BIG = ("Segoe UI", 22, "bold")
FONT_HUGE = ("Segoe UI", 30, "bold")
FONT_MONO = ("Consolas", 10)
FONT_ICON = ("Segoe UI Emoji", 15)
FONT_ICON_SM = ("Segoe UI Emoji", 11)

SQ = 70
BOARD_PX = SQ * 8

RAIL_W = 58
SIDE_PANEL_W = 328

# Animation durations in milliseconds.
ANIM_SPEEDS = {"off": 0, "fast": 90, "normal": 150, "slow": 240}
BOT_SPEEDS = {"instant": 0.0, "fast": 0.6, "normal": 1.0, "slow": 1.6}

# Material values used by the captured-piece trays.
PIECE_VALUES = {
    1: 1,   # pawn
    2: 3,   # knight
    3: 3,   # bishop
    4: 5,   # rook
    5: 9,   # queen
    6: 0,   # king
}
START_COUNTS = {1: 8, 2: 2, 3: 2, 4: 2, 5: 1, 6: 1}
