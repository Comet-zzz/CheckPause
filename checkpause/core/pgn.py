import io
from dataclasses import dataclass

import chess.pgn

try:
    import _checkpause_native
except ImportError:
    _checkpause_native = None


@dataclass(frozen=True)
class PgnGame:
    """Where one game sits in a PGN document, plus its header tags."""

    offset: int
    end: int
    headers: dict


def scan_pgn_games(text):
    source = text or ""
    if _checkpause_native is not None:
        try:
            native = _checkpause_native.scan_pgn_games(source)
        except UnicodeError:
            native = None
        if native is not None:
            games, stop = native
            result = [
                PgnGame(offset=start, end=end, headers=dict(headers))
                for start, end, headers in games
            ]
            if stop < len(source):
                result.extend(
                    PgnGame(
                        offset=stop + game.offset,
                        end=stop + game.end,
                        headers=game.headers,
                    )
                    for game in _scan_pgn_games_python(source[stop:])
                )
            return result
    return _scan_pgn_games_python(source)


def _scan_pgn_games_python(text):
    """Return every game in ``text`` without parsing all of their moves.

    Header scanning is much cheaper than parsing complete games, which keeps a
    large collection usable in a picker. Headerless games are checked for at
    least one move so trailing text does not become a phantom entry.
    """
    games = []
    handle = io.StringIO(text)
    while True:
        offset = handle.tell()
        try:
            headers = chess.pgn.read_headers(handle)
        except (ValueError, OSError):
            break
        if headers is None:
            break
        end = handle.tell()
        if not headers:
            handle.seek(offset)
            try:
                game = chess.pgn.read_game(handle)
            except (ValueError, OSError):
                break
            if game is None or not _has_moves(game):
                continue
            headers = game.headers
            end = handle.tell()
        games.append(PgnGame(offset=offset, end=end, headers=dict(headers)))
    return games


def pgn_game_text(text, game):
    """The exact slice of ``text`` belonging to one scanned game."""
    return (text or "")[game.offset : game.end].strip()


def parse_pgn_game(text):
    """Parse one PGN game, returning ``None`` when the text is unreadable."""
    source = text or ""
    parse_native = getattr(_checkpause_native, "parse_pgn_game", None)
    if parse_native is not None:
        try:
            native = parse_native(source)
        except UnicodeError:
            native = None
        if native is not None:
            return _game_from_native(native)
    try:
        return chess.pgn.read_game(io.StringIO(source))
    except (ValueError, OSError):
        return None


def _game_from_native(payload):
    """Rebuild a python-chess game from the native parser's flat move list."""
    headers, root_comment, plies, result = payload
    game = chess.pgn.Game()
    for key, value in headers:
        game.headers[key] = value
    if root_comment:
        game.comment = root_comment
    nodes = []
    for parent, from_square, to_square, promotion, starting, comment, nags in plies:
        parent_node = game if parent is None else nodes[parent]
        nodes.append(
            parent_node.add_variation(
                chess.Move(from_square, to_square, promotion),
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
