"""Colours, fonts and layout constants for the whole app."""

BG = "#17181c"
PANEL = "#22242a"
PANEL_2 = "#2b2e36"
BORDER = "#3a3e48"
TEXT = "#e9eaee"
MUTED = "#9aa0ab"
ACCENT = "#7fa650"
ACCENT_DARK = "#5f7f3a"
RED = "#e05a5a"
YELLOW = "#f0c419"
ORANGE = "#f08a24"
GREEN = "#7fb069"
BLUE = "#6b9bd1"
WHITE_SQ = "#EBECD0"
BLACK_SQ = "#779556"
HIGHLIGHT = "#F5F57A"

BOARD_THEMES = {
    "Green": {"light": "#EBECD0", "dark": "#779556"},
    "Blue": {"light": "#DEE3E6", "dark": "#8CA2AD"},
    "Wood": {"light": "#EAD7B2", "dark": "#A97C50"},
    "Slate": {"light": "#D6D6D6", "dark": "#7C7C7C"},
}

# Verdict colours for the coach / review table.
CLASS_COLORS = {
    "Best": "#7fb069",
    "Good": "#a3c585",
    "Book": "#9d8df1",
    "Inaccuracy": "#f0c419",
    "Mistake": "#f08a24",
    "Blunder": "#e05a5a",
}
CLASS_ICONS = {
    "Best": "\u2605",
    "Good": "\u2713",
    "Book": "\u265e",
    "Inaccuracy": "?",
    "Mistake": "??",
    "Blunder": "??!",
}

FONT = ("Segoe UI", 10)
FONT_SM = ("Segoe UI", 9)
FONT_B = ("Segoe UI Semibold", 10)
FONT_H = ("Segoe UI Semibold", 12)
FONT_TITLE = ("Segoe UI", 16, "bold")
FONT_MONO = ("Consolas", 10)
FONT_BIG = ("Segoe UI", 20, "bold")

SQ = 70
BOARD_PX = SQ * 8
