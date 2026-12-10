"""Unit tests for the board widget: geometry, click-click, drag and promotion.

No engine and no app window are needed - this only exercises `BoardView`.

Run with:  python tools\\test_board.py
"""

from __future__ import annotations

import sys
import tkinter as tk
from pathlib import Path

import chess

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from app.board import BoardView  # noqa: E402
from app.main import App  # noqa: E402

FAILED = 0


def check(condition: bool, message: str) -> None:
    global FAILED
    if condition:
        print(f"  ok   {message}")
    else:
        FAILED += 1
        print(f"  FAIL {message}")


class Harness:
    def __init__(self, root, **kwargs):
        self.calls: list[tuple] = []
        self.root = root

        def on_move(frm, to, promotion):
            self.calls.append((frm, to, promotion))
            return True

        self.view = BoardView(root, size=400, on_move=on_move, **kwargs)
        self.view.pack()
        root.update()

    # ------------------------------------------------------------- events
    def _xy(self, square):
        x, y = self.view.xy(square)
        return int(x + self.view.sq / 2), int(y + self.view.sq / 2)

    def press(self, square):
        x, y = self._xy(square)
        self.view.event_generate("<Button-1>", x=x, y=y)
        self.root.update()

    def release(self, square):
        x, y = self._xy(square)
        self.view.event_generate("<ButtonRelease-1>", x=x, y=y)
        self.root.update()

    def motion(self, square):
        x, y = self._xy(square)
        self.view.event_generate("<B1-Motion>", x=x, y=y)
        self.root.update()

    def click(self, square):
        self.press(square)
        self.release(square)

    def drag(self, frm, to):
        self.press(frm)
        self.motion(to)
        self.release(to)


def test_geometry(root) -> None:
    print("geometry")
    board = BoardView(root, size=400, interactive=False)
    board.pack()
    root.update()
    for flipped in (False, True):
        board.flipped = flipped
        ok = all(board.square_at(*board.xy(square)) == square for square in chess.SQUARES)
        check(ok, f"square_at(xy(s)) round-trips with flipped={flipped}")
    board.destroy()


def test_click_click(root) -> None:
    print("click-click")
    h = Harness(root, animate=False)
    h.click(chess.E2)
    check(h.view.selected == chess.E2, "clicking a pawn selects it")
    check(len(h.view.targets) == 2, "legal targets appear immediately")
    h.click(chess.E4)
    check(h.calls == [(chess.E2, chess.E4, None)], "second click fires on_move once")

    h.calls.clear()
    h.click(chess.D2)
    h.click(chess.D4)
    check(h.calls == [(chess.D2, chess.D4, None)], "click-click works again")

    h.calls.clear()
    h.click(chess.A2)
    check(h.view.selected == chess.A2, "clicking another own piece starts a selection")
    h.click(chess.B2)
    check(h.view.selected == chess.B2, "clicking a second own piece switches selection")
    check(not h.calls, "switching selection does not move a piece")
    h.view.destroy()


def test_drag(root) -> None:
    print("drag and drop")
    h = Harness(root, animate=False)
    h.drag(chess.E2, chess.E4)
    check(h.calls == [(chess.E2, chess.E4, None)], "drag to a legal square fires on_move")
    check(not h.view.find_withtag("float"), "the floating sprite is cleaned up")

    h.calls.clear()
    h.drag(chess.D2, chess.D5)
    check(not h.calls, "illegal drop never fires on_move")
    check(h.view.selected is None, "illegal drop clears the selection")
    check(not h.view.tween.running, "snap-back is instant when animations are off")

    h.calls.clear()
    h.drag(chess.E7, chess.E5)
    check(not h.calls, "dragging an opponent piece does nothing")

    h.click(chess.G1)
    check(h.view.selected == chess.G1, "a knight can be selected")
    h.calls.clear()
    h.drag(chess.G1, chess.F3)
    check(h.calls == [(chess.G1, chess.F3, None)], "the knight drags to f3")
    h.view.destroy()


def test_read_only(root) -> None:
    print("read-only")
    h = Harness(root, animate=False, interactive=False)
    h.drag(chess.E2, chess.E4)
    h.click(chess.E2)
    check(not h.calls, "a read-only board ignores clicks and drags")
    check(h.view.selected is None, "nothing is selected on a read-only board")
    h.view.destroy()


def test_promotion(root) -> None:
    print("promotion")
    board = chess.Board("4k3/P7/8/8/8/8/8/4K3 w - - 0 1")

    h = Harness(root, animate=False, auto_queen=True)
    h.view.show(board, None)
    h.drag(chess.A7, chess.A8)
    check(h.calls == [(chess.A7, chess.A8, chess.QUEEN)], "auto-queen skips the picker")
    h.view.destroy()

    h = Harness(root, animate=False, auto_queen=False)
    h.view.show(board, None)
    h.drag(chess.A7, chess.A8)
    check(not h.calls and h.view._promo is not None, "the inline picker opens")
    sq = h.view.sq
    h.view.event_generate("<Button-1>", x=sq // 2, y=sq // 2)
    root.update()
    check(h.calls == [(chess.A7, chess.A8, chess.QUEEN)], "choosing the queen commits")
    h.view.destroy()

    h = Harness(root, animate=False, auto_queen=False)
    h.view.show(board, None)
    h.view._open_promotion(chess.A7, chess.A8)
    picker_x = h.view._promo["x"]
    outside_x = int(picker_x + 2 * h.view.sq)
    outside_y = (h.view._promo["start_row"] + 1) * h.view.sq + h.view.sq // 2
    h.view.event_generate("<Button-1>", x=outside_x, y=outside_y)
    root.update()
    check(h.view._promo is None, "click outside promotion picker cancels it")
    check(not h.calls, "click outside picker does not promote")
    h.view._open_promotion(chess.A7, chess.A8)
    knight_y = (h.view._promo["start_row"] + 3) * h.view.sq + h.view.sq // 2
    h.view.event_generate(
        "<Button-1>", x=int(picker_x + h.view.sq // 2), y=knight_y
    )
    root.update()
    check(
        h.calls == [(chess.A7, chess.A8, chess.KNIGHT)],
        "choosing the knight promotion commits an underpromotion",
    )
    h.view.destroy()


def test_animation_off(root) -> None:
    print("animation off")
    h = Harness(root, animate=False)
    before = chess.Board()
    move = chess.Move.from_uci("e2e4")
    after = before.copy()
    after.push(move)
    done = []
    h.view.show(before, None)
    h.view.animate_move(before, move, after, on_done=lambda: done.append(True))
    check(done == [True], "the move commits immediately")
    check(h.view.board.fen() == after.fen(), "the board shows the new position")
    check(not h.view.tween.running, "no animation loop is left running")
    h.view.destroy()


def test_think_delay() -> None:
    print("bot thinking delay")

    class Rng:
        def __init__(self, roll=0.5):
            self.roll = roll

        def uniform(self, low, high):
            return (low + high) / 2.0

        def random(self):
            return self.roll

    class ProfileStub:
        def __init__(self, speed):
            self.speed = speed

        def setting(self, key, default=None):
            return self.speed if key == "bot_speed" else default

    class Stub:
        bot = {"think": (650, 1100)}
        _bot_speed_override = None

    def delay(speed, roll=0.5):
        stub = Stub()
        stub.rng = Rng(roll)
        stub.profile = ProfileStub(speed)
        return App._think_delay(stub)

    normal = delay("normal")
    check(650 <= normal <= 1100, "normal delay stays inside the bot range")
    check(delay("slow") > normal, "slow adds more thinking time")
    check(delay("fast") >= 450, "fast never drops below the 450 ms floor")
    check(delay("instant") == 0, "instant mode skips the pause")
    check(delay("normal", 0.0) > 1100, "a deep think adds extra time")
    check(delay("normal", 0.0) <= 3000, "the deep think is capped at 3 s")
    check(all(450 <= delay("normal") <= 3000 for _ in range(200)),
          "200 samples all stay above the floor")


def main() -> int:
    root = tk.Tk()
    root.geometry("480x480+4000+4000")
    root.update()
    try:
        test_geometry(root)
        test_click_click(root)
        test_drag(root)
        test_read_only(root)
        test_promotion(root)
        test_animation_off(root)
    finally:
        root.destroy()
    test_think_delay()
    print()
    if FAILED:
        print(f"{FAILED} BOARD CHECK(S) FAILED")
        return 1
    print("ALL BOARD CHECKS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
