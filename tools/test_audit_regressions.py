"""Regression tests for UX/UI audit findings (BUG-1 through BUG-5, RISK-1, RISK-9).

Run with:  python tools\test_audit_regressions.py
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

from app.main import App  # noqa: E402
from app.profile import Profile  # noqa: E402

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


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        root = tk.Tk()
        app = App(root, animate=False, bot_speed="instant")
        app.profile = Profile(Path(tmp) / "profile.json")
        app.bot_turn = lambda: None
        pump(root, 0.25)

        print("bug-1: resign from preview snaps board to live")
        for san in ("e4", "c5"):
            app.push(app.board.parse_san(san))
        app.preview_move(0)
        pump(root, 0.05)
        check(app.preview_ply == 0, "entered preview at ply 0")
        check(app.live_banner.winfo_ismapped() == 1, "live banner visible during preview")
        app.resign()
        pump(root, 0.05)
        check(app.preview_ply is None, "resign clears preview_ply")
        check(app.live_banner.winfo_ismapped() == 0, "resign hides live banner")
        check(
            app.board_view.board.fen() == app.board.fen(),
            "board view matches live position after resign",
        )
        check(app.result_card.winfo_ismapped() == 1, "result card shown on resign")

        print("bug-2: go_live after checkmate restores terminal status")
        app.new_game()
        for san in ("f3", "e5", "g4", "Qh4#"):
            app.push(app.board.parse_san(san))
        pump(root, 0.05)
        check(app.game_over is True, "checkmate ends game")
        app.preview_move(1)
        pump(root, 0.05)
        check("Reviewing" in app.status.cget("text"), "preview updates status")
        app.go_live()
        pump(root, 0.05)
        check(app.preview_ply is None, "go_live clears preview_ply")
        check(
            app.board_view.board.fen() == app.board.fen(),
            "go_live restores final checkmate board",
        )
        status_text = app.status.cget("text")
        check("Reviewing" not in status_text, "go_live clears Reviewing status")
        check("Checkmate" in status_text, "go_live restores Checkmate terminal status")

        print("risk-1 & risk-9: on_square blocked in preview; push hides banner")
        app.new_game()
        app.push(app.board.parse_san("e4"))
        app.preview_move(0)
        pump(root, 0.05)
        app.on_square(chess.E7)
        check(app.selected is None, "on_square ignored during preview")
        app.push(app.board.parse_san("c5"))
        pump(root, 0.05)
        check(app.live_banner.winfo_ismapped() == 0, "push hides live banner")

        print("bug-3: side selection radio")
        app.new_game()
        app.side_var.set("Black")
        app.on_side_changed()
        pump(root, 0.05)
        check(app.human == chess.BLACK, "side radio switches to Black at move 0")
        check(app.board_view.flipped is True, "board flips when switching to Black")
        app.push(app.board.parse_san("e4"))
        app.side_var.set("White")
        app.on_side_changed()
        check(app.human == chess.BLACK, "mid-game side change waits for new game")

        print("bug-4: keyboard shortcuts re-bind on apply_settings")
        app.side_var.set("White")
        app.new_game()
        app.profile.set_setting("keyboard_shortcuts", False)
        app.apply_settings()
        gen_before = app.generation
        root.focus_force()
        pump(root, 0.05)
        root.event_generate("<Key-n>")
        pump(root, 0.05)
        check(app.generation == gen_before, "N ignored when keyboard_shortcuts=False")
        app.profile.set_setting("keyboard_shortcuts", True)
        app.apply_settings()
        root.event_generate("<Key-n>")
        pump(root, 0.05)
        check(app.generation == gen_before + 1, "N works after re-enabling shortcuts")

        print("bug-5: open_review refreshes after new_game")
        app.new_game()
        app.push(app.board.parse_san("e4"))
        app.open_review()
        pump(root, 0.1)
        review1 = app.window_refs.get("review")
        check(review1 is not None and len(review1.rows) == 1, "first review has 1 move")
        check(review1.rows[0]["san"] == "e4", "first review shows e4")
        app.new_game()
        app.push(app.board.parse_san("d4"))
        app.open_review()
        pump(root, 0.1)
        review2 = app.window_refs.get("review")
        check(review2 is not None and len(review2.rows) == 1, "reopened review has 1 move")
        check(review2.rows[0]["san"] == "d4", "reopened review shows d4 from new game")

        app.on_close()

    if FAILED:
        print(f"\n{FAILED} REGRESSION CHECK(S) FAILED")
        return 1
    print("\nALL AUDIT REGRESSION CHECKS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
