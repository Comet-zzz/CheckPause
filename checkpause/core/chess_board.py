"""A ``chess.Board``-compatible facade over the Rust position core.

The GUI and the sessions pass :class:`checkpause.core.pieces.Move` /
:class:`checkpause.core.pieces.Piece` objects around, so this wrapper keeps
those public types and only offloads the rules engine. The Rust extension is a
hard dependency; there is no python-chess fallback.
"""

from dataclasses import dataclass

from checkpause.core.pieces import (
    KING,
    PAWN,
    ROOK,
    STARTING_FEN,
    WHITE,
    Move,
    Piece,
    square_file,
    square_rank,
)

try:
    from _checkpause_native import Position as _Position
except ImportError:  # pragma: no cover - the extension is required at runtime
    _Position = None

NATIVE = _Position is not None

_STARTING_FEN = STARTING_FEN


@dataclass(frozen=True)
class Outcome:
    """Subset of ``chess.Outcome`` used by the sessions."""

    termination: str
    winner: bool | None

    def result(self):
        if self.winner is None:
            return "1/2-1/2"
        return "1-0" if self.winner else "0-1"


def _uci(move):
    return move.uci() if hasattr(move, "uci") else str(move)


def _piece(value):
    if value is None:
        return None
    white, piece_type = value
    return Piece(piece_type, white)


class _NativeBoard:
    """``chess.Board`` subset backed by ``_checkpause_native.Position``."""

    def __init__(self, fen=None, chess960=False):
        if _Position is None:
            raise RuntimeError(
                "the _checkpause_native extension is required; build rust/native first"
            )
        self.chess960 = bool(chess960)
        self._position = _Position(fen or _STARTING_FEN, self.chess960)

    # -- position -------------------------------------------------------
    def fen(self):
        return self._position.fen()

    def board_fen(self):
        return self._position.board_fen()

    @property
    def turn(self):
        return self._position.turn

    @property
    def ep_square(self):
        return self._position.ep_square

    @property
    def halfmove_clock(self):
        return self._position.halfmove_clock

    @property
    def fullmove_number(self):
        return self._position.fullmove_number

    def piece_at(self, square):
        return _piece(self._position.piece_at(square))

    def king(self, color):
        return self._position.king(color == WHITE)

    def attackers(self, color, square):
        return self._position.attackers(color == WHITE, square)

    @property
    def legal_moves(self):
        return [Move.from_uci(uci) for uci in self._position.legal_moves()]

    # -- moves ----------------------------------------------------------
    def push(self, move):
        self._position.push_uci(_uci(move))

    def pop(self):
        uci = self._position.pop()
        if uci is None:
            raise IndexError("pop from empty position")
        return Move.from_uci(uci)

    def is_en_passant(self, move):
        piece = self.piece_at(move.from_square)
        if piece is None or piece.piece_type != PAWN:
            return False
        if self.ep_square is None or move.to_square != self.ep_square:
            return False
        return square_file(move.from_square) != square_file(move.to_square)

    def gives_check(self, move):
        probe = self.copy()
        probe.push(move)
        return probe.is_check()

    def is_capture(self, move):
        return self.piece_at(move.to_square) is not None or self.is_en_passant(move)

    def copy(self):
        clone = self.__class__.__new__(self.__class__)
        clone.chess960 = self.chess960
        clone._position = self._position.copy()
        return clone

    def san(self, move):
        return self._position.san(_uci(move))

    def is_legal(self, move):
        return self._position.is_legal(_uci(move))

    def is_castling(self, move):
        if not self.is_legal(move):
            return False
        piece = self.piece_at(move.from_square)
        if piece is None or piece.piece_type != KING:
            return False
        if square_rank(move.from_square) != square_rank(move.to_square):
            return False
        if self.chess960:
            target = self.piece_at(move.to_square)
            return target is not None and target.color == piece.color and target.piece_type == ROOK
        return abs(square_file(move.from_square) - square_file(move.to_square)) == 2

    def is_kingside_castling(self, move):
        if not self.is_castling(move):
            return False
        return square_file(move.to_square) > square_file(move.from_square)

    def is_queenside_castling(self, move):
        if not self.is_castling(move):
            return False
        return square_file(move.to_square) < square_file(move.from_square)

    # -- state ----------------------------------------------------------
    def is_check(self):
        return self._position.is_check()

    def is_checkmate(self):
        return self._position.is_checkmate()

    def is_stalemate(self):
        return self._position.is_stalemate()

    def is_insufficient_material(self):
        return self._position.is_insufficient_material()

    def is_seventyfive_moves(self):
        return self._position.is_seventyfive_moves()

    def is_fivefold_repetition(self):
        return self._position.is_fivefold_repetition()

    def is_repetition(self, count=1):
        return self._position.is_repetition(count)

    def is_game_over(self):
        return self._position.is_game_over()

    def outcome(self):
        result = self._position.outcome()
        if result is None:
            return None
        termination, winner = result
        return Outcome(termination, winner)

    def __repr__(self):
        return f"Board({self.fen()!r})"


Board = _NativeBoard
