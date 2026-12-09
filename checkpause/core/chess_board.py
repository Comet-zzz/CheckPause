"""A ``chess.Board``-compatible facade over the Rust position core.

The GUI and the sessions pass :class:`checkpause.core.pieces.Move` /
:class:`checkpause.core.pieces.Piece` objects around, so this wrapper keeps
those public types and only offloads the rules engine. The Rust extension is a
hard dependency; there is no python-chess fallback.
"""

from dataclasses import dataclass
from functools import lru_cache

from _checkpause_native import Position as _Position

from checkpause.core.pieces import (
    BB_A1,
    BB_A8,
    BB_H1,
    BB_H8,
    BISHOP,
    KING,
    KNIGHT,
    PAWN,
    QUEEN,
    ROOK,
    STARTING_FEN,
    WHITE,
    Move,
    Piece,
    parse_square,
    square_file,
    square_name,
    square_rank,
)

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


def chess960_start_fen(index):
    """The FEN of Chess960 starting setup ``index`` (0..959).

    The index-to-layout mapping matches python-chess (Scharnagl numbering) so
    the same index means the same position across the two engines.
    """
    if not 0 <= index <= 959:
        raise ValueError(f"chess960 position index not 0 <= {index} <= 959")
    number, light_bishop = divmod(index, 4)
    number, dark_bishop = divmod(number, 4)
    number, queen = divmod(number, 6)
    for first in range(4):
        second = number + (3 - first) * (4 - first) // 2 - 5
        if first < second and 1 <= second <= 4:
            break

    light_file = light_bishop * 2 + 1
    dark_file = dark_bishop * 2
    queen_file = queen + int(min(light_file, dark_file) <= queen)
    queen_file += int(max(light_file, dark_file) <= queen_file)

    back_rank = [None] * 8
    back_rank[light_file] = BISHOP
    back_rank[dark_file] = BISHOP
    back_rank[queen_file] = QUEEN
    used = [light_file, dark_file, queen_file]

    for file_index in range(8):
        if file_index not in used:
            if first == 0 or second == 0:
                back_rank[file_index] = KNIGHT
                used.append(file_index)
            first -= 1
            second -= 1

    for file_index in range(8):
        if file_index not in used:
            back_rank[file_index] = ROOK
            used.append(file_index)
            break
    for file_index in range(1, 8):
        if file_index not in used:
            back_rank[file_index] = KING
            used.append(file_index)
            break
    for file_index in range(2, 8):
        if file_index not in used:
            back_rank[file_index] = ROOK
            break

    letters = {ROOK: "r", BISHOP: "b", KNIGHT: "n", QUEEN: "q", KING: "k"}
    black_rank = "".join(letters[piece] for piece in back_rank)
    white_rank = black_rank.upper()
    placement = "/".join((black_rank, "pppppppp", "8", "8", "8", "8", "PPPPPPPP", white_rank))
    raw = f"{placement} w KQkq - 0 1"
    return _NativeBoard(raw, chess960=True).fen()


@lru_cache(maxsize=1)
def _chess960_placements():
    return tuple(chess960_start_fen(index).split(" ")[0] for index in range(960))


def chess960_index_for_fen(fen):
    """The setup number whose starting position matches ``fen``.

    Only the piece placement is compared, so a game that was castled or has
    extra FEN fields still maps back to its starting setup. Returns ``None``
    when the placement is not a setup at all. The standard layout is setup
    518, so callers use the game's variant flag - not this result - to tell a
    real Chess960 game from a standard one.
    """
    fields = (fen or "").split(" ")
    if len(fields) != 6 or "/" not in fields[0]:
        return None
    try:
        return _chess960_placements().index(fields[0])
    except ValueError:
        return None


class EditBoard:
    """A mutable board used only while editing a position.

    The rules engine is immutable, so editing keeps a plain 8x8 placement plus
    the side/rights fields and only builds a real position when a rule answer is
    needed. This lets the editor create positions the engine would reject while
    it is half-built.
    """

    def __init__(self, fen=STARTING_FEN, chess960=False):
        self.chess960 = bool(chess960)
        self._squares = [None] * 64
        self._turn = WHITE
        self._castling = 0
        self._ep = None
        self._halfmove = 0
        self._fullmove = 1
        self._parse(fen)

    def _parse(self, fen):
        if fen is None:
            return
        fields = fen.split()
        ranks = fields[0].split("/") if fields else []
        if len(ranks) != 8:
            raise ValueError("invalid fen")
        for row, rank in enumerate(ranks):
            column = 0
            for letter in rank:
                if letter.isdigit():
                    column += int(letter)
                    continue
                piece_type = ".pnbrqk".find(letter.lower())
                if piece_type <= 0 or column > 7:
                    raise ValueError("invalid fen")
                self._squares[(7 - row) * 8 + column] = Piece(piece_type, letter.isupper())
                column += 1
        if len(fields) > 1:
            self._turn = fields[1] != "b"
        if len(fields) > 2:
            self._castling = self._parse_castling(fields[2])
        if len(fields) > 3 and fields[3] != "-":
            self._ep = parse_square(fields[3])
        if len(fields) > 4:
            self._halfmove = int(fields[4])
        if len(fields) > 5:
            self._fullmove = max(1, int(fields[5]))

    @staticmethod
    def _parse_castling(text):
        rights = 0
        for letter in text:
            if letter == "-":
                continue
            if letter == "K":
                rights |= BB_H1
            elif letter == "Q":
                rights |= BB_A1
            elif letter == "k":
                rights |= BB_H8
            elif letter == "q":
                rights |= BB_A8
            elif "A" <= letter <= "H":
                rights |= 1 << (ord(letter) - ord("A"))
            elif "a" <= letter <= "h":
                rights |= 1 << (56 + ord(letter) - ord("a"))
        return rights

    def _castling_field(self):
        letters = ""
        if self._castling & BB_H1:
            letters += "K"
        if self._castling & BB_A1:
            letters += "Q"
        if self._castling & BB_H8:
            letters += "k"
        if self._castling & BB_A8:
            letters += "q"
        return letters or "-"

    def fen(self):
        rows = []
        for row in range(7, -1, -1):
            text = ""
            empty = 0
            for column in range(8):
                piece = self._squares[row * 8 + column]
                if piece is None:
                    empty += 1
                    continue
                if empty:
                    text += str(empty)
                    empty = 0
                text += piece.symbol()
            if empty:
                text += str(empty)
            rows.append(text)
        turn = "w" if self._turn else "b"
        ep = square_name(self._ep) if self._ep is not None else "-"
        return (
            f"{'/'.join(rows)} {turn} {self._castling_field()} {ep} "
            f"{self._halfmove} {self._fullmove}"
        )

    def piece_at(self, square):
        return self._squares[square]

    def set_piece_at(self, square, piece):
        self._squares[square] = Piece(piece.piece_type, piece.color)

    def remove_piece_at(self, square):
        self._squares[square] = None

    def copy(self):
        clone = EditBoard.__new__(EditBoard)
        clone.chess960 = self.chess960
        clone._squares = list(self._squares)
        clone._turn = self._turn
        clone._castling = self._castling
        clone._ep = self._ep
        clone._halfmove = self._halfmove
        clone._fullmove = self._fullmove
        return clone

    @property
    def turn(self):
        return self._turn

    @turn.setter
    def turn(self, value):
        self._turn = bool(value)

    @property
    def castling_rights(self):
        return self._castling

    @castling_rights.setter
    def castling_rights(self, value):
        self._castling = int(value)

    @property
    def ep_square(self):
        return self._ep

    @ep_square.setter
    def ep_square(self, value):
        self._ep = None if value is None else int(value)

    @property
    def halfmove_clock(self):
        return self._halfmove

    @halfmove_clock.setter
    def halfmove_clock(self, value):
        self._halfmove = max(0, int(value))

    @property
    def fullmove_number(self):
        return self._fullmove

    @fullmove_number.setter
    def fullmove_number(self, value):
        self._fullmove = max(1, int(value))

    def _rules(self):
        return _NativeBoard(self.fen(), chess960=self.chess960)

    def king(self, color):
        try:
            return self._rules().king(color)
        except (ValueError, RuntimeError):
            return None

    def is_check(self):
        try:
            return self._rules().is_check()
        except (ValueError, RuntimeError):
            return False

    def has_legal_en_passant(self):
        if self._ep is None:
            return False
        try:
            board = self._rules()
        except (ValueError, RuntimeError):
            return False
        for move in board.legal_moves:
            if (
                move.to_square == self._ep
                and square_file(move.from_square) != square_file(self._ep)
                and self.piece_at(move.from_square) is not None
                and self.piece_at(move.from_square).piece_type == PAWN
            ):
                return True
        return False
