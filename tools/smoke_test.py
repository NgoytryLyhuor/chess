"""End-to-end smoke test: starts the app, plays e4 vs the bot, checks the coach."""

import sys
import time
import tkinter as tk
from pathlib import Path

import chess

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from app.main import App  # noqa: E402


def pump(root, seconds: float) -> None:
    end = time.time() + seconds
    while time.time() < end:
        root.update()
        time.sleep(0.01)


def main() -> int:
    root = tk.Tk()
    app = App(root, animate=False, bot_speed="instant")

    start = time.time()
    while not app.worker.ready.is_set() and time.time() - start < 20:
        pump(root, 0.1)
    print("engine ready:", app.worker.ready.is_set(), "error:", app.worker.error)
    assert app.worker.ready.is_set(), "engine did not start"
    assert app.worker.error is None, f"engine error: {app.worker.error}"

    pump(root, 1.0)
    print("status:", app.status.cget("text"))

    # Play 1. e4 by clicking e2 then e4.
    app.on_square(chess.E2)
    print("legal targets from e2:", len(app.targets))
    assert app.targets, "no legal moves selected"
    app.on_square(chess.E4)
    pump(root, 0.4)
    assert app.moves_san[:1] == ["e4"], app.moves_san

    # Wait for the bot reply.
    deadline = time.time() + 20
    while len(app.moves_san) < 2 and time.time() < deadline:
        pump(root, 0.1)
    print("moves:", app.moves_san)
    assert len(app.moves_san) >= 2, "bot did not reply"

    pump(root, 1.5)
    print("evals:", {k: v["cp"] for k, v in app.evals.items()})
    print("coach says:")
    print(app.coach_text.get("1.0", "end").strip())

    # Hint request
    app.hint()
    pump(root, 2.5)
    print("arrow:", app.board_view.arrow)

    # Undo one full move
    app.undo()
    pump(root, 1.0)
    print("after undo:", app.moves_san, "status:", app.status.cget("text"))

    # Save a screenshot for a quick visual check.
    try:
        from PIL import ImageGrab

        root.update()
        full = ImageGrab.grab()
        scale = full.size[0] / root.winfo_screenwidth()
        x, y = root.winfo_rootx(), root.winfo_rooty()
        w, h = root.winfo_width(), root.winfo_height()
        box = (int(x * scale), int(y * scale), int((x + w) * scale), int((y + h) * scale))
        out = Path(__file__).resolve().parent.parent / "assets" / "screenshot.png"
        full.crop(box).save(out)
        print("screenshot:", out)
    except Exception as exc:
        print("screenshot skipped:", exc)

    app.on_close()
    print("SMOKE TEST OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
