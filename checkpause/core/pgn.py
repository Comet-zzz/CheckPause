"""PGN scanning, parsing and export.

Games are parsed by the Rust extension into a small internal move tree
(:class:`GameNode`), so reading, displaying and writing a game needs no
python-chess.
"""

import re
from dataclasses import dataclass

from checkpause.core.chess_board import Board as RulesBoard
from checkpause.core.pieces import BLACK, STARTING_FEN, WHITE, Move

try:
    import _checkpause_native
except ImportError:  # pragma: no cover - the extension is a hard dependency
    _checkpause_native = None

DEFAULT_HEADERS = (
    ("Event", "?"),
    ("Site", "?"),
    ("Date", "????.??.??"),
    ("Round", "?"),
    ("White", "?"),
    ("Black", "?"),
    ("Result", "*"),
)


@dataclass(frozen=True)
class PgnGame:
    """Where one game sits in a PGN document, plus its header tags."""

    offset: int
    end: int
    headers: dict


class GameNode:
    """One ply in a game tree, mirroring the python-chess node API we use."""

    __slots__ = ("parent", "move", "comment", "starting_comment", "nags", "variations")

    def __init__(self, parent=None, move=None):
        self.parent = parent
        self.move = move
        self.comment = ""
        self.starting_comment = ""
        self.nags = set()
        self.variations = []

    def add_variation(self, move, *, comment="", starting_comment="", nags=()):
        node = GameNode(self, move)
        node.comment = comment or ""
        node.starting_comment = starting_comment or ""
        node.nags = set(nags or ())
        self.variations.append(node)
        return node

    def add_main_variation(self, move, *, comment="", starting_comment="", nags=()):
        return self.add_variation(
            move,
            comment=comment,
            starting_comment=starting_comment,
            nags=nags,
        )

    def root(self):
        node = self
        while node.parent is not None:
            node = node.parent
        return node

    def mainline(self):
        node = self
        while node.variations:
            node = node.variations[0]
            yield node

    def mainline_moves(self):
        for node in self.mainline():
            if node.move is not None:
                yield node.move

    def next(self):
        return self.variations[0] if self.variations else None

    def board(self):
        """Position at this node (after its move), python-chess style."""
        root = self.root()
        board = root.start_board()
        moves = []
        node = self
        while node.parent is not None:
            moves.append(node.move)
            node = node.parent
        for move in reversed(moves):
            board.push(move)
        return board

    def ply(self):
        count = 0
        node = self
        while node.parent is not None:
            count += 1
            node = node.parent
        return count

    def san(self):
        if self.move is None or self.parent is None:
            return ""
        return self.parent.board().san(self.move)

    def __str__(self):
        return game_to_pgn(self.root())


class Game(GameNode):
    """A game root: headers plus the move tree."""

    __slots__ = ("headers", "errors", "chess960", "_start_fen")

    def __init__(self):
        super().__init__(None, None)
        self.headers = dict(DEFAULT_HEADERS)
        self.errors = []
        self.chess960 = False
        self._start_fen = None

    def start_board(self):
        fen = self._start_fen
        if fen is None and self.headers.get("SetUp") == "1":
            fen = self.headers.get("FEN")
        return RulesBoard(fen or STARTING_FEN, chess960=self.chess960)

    def board(self):
        return self.start_board()

    def setup(self, board):
        fen = board.fen()
        self._start_fen = fen
        self.headers["SetUp"] = "1"
        self.headers["FEN"] = fen
        self.chess960 = bool(getattr(board, "chess960", False))


def scan_pgn_games(text):
    source = text or ""
    if _checkpause_native is None:
        return _scan_headerless(source)
    try:
        native = _checkpause_native.scan_pgn_games(source)
    except UnicodeError:
        return _scan_headerless(source)
    if native is None:
        return _scan_headerless(source)
    games, stop = native
    if not games:
        return _scan_headerless(source)
    result = [
        PgnGame(offset=start, end=end, headers=dict(headers)) for start, end, headers in games
    ]
    if stop < len(source):
        result.extend(_scan_headerless(source[stop:], stop))
    return result


_BLANK_LINE = re.compile(r"\n[ \t]*\n")


def _scan_headerless(text, base=0):
    """Split headerless movetext into blank-line separated games.

    The native scanner deliberately leaves headerless movetext to Python; here
    each chunk is parsed with the native move parser, which both decides whether
    it is a real game and rejects trailing notes, so a document never grows a
    phantom entry.
    """
    games = []
    start = 0
    length = len(text)
    while start < length:
        match = _BLANK_LINE.search(text, start)
        end = match.start() if match else length
        chunk = text[start:end]
        if chunk.strip():
            game = parse_pgn_game(chunk)
            if game is not None and _has_moves(game):
                games.append(PgnGame(offset=base + start, end=base + end, headers={}))
        if match is None:
            break
        start = match.end()
    return games


def pgn_game_text(text, game):
    """The exact slice of ``text`` belonging to one scanned game."""
    return (text or "")[game.offset : game.end].strip()


def parse_pgn_game(text):
    """Parse one PGN game, returning ``None`` when the text is unreadable."""
    parse_native = getattr(_checkpause_native, "parse_pgn_game", None)
    if parse_native is None:
        return None
    try:
        native = parse_native(text or "")
    except UnicodeError:
        return None
    if native is None:
        return None
    return _game_from_native(native)


def _is_chess960_fen(fen):
    if not fen:
        return False
    fields = fen.split()
    if len(fields) < 3:
        return False
    return any(character.isalpha() and character not in "KQkq" for character in fields[2])


def _game_from_native(payload):
    """Build an internal game tree from the native parser's flat ply list."""
    headers, root_comment, plies, result = payload
    game = Game()
    for key, value in headers:
        game.headers[key] = value
        if key == "FEN":
            game._start_fen = value.strip()
    if root_comment:
        game.comment = root_comment
    game.chess960 = game.headers.get("Variant", "").strip().lower() == "chess960" or (
        _is_chess960_fen(game.headers.get("FEN"))
    )
    nodes = []
    for parent, from_square, to_square, promotion, starting, comment, nags in plies:
        parent_node = game if parent is None else nodes[parent]
        nodes.append(
            parent_node.add_variation(
                Move(from_square, to_square, promotion),
                comment=comment,
                starting_comment=starting,
                nags=nags,
            )
        )
    if result is not None and game.headers.get("Result", "*") == "*":
        game.headers["Result"] = result
    return game


def parse_single_game(text):
    """Parse exactly one game; a document with several games is rejected."""
    games = scan_pgn_games(text)
    if len(games) != 1:
        return None
    return parse_pgn_game(pgn_game_text(text, games[0]))


def _has_moves(game):
    try:
        return any(game.mainline_moves())
    except (ValueError, OSError):
        return False


def game_from_moves(start_fen, moves, chess960=False):
    """Build a single-line game from a start FEN and a move list."""
    game = Game()
    game.chess960 = bool(chess960)
    if game.chess960:
        game.headers["Variant"] = "Chess960"
    if start_fen and start_fen != STARTING_FEN:
        game.headers["SetUp"] = "1"
        game.headers["FEN"] = start_fen
    node = game
    for move in moves:
        node = node.add_variation(move)
    return game


# -- PGN export ---------------------------------------------------------


def _result_token(game):
    return game.headers.get("Result") or "*"


def _move_number(board, move, force_number):
    san = board.san(move)
    if board.turn == WHITE:
        return f"{board.fullmove_number}. {san}"
    if force_number:
        return f"{board.fullmove_number}... {san}"
    return san


def _write_move(node, board, tokens, force_number):
    if node.starting_comment:
        tokens.append("{" + node.starting_comment + "}")
    tokens.append(_move_number(board, node.move, force_number))
    for nag in sorted(node.nags):
        tokens.append(f"${nag}")
    if node.comment:
        tokens.append("{" + node.comment + "}")
    board.push(node.move)


def _write_line(node, board, tokens, force_number):
    _write_move(node, board, tokens, force_number)
    children = node.variations
    if not children:
        return
    for alternative in children[1:]:
        tokens.append("(")
        _write_line(alternative, board.copy(), tokens, True)
        tokens.append(")")
    _write_line(children[0], board, tokens, board.turn == BLACK)


def game_to_pgn(game):
    """Serialize an internal game to PGN text."""
    headers = game.headers or dict(DEFAULT_HEADERS)
    lines = [f'[{key} "{value}"]' for key, value in headers.items()]
    tokens = []
    if game.comment:
        tokens.append("{" + game.comment + "}")
    if game.variations:
        _write_line(game.variations[0], game.start_board(), tokens, True)
    tokens.append(_result_token(game))
    body = " ".join(tokens)
    return "\n".join(lines) + "\n\n" + body
