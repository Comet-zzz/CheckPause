"""Internal chess value types.

These mirror the small slice of the python-chess API the app actually uses:
colors, piece types, :class:`Piece`, :class:`Move`, square helpers and the few
bitboard constants the board editor needs. They deliberately compare equal to
the matching python-chess objects so the two can be mixed during the migration,
and their hashes line up so sets and dicts keep working.
"""

from dataclasses import dataclass

# Colors use the same bool encoding as python-chess: White is True, Black is
# False. Keeping this lets ``board.turn`` stay a plain truthy value everywhere.
WHITE = True
BLACK = False

PAWN = 1
KNIGHT = 2
BISHOP = 3
ROOK = 4
QUEEN = 5
KING = 6

PIECE_TYPES = (PAWN, KNIGHT, BISHOP, ROOK, QUEEN, KING)

# Lowercase symbols, indexed by piece type (index 0 unused).
PIECE_SYMBOLS = ("", "p", "n", "b", "r", "q", "k")

STARTING_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
STARTING_BOARD_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR"

FILE_NAMES = "abcdefgh"
SQUARE_NAMES = tuple(file_name + str(rank + 1) for rank in range(8) for file_name in FILE_NAMES)

SQUARES = range(64)

_SQUARE_INDEX = {name: index for index, name in enumerate(SQUARE_NAMES)}


def square(file_index, rank_index):
    """The square index for a file/rank pair (both 0-based, rank 0 is rank 1)."""
    return rank_index * 8 + file_index


def square_file(sq):
    return sq & 7


def square_rank(sq):
    return sq >> 3


def square_name(sq):
    return SQUARE_NAMES[sq]


def parse_square(name):
    try:
        return _SQUARE_INDEX[name]
    except KeyError:
        raise ValueError(f"invalid square name: {name!r}") from None


def _bb(*squares):
    value = 0
    for sq in squares:
        value |= 1 << sq
    return value


BB_EMPTY = 0
BB_A = _bb(*range(0, 64, 8))
BB_H = _bb(*range(7, 64, 8))
BB_A1 = _bb(0)
BB_H1 = _bb(7)
BB_A8 = _bb(56)
BB_H8 = _bb(63)


@dataclass(frozen=True, eq=False)
class Piece:
    """A piece type on a color, comparing equal to ``chess.Piece`` values."""

    piece_type: int
    color: bool

    def symbol(self):
        symbol = PIECE_SYMBOLS[self.piece_type]
        return symbol.upper() if self.color else symbol

    def __eq__(self, other):
        if hasattr(other, "piece_type") and hasattr(other, "color"):
            return self.piece_type == other.piece_type and self.color == other.color
        return NotImplemented

    def __hash__(self):
        return hash((self.piece_type, self.color))

    def __repr__(self):
        return f"Piece.from_symbol({self.symbol()!r})"


@dataclass(frozen=True, eq=False)
class Move:
    """A from/to square move, comparing equal to ``chess.Move`` values."""

    from_square: int
    to_square: int
    promotion: int | None = None
    drop: int | None = None

    def uci(self):
        if self.drop:
            return PIECE_SYMBOLS[self.drop].upper() + "@" + square_name(self.to_square)
        if not self:
            return "0000"
        text = square_name(self.from_square) + square_name(self.to_square)
        if self.promotion:
            text += PIECE_SYMBOLS[self.promotion]
        return text

    def __bool__(self):
        return bool(self.from_square or self.to_square or self.promotion or self.drop)

    def __eq__(self, other):
        if not hasattr(other, "from_square") or not hasattr(other, "to_square"):
            return NotImplemented
        return (
            self.from_square == other.from_square
            and self.to_square == other.to_square
            and self.promotion == getattr(other, "promotion", None)
        )

    def __hash__(self):
        return hash((self.from_square, self.to_square, self.promotion, self.drop))

    def __str__(self):
        return self.uci()

    def __repr__(self):
        return f"Move.from_uci({self.uci()!r})"

    @classmethod
    def from_uci(cls, uci):
        if uci == "0000":
            return cls(0, 0)
        try:
            from_square = _SQUARE_INDEX[uci[0:2]]
            to_square = _SQUARE_INDEX[uci[2:4]]
            promotion = PIECE_SYMBOLS.index(uci[4].lower()) if len(uci) == 5 else None
        except (KeyError, ValueError, IndexError):
            raise ValueError(f"invalid uci: {uci!r}") from None
        if from_square == to_square:
            raise ValueError(f"invalid uci (use 0000 for null moves): {uci!r}")
        return cls(from_square, to_square, promotion)
