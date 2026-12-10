"""Exercise the new study features through the real Tk UI.

Run with:  python tools\test_features.py
Needs Stockfish (it is part of the normal setup).
"""

from __future__ import annotations

import sys
import tempfile
import time
import tkinter as tk
from pathlib import Path

import chess
import chess.pgn

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.main import App  # noqa: E402
from app.paths import GAMES_DIR  # noqa: E402
from app.profile import Profile  # noqa: E402
from app.review import ReviewWindow  # noqa: E402

FAILED = 0


def check(condition: bool, message: str) -> None:
    global FAILED
    if condition:
        print(f"  ok   {message}")
    else:
        FAILED += 1
        print(f"  FAIL {message}")


def pump(root, seconds: float) -> None:
    end = time.time() + seconds
    while time.time() < end:
        try:
            root.update()
        except tk.TclError:
            return
        time.sleep(0.01)


def pump_until(root, predicate, seconds: float) -> bool:
    end = time.time() + seconds
    while time.time() < end:
        if predicate():
            return True
        pump(root, 0.05)
    return bool(predicate())


def main() -> int:
    root = tk.Tk()
    app = App(root, animate=False, bot_speed="instant")
    ok = pump_until(root, lambda: app.worker.ready.is_set(), 20)
    check(ok and app.worker.error is None, "engine started")
    if not ok or app.worker.error is not None:
        app.on_close()
        return 1

    tmp = tempfile.TemporaryDirectory()
    app.profile = Profile(Path(tmp.name) / "profile.json")
    app.new_game()
    app.bot_turn = lambda: None
    for san in ("f3", "e5", "g4", "Qh4#"):
        app.push(app.board.parse_san(san))
    pump(root, 0.4)
    check(app.game_over, "game finished by mate")
    check(app.recorded, "game recorded to profile")
    check(app.profile.data["games"] == 1, "profile counted the game")
    saved_game = max(GAMES_DIR.glob("*.pgn"), key=lambda path: path.stat().st_mtime)
    with saved_game.open(encoding="utf-8") as stream:
        pgn_game = chess.pgn.read_game(stream)
    check(pgn_game.headers.get("Result") == "0-1", "completed PGN records the winner")

    print("review")
    app.open_review()
    pump(root, 0.3)
    review = app.window_refs.get("review")
    check(review is not None, "review window opened")
    if review is not None:
        check(len(review.rows) == 4, "review table has 4 moves")
        class GraphCapture:
            def set_values(self, values, selected=None):
                self.values = values
                self.selected = selected

        graph_capture = GraphCapture()
        graph_probe = type("GraphProbe", (), {})()
        graph_probe.evals = {0: {"cp": 10}}
        graph_probe.rows = [
            {"eval_after": None},
            {"eval_after": {"cp": -20}},
        ]
        graph_probe.selected_ply = None
        graph_probe.graph = graph_capture
        ReviewWindow._render_graph(graph_probe)
        check(
            graph_capture.values[0] is not None
            and graph_capture.values[1] is None
            and graph_capture.values[2] is not None,
            "missing review evaluations remain graph gaps",
        )
        review.select(3)
        check(review.selected_ply == 3, "selecting a move replays it")
        review.analyse()
        done = pump_until(
            root, lambda: review.analyse_btn.cget("state") == "normal", 40
        )
        check(done and len(review.evals) == 5, "review analysis filled all positions")
        check(review.stats["human"]["moves"] == 2, "review counts human moves")
        if review.winfo_exists():
            review.destroy()
        pump(root, 0.2)

    print("lessons")
    app.open_lessons()
    pump(root, 0.3)
    lessons = app.window_refs.get("lessons")
    check(lessons is not None, "lesson window opened")
    if lessons is not None:
        check(lessons.lessons[0]["id"] == "board", "first lesson loaded")
        check(lessons.step_index == 0, "first step loaded")
        lessons.on_square(chess.E2)
        lessons.on_square(chess.E4)
        check(lessons.step_solved, "correct lesson move accepted")
        lessons.next_step()
        check(lessons.step_index == 1, "next step works")
        lessons.on_square(chess.G1)
        lessons.on_square(chess.F3)
        check(lessons.step_solved, "second lesson move accepted")
        lessons.next_step()
        check(app.profile.lesson_done("board"), "lesson completion saved")
        lessons.open_lesson(2)
        pump(root, 0.75)
        check(lessons.lesson_index == 2, "manual lesson selection cancels auto-advance")

        promotion_board = chess.Board("4k3/P7/8/8/8/8/8/4K3 w - - 0 1")
        lessons.board = promotion_board
        lessons.expected = [chess.Move.from_uci("a7a8n")]
        lessons.step_solved = False
        lessons.board_view.show(promotion_board, None)
        check(
            lessons._on_move(chess.A7, chess.A8, chess.KNIGHT)
            and lessons.board.piece_at(chess.A8).piece_type == chess.KNIGHT,
            "lesson accepts the selected underpromotion",
        )
        if lessons.winfo_exists():
            lessons.destroy()
        pump(root, 0.2)

    print("puzzles")
    app.open_puzzles()
    pump(root, 0.3)
    puzzles = app.window_refs.get("puzzles")
    check(puzzles is not None, "puzzle window opened")
    if puzzles is not None:
        ready = pump_until(root, lambda: puzzles.ready or puzzles.closed, 30)
        check(ready, "puzzle position analysed")
        check(puzzles.best is not None, "engine best move available")
        puzzles.on_square(chess.A1)
        puzzles.on_square(chess.A8)
        check(puzzles.solved, "solution move accepted")
        check(app.profile.data["puzzles_solved"] == 1, "puzzle solve saved")
        promotion_board = chess.Board("4k3/P7/8/8/8/8/8/4K3 w - - 0 1")
        puzzles.board = promotion_board
        puzzles.puzzle = {**puzzles.puzzle, "fen": promotion_board.fen()}
        puzzles.solution = [chess.Move.from_uci("a7a8n")]
        puzzles.best = puzzles.solution[0]
        puzzles.eval_before = {"cp": 0, "best": puzzles.best}
        puzzles.ready = True
        puzzles.solved = False
        puzzles.wrong = False
        puzzles.board_view.show(promotion_board, None)
        check(
            puzzles._on_move(chess.A7, chess.A8, chess.KNIGHT)
            and puzzles.board.piece_at(chess.A8).piece_type == chess.KNIGHT,
            "puzzle accepts the selected underpromotion",
        )
        puzzles.next_puzzle()
        check(puzzles.index == 1, "next puzzle works")
        ready = pump_until(root, lambda: puzzles.ready or puzzles.closed, 30)
        check(ready, "second puzzle analysed")
        # Play a clearly inferior queen move, then solve the puzzle.
        puzzles.on_square(chess.G5)
        puzzles.on_square(chess.G6)
        judged = pump_until(
            root, lambda: puzzles.wrong or puzzles.solved or puzzles.closed, 30
        )
        check(judged and puzzles.wrong, "inferior puzzle move rejected")
        puzzles.retry()
        ready = pump_until(root, lambda: puzzles.ready or puzzles.closed, 30)
        check(ready, "puzzle reset after wrong move")
        puzzles.on_square(chess.G5)
        puzzles.on_square(chess.G7)
        check(puzzles.solved, "correct move accepted after retry")
        if puzzles.winfo_exists():
            puzzles.destroy()
        pump(root, 0.2)

    print("stats")
    app.open_stats()
    pump(root, 0.2)
    stats = app.window_refs.get("stats")
    check(stats is not None, "stats window opened")
    if stats is not None:
        text = stats.text.get("1.0", "end")
        check("Puzzles solved: 3" in text, "stats shows puzzles")
        check("Pawn" in text or "games" in text, "stats shows games")
        app.profile.data["bots"] = {
            "Numeric": {"elo": 1200, "w": 1, "l": 0, "d": 0},
            "Malformed": {"elo": "not-an-elo", "w": "bad", "l": None},
        }
        app.profile.data["history"] = [None, {"rating": "broken", "delta": "bad"}]
        app.profile.data["puzzles_solved"] = "not-a-count"
        app.profile.data["lessons_done"] = [["nested", "invalid"]]
        try:
            stats.refresh()
            malformed_profile_safe = "Malformed" in stats.text.get("1.0", "end")
        except Exception:
            malformed_profile_safe = False
        check(malformed_profile_safe, "stats tolerates malformed profile entries")
        if stats.winfo_exists():
            stats.destroy()
        pump(root, 0.2)

    print("settings")
    app.open_settings()
    pump(root, 0.2)
    settings = app.window_refs.get("settings")
    check(settings is not None, "settings window opened")
    if settings is not None:
        settings.theme_var.set("Blue")
        settings.coach_var.set(False)
        settings.sound_var.set(False)
        settings.eval_var.set(False)
        settings.save()
        pump(root, 0.2)
        check(app.board_theme == "Blue", "theme applied")
        check(app.board_view.theme_name == "Blue", "board theme changed")
        check(app.coach_enabled is False, "coach disabled")
        check(app.show_eval is False, "eval bar hidden")
        check(not app.evalbar.winfo_ismapped(), "eval bar is not mapped")
        if settings.winfo_exists():
            settings.destroy()

    app.on_close()
    app.worker.join(timeout=10)
    check(not app.worker.is_alive(), "engine worker stops on app close")
    process_exited = False
    if app.worker.engine is not None:
        try:
            process_exited = app.worker.engine._engine.returncode.result(timeout=5) == 0
        except Exception:
            process_exited = False
    check(process_exited, "Stockfish process exits on app close")
    tmp.cleanup()
    print()
    if FAILED:
        print(f"{FAILED} FEATURE CHECK(S) FAILED")
        return 1
    print("ALL FEATURE CHECKS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
