"""Offline checks for all the data files and the non-UI new features.

Run with:  python tools\validate_content.py
No engine and no display are needed.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import chess

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import coach  # noqa: E402
from app.learn import load_lessons  # noqa: E402
from app.openings import OpeningBook  # noqa: E402
from app.profile import Profile  # noqa: E402
from app import puzzles as puzzle_module  # noqa: E402
from app.puzzles import load_my_puzzles, load_puzzles  # noqa: E402
from app.review import analyse_game, move_accuracy, summarise  # noqa: E402

FAILED = 0


def check(condition: bool, message: str) -> None:
    global FAILED
    if condition:
        print(f"  ok   {message}")
    else:
        FAILED += 1
        print(f"  FAIL {message}")


def test_openings() -> None:
    print("openings")
    book = OpeningBook()
    check(len(book.lines) >= 25, f"{len(book.lines)} opening lines loaded")
    seen = set()
    for line in book.lines:
        board = chess.Board()
        key = tuple(line["moves"])
        check(key not in seen, f"no duplicate line: {line['name']}")
        seen.add(key)
        for san in line["moves"]:
            try:
                board.push_san(san)
            except ValueError as exc:
                check(False, f"{line['name']}: illegal move {san} ({exc})")
                break
        else:
            check(bool(line["idea"]), f"{line['name']} has an idea")
    ruy = book.identify(["e4", "e5", "Nf3", "Nc6", "Bb5"])
    check(ruy is not None and ruy["name"] == "Ruy Lopez", "Ruy Lopez recognised")
    sicilian = book.identify(["e4", "c5", "Nf3"])
    check(sicilian is not None and sicilian["name"] == "Sicilian Defence", "Sicilian recognised")
    check(book.identify([]) is None, "empty game has no opening")


def test_lessons() -> None:
    print("lessons")
    lessons = load_lessons()
    check(len(lessons) >= 9, f"{len(lessons)} lessons loaded")
    ids = {lesson["id"] for lesson in lessons}
    check(len(ids) == len(lessons), "lesson ids are unique")
    for lesson in lessons:
        check(bool(lesson.get("title")), f"{lesson['id']} has a title")
        check(len(lesson["steps"]) >= 1, f"{lesson['id']} has steps")
        for index, step in enumerate(lesson["steps"], start=1):
            try:
                board = chess.Board(step["fen"])
            except (KeyError, ValueError):
                check(False, f"{lesson['id']} step {index}: bad FEN")
                continue
            check(bool(step.get("prompt")), f"{lesson['id']} step {index} has a prompt")
            for uci in step.get("moves", []):
                try:
                    move = chess.Move.from_uci(uci)
                except ValueError:
                    check(False, f"{lesson['id']} step {index}: bad UCI {uci}")
                    continue
                check(move in board.legal_moves, f"{lesson['id']} step {index}: {uci} legal")
            if step.get("goal"):
                check(step["goal"] == "no_hanging", f"{lesson['id']} step {index}: known goal")
            if not step.get("moves") and not step.get("goal"):
                check(bool(step.get("explanation")), f"{lesson['id']} info step has an explanation")


def test_puzzles() -> None:
    print("puzzles")
    puzzles = load_puzzles(include_mine=False)
    check(len(puzzles) >= 12, f"{len(puzzles)} starter puzzles loaded")
    ids = set()
    for puzzle in puzzles:
        check(puzzle["id"] not in ids, f"puzzle id unique: {puzzle['id']}")
        ids.add(puzzle["id"])
        try:
            board = chess.Board(puzzle["fen"])
        except (KeyError, ValueError):
            check(False, f"{puzzle['id']}: bad FEN")
            continue
        check(bool(puzzle.get("theme")), f"{puzzle['id']} has a theme")
        moves = puzzle.get("moves") or []
        check(bool(moves), f"{puzzle['id']} has a solution")
        for uci in moves:
            try:
                move = chess.Move.from_uci(uci)
            except ValueError:
                check(False, f"{puzzle['id']}: bad UCI {uci}")
                break
            check(move in board.legal_moves, f"{puzzle['id']}: {uci} legal")
            board.push(move)
    check(isinstance(load_my_puzzles(), list), "personal puzzle file readable")

    with tempfile.TemporaryDirectory() as tmp:
        old_path = puzzle_module.MINE_PATH
        puzzle_module.MINE_PATH = Path(tmp) / "my_puzzles.json"
        try:
            board = chess.Board("4k3/8/8/5n2/3Q4/8/8/4K3 w - - 0 1")
            row = {"board_before": board, "best": chess.Move.from_uci("d4d2")}
            added = puzzle_module.save_mistakes([row, row])
            check(added == 1, "mistake saved once (duplicates skipped)")
            check(len(puzzle_module.load_my_puzzles()) == 1, "personal puzzle stored")
            added = puzzle_module.save_mistakes([row])
            check(added == 0, "same mistake not saved twice")
        finally:
            puzzle_module.MINE_PATH = old_path


def test_profile() -> None:
    print("profile")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "profile.json"
        profile = Profile(path)
        check(profile.rating == 800, "default rating is 800")
        before = profile.rating
        result = profile.record_game("Pawn", 700, 1.0)
        check(result["rating"] > before, "win increases rating")
        check(profile.data["wins"] == 1, "win counted")
        check(profile.bot_row("Pawn")["w"] == 1, "per-bot win counted")
        result = profile.record_game("Pawn", 700, 0.0)
        check(result["rating"] < profile.peak, "loss does not raise peak")
        check(profile.data["losses"] == 1, "loss counted")
        profile.set_setting("coach", False)
        reloaded = Profile(path)
        check(reloaded.setting("coach") is False, "settings persist")
        check(reloaded.rating == profile.rating, "rating persists")
        reloaded.mark_lesson("board")
        check(reloaded.lesson_done("board"), "lesson completion persists")
        reloaded.record_puzzle()
        check(reloaded.data["puzzles_solved"] == 1, "puzzle counter persists")


def test_review() -> None:
    print("review")
    board = chess.Board()
    for san in ("f3", "e5", "g4", "Qh4#"):
        board.push_san(san)
    evals = {
        0: {"cp": 20, "mate": None, "best": chess.Move.from_uci("e2e4")},
        1: {"cp": -40, "mate": None, "best": chess.Move.from_uci("e7e5")},
        2: {"cp": 10, "mate": None, "best": chess.Move.from_uci("g1f3")},
        3: {"cp": -90, "mate": None, "best": chess.Move.from_uci("e7e5")},
        4: {"cp": -100000, "mate": -1, "best": None},
    }
    rows = analyse_game(board, evals, chess.WHITE)
    check(len(rows) == 4, "four half-moves scored")
    check(rows[2]["mover"] == chess.WHITE, "mover colours correct")
    check(rows[2]["label"] in ("Best", "Good", "Inaccuracy", "Mistake", "Blunder"), "verdict present")
    stats = summarise(rows, chess.WHITE)
    check(stats["human"]["moves"] == 2, "human move count")
    check(stats["total"] == 4, "total move count")
    check(0 <= move_accuracy(0) <= 100, "accuracy in range")
    check(move_accuracy(0) > move_accuracy(50), "accuracy falls with bigger loss")
    empty = analyse_game(chess.Board(), {}, chess.WHITE)
    check(empty == [], "empty game has no rows")


def test_coach_detects_hanging() -> None:
    print("coach")
    board = chess.Board("4k3/8/8/5n2/3Q4/8/8/4K3 w - - 0 1")
    loose = coach.hanging(board, chess.WHITE)
    check(bool(loose) and loose[0][1].piece_type == chess.QUEEN, "hanging queen detected")


def main() -> int:
    test_openings()
    test_lessons()
    test_puzzles()
    test_profile()
    test_review()
    test_coach_detects_hanging()
    print()
    if FAILED:
        print(f"{FAILED} CHECK(S) FAILED")
        return 1
    print("ALL CONTENT CHECKS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
