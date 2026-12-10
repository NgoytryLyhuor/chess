"""The bot ladder - one entry per strength, from beginner to full Stockfish.

`think` is the range (in milliseconds) the UI waits after the engine has
answered, so the opponent never replies instantly.  It is sampled and scaled
by the Bot speed setting in Settings.
"""

BOTS = [
    {
        "name": "Pip", "elo": 250, "skill": 0, "depth": 1, "time": 0.05, "random": 0.60,
        "think": (500, 900),
        "blurb": "Just learning the moves. Moves almost at random - a good first win.",
    },
    {
        "name": "Sprout", "elo": 400, "skill": 0, "depth": 2, "time": 0.06, "random": 0.45,
        "think": (500, 900),
        "blurb": "Grabs pieces when it notices them, but misses most threats.",
    },
    {
        "name": "Pebble", "elo": 550, "skill": 0, "depth": 2, "time": 0.08, "random": 0.35,
        "think": (500, 900),
        "blurb": "Knows how the pieces move and sometimes spots a free piece.",
    },
    {
        "name": "Pawn", "elo": 700, "skill": 1, "depth": 3, "time": 0.10, "random": 0.25,
        "think": (650, 1100),
        "blurb": "Plays simple moves and takes what it can. Watch your loose pieces.",
    },
    {
        "name": "Knight", "elo": 850, "skill": 2, "depth": 4, "time": 0.15, "random": 0.18,
        "think": (650, 1100),
        "blurb": "Starting to see one-move tactics. Punishes obvious blunders.",
    },
    {
        "name": "Bishop", "elo": 1000, "skill": 3, "depth": 5, "time": 0.20, "random": 0.12,
        "think": (800, 1500),
        "blurb": "A solid club beginner. Trades sensibly and likes open lines.",
    },
    {
        "name": "Rook", "elo": 1150, "skill": 5, "depth": 6, "time": 0.25, "random": 0.07,
        "think": (800, 1500),
        "blurb": "Understands development and basic plans. Careful with your queen.",
    },
    {
        "name": "Club", "elo": 1320, "uci_elo": 1320, "depth": 20, "time": 0.30,
        "think": (900, 2000),
        "blurb": "A steady club player with no obvious weaknesses.",
    },
    {
        "name": "Steady", "elo": 1500, "uci_elo": 1500, "depth": 20, "time": 0.35,
        "think": (900, 2000),
        "blurb": "Consistent and tactical. You need a real plan to beat this one.",
    },
    {
        "name": "Sharp", "elo": 1700, "uci_elo": 1700, "depth": 20, "time": 0.40,
        "think": (900, 2000),
        "blurb": "Hunts for tactics and punishes slow moves.",
    },
    {
        "name": "Expert", "elo": 1900, "uci_elo": 1900, "depth": 20, "time": 0.45,
        "think": (900, 2000),
        "blurb": "Strong tournament level. Every inaccuracy gets punished.",
    },
    {
        "name": "Master", "elo": 2100, "uci_elo": 2100, "depth": 20, "time": 0.50,
        "think": (900, 2000),
        "blurb": "National master strength. Expect long, accurate defence.",
    },
    {
        "name": "IM", "elo": 2300, "uci_elo": 2300, "depth": 20, "time": 0.60,
        "think": (900, 2000),
        "blurb": "International master strength. Very hard to bluff.",
    },
    {
        "name": "GM", "elo": 2500, "uci_elo": 2500, "depth": 20, "time": 0.75,
        "think": (900, 2000),
        "blurb": "Grandmaster strength. Good luck.",
    },
    {
        "name": "Stockfish", "elo": 2850, "uci_elo": 2850, "depth": 24, "time": 1.00,
        "think": (1000, 2200),
        "blurb": "Maximum strength - the engine itself. Not recommended while learning.",
    },
]

DEFAULT_INDEX = 3  # Pawn, ~700

_PROFILE_KEYS = ("skill", "depth", "time", "random", "uci_elo")

DEFAULT_THINK = (700, 1400)


def profile(bot: dict) -> dict:
    """Only the fields the engine cares about."""
    return {key: bot[key] for key in _PROFILE_KEYS if key in bot}


def label(bot: dict) -> str:
    return f"{bot['name']}  \u00b7  {bot['elo']}"
