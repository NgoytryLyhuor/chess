"""Stockfish on a background thread, plus the small API the UI uses."""

from __future__ import annotations

import heapq
import itertools
import queue
import random
import threading

import chess
import chess.engine

MATE_CP = 100_000


def parse_info(info) -> dict:
    """Convert a python-chess Info dict into plain values (White's point of view)."""
    score = info["score"].pov(chess.WHITE)
    mate = score.mate()
    if mate is not None:
        # mate == 0 means the game is already over: python-chess uses 0 both for
        # "White is checkmated" and "White just gave mate", so tell them apart.
        if mate == 0:
            sign = 1 if score == chess.engine.MateGiven else -1
        else:
            sign = 1 if mate > 0 else -1
        cp = (MATE_CP - abs(mate)) * sign
    else:
        cp = score.score()
    pv = list(info.get("pv") or [])
    return {
        "cp": cp,
        "mate": mate,
        "best": pv[0] if pv else None,
        "pv": pv,
        "depth": info.get("depth", 0),
    }


def eval_text(cp: int, mate: int | None) -> str:
    if mate == 0:
        return "1-0" if cp > 0 else "0-1"  # game already decided by checkmate
    if mate is not None:
        return f"M{abs(mate)}" if mate > 0 else f"-M{abs(mate)}"
    value = cp / 100.0
    return f"{value:+.1f}"


def win_percent(cp: int) -> float:
    """White's expected score, 0..100 (lichess-style curve)."""
    cp = max(-2000, min(2000, cp))
    return 50 + 50 * (2 / (1 + pow(2.718281828, -0.00368208 * cp)) - 1)


class Stockfish:
    def __init__(self, path, threads: int = 2, hash_mb: int = 128):
        self._engine = chess.engine.SimpleEngine.popen_uci(str(path))
        self._engine.configure({"Threads": threads, "Hash": hash_mb})
        self._lock = threading.Lock()

    def _strength(self, profile: dict) -> None:
        elo = profile.get("uci_elo")
        if elo:
            self._engine.configure(
                {"UCI_LimitStrength": True, "UCI_Elo": int(elo), "Skill Level": 20}
            )
        else:
            self._engine.configure(
                {"UCI_LimitStrength": False, "Skill Level": int(profile.get("skill", 20))}
            )

    def move(self, board: chess.Board, profile: dict, rng: random.Random) -> chess.Move:
        with self._lock:
            self._strength(profile)
            # Deliberate "human" mistakes for the low levels.
            if profile.get("random", 0.0) and rng.random() < profile["random"]:
                return rng.choice(list(board.legal_moves))
            limit = chess.engine.Limit(
                depth=profile.get("depth", 8), time=profile.get("time", 1.0)
            )
            return self._engine.play(board, limit).move

    def analyse(self, board: chess.Board, depth: int = 12) -> dict:
        with self._lock:
            self._strength({"skill": 20})
            info = self._engine.analyse(board, chess.engine.Limit(depth=depth))
            return parse_info(info)

    def close(self) -> None:
        with self._lock:
            try:
                self._engine.quit()
            except Exception:
                pass


class Worker(threading.Thread):
    """Single background thread that owns the engine. Results go to `results`."""

    def __init__(self, engine_path):
        super().__init__(daemon=True)
        self.engine_path = engine_path
        self.engine: Stockfish | None = None
        self.error: Exception | None = None
        self.ready = threading.Event()
        self.results: queue.Queue = queue.Queue()
        self._jobs: list = []
        self._counter = itertools.count()
        self._cv = threading.Condition()
        self._stop_requested = False

    def submit(self, priority: int, job, done) -> None:
        with self._cv:
            heapq.heappush(self._jobs, (priority, next(self._counter), job, done))
            self._cv.notify()

    def run(self) -> None:
        try:
            self.engine = Stockfish(self.engine_path)
        except Exception as exc:  # engine missing / broken
            self.error = exc
            self.ready.set()
            return
        self.ready.set()
        try:
            while True:
                with self._cv:
                    while not self._jobs and not self._stop_requested:
                        self._cv.wait()
                    if self._stop_requested:
                        return
                    _, _, job, done = heapq.heappop(self._jobs)
                try:
                    result = job(self.engine)
                except Exception as exc:
                    result = exc
                self.results.put((done, result))
        finally:
            self.engine.close()

    def stop(self) -> None:
        with self._cv:
            self._stop_requested = True
            self._cv.notify()
