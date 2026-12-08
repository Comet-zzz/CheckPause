import os
import subprocess

import chess
import chess.engine
import chess.polyglot

from checkpause.config import BOOK_MAX_PLIES, BOOK_MIN_WEIGHT, ENGINE_LIMIT, REVIEW_MULTIPV
from checkpause.core.chess_board import Board as RulesBoard
from checkpause.core.pgn import parse_single_game
from checkpause.i18n import t
from checkpause.resources import get_opening_book_path, get_stockfish_path


def _popen_args():
    if os.name == "nt":
        return {"creationflags": subprocess.CREATE_NO_WINDOW}
    return {}


def open_stockfish(path):
    return chess.engine.SimpleEngine.popen_uci(path, **_popen_args())


def read_score(info):
    """Pull a white-point-of-view score out of an engine info dict.

    Returns ``(margin, mate)``: a centipawn margin in white's favour, or a
    signed mate-in-N count. Exactly one of the two is set; both are ``None``
    when the engine reported no score at all.
    """
    score = info.get("score") if info else None
    if score is None:
        return None, None
    score = score.white()
    if score.is_mate():
        return None, score.mate()
    return score.score(), None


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
    """Turn the engine's MultiPV infos into candidate moves for the review.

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


def _engine_board(board):
    """python-chess view of the native board, used only to talk to Stockfish."""
    return chess.Board(board.fen(), chess960=board.chess960)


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
            if path:
                try:
                    self._book = chess.polyglot.open_reader(path)
                except Exception:
                    self._book = False
            else:
                self._book = False
        return self._book or None

    def _is_book_move(self, book, board, move):
        try:
            entries = book.find_all(board, minimum_weight=BOOK_MIN_WEIGHT)
        except Exception:
            return False
        return any(entry.move == move for entry in entries)

    def close(self):
        if self._engine is not None:
            try:
                self._engine.quit()
            finally:
                self._engine = None
        if self._book:
            try:
                self._book.close()
            finally:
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
        book_active = book is not None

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

                is_book = (
                    book_active
                    and idx <= BOOK_MAX_PLIES
                    and self._is_book_move(book, _engine_board(board), move)
                )
                legal_count = len(board.legal_moves)

                if is_book:
                    board.push(move)
                    move_score = 1.0
                    rel_score = None
                    best = None
                    eval_before = None
                    eval_after = None
                    alts = []
                    cached_infos = None
                else:
                    try:
                        engine = self._start(language)
                    except Exception as exc:
                        return None, str(exc), None

                    # The position searched as "after" the previous ply is the
                    # very same position as "before" this one, so reuse that
                    # analysis instead of searching it a second time. Only a
                    # book move (which skips the engine) invalidates the cache.
                    if cached_infos is None:
                        cached_infos = engine.analyse(
                            _engine_board(board), self.limit, multipv=REVIEW_MULTIPV
                        )
                    infos = cached_infos
                    if isinstance(infos, dict):
                        infos = [infos]
                    info_before = infos[0] if infos else {}
                    score_before = info_before.get("score")
                    best = info_before.get("pv")[0] if info_before.get("pv") else None
                    before_margin, before_mate = read_score(info_before)
                    eval_before = {"cp": before_margin, "mate": before_mate}
                    alts = _candidate_lines(infos)

                    board.push(move)

                    after_infos = engine.analyse(
                        _engine_board(board), self.limit, multipv=REVIEW_MULTIPV
                    )
                    cached_infos = after_infos
                    if isinstance(after_infos, dict):
                        after_infos = [after_infos]
                    info_after = after_infos[0] if after_infos else {}
                    score_after = info_after.get("score")
                    after_margin, after_mate = read_score(info_after)
                    eval_after = {"cp": after_margin, "mate": after_mate}

                    move_score = 0.0
                    if (score_before and score_before.is_mate()) or (
                        score_after and score_after.is_mate()
                    ):
                        move_score = 1.0
                    else:
                        try:
                            score_best = score_before.white().score() if score_before else None
                            score_user = score_after.white().score() if score_after else None
                            if score_best is not None and score_user is not None:
                                cpl = abs(score_best - score_user)
                                if cpl <= 20:
                                    move_score = 1.0
                                elif cpl <= 80:
                                    move_score = 0.75
                                elif cpl <= 180:
                                    move_score = 0.5
                                elif cpl <= 300:
                                    move_score = 0.25
                                else:
                                    move_score = 0.0
                            else:
                                move_score = 0.5
                        except Exception:
                            move_score = 0.5

                    if score_after:
                        if score_after.is_mate():
                            try:
                                mate_steps = score_after.mate()
                                rel_score = f"Checkmate in {mate_steps}"
                            except AttributeError:
                                rel_score = "Checkmate"
                        else:
                            rel_score = score_after.relative.score()
                    else:
                        rel_score = None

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
