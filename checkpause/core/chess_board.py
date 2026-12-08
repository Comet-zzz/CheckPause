"""A ``chess.Board``-compatible facade over the Rust position core.

The GUI and the sessions pass ``chess.Move``/``chess.Piece`` objects around
and render with python-chess constants, so this wrapper keeps those public
types and only offloads the rules engine. When the native module is missing
(e.g. running from source before a Rust build) it falls back to python-chess
with the same API.
"""

from dataclasses import dataclass

import chess

try:
    from _checkpause_native import Position as _Position
except ImportError:  # pragma: no cover - the extension is optional
    _Position = None

NATIVE = _Position is not None

_STARTING_FEN = chess.STARTING_FEN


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
    return move.uci() if isinstance(move, chess.Move) else str(move)


def _piece(value):
    if value is None:
        return None
    white, piece_type = value
    return chess.Piece(piece_type, chess.WHITE if white else chess.BLACK)


class _NativeBoard:
    """``chess.Board`` subset backed by ``_checkpause_native.Position``."""

    def __init__(self, fen=None, chess960=False):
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
        return self._position.king(color == chess.WHITE)

    def attackers(self, color, square):
        return self._position.attackers(color == chess.WHITE, square)

    @property
    def legal_moves(self):
        return [chess.Move.from_uci(uci) for uci in self._position.legal_moves()]

    # -- moves ----------------------------------------------------------
    def push(self, move):
        self._position.push_uci(_uci(move))

    def pop(self):
        uci = self._position.pop()
        if uci is None:
            raise IndexError("pop from empty position")
        return chess.Move.from_uci(uci)

    def is_en_passant(self, move):
        piece = self.piece_at(move.from_square)
        if piece is None or piece.piece_type != chess.PAWN:
            return False
        if self.ep_square is None or move.to_square != self.ep_square:
            return False
        return chess.square_file(move.from_square) != chess.square_file(move.to_square)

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
        if piece is None or piece.piece_type != chess.KING:
            return False
        if chess.square_rank(move.from_square) != chess.square_rank(move.to_square):
            return False
        if self.chess960:
            target = self.piece_at(move.to_square)
            return (
                target is not None
                and target.color == piece.color
                and target.piece_type == chess.ROOK
            )
        return abs(chess.square_file(move.from_square) - chess.square_file(move.to_square)) == 2

    def is_kingside_castling(self, move):
        if not self.is_castling(move):
            return False
        return chess.square_file(move.to_square) > chess.square_file(move.from_square)

    def is_queenside_castling(self, move):
        if not self.is_castling(move):
            return False
        return chess.square_file(move.to_square) < chess.square_file(move.from_square)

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


class _PythonBoard(chess.Board):
    """Fallback used when the Rust module is not built."""

    def __init__(self, fen=None, chess960=False):
        super().__init__(fen or _STARTING_FEN, chess960=chess960)


Board = _NativeBoard if NATIVE else _PythonBoard
