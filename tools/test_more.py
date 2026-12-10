"""Extra checks: bot ladder, black side, mate + PGN saving, coach rules."""

import sys
import time
import tkinter as tk
from pathlib import Path

import chess
import chess.pgn

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import random

from app import coach
from app.bots import BOTS, profile
from app.engine import Stockfish
from app.main import App, ENGINE_PATH

ROOT = Path(__file__).resolve().parent.parent


def pump(root, seconds):
    end = time.time() + seconds
    while time.time() < end:
        root.update()
        time.sleep(0.01)


def test_coach():
    board = chess.Board()
    for san in "f3 e5 g4".split():
        board.push_san(san)
    move = chess.Move.from_uci("d8h4")
    before = {"cp": 0, "mate": None, "best": chess.Move.from_uci("d8h4")}
    after = {"cp": -100000, "mate": -1, "best": None}
    label, text = coach.verdict(board, move, before, after, chess.WHITE)
    print("coach:", label, "-", text)
    assert label in ("Best", "Blunder")

    b2 = chess.Board("4k3/8/8/5n2/3Q4/8/8/4K3 w - - 0 1")
    loose = coach.hanging(b2, chess.WHITE)
    print("hanging white pieces:", [(chess.square_name(s), p.symbol()) for s, p in loose])
    assert loose and loose[0][1].piece_type == chess.QUEEN

    print("coach OK")


def test_ladder():
    engine = Stockfish(ENGINE_PATH)
    rng = random.Random(7)
    for bot in BOTS:
        board = chess.Board()
        board.push_san("e4")
        board.push_san("e5")
        move = engine.move(board, profile(bot), rng)
        assert move in board.legal_moves, (bot["name"], move)
        print(f"  {bot['name']:>10} {bot['elo']:>4}: {board.san(move)}")
    engine.close()
    print("ladder OK")


def test_black_and_mate(root):
    app = App(root, animate=False, bot_speed="instant")
    while not app.worker.ready.is_set():
        pump(root, 0.1)
    pump(root, 0.5)

    # Play as Black: the bot must move first.
    app.side_var.set("Black")
    app.new_game()
    deadline = time.time() + 15
    while not app.moves_san and time.time() < deadline:
        pump(root, 0.1)
    print("as black, bot opened with:", app.moves_san)
    assert app.moves_san, "bot did not open as White"
    assert app.board_view.flipped is True

    # Fool's mate through the real move pipeline, with the bot silenced.
    app.new_game()
    app.bot_turn = lambda: None
    for san in ("f3", "e5", "g4", "Qh4#"):
        app.push(app.board.parse_san(san))
    pump(root, 0.4)
    print("game over:", app.game_over, "| status:", app.status.cget("text"))
    assert app.game_over, "mate was not detected"
    saved = sorted((ROOT / "games").glob("*.pgn"), key=lambda path: path.stat().st_mtime)
    print("saved games:", len(saved))
    assert saved, "PGN was not saved"
    print("last pgn:", saved[-1].name)
    with saved[-1].open(encoding="utf-8") as stream:
        pgn_game = chess.pgn.read_game(stream)
    assert pgn_game.headers.get("Result") == "0-1", pgn_game.headers
    app.on_close()
    app.worker.join(timeout=10)
    assert not app.worker.is_alive(), "engine worker did not stop"
    assert app.worker.engine._engine.returncode.result(timeout=5) == 0
    print("black + mate OK")


def main():
    test_coach()
    test_ladder()
    root = tk.Tk()
    test_black_and_mate(root)
    print("ALL EXTRA TESTS OK")


if __name__ == "__main__":
    main()
