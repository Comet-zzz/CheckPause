"""Classify analysed moves the way a game-review report does.

The engine stores, per ply, the evaluation of the position before and after the
move (white point of view) plus the top few candidate moves. This module turns
those numbers into the familiar move labels - Best, Inaccuracy, Blunder and so
on - using a win-probability loss model rather than raw centipawns, so a quiet
position is judged differently from a sharp one.

It is a heuristic approximation of a proprietary review: Brilliant, Great,
Only move and Miss are best-effort and will not always match other tools. The
thresholds live in ``native/src/review.rs``.
"""

from _checkpause_native import classify_move as _native_classify_move
from _checkpause_native import win_percent as _native_win_percent

from checkpause.core.chess_board import Board as RulesBoard
from checkpause.core.pgn import parse_single_game
from checkpause.core.pieces import WHITE

# Every label, in the order the report should list them.
MOVE_LABELS = (
    "Brilliant",
    "Great",
    "Best",
    "Excellent",
    "Good",
    "Book",
    "Forced",
    "Only move",
    "Inaccuracy",
    "Mistake",
    "Miss",
    "Blunder",
)


def win_percent(cp, mate=None):
    """White's win probability (0..100)."""
    return _native_win_percent(cp, mate)


def _eval_pair(value):
    value = value or {}
    return value.get("cp"), value.get("mate")


def _native_record_args(board, move, record):
    before_cp, before_mate = _eval_pair(record.get("eval_before"))
    after_cp, after_mate = _eval_pair(record.get("eval_after"))
    alts = [_eval_pair(alt) for alt in record.get("alts") or []]
    return (
        board.fen(),
        move.uci(),
        bool(record.get("book")),
        record.get("move_score"),
        record.get("legal_count"),
        record.get("best_move"),
        before_cp,
        before_mate,
        after_cp,
        after_mate,
        alts,
        bool(getattr(board, "chess960", False)),
    )


def classify_move(board, move, record):
    """Label one played move."""
    return _native_classify_move(*_native_record_args(board, move, record))


def classify(results, pgn_text, game=None):
    """Annotate every analysed ply with a label and return a summary.

    ``results`` are the engine records for the game; ``pgn_text`` supplies the
    board states (side to move, material) that the records do not carry. The
    original records are not modified - each is copied before a ``label`` key is
    added - and any record without a matching move is kept with a null label.
    """
    annotated = []
    counts = {label: 0 for label in MOVE_LABELS}
    if not results:
        return [], {"counts": counts, "total": 0}

    if game is None:
        game = parse_single_game(pgn_text)
    moves = list(game.mainline_moves()) if game is not None else []
    if game is not None:
        start_board = game.board()
        chess960 = bool(start_board.chess960)
        if game.headers.get("SetUp") == "1" and game.headers.get("FEN"):
            board = RulesBoard(game.headers["FEN"], chess960=chess960)
        else:
            board = RulesBoard(chess960=chess960)
    else:
        board = None

    for index, record in enumerate(results):
        annotated_record = dict(record)
        if board is not None and index < len(moves):
            move = moves[index]
            side = "white" if board.turn == WHITE else "black"
            annotated_record["label"] = classify_move(board, move, record)
            annotated_record["side"] = side
            board.push(move)
        else:
            annotated_record["label"] = None
            annotated_record["side"] = None
        annotated.append(annotated_record)
        label = annotated_record["label"]
        if label is not None:
            counts[label] = counts.get(label, 0) + 1

    return annotated, {"counts": counts, "total": len(annotated)}


def labels_for(annotated, side="all"):
    """The labels to show, or ``None`` for moves outside the chosen side."""
    if side == "all":
        return [record.get("label") for record in annotated]
    return [record.get("label") if record.get("side") == side else None for record in annotated]


def summary_for(annotated, side="all"):
    """Recount the labels, keeping only moves played by the chosen side."""
    counts = {label: 0 for label in MOVE_LABELS}
    total = 0
    for record in annotated:
        if side != "all" and record.get("side") != side:
            continue
        total += 1
        label = record.get("label")
        if label is not None:
            counts[label] = counts.get(label, 0) + 1
    return {"counts": counts, "total": total}


def format_summary(summary):
    """Render the label counts as a single report line, in report order."""
    counts = (summary or {}).get("counts") or {}
    parts = [f"{label} {counts[label]}" for label in MOVE_LABELS if counts.get(label)]
    return " \u00b7 ".join(parts)
