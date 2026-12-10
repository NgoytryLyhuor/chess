"""The 'teacher': turns engine numbers into plain-English feedback."""

from __future__ import annotations

import chess

VALUE = {
    chess.PAWN: 1,
    chess.KNIGHT: 3,
    chess.BISHOP: 3,
    chess.ROOK: 5,
    chess.QUEEN: 9,
    chess.KING: 0,
}
NAME = {
    chess.PAWN: "pawn",
    chess.KNIGHT: "knight",
    chess.BISHOP: "bishop",
    chess.ROOK: "rook",
    chess.QUEEN: "queen",
    chess.KING: "king",
}


def hanging(board: chess.Board, color: bool) -> list[tuple[int, chess.Piece]]:
    """Pieces of `color` that are attacked by something cheaper and not defended."""
    out = []
    for square, piece in board.piece_map().items():
        if piece.color != color or piece.piece_type == chess.KING:
            continue
        attackers = board.attackers(not color, square)
        if not attackers:
            continue
        cheapest = min(VALUE[board.piece_at(a).piece_type] for a in attackers)
        defenders = board.attackers(color, square)
        if not defenders or cheapest < VALUE[piece.piece_type]:
            out.append((square, piece))
    return out


def classify(loss: int, is_best: bool) -> str:
    if is_best:
        return "Best"
    if loss < 25:
        return "Good"
    if loss < 80:
        return "Inaccuracy"
    if loss < 200:
        return "Mistake"
    return "Blunder"


def describe(board: chess.Board, move: chess.Move) -> str:
    after = board.copy()
    after.push(move)
    if after.is_checkmate():
        return "Checkmate!"
    notes = []
    if board.is_castling(move):
        notes.append("Castling gets the king out of the centre.")
    elif board.is_en_passant(move):
        notes.append("En passant keeps the pawn structure tidy.")
    elif board.piece_at(move.to_square):
        notes.append("It wins a piece.")
    if board.gives_check(move):
        notes.append("It gives check.")
    if board.is_capture(move) and not notes:
        notes.append("It wins material.")
    piece = board.piece_at(move.from_square)
    if piece and piece.piece_type in (chess.KNIGHT, chess.BISHOP):
        home = 0 if board.turn == chess.WHITE else 7
        if chess.square_rank(move.from_square) == home:
            notes.append("It develops a piece towards the centre.")
    elif piece and piece.piece_type == chess.PAWN and chess.square_file(move.from_square) in (3, 4):
        notes.append("It grabs space in the centre.")
    if not notes:
        notes.append("It keeps your position solid.")
    return " ".join(notes)


def verdict(
    board_before: chess.Board,
    move: chess.Move,
    before: dict,
    after: dict,
    human_color: bool,
) -> tuple[str, str]:
    """Return (label, sentence) for the move the human just played."""
    mover = board_before.turn
    white_before, white_after = before["cp"], after["cp"]
    loss = white_before - white_after if mover == chess.WHITE else white_after - white_before
    loss = max(0, loss)
    best = before.get("best")
    label = classify(loss, move == best)
    san = board_before.san(move)
    parts: list[str] = []

    if label in ("Best", "Good"):
        parts.append(f"{san} - {label.lower()} move.")
        parts.append(describe(board_before, move))
    else:
        tail = f", about {loss / 100:.1f} pawns worse." if loss >= 80 else "."
        parts.append(f"{san} - {label.lower()}{tail}")
        if best is not None:
            best_san = board_before.san(best)
            after_best = board_before.copy()
            after_best.push(best)
            if after_best.is_checkmate():
                parts.append(f"You missed checkmate with {best_san}!")
            else:
                reason = describe(board_before, best)
                parts.append(f"Better was {best_san}: {reason[0].lower()}{reason[1:]}")
        board_after = board_before.copy()
        board_after.push(move)
        loose = hanging(board_after, mover)
        if loose:
            square, piece = loose[0]
            parts.append(
                f"Your {NAME[piece.piece_type]} on {chess.square_name(square)} "
                "is now undefended."
            )

    mate = after.get("mate")
    if mate is not None and ((mate > 0 and mover == chess.BLACK) or (mate < 0 and mover == chess.WHITE)):
        parts.append(f"Your opponent now has a forced mate in {abs(mate)}.")

    return label, " ".join(parts)


def game_takeaways(
    rows: list[dict],
    human_color: bool,
    opening_name: str = "",
    opening_idea: str = "",
) -> dict:
    """Summarize what the player did well and what to work on (chess.com-style)."""
    own = [r for r in rows if r["mover"] == human_color]
    strengths: list[str] = []
    improvements: list[str] = []

    if not own:
        return {"strengths": strengths, "improvements": improvements, "opening": ""}

    best_count = sum(1 for r in own if r["label"] == "Best")
    blunders = [r for r in own if r["label"] == "Blunder"]
    mistakes = [r for r in own if r["label"] == "Mistake"]
    opening_own = [r for r in own if r["number"] <= 10]
    opening_accs = [r["accuracy"] for r in opening_own if r["accuracy"] is not None]

    if opening_accs and (sum(opening_accs) / len(opening_accs)) >= 82 and not any(
        r["label"] == "Blunder" for r in opening_own
    ):
        strengths.append("Solid opening: you handled the first moves cleanly.")

    if not blunders and len(own) >= 6:
        strengths.append("No blunders — you kept your pieces safe.")
    elif best_count >= 3:
        strengths.append(f"Sharp eye: you found {best_count} engine-best moves.")

    if any(r["board_before"].is_castling(r["move"]) for r in own):
        strengths.append("Good king safety: you castled to protect your king.")

    hung_moves = 0
    missed_tactics = 0
    for r in own:
        if r["label"] in ("Inaccuracy", "Mistake", "Blunder"):
            if hanging(r["board_after"], human_color):
                hung_moves += 1
            best = r.get("best")
            if best is not None and (
                r["board_before"].is_capture(best)
                or r["board_before"].gives_check(best)
            ):
                missed_tactics += 1

    if hung_moves:
        improvements.append(
            f"Hanging pieces: you left a piece undefended {hung_moves} time(s). "
            "Check if squares are defended before moving."
        )
    if missed_tactics:
        improvements.append(
            f"Missed tactics: you missed {missed_tactics} strong check or capture. "
            "Scan checks and captures first on every turn."
        )

    bad_with_loss = [
        r for r in own
        if r.get("loss_cp") is not None and r["label"] in ("Mistake", "Blunder")
    ]
    if bad_with_loss:
        worst = max(bad_with_loss, key=lambda r: r["loss_cp"])
        dots = "." if worst["mover"] == chess.WHITE else "..."
        improvements.append(
            f"Turning point: {worst['number']}{dots}{worst['san']} "
            f"({worst['label']}, -{worst['loss_cp'] / 100:.1f} pawns)."
        )

    late_bad = sum(1 for r in (mistakes + blunders) if r["number"] > 20)
    if late_bad >= 2:
        improvements.append(
            f"Endgame focus: {late_bad} mistake(s) happened after move 20."
        )

    opening_text = ""
    if opening_name:
        opening_text = (
            f"{opening_name} — {opening_idea}" if opening_idea else opening_name
        )

    return {
        "strengths": strengths[:2],
        "improvements": improvements[:3],
        "opening": opening_text,
    }


def threats(board: chess.Board) -> str:
    """Short note about loose pieces for the side to move."""
    loose = hanging(board, board.turn)
    if not loose:
        return ""
    bits = []
    for square, piece in loose[:2]:
        bits.append(f"your {NAME[piece.piece_type]} on {chess.square_name(square)}")
    joined = " and ".join(bits)
    return f"Watch out - {joined} {'is' if len(bits) == 1 else 'are'} attacked."
