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
            parts.append(f"Better was {board_before.san(best)}.")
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
