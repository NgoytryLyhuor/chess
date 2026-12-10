"""QA tests for drag reliability, Bot Picker, responsiveness, and chess.com-style Game Review.

Run with:  python tools\test_qa_enhancements.py
"""

from __future__ import annotations

import sys
import tempfile
import time
import tkinter as tk
from pathlib import Path

import chess

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import coach  # noqa: E402
from app.main import App  # noqa: E402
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
        time.sleep(0.02)


class _Event:
    def __init__(self, x: int, y: int):
        self.x = x
        self.y = y


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        root = tk.Tk()
        app = App(root, animate=True, bot_speed="instant")
        app.profile = Profile(Path(tmp) / "profile.json")
        app.bot_turn = lambda: None
        pump(root, 0.25)

        print("1. drag and animation reliability")
        before = chess.Board()
        move = chess.Move.from_uci("e2e4")
        after = before.copy()
        after.push(move)
        app.board_view.board = before
        app.board_view.animate_move(before, move, after)
        check(app.board_view._animating is True, "animation started")
        app.board_view.set_size(480)
        check(app.board_view._animating is False, "set_size flushes _animating")
        check(app.board_view.board.fen() == after.fen(), "set_size lands on after board")

        # Simulate grabbing a human piece while an animation is still running
        after2 = after.copy()
        move2 = chess.Move.from_uci("e7e5")
        after2.push(move2)
        app.board_view.interactive = True
        app.board_view.human_color = chess.WHITE
        app.board_view.animate_move(after, move2, after2)
        x, y = app.board_view._center(chess.D2)
        app.board_view._on_press(_Event(int(x), int(y)))
        check(app.board_view._animating is False, "press flushes active animation")
        check(app.board_view.selected == chess.D2, "piece selected immediately without dead-click")
        app.board_view.cancel()

        print("2. clickable bot picker")
        app.open_bot_picker()
        pump(root, 0.1)
        picker = app.window_refs.get("bot_picker")
        check(picker is not None and picker.winfo_exists(), "BotPickerWindow opened")
        if picker is not None:
            from app.bots import BOTS
            knight = next(b for b in BOTS if b["name"] == "Knight")
            picker.selected_bot = knight
            picker.side_var.set("Black")
            picker._confirm()
            pump(root, 0.1)
            check(app.bot["name"] == "Knight", "bot updated to Knight")
            check(app.human == chess.BLACK, "side updated to Black")
            check(app.opp_card.name_label.cget("text") == "Knight", "opponent card updated")

        print("3. responsive main and study windows")
        root.geometry("920x640")
        pump(root, 0.15)
        app._fit_board()
        check(320 <= app.board_view.size <= 640, f"main board resized cleanly ({app.board_view.size})")
        app.open_lessons()
        pump(root, 0.1)
        lessons = app.window_refs.get("lessons")
        if lessons is not None:
            lessons.geometry("900x600")
            pump(root, 0.1)
            lessons._fit_board()
            check(320 <= lessons.board_view.size <= 640, f"lesson board responsive ({lessons.board_view.size})")
            lessons.destroy()
        app.open_puzzles()
        pump(root, 0.1)
        puzzles = app.window_refs.get("puzzles")
        if puzzles is not None:
            puzzles.geometry("820x560")
            pump(root, 0.1)
            puzzles._fit_board()
            check(320 <= puzzles.board_view.size <= 640, f"puzzle board responsive ({puzzles.board_view.size})")
            puzzles.destroy()

        print("4. chess.com-style game review")
        board = chess.Board()
        moves = ["e4", "e5", "Nf3", "Nc6", "Bc4", "a6"]
        for san in moves:
            board.push_san(san)
        # Provide evals where ply 5 (Bc4) is Best and ply 6 (a6) is a Mistake for Black
        evals = {
            0: {"cp": 25, "mate": None, "best": chess.Move.from_uci("e2e4")},
            1: {"cp": 25, "mate": None, "best": chess.Move.from_uci("e7e5")},
            2: {"cp": 25, "mate": None, "best": chess.Move.from_uci("g1f3")},
            3: {"cp": 25, "mate": None, "best": chess.Move.from_uci("b8c6")},
            4: {"cp": 30, "mate": None, "best": chess.Move.from_uci("f1c4")},
            5: {"cp": 30, "mate": None, "best": chess.Move.from_uci("g8f6")},
            6: {"cp": 180, "mate": None, "best": None},
        }
        review = ReviewWindow(
            root,
            board,
            evals,
            chess.BLACK,
            app.bot,
            None,
            opening_name="Italian Game",
            opening_idea="Controls the centre and eyes f7.",
        )
        pump(root, 0.15)
        check(len(review.counts_frame.winfo_children()) == 5, "classification pills rendered")
        summary_txt = review.summary.cget("text")
        check("Italian Game" in summary_txt, "opening shown in review summary")
        takeaways = coach.game_takeaways(review.rows, chess.BLACK, "Italian Game", "Controls f7")
        check(bool(takeaways["improvements"]), "takeaways identify turning point")

        review.select(6)
        pump(root, 0.05)
        check(review.board_view.arrow is not None, "best move green arrow drawn")
        check(len(review.board_view._arrows) == 1, "played move arrow drawn")
        review._step(-1)
        check(review.selected_ply == 5, "Prev navigation works")
        review._step(1)
        check(review.selected_ply == 6, "Next navigation works")

        review.show_best()
        check("Showing best move" in review.replay_note.cget("text"), "show_best displays best move")

        review.select(6)
        review.retry_move()
        check(review.board_view.interactive is True, "retry_move enables board")
        ok_retry = review._on_retry_move(chess.G8, chess.F6)
        check(ok_retry is True and review.board_view.interactive is False, "retry_move accepts Nf6 and locks")
        check("best move" in review.note.get("1.0", "end").lower(), "retry_move praises best move")

        review.geometry("900x600")
        pump(root, 0.1)
        review._fit_board()
        check(320 <= review.board_view.size <= 660, f"review board responsive ({review.board_view.size})")
        review.destroy()

        app.on_close()

    if FAILED:
        print(f"\n{FAILED} QA CHECK(S) FAILED")
        return 1
    print("\nALL QA ENHANCEMENT CHECKS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
