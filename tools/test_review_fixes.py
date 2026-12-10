"""Regression tests for the checkmate-eval sign, draw claiming and profile loading.

Needs no engine:  python tools/test_review_fixes.py
"""
import sys, tempfile, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import chess, chess.engine
from app.engine import parse_info, eval_text
from app.profile import Profile

fails = 0
def check(name, cond):
    global fails
    print(("  ok   " if cond else "  FAIL ") + name)
    fails += 0 if cond else 1

def info(score):  # score from the side-to-move's point of view, like Stockfish
    return {"score": chess.engine.PovScore(score, chess.WHITE), "depth": 1}

print("checkmate evaluation sign")
won = parse_info(info(chess.engine.MateGiven))       # White just gave mate
lost = parse_info(info(chess.engine.Mate(0)))        # White is mated
check("White gave mate -> positive eval", won["cp"] > 0)
check("White is mated -> negative eval", lost["cp"] < 0)
check("label says 1-0 when White mated Black", eval_text(won["cp"], won["mate"]) == "1-0")
check("label says 0-1 when White is mated", eval_text(lost["cp"], lost["mate"]) == "0-1")
check("normal mate-in-3 still positive", parse_info(info(chess.engine.Mate(3)))["cp"] > 0)
check("normal mated-in-2 still negative", parse_info(info(chess.engine.Mate(-2)))["cp"] < 0)

print("draw by repetition")
b = chess.Board()
for m in ["Nf3", "Nf6", "Ng1", "Ng8"] * 2:
    b.push_san(m)
out = b.outcome(claim_draw=True)
check("threefold repetition ends the game", out is not None and out.winner is None)

print("corrupt profile")
d = pathlib.Path(tempfile.mkdtemp()); p = d / "profile.json"
p.write_bytes(b"\xff\xfe\x00 not json")
check("bad bytes do not crash", Profile(p).rating == 800)
check("the bad file is kept as profile.bad", (d / "profile.bad").exists())

print("\nALL REVIEW-FIX CHECKS PASSED" if not fails else f"\n{fails} CHECK(S) FAILED")
raise SystemExit(1 if fails else 0)
