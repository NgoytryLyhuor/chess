"""Local player profile: Elo rating, per-bot results and app settings.

Everything is stored in `data/profile.json`, which stays on this machine.
"""

from __future__ import annotations

import copy
import datetime
import json
from pathlib import Path

from app.paths import DATA_DIR

PROFILE_PATH = DATA_DIR / "profile.json"

K_FACTOR = 32

DEFAULT_SETTINGS = {
    "board_theme": "Green",
    "piece_set": "Classic",
    "animations": True,
    "animation_speed": "normal",
    "bot_speed": "normal",
    "coach": True,
    "sound": True,
    "sound_volume": "normal",
    "show_eval": True,
    "show_coords": True,
    "show_legal": True,
    "highlight_last": True,
    "auto_queen": True,
    "show_move_ratings": True,
    "keyboard_shortcuts": True,
}

DEFAULT = {
    "rating": 800,
    "peak": 800,
    "games": 0,
    "wins": 0,
    "losses": 0,
    "draws": 0,
    "bots": {},
    "settings": DEFAULT_SETTINGS,
    "puzzles_solved": 0,
    "lessons_done": [],
}


def _merge(base: dict, data: dict) -> dict:
    out = copy.deepcopy(base)
    for key, value in (data or {}).items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _merge(out[key], value)
        else:
            out[key] = value
    return out


class Profile:
    def __init__(self, path: Path | str = PROFILE_PATH):
        self.path = Path(path)
        self.data = copy.deepcopy(DEFAULT)
        self.load()

    # ---- storage ------------------------------------------------------
    def load(self) -> None:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                self.data = _merge(DEFAULT, raw)
        except ValueError:  # bad JSON or bad bytes: keep the file, start fresh
            try:
                self.path.replace(self.path.with_suffix(".bad"))
            except OSError:
                pass
            self.data = copy.deepcopy(DEFAULT)
        except OSError:  # missing or unreadable
            self.data = copy.deepcopy(DEFAULT)

    def save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(
                json.dumps(self.data, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
            tmp.replace(self.path)
        except OSError:
            pass

    # ---- settings -----------------------------------------------------
    def setting(self, key: str, default=None):
        return self.data.get("settings", {}).get(key, default)

    def set_setting(self, key: str, value) -> None:
        self.data.setdefault("settings", {})[key] = value
        self.save()

    # ---- rating -------------------------------------------------------
    @property
    def rating(self) -> int:
        return int(self.data.get("rating", DEFAULT["rating"]))

    @property
    def peak(self) -> int:
        return int(self.data.get("peak", self.rating))

    def expected_score(self, bot_elo: int) -> float:
        return 1.0 / (1.0 + 10 ** ((bot_elo - self.rating) / 400.0))

    def record_game(self, bot_name: str, bot_elo: int, score: float) -> dict:
        """Update the local Elo (K=32). score: 1 win, 0.5 draw, 0 loss."""
        before = self.rating
        expected = self.expected_score(bot_elo)
        delta = round(K_FACTOR * (score - expected))
        after = max(100, before + delta)
        self.data["rating"] = after
        self.data["peak"] = max(int(self.data.get("peak", before)), after)
        self.data["games"] = int(self.data.get("games", 0)) + 1
        key = "wins" if score > 0.5 else "losses" if score < 0.5 else "draws"
        self.data[key] = int(self.data.get(key, 0)) + 1

        bots = self.data.setdefault("bots", {})
        entry = bots.setdefault(
            bot_name,
            {"elo": bot_elo, "w": 0, "l": 0, "d": 0},
        )
        entry["elo"] = bot_elo
        entry[key[0]] = int(entry.get(key[0], 0)) + 1

        history = self.data.setdefault("history", [])
        history.append(
            {
                "date": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
                "bot": bot_name,
                "bot_elo": bot_elo,
                "score": score,
                "rating": after,
                "delta": delta,
            }
        )
        self.data["history"] = history[-200:]
        self.save()
        return {
            "rating_before": before,
            "rating": after,
            "delta": delta,
            "expected": expected,
        }

    # ---- progress -----------------------------------------------------
    def record_puzzle(self, solved: bool = True) -> None:
        if solved:
            self.data["puzzles_solved"] = int(self.data.get("puzzles_solved", 0)) + 1
            self.save()

    def mark_lesson(self, lesson_id: str) -> None:
        done = set(self.data.get("lessons_done", []))
        if lesson_id not in done:
            done.add(lesson_id)
            self.data["lessons_done"] = sorted(done)
            self.save()

    def lesson_done(self, lesson_id: str) -> bool:
        return lesson_id in set(self.data.get("lessons_done", []))

    def bot_row(self, bot_name: str) -> dict:
        return self.data.get("bots", {}).get(
            bot_name, {"elo": None, "w": 0, "l": 0, "d": 0}
        )
