"""Recognise the opening from the moves played and show its idea."""

from __future__ import annotations

import json
from pathlib import Path

from app.paths import DATA_DIR

OPENINGS_PATH = DATA_DIR / "openings.json"


class OpeningBook:
    def __init__(self, path: Path | str = OPENINGS_PATH):
        self.path = Path(path)
        self.lines: list[dict] = []
        self.load()

    def load(self) -> None:
        self.lines = []
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            return
        if isinstance(raw, dict):
            raw = raw.get("openings", [])
        for entry in raw:
            moves = entry.get("moves") or []
            if entry.get("name") and moves:
                self.lines.append(
                    {
                        "name": entry["name"],
                        "eco": entry.get("eco", ""),
                        "idea": entry.get("idea", ""),
                        "moves": list(moves),
                    }
                )
        # Longer lines win, so exact deeper openings beat their parents.
        self.lines.sort(key=lambda item: len(item["moves"]), reverse=True)

    def identify(self, moves_san: list[str]) -> dict | None:
        if not moves_san:
            return None
        for line in self.lines:
            seq = line["moves"]
            if len(seq) <= len(moves_san) and moves_san[: len(seq)] == seq:
                return line
        return None

    def label(self, moves_san: list[str]) -> str:
        line = self.identify(moves_san)
        if line is None:
            return "Opening: still a mainline position."
        eco = f"{line['eco']}  " if line["eco"] else ""
        idea = f" - {line['idea']}" if line["idea"] else ""
        return f"Opening: {eco}{line['name']}{idea}"
