import contextlib
import threading
import time

from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

from checkpause.config import EVAL_MULTIPV, analysis_limit, play_engine_settings
from checkpause.core import cloud
from checkpause.core.ai import ChatRequestError, chat_with_model
from checkpause.core.cloud import CloudRequestError
from checkpause.core.engine import (
    StockfishAnalyzer,
    open_stockfish,
    read_lines,
)
from checkpause.core.puzzle_game import load_history
from checkpause.core.uci import EngineError, Limit
from checkpause.core.updater import (
    UpdateDownloadCancelledError,
    UpdateDownloadError,
    check_for_update,
    download_update,
    keep_system_awake,
)
from checkpause.data.puzzles import PuzzleImportError, import_collection
from checkpause.i18n import t
from checkpause.resources import get_stockfish_path


def load_image_array(path):
    """Decode an image file into an HxWx3 numpy array for the recogniser."""
    import numpy as np

    from checkpause.core.recognize import RecognizeError

    image = QImage(path)
    if image.isNull():
        raise RecognizeError("image_error_read")
    image = image.convertToFormat(QImage.Format.Format_RGB888)
    width, height = image.width(), image.height()
    stride = image.bytesPerLine()
    buffer = image.constBits()
    rows = np.frombuffer(buffer, dtype=np.uint8).reshape(height, stride)
    return rows[:, : width * 3].reshape(height, width, 3).copy()


def _engine_elo_floor(engine):
    """Return ``(has_uci_elo, floor)`` for the running engine."""
    option = engine.options.get("UCI_Elo")
    if option is None:
        return False, None
    try:
        return True, int(option.min)
    except (TypeError, ValueError):
        return True, None


class AnalysisWorker(QThread):
    progress = Signal(int)
    move_done = Signal(int, int, str, str)
    done = Signal(list, float)
    failed = Signal(str)

    def __init__(self, pgn_text, language="zh-CN", parent=None, depth=None, game=None):
        super().__init__(parent)
        self.pgn_text = pgn_text
        self.language = language
        self.depth = depth
        self.game = game

    def run(self):
        analyzer = StockfishAnalyzer(limit=analysis_limit(self.depth))
        try:
            results, err, accuracy = analyzer.analyze(
                self.pgn_text,
                self.language,
                on_progress=self.progress.emit,
                on_move=self._emit_move,
                should_stop=self.isInterruptionRequested,
                game=self.game,
            )
        except Exception as exc:
            self.failed.emit(str(exc))
            return

        if err:
            self.failed.emit(err)
            return

        self.done.emit(results, accuracy if accuracy is not None else 0.0)

    def _emit_move(self, index, total, san, fen, record):
        self.move_done.emit(index, total, san, fen)


class PlayEngineWorker(QThread):
    """Keep one Stockfish alive and play one move per request.

    Restarting the engine for every move paid its start-up cost each time and
    threw away the transposition table. This worker keeps the process across
    moves and games, passes a per-game token so ``ucinewgame`` runs once per
    game, and drops a move whose request the user has already replaced.
    """

    move_ready = Signal(int, str)
    failed = Signal(int, str)

    def __init__(self, language="zh-CN", parent=None):
        super().__init__(parent)
        self.language = language
        self._engine = None
        self._supports_elo = True
        self._elo_floor = None
        self._lock = threading.Lock()
        self._wake = threading.Condition(self._lock)
        self._request = None
        self._token = 0
        self._running = True
        self._warm = False

    def request(self, fen, rating, game, chess960=False):
        with self._wake:
            self._token += 1
            token = self._token
            self._request = (token, fen, int(rating), game, bool(chess960))
            self._wake.notify_all()
        return token

    def warmup(self):
        """Start the engine now instead of waiting for the first move.

        Loading Stockfish takes a few hundred milliseconds. Doing it while
        the player thinks about the first move keeps that cost away from the
        move animation, which otherwise competes with a fresh engine process.
        """
        with self._wake:
            self._warm = True
            self._wake.notify_all()

    def cancel(self):
        with self._wake:
            self._token += 1
            self._request = None
            self._wake.notify_all()

    def stop(self):
        with self._wake:
            self._running = False
            self._warm = False
            self._token += 1
            self._request = None
            self._wake.notify_all()

    def run(self):
        try:
            while True:
                with self._wake:
                    while self._running and self._request is None and not self._warm:
                        self._wake.wait()
                    if not self._running:
                        break
                    if self._request is None:
                        self._warm = False
                        warm = True
                    else:
                        self._warm = False
                        token, fen, rating, game, chess960 = self._request
                        self._request = None
                        warm = False
                if warm:
                    # A real request reports the failure with its token; a
                    # warm-up must stay silent.
                    with contextlib.suppress(Exception):
                        self._ensure_engine()
                    continue
                try:
                    move = self._play(fen, rating, game, chess960)
                except Exception as exc:
                    self._discard_engine()
                    if self._is_current(token):
                        self.failed.emit(token, str(exc))
                    continue
                if not self._is_current(token):
                    continue
                if move is None:
                    self.failed.emit(token, t("play_no_move", self.language))
                else:
                    self.move_ready.emit(token, move.uci())
        finally:
            self._discard_engine()

    def _is_current(self, token):
        with self._lock:
            return self._running and token == self._token

    def _play(self, fen, rating, game, chess960=False):
        engine = self._ensure_engine()
        settings = play_engine_settings(
            rating, elo_floor=self._elo_floor, supports_elo=self._supports_elo
        )
        options = dict(settings["options"])
        if self._supports_elo and settings["approximate"]:
            # A previous stronger level can leave the Elo limiter on, and it
            # overrides Skill Level, so switch it off explicitly.
            options["UCI_LimitStrength"] = False
        result = engine.play(
            fen,
            Limit(nodes=settings["nodes"]),
            game=game,
            options=options,
            chess960=chess960,
        )
        return result.move

    def _ensure_engine(self):
        if self._engine is None:
            engine = open_stockfish(get_stockfish_path(self.language))
            self._supports_elo, self._elo_floor = _engine_elo_floor(engine)
            self._engine = engine
        return self._engine

    def _discard_engine(self):
        engine, self._engine = self._engine, None
        if engine is not None:
            with contextlib.suppress(Exception):
                engine.quit()


# Live searches stream every new depth. The board redraws on each one, so the
# rate is capped to keep a fast engine from flooding the GUI thread.
_EVAL_EMIT_INTERVAL = 0.08


class LiveAnalysisWorker(QThread):
    """Deepens the on-board evaluation with one persistent engine.

    The engine stays alive between positions, so a new request does not pay
    the startup cost, and each search streams every new depth: arrows and the
    bar settle over time the way an online analysis board behaves. A newer
    request abandons the search in flight instead of queueing behind it, and a
    result carries the token of the request that produced it.
    """

    evaluated = Signal(object)
    failed = Signal(str)

    def __init__(self, language="zh-CN", parent=None):
        super().__init__(parent)
        self.language = language
        self._engine = None
        self._lock = threading.Lock()
        self._wake = threading.Condition(self._lock)
        self._request = None
        self._generation = 0
        self._running = True

    def request(self, fen, depth, token, chess960=False):
        with self._wake:
            self._request = (fen, depth, token, bool(chess960))
            self._generation += 1
            self._wake.notify_all()

    def stop(self):
        with self._wake:
            self._running = False
            self._wake.notify_all()

    def run(self):
        try:
            self._engine = open_stockfish(get_stockfish_path(self.language))
        except Exception as exc:
            self.failed.emit(str(exc))
            return

        try:
            while True:
                with self._wake:
                    while self._running and self._request is None:
                        self._wake.wait()
                    if not self._running:
                        break
                    fen, depth, token, chess960 = self._request
                    self._request = None
                    generation = self._generation
                self._search(fen, depth, token, generation, chess960)
        finally:
            engine, self._engine = self._engine, None
            if engine is not None:
                # A shutdown failure must not strand the worker thread.
                with contextlib.suppress(Exception):
                    engine.quit()

    def _superseded(self, generation):
        with self._lock:
            return not self._running or generation != self._generation

    def _search(self, fen, depth, token, generation, chess960=False):
        infos = {}
        last_emit = 0.0
        analysis = self._engine.analysis(
            fen, Limit(depth=depth), multipv=EVAL_MULTIPV, chess960=chess960
        )
        try:
            for info in analysis:
                if self._superseded(generation):
                    break
                index = info.get("multipv")
                if index is None or ("cp" not in info and "mate" not in info):
                    continue
                infos[index] = info
                reached = info.get("depth") or 0
                now = time.monotonic()
                if reached < depth and now - last_emit < _EVAL_EMIT_INTERVAL:
                    continue
                last_emit = now
                self.evaluated.emit(
                    {
                        "token": token,
                        "depth": reached,
                        "lines": read_lines(infos),
                    }
                )
        except EngineError as exc:
            self.failed.emit(str(exc))
        except Exception as exc:
            self.failed.emit(str(exc))
        finally:
            analysis.close()


class PuzzleImportWorker(QThread):
    progress = Signal(int)
    done = Signal(dict)
    failed = Signal(str, str)

    def __init__(self, path, name=None, parent=None):
        super().__init__(parent)
        self.path = path
        self.name = name
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        try:
            meta = import_collection(
                self.path,
                self.name,
                self._emit_progress,
                should_stop=lambda: self._cancelled,
            )
        except PuzzleImportError as exc:
            self.failed.emit(exc.code, exc.detail)
            return
        except Exception as exc:
            self.failed.emit("read_error", str(exc))
            return
        self.done.emit(meta)

    def _emit_progress(self, count):
        self.progress.emit(count)


class PuzzleGameWorker(QThread):
    """Loads the source game's move history in the background."""

    done = Signal(str, list, str)
    failed = Signal(str)

    def __init__(self, puzzle_id, fen, opponent_first=False, parent=None):
        super().__init__(parent)
        self.puzzle_id = str(puzzle_id)
        self.fen = fen
        self.opponent_first = bool(opponent_first)

    def run(self):
        try:
            moves, start_fen = load_history(
                self.puzzle_id,
                self.fen,
                self.opponent_first,
            )
        except Exception as exc:
            self.failed.emit(str(exc))
            return
        self.done.emit(self.puzzle_id, moves, start_fen or "")


class ChatWorker(QThread):
    chunk = Signal(str)
    done = Signal(str)
    failed = Signal(str)

    def __init__(self, messages, language="zh-CN", parent=None, cloud_request=None):
        """``cloud_request`` selects the paid path.

        It is a dict with server_url, token, pgn, analysis, history and side.
        The request then carries raw material only - the server builds the
        prompt - which is what keeps the tuned prompt off user machines.
        Passing None keeps the bring-your-own-key path.
        """
        super().__init__(parent)
        self.messages = list(messages)
        self.language = language
        self.cloud_request = dict(cloud_request) if cloud_request else None

    def _pieces(self):
        if not self.cloud_request:
            return chat_with_model(self.messages, self.language)
        return cloud.stream_reply(
            self.cloud_request.get("server_url", ""),
            self.cloud_request.get("token", ""),
            self.cloud_request.get("pgn", ""),
            self.cloud_request.get("analysis", ""),
            self.cloud_request.get("history", []),
            self.language,
            side=self.cloud_request.get("side", ""),
        )

    def run(self):
        full_reply = ""
        try:
            for piece in self._pieces():
                full_reply += piece
                self.chunk.emit(piece)
        except (ChatRequestError, CloudRequestError) as exc:
            self.failed.emit(str(exc))
            return
        except Exception as exc:
            self.failed.emit(str(exc))
            return
        self.done.emit(full_reply)


class RecognizeWorker(QThread):
    """Reads a board screenshot without freezing the UI.

    The failure code is an i18n key, so the page can show a translated message
    for a missing model, an unreadable file or a board that was not found.
    """

    done = Signal(dict)
    failed = Signal(str)

    def __init__(self, path, parent=None):
        super().__init__(parent)
        self.path = path

    def run(self):
        try:
            from checkpause.core.recognize import RecognizeError, recognize

            image = load_image_array(self.path)
            result = recognize(image, auto_flip=True)
        except RecognizeError as exc:
            self.failed.emit(exc.code)
            return
        except Exception:
            # A decoder or shape surprise must not escape a worker thread.
            self.failed.emit("image_error_read")
            return
        self.done.emit(result)


class AccountWorker(QThread):
    """Signs in, registers, or re-reads the balance without freezing the UI."""

    done = Signal(dict)
    failed = Signal(str)

    def __init__(
        self,
        action,
        server_url,
        language="zh-CN",
        username="",
        password="",
        token="",
        product_id="",
        order_id="",
        parent=None,
    ):
        super().__init__(parent)
        self.action = action
        self.server_url = server_url
        self.language = language
        self.username = username
        self.password = password
        self.token = token
        self.product_id = product_id
        self.order_id = order_id

    def run(self):
        try:
            if self.action == "register":
                result = cloud.register(
                    self.server_url, self.username, self.password, self.language
                )
            elif self.action == "sign_in":
                result = cloud.sign_in(self.server_url, self.username, self.password, self.language)
            elif self.action == "sign_out":
                cloud.sign_out(self.server_url, self.token, self.language)
                result = {"token": "", "account": {}}
            elif self.action == "delete_account":
                cloud.close_account(self.server_url, self.token, self.language)
                result = {"token": "", "account": {}}
            elif self.action == "rename":
                result = {
                    "token": self.token,
                    "account": cloud.rename(
                        self.server_url, self.token, self.username, self.language
                    ),
                }
            elif self.action == "packs":
                result = {"packs": cloud.fetch_packs(self.server_url, self.language)}
            elif self.action == "open_order":
                result = {
                    "order": cloud.create_order(
                        self.server_url, self.token, self.product_id, self.language
                    )
                }
            elif self.action == "order_status":
                result = {
                    "order": cloud.order_status(
                        self.server_url,
                        self.token,
                        self.order_id,
                        self.language,
                    )
                }
            else:
                result = {
                    "token": self.token,
                    "account": cloud.fetch_account(self.server_url, self.token, self.language),
                }
        except CloudRequestError as exc:
            self.failed.emit(str(exc))
            return
        except Exception as exc:
            self.failed.emit(str(exc))
            return
        self.done.emit(result)


class PuzzleOnlineWorker(QThread):
    """Fetches or submits online puzzle data without blocking the page."""

    done = Signal(str, dict)
    failed = Signal(str, str, str)

    def __init__(self, action, server_url, token, language="zh-CN", payload=None, parent=None):
        super().__init__(parent)
        self.action = action
        self.server_url = server_url
        self.token = token
        self.language = language
        self.payload = dict(payload or {})

    def run(self):
        try:
            result = self._request()
        except CloudRequestError as exc:
            self.failed.emit(self.action, str(exc), exc.code)
            return
        except Exception as exc:
            self.failed.emit(self.action, str(exc), "")
            return
        self.done.emit(self.action, result)

    def _request(self):
        if self.action == "next":
            return cloud.next_puzzle(
                self.server_url,
                self.token,
                self.payload.get("theme", ""),
                self.payload.get("difficulty", "normal"),
                self.language,
            )
        if self.action == "practice":
            return cloud.next_puzzle(
                self.server_url,
                self.token,
                self.payload.get("theme", ""),
                self.payload.get("difficulty", "normal"),
                self.language,
            )
        if self.action == "retry":
            return cloud.retry_puzzle(self.server_url, self.token, self.language)
        if self.action == "retry_list":
            return cloud.retry_puzzles(self.server_url, self.token, language=self.language)
        if self.action == "me":
            return cloud.fetch_account(
                self.server_url,
                self.token,
                self.language,
                timeout=cloud.PUZZLE_TIMEOUT,
            )
        if self.action == "daily":
            return cloud.fetch_daily_puzzle(
                self.server_url,
                self.token,
                self.payload.get("difficulty", "normal"),
                self.language,
            )
        if self.action == "solved":
            return cloud.fetch_solved_puzzles(
                self.server_url,
                self.token,
                self.payload.get("limit", 30),
                self.language,
            )
        if self.action == "vote":
            return cloud.vote_puzzle(
                self.server_url,
                self.token,
                self.payload["puzzle_id"],
                self.payload["vote"],
                self.language,
            )
        if self.action == "attempt":
            return cloud.submit_puzzle_attempt(
                self.server_url,
                self.token,
                self.payload["puzzle_id"],
                self.payload["result"],
                duration_ms=self.payload.get("duration_ms", 0),
                hinted=self.payload.get("hinted", False),
                rated=self.payload.get("rated", True),
                client_attempt_id=self.payload.get("client_attempt_id", ""),
                created_at=self.payload.get("created_at", ""),
                language=self.language,
            )
        if self.action == "stats":
            return cloud.fetch_puzzle_stats(
                self.server_url,
                self.token,
                self.payload.get("days", 30),
                self.language,
            )
        if self.action == "profile":
            return cloud.fetch_puzzle_profile(self.server_url, self.token, self.language)
        raise ValueError("unknown puzzle action: " + self.action)


class UpdateCheckWorker(QThread):
    """Looks for a newer release; reports the result and never raises.

    A manual check passes ``quick`` so the dialog appears as soon as the
    project's own server answers, instead of waiting on the GitHub mirrors.
    """

    checked = Signal(object)
    failed = Signal()

    def __init__(self, parent=None, quick=False):
        super().__init__(parent)
        self._quick = quick

    def run(self):
        try:
            info = check_for_update(strict=True, quick=self._quick)
        except Exception:
            self.failed.emit()
            return
        self.checked.emit(info)


class UpdateDownloadWorker(QThread):
    progress = Signal(int, int)

    def __init__(self, url, version, sha256="", parent=None):
        super().__init__(parent)
        self._url = url
        self._version = version
        self._sha256 = sha256
        self.installer_path = None
        self.error = None

    def run(self):
        try:
            with keep_system_awake():
                self.installer_path = download_update(
                    self._url,
                    self._version,
                    progress=self.progress.emit,
                    should_cancel=self.isInterruptionRequested,
                    expected_sha256=self._sha256,
                )
        except UpdateDownloadCancelledError:
            return
        except UpdateDownloadError as exc:
            self.error = str(exc)
