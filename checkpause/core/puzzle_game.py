"""Load a puzzle's source game so the sidebar can show the full move list."""

import json
import urllib.parse
import urllib.request

from checkpause.core.chess_board import Board as RulesBoard
from checkpause.core.pgn import parse_single_game

LICHESS_PUZZLE_API = "https://lichess.org/api/puzzle/{puzzle_id}"
_HISTORY_CACHE = {}


def _position_key(board):
    # The en passant square is deliberately ignored: puzzle FENs and PGN game
    # records do not reliably agree on recording it, while the board, side and
    # castling rights are enough to identify the position.
    fields = board.board_fen().split(" ")
    return fields[0], board.turn, fields[2] if len(fields) > 2 else "-"


def _same_position(left, right):
    return _position_key(left) == _position_key(right)


def history_from_pgn(pgn, fen, opponent_first=False):
    """Return the moves leading to ``fen`` and the game's starting FEN.

    The returned line stops at the puzzle's setup move, so the solution is not
    exposed. Moves are ``chess.Move`` objects.
    """
    try:
        target = RulesBoard(fen)
    except ValueError:
        return [], None
    game = parse_single_game(pgn)
    if game is None:
        return [], None
    start_fen = None
    if game.headers.get("SetUp") == "1" and game.headers.get("FEN"):
        start_fen = game.headers["FEN"]
    moves = list(game.mainline_moves())
    board = RulesBoard(start_fen) if start_fen else RulesBoard()
    for index, move in enumerate(moves):
        if _same_position(board, target):
            end = index + 1 if opponent_first else index
            return moves[:end], start_fen
        board.push(move)
    if _same_position(board, target):
        return moves, start_fen
    return [], None


def fetch_pgn(puzzle_id, timeout=6):
    url = LICHESS_PUZZLE_API.format(puzzle_id=urllib.parse.quote(str(puzzle_id), safe=""))
    request = urllib.request.Request(
        url,
        headers={"Accept": "application/json", "User-Agent": "CheckPause"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        data = json.loads(response.read().decode("utf-8"))
    pgn = (data.get("game") or {}).get("pgn") or ""
    if not pgn:
        raise ValueError("puzzle game has no PGN")
    return pgn


def load_history(puzzle_id, fen, opponent_first=False, timeout=6):
    """Fetch and parse the game, caching by puzzle id and position."""
    key = (str(puzzle_id), fen, bool(opponent_first))
    if key in _HISTORY_CACHE:
        return _HISTORY_CACHE[key]
    pgn = fetch_pgn(puzzle_id, timeout=timeout)
    history = history_from_pgn(pgn, fen, opponent_first)
    _HISTORY_CACHE[key] = history
    return history
