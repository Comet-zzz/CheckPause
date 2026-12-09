import os
import subprocess

from checkpause.config import BOOK_MAX_PLIES, BOOK_MIN_WEIGHT, ENGINE_LIMIT, REVIEW_MULTIPV
from checkpause.core.chess_board import Board as RulesBoard
from checkpause.core.pgn import parse_single_game
from checkpause.core.pieces import WHITE
from checkpause.core.uci import UciEngine
from checkpause.i18n import t
from checkpause.resources import get_opening_book_path, get_stockfish_path


def _popen_args():
    if os.name == "nt":
        return {"creationflags": subprocess.CREATE_NO_WINDOW}
    return {}


def open_stockfish(path):
    return UciEngine(path)


def read_score(info):
    """Pull a white-point-of-view score out of an engine info dict.

    Returns ``(margin, mate)``: a centipawn margin in white's favour, or a
    signed mate-in-N count. Exactly one of the two is set; both are ``None``
    when the engine reported no score at all.
    """
    if not info:
        return None, None
    return info.get("cp"), info.get("mate")


def read_lines(infos):
    """Turn the latest info dict per MultiPV index into ranked arrow lines.

    ``infos`` maps a MultiPV index (1 = best) to the most recent engine info
    dict for that line. The returned list is ordered best first and keeps only
    lines that actually carry a continuation, so it is safe to feed straight
    into the board's arrow renderer.
    """
    lines = []
    for index in sorted(infos):
        info = infos[index]
        pv = info.get("pv") if info else None
        if not pv:
            continue
        margin, mate = read_score(info)
        lines.append({"uci": pv[0].uci(), "margin": margin, "mate": mate})
    return lines


def _candidate_lines(infos):
    """The move that starts each engine line plus its evaluation.

    Each entry is the move that starts a line plus the evaluation of the
    position it leads to (white point of view), best line first, so the review
    can compare the played move against the runner-up.
    """
    lines = []
    for info in infos:
        pv = info.get("pv") if info else None
        if not pv:
            continue
        margin, mate = read_score(info)
        lines.append({"uci": pv[0].uci(), "cp": margin, "mate": mate})
    return lines


def eval_ratio(margin, mate=None):
    """White's share of the evaluation bar, as a 0..1 fraction.

    Centipawns are mapped through a logistic curve so a one-pawn edge leans
    the bar noticeably but only a rout pins it; a forced mate pins it fully.
    """
    if mate is not None:
        if mate > 0:
            return 1.0
        if mate < 0:
            return 0.0
        return 0.5
    if margin is None:
        return 0.5
    return 1.0 / (1.0 + 10.0 ** (-margin / 400.0))


def format_eval(margin, mate=None):
    """Render an evaluation the way a player reads it, e.g. ``+1.24``, ``M3``."""
    if mate is not None:
        sign = "+" if mate >= 0 else "-"
        return f"{sign}M{abs(mate)}"
    if margin is None:
        return "0.00"
    return f"{margin / 100.0:+.2f}"


def player_side(pgn_text, username, game=None):
    """Which side of the game the local user played: "white", "black" or "".

    The PGN tag pairs are the only place that says who played which side, and
    a game exported from Chess.com or Lichess usually carries the same account
    name the user typed here. Matching ignores case and every character that
    is not a letter or digit, so "Comet-ZZZ" matches "CometZZZ". An unknown
    side comes back empty rather than guessed: the prompts tell the model to
    ask instead of assuming.
    """
    needle = _name_key(username)
    if not needle:
        return ""
    if game is None:
        game = parse_single_game(pgn_text)
    if game is None:
        return ""
    for side, tag in (("white", "White"), ("black", "Black")):
        if _name_key(game.headers.get(tag)) == needle:
            return side
    return ""


def _name_key(name):
    return "".join(character for character in (name or "").casefold() if character.isalnum())


def _move_score(before_margin, before_mate, after_margin, after_mate):
    if before_mate is not None or after_mate is not None:
        return 1.0
    if before_margin is None or after_margin is None:
        return 0.5
    cpl = abs(before_margin - after_margin)
    if cpl <= 20:
        return 1.0
    if cpl <= 80:
        return 0.75
    if cpl <= 180:
        return 0.5
    if cpl <= 300:
        return 0.25
    return 0.0


def _relative_score(margin, mate, side_to_move):
    """A score from the side-to-move's point of view, for the chat report."""
    if mate is not None:
        steps = mate if side_to_move == WHITE else -mate
        return f"Checkmate in {steps}"
    if margin is not None:
        return margin if side_to_move == WHITE else -margin
    return None


class StockfishAnalyzer:
    def __init__(self, path=None, limit=ENGINE_LIMIT, book_path=None):
        self.path = path
        self.limit = limit
        self.book_path = book_path
        self._engine = None
        self._book = None

    def _start(self, language="zh-CN"):
        if self._engine is None:
            path = self.path or get_stockfish_path(language)
            self._engine = open_stockfish(path)
        return self._engine

    def _open_book(self):
        if self._book is None:
            path = self.book_path or get_opening_book_path()
            try:
                if path:
                    from _checkpause_native import OpeningBook

                    self._book = OpeningBook(path)
                else:
                    self._book = False
            except Exception:
                self._book = False
        return self._book or None

    def _is_book_move(self, book, board, move):
        try:
            return book.is_book_move(
                board.fen(),
                move.uci(),
                BOOK_MIN_WEIGHT,
                bool(board.chess960),
            )
        except Exception:
            return False

    def close(self):
        if self._engine is not None:
            try:
                self._engine.quit()
            finally:
                self._engine = None
        self._book = None

    def analyze(
        self,
        pgn_text,
        language="zh-CN",
        on_progress=None,
        on_move=None,
        should_stop=None,
        game=None,
    ):
        if game is None:
            game = parse_single_game(pgn_text)
        if game is None:
            return None, t("pgn_invalid", language), None
        return self.analyze_game(game, language, on_progress, on_move, should_stop)

    def analyze_game(
        self, game, language="zh-CN", on_progress=None, on_move=None, should_stop=None
    ):
        try:
            start_board = game.board()
        except ValueError:
            return None, t("pgn_invalid", language), None
        chess960 = bool(start_board.chess960)
        if game.headers.get("SetUp") == "1" and game.headers.get("FEN"):
            board = RulesBoard(game.headers["FEN"], chess960=chess960)
        else:
            board = RulesBoard(chess960=chess960)
        moves = list(game.mainline_moves())
        total_moves = len(moves)
        if total_moves == 0:
            return None, t("pgn_no_moves", language), None

        book = self._open_book()
        results = []
        total_moves_analyzed = 0
        total_score = 0.0
        cached_infos = None

        try:
            for idx, move in enumerate(moves, start=1):
                if should_stop is not None and should_stop():
                    break

                san = board.san(move)
                color = "White" if board.turn else "Black"
                turn_desc = f"Turn {board.fullmove_number} {color}"
                legal_count = len(board.legal_moves)

                is_book = (
                    book is not None
                    and idx <= BOOK_MAX_PLIES
                    and self._is_book_move(book, board, move)
                )

                if is_book:
                    board.push(move)
                    best = None
                    eval_before = None
                    eval_after = None
                    alts = []
                    move_score = 1.0
                    rel_score = None
                    # A book move skips the engine, so the cached "after" search
                    # no longer matches the next position.
                    cached_infos = None
                else:
                    try:
                        engine = self._start(language)
                    except Exception as exc:
                        return None, str(exc), None

                    if cached_infos is None:
                        cached_infos = engine.analyse(
                            board.fen(),
                            self.limit,
                            multipv=REVIEW_MULTIPV,
                            chess960=board.chess960,
                        )
                    infos = cached_infos
                    info_before = infos[0] if infos else {}
                    best = info_before.get("pv")[0] if info_before.get("pv") else None
                    before_margin, before_mate = read_score(info_before)
                    eval_before = {"cp": before_margin, "mate": before_mate}
                    alts = _candidate_lines(infos)

                    board.push(move)

                    after_infos = engine.analyse(
                        board.fen(),
                        self.limit,
                        multipv=REVIEW_MULTIPV,
                        chess960=board.chess960,
                    )
                    cached_infos = after_infos
                    info_after = after_infos[0] if after_infos else {}
                    after_margin, after_mate = read_score(info_after)
                    eval_after = {"cp": after_margin, "mate": after_mate}
                    move_score = _move_score(before_margin, before_mate, after_margin, after_mate)
                    rel_score = _relative_score(after_margin, after_mate, board.turn)

                total_moves_analyzed += 1
                total_score += move_score

                record = {
                    "turn_color": turn_desc,
                    "move": san,
                    "engine_score": rel_score,
                    "best_move": best.uci() if best else None,
                    "fen_after": board.fen(),
                    "move_score": move_score,
                    "book": is_book,
                    "move_uci": move.uci(),
                    "legal_count": legal_count,
                    "eval_before": eval_before,
                    "eval_after": eval_after,
                    "alts": alts,
                }
                results.append(record)

                if on_move is not None:
                    on_move(idx, total_moves, san, board.fen(), record)
                if on_progress is not None:
                    on_progress(int(idx / total_moves * 100))

            if total_moves_analyzed > 0:
                accuracy = round((total_score / total_moves_analyzed) * 100, 1)
            else:
                accuracy = None
            return results, None, accuracy

        finally:
            self.close()


def compact_analysis(results):
    lines = []
    for r in results:
        move = r["move"]
        if r.get("book"):
            lines.append(f"{move}(book)")
            continue
        score = r["engine_score"]
        best = r.get("best_move")
        if best and best != move:
            lines.append(f"{move}(score:{score}, best:{best})")
        else:
            lines.append(f"{move}(score:{score})")
    return "; ".join(lines)
