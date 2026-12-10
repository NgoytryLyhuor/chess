"""Tiny sound helper - uses the built-in Windows sounds, so no assets needed."""

from __future__ import annotations

try:  # Windows only; on other systems sound is simply skipped.
    import winsound
except Exception:  # pragma: no cover - platform dependent
    winsound = None

ALIASES = {
    "move": "SystemDefault",
    "capture": "SystemExclamation",
    "check": "SystemExclamation",
    "checkmate": "SystemHand",
    "gameover": "SystemAsterisk",
    "win": "SystemAsterisk",
    "correct": "SystemAsterisk",
    "wrong": "SystemHand",
}


def play(event: str, enabled: bool = True) -> None:
    if not enabled or winsound is None:
        return
    alias = ALIASES.get(event)
    if alias is None:
        return
    try:
        winsound.PlaySound(
            alias, winsound.SND_ALIAS | winsound.SND_ASYNC | winsound.SND_NODEFAULT
        )
    except Exception:
        pass
