"""Local rating and progress window."""

from __future__ import annotations

import math
import tkinter as tk

from app import theme
from app.bots import BOTS
from app.ui import flat_button
from app.widgets import RatingGraph


def _safe_int(value, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        return default


class StatsWindow(tk.Toplevel):
    def __init__(self, parent, profile):
        super().__init__(parent)
        self.title("Your rating and stats")
        self.configure(bg=theme.BG)
        self.geometry("720x680")
        self.minsize(560, 480)
        self.profile = profile
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        header = tk.Frame(self, bg=theme.PANEL)
        header.pack(fill="x")
        tk.Label(
            header, text="Your rating", bg=theme.PANEL, fg=theme.TEXT,
            font=theme.FONT_TITLE,
        ).pack(side="left", padx=16, pady=12)
        self.rating_label = tk.Label(
            header, text="", bg=theme.PANEL, fg=theme.ACCENT, font=theme.FONT_BIG
        )
        self.rating_label.pack(side="left", padx=10)
        self.record_label = tk.Label(
            header, text="", bg=theme.PANEL, fg=theme.MUTED, font=theme.FONT_SM
        )
        self.record_label.pack(side="left", padx=10)
        flat_button(header, "Refresh", self.refresh).pack(side="right", padx=14)

        body = tk.Frame(self, bg=theme.BG)
        body.pack(fill="both", expand=True, padx=14, pady=14)
        graph_wrap = tk.Frame(body, bg=theme.PANEL)
        graph_wrap.pack(fill="x", pady=(0, 10))
        self.graph = RatingGraph(graph_wrap, height=150)
        self.graph.pack(fill="x", padx=10, pady=10)
        lower = tk.Frame(body, bg=theme.BG)
        lower.pack(fill="both", expand=True)
        self.text = tk.Text(
            lower, bg=theme.PANEL, fg=theme.TEXT, font=theme.FONT_MONO,
            relief="flat", wrap="none", padx=14, pady=12, state="disabled",
        )
        scroll = tk.Scrollbar(lower, command=self.text.yview)
        self.text.configure(yscrollcommand=scroll.set)
        self.text.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.text.tag_configure("head", foreground=theme.MUTED, font=theme.FONT_B)
        self.text.tag_configure("good", foreground=theme.GREEN)
        self.text.tag_configure("bad", foreground=theme.RED)
        self.text.tag_configure("accent", foreground=theme.ACCENT)

    def refresh(self) -> None:
        data = self.profile.data
        if not isinstance(data, dict):
            data = {}
        rating = _safe_int(data.get("rating", 800), 800)
        peak = _safe_int(data.get("peak", rating), rating)
        games = _safe_int(data.get("games", 0))
        wins = _safe_int(data.get("wins", 0))
        losses = _safe_int(data.get("losses", 0))
        draws = _safe_int(data.get("draws", 0))
        self.rating_label.config(text=str(rating))
        self.record_label.config(
            text=f"peak {peak}   \u00b7   {games} games: {wins}W {losses}L {draws}D"
        )
        self.text.config(state="normal")
        self.text.delete("1.0", "end")
        lessons_done = data.get("lessons_done", [])
        done = (
            {item for item in lessons_done if isinstance(item, str)}
            if isinstance(lessons_done, (list, tuple, set))
            else set()
        )
        self.text.insert(
            "end",
            f"Puzzles solved: {_safe_int(data.get('puzzles_solved', 0))}   \u00b7   "
            f"Lessons complete: {len(done)}\n\n",
            "accent",
        )
        self.text.insert(
            "end", f"{'Opponent':<14}{'Elo':>6}{'W':>5}{'L':>5}{'D':>5}{'Score':>9}\n", "head"
        )
        rows = []
        by_name = {bot["name"]: bot for bot in BOTS}
        bots = data.get("bots", {})
        if not isinstance(bots, dict):
            bots = {}
        for name, raw_entry in bots.items():
            entry = raw_entry if isinstance(raw_entry, dict) else {}
            default_elo = by_name.get(name, {}).get("elo", "")
            elo = entry.get("elo") or default_elo
            try:
                elo_sort = float(elo) if elo != "" else float("-inf")
                if not math.isfinite(elo_sort):
                    elo_sort = float("-inf")
                elo_text = str(int(elo_sort)) if elo_sort != float("-inf") else ""
            except (TypeError, ValueError, OverflowError):
                elo_sort = float("-inf")
                elo_text = ""
            w = _safe_int(entry.get("w", 0))
            l = _safe_int(entry.get("l", 0))
            d = _safe_int(entry.get("d", 0))
            score = w + 0.5 * d
            total = w + l + d
            pct = f"{100 * score / total:.0f}%" if total else "-"
            rows.append((str(name), elo_text, w, l, d, pct, elo_sort))
        if not rows:
            self.text.insert("end", "No games yet. Play one and your rating will appear.\n", "good")
        for name, elo, w, l, d, pct, _elo_sort in sorted(
            rows, key=lambda row: row[6], reverse=True
        ):
            self.text.insert(
                "end", f"{name:<14}{elo:>6}{w:>5}{l:>5}{d:>5}{pct:>9}\n"
            )

        history_data = data.get("history", [])
        history = history_data[-12:] if isinstance(history_data, list) else []
        if history:
            self.text.insert("end", "\nRecent rating changes\n", "head")
            for item in reversed(history):
                if not isinstance(item, dict):
                    continue
                delta = _safe_int(item.get("delta", 0))
                tag = "good" if delta >= 0 else "bad"
                self.text.insert(
                    "end",
                    f"{str(item.get('date', '')):<18}{str(item.get('bot', '')):<12}"
                    f"{_safe_int(item.get('rating', rating), rating):>6}  {delta:+d}\n",
                    tag,
                )
        self.text.config(state="disabled")
        points = [
            _safe_int(item.get("rating", rating), rating)
            for item in history_data
            if isinstance(item, dict)
        ][-60:] if isinstance(history_data, list) else []
        self.graph.set_values(points)
