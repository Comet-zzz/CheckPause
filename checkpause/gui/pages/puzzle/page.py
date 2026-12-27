import time
import uuid

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from checkpause.core.chess_board import Board as RulesBoard
from checkpause.core.pieces import PAWN, Move, square_rank
from checkpause.core.puzzle import PuzzleSession, validate_puzzle
from checkpause.data.puzzles import (
    PuzzleCollection,
    list_collections,
    load_outbox,
    mark_solved_key,
    puzzle_key,
    solved_keys,
)
from checkpause.data.unfinished_puzzle import save_unfinished_puzzle
from checkpause.gui.pages.puzzle.account import AccountMixin
from checkpause.gui.pages.puzzle.attempts import AttemptMixin
from checkpause.gui.pages.puzzle.challenge import ChallengeMixin
from checkpause.gui.pages.puzzle.hub_view import _HubView
from checkpause.gui.pages.puzzle.library_actions import LibraryActionsMixin
from checkpause.gui.pages.puzzle.library_view import _LibraryView
from checkpause.gui.pages.puzzle.loading import _PuzzleLoadingOverlay
from checkpause.gui.pages.puzzle.profile_view import _ProfileView
from checkpause.gui.pages.puzzle.sessions import SessionMixin
from checkpause.gui.pages.puzzle.shared import _collection_name
from checkpause.gui.pages.puzzle.train_view import _TrainView
from checkpause.gui.sound import SoundSettingsMixin
from checkpause.gui.theme import LIGHT
from checkpause.gui.workers import PuzzleGameWorker
from checkpause.i18n import t

# A worker that outlives a closing window must stay referenced, otherwise Qt
# destroys a running QThread and aborts the process.
_LINGERING_WORKERS = set()


class PuzzlePage(
    AccountMixin,
    AttemptMixin,
    ChallengeMixin,
    LibraryActionsMixin,
    SessionMixin,
    SoundSettingsMixin,
    QWidget,
):
    sign_in_requested = Signal()
    analysis_requested = Signal(str)

    def __init__(self, parent=None, storage_base_dir=None):
        super().__init__(parent)
        self._storage_base_dir = storage_base_dir
        self._language = "zh-CN"
        self._theme = LIGHT
        self._suspended_elapsed_ms = None
        self._collections = []
        self._solved_keys = set()
        self._collection = None
        self._index = 0
        self._puzzle = None
        self._session = None
        self._import_worker = None
        self._attempt_recorded = False
        self._hinted = False
        self._started_at = 0.0
        self._last_duration_ms = 0
        self._revealing = False
        self._train_origin = "hub"
        self._library_collection = None
        self._library_index = 0
        self._profile_days = 30
        self._token = ""
        self._server_url = ""
        self._online = False
        self._online_rating = None
        self._online_rd = None
        self._online_stats = None
        self._online_stats_days = None
        self._online_rated = True
        self._practice_mode = False
        self._client_attempt_id = ""
        self._next_worker = None
        self._next_request_id = 0
        self._stats_worker = None
        self._stats_requested_days = None
        self._stats_refresh_pending = False
        self._attempt_worker = None
        self._vote_worker = None
        self._pending_attempts = load_outbox()
        self._attempts_paused = False
        self._attempt_retry_timer = QTimer(self)
        self._attempt_retry_timer.setSingleShot(True)
        self._attempt_retry_timer.timeout.connect(self._resume_attempts)
        self._hub_stats = None
        self._hub_stats_worker = None
        self._account_username = ""
        self._account_id = None
        self._account_id_worker = None
        self._account_id_attached = False
        self._account_id_checked = False
        self._auth_expired = False
        self._theme_filter = ""
        self._difficulty = "normal"
        self._auto_next = False
        self._streak = 0
        self._review_puzzles = []
        self._review_index = -1
        self._retry_mode = False
        self._game_workers = set()
        self._history_moves = []
        self._history_start_fen = None
        self._history_applied = False
        self._replay_moves = []
        self._replay_index = 0
        self._replay_timer = QTimer(self)
        self._replay_timer.setInterval(700)
        self._replay_timer.timeout.connect(self._replay_step)
        self._auto_next_timer = QTimer(self)
        self._auto_next_timer.setSingleShot(True)
        self._auto_next_timer.timeout.connect(self._next)
        self._challenge_mode = ""
        self._challenge_active = False
        self._challenge_paused = False
        self._challenge_remaining = 0
        self._challenge_solved = 0
        self._challenge_mistakes = 0
        self._challenge_target = 12
        self._challenge_timer = QTimer(self)
        self._challenge_timer.setInterval(1000)
        self._challenge_timer.timeout.connect(self._challenge_tick)

        self._hub = _HubView(self)
        self._train = _TrainView(self)
        self._library = _LibraryView(self)
        self._profile = _ProfileView(self)
        self._sound_target = self._train.board
        self._stack = QStackedWidget(self)
        for view in (self._hub, self._train, self._library, self._profile):
            self._stack.addWidget(view)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._stack)
        self._loading = _PuzzleLoadingOverlay(self)

        self._train.board.move_requested.connect(self._on_move_requested)
        self._train.analysis_requested.connect(self.analysis_requested.emit)
        self._hub.train_requested.connect(self._start_training)
        self._hub.library_requested.connect(self.show_library)
        self._hub.import_requested.connect(self._import_from_hub)
        self._hub.profile_requested.connect(self.show_profile)
        self._hub.collection_requested.connect(self._start_collection)
        self._hub.daily_requested.connect(self._start_daily)
        self._hub.practice_requested.connect(self._start_practice)
        self._hub.sign_in_requested.connect(self.sign_in_requested.emit)
        self._hub.difficulty_changed.connect(self._set_difficulty)
        self._hub.theme_filter_changed.connect(self._set_theme_filter)
        self._hub.auto_next_changed.connect(self._set_auto_next)
        self._hub.challenge_requested.connect(self._start_challenge_session)
        self._train.back_requested.connect(self._back_from_train)
        self._train.hint_requested.connect(self._show_hint)
        self._train.reveal_requested.connect(self._reveal_solution)
        self._train.next_requested.connect(self._next)
        self._train.vote_requested.connect(self._send_vote)
        self._library.back_requested.connect(self.show_hub)
        self._library.import_requested.connect(self._choose_file)
        self._library.delete_requested.connect(self._delete_collection)
        self._library.start_requested.connect(self._start_collection)
        self._library.prev_requested.connect(lambda: self._browse(-1))
        self._library.next_requested.connect(lambda: self._browse(1))
        self._library.jump_requested.connect(self._jump)
        self._library.selection_changed.connect(self._select_collection)
        self._profile.back_requested.connect(self.show_hub)
        self._profile.range_changed.connect(self._set_profile_range)
        self._profile.mistakes_requested.connect(self._start_mistakes)

        self._apply_icons()
        self.retranslate(self._language)
        self.refresh_collections()
        self.show_hub()

    def _apply_icons(self):
        self._train.apply_icons(self._theme)
        self._library.apply_icons(self._theme)
        self._profile.apply_icons(self._theme)

    def _find_collection(self, collection_id):
        for collection in self._collections:
            if collection.id == collection_id:
                return collection
        return None

    def refresh_collections(self, select_id=None):
        self._collections = [PuzzleCollection(meta) for meta in list_collections()]
        self._hub.set_collections(self._collections, self._language)
        self._library.set_collections(self._collections, select_id)
        if select_id:
            self._library.select_row(select_id)
        self._refresh_library()

    def _clear_retry_session(self):
        self._retry_mode = False
        self._train.clear_retry_session()

    def show_hub(self):
        self._auto_next_timer.stop()
        self._replay_timer.stop()
        self._clear_retry_session()
        self._leave_challenge()
        self._train_origin = "hub"
        self._practice_mode = False
        self._train.set_counter("")
        self._review_puzzles = []
        self._review_index = -1
        self._refresh_account()
        self.refresh_collections()
        self._hub.set_online(self._is_online(), self._online_rating)
        self._hub.set_notice(
            t("puzzle_online_signin_required", self._language) if self._auth_expired else ""
        )
        self._hub.set_train_enabled(True)
        self._stack.setCurrentWidget(self._hub)
        self._refresh_hub_stats()
        self._resume_attempts()

    def _preferred_collection(self):
        """User imports first, then the bundled sample."""
        preferred = None
        builtin = None
        for collection in self._collections:
            if collection.count == 0:
                continue
            if collection.builtin:
                if builtin is None:
                    builtin = collection
                continue
            if preferred is None:
                preferred = collection
        return preferred if preferred is not None else builtin

    def show_library(self):
        self.refresh_collections()
        if self._library_collection is None and self._collections:
            candidates = [item for item in self._collections if item.count > 0]
            selected = (candidates or self._collections)[0]
            self._select_collection(selected.id)
            self._library.select_row(selected.id)
        elif self._library_collection is not None:
            self._library.select_row(self._library_collection.id)
        self._stack.setCurrentWidget(self._library)

    def _import_from_hub(self):
        self.show_library()
        self._choose_file()

    def show_profile(self):
        self._refresh_account()
        if not self._is_online():
            self.show_hub()
            return
        self._profile.set_range(self._profile_days)
        if self._online_stats is not None and self._online_stats_days == self._profile_days:
            self._profile.refresh(self._online_stats, self._language)
            self._profile.set_notice("")
        else:
            self._profile.refresh({}, self._language)
            self._fetch_online_stats()
        self._stack.setCurrentWidget(self._profile)

    def _set_profile_range(self, days):
        self._profile_days = int(days)
        if not self._is_online():
            return
        self._online_stats = None
        self._set_loading(True)
        if self._stats_worker is not None and self._stats_worker.isRunning():
            self._stats_refresh_pending = True
        else:
            self._fetch_online_stats()

    def _set_loading(self, active):
        self._loading.set_loading(active)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._loading.setGeometry(self.rect())

    def hideEvent(self, event):
        self.suspend_active_puzzle()
        super().hideEvent(event)

    def suspend_active_puzzle(self):
        # Switching to another module must not let a timed challenge run down
        # (or auto-advance puzzles) behind the user's back.
        if self._challenge_active and self._challenge_timer.isActive():
            self._challenge_timer.stop()
            self._challenge_paused = True
        self._auto_next_timer.stop()
        self._replay_timer.stop()
        snapshot = self.unfinished_puzzle_snapshot()
        if snapshot is not None:
            self._suspended_elapsed_ms = snapshot["elapsed_ms"]
            save_unfinished_puzzle(snapshot, self._storage_base_dir)

    def showEvent(self, event):
        super().showEvent(event)
        self._start_resumed_puzzle_side_effects()

    def _clear_worker(self, kind, worker):
        if kind == "next" and self._next_worker is worker:
            self._next_worker = None
        elif kind == "stats" and self._stats_worker is worker:
            self._stats_worker = None
            if self._stats_refresh_pending:
                self._stats_refresh_pending = False
                self._fetch_online_stats()
        elif kind == "hub_stats" and self._hub_stats_worker is worker:
            self._hub_stats_worker = None
        elif kind == "attempt" and self._attempt_worker is worker:
            self._attempt_worker = None
        elif kind == "vote" and self._vote_worker is worker:
            self._vote_worker = None
        elif kind == "me" and self._account_id_worker is worker:
            self._account_id_worker = None
        worker.deleteLater()

    def _start_collection(self, collection_id, index=None):
        collection = self._find_collection(collection_id)
        if collection is None:
            return
        self._leave_challenge()
        self._start_collection_object(collection, index=index)

    def _start_collection_object(self, collection, index=None, origin=None):
        if collection is None or collection.count == 0:
            self.show_library()
            self._library.set_status(t("puzzle_status_bad_data", self._language))
            return
        if origin is None:
            from_library = self._stack.currentWidget() is self._library
            origin = "library" if from_library else "hub"
        # A local session supersedes any online puzzle still being fetched.
        self._next_request_id += 1
        self._set_loading(False)
        self._online = False
        self._online_rated = True
        self._practice_mode = False
        self._clear_retry_session()
        self._review_puzzles = []
        self._review_index = -1
        self._streak = 0
        self._collection = collection
        self._solved_keys = solved_keys(collection)
        self._train_origin = origin
        if index is None:
            target = self._library_index if origin == "library" else self._start_index()
        else:
            target = index
        target = max(0, min(int(target), collection.count - 1))
        if not self._load_puzzle(target):
            if origin == "library":
                self.show_library()
                self._library.set_status(t("puzzle_status_bad_data", self._language))
            else:
                self.show_hub()
                self._hub.set_notice(t("puzzle_status_bad_data", self._language))
            return
        self._stack.setCurrentWidget(self._train)

    def _start_index(self):
        if self._collection is None:
            return 0
        for index, puzzle in self._collection.iter_from():
            if puzzle_key(puzzle) not in self._solved_keys:
                return index
        return 0

    def _load_puzzle(self, index):
        if self._collection is None:
            return False
        self._online = False
        count = self._collection.count
        if count <= 0:
            self._show_bad_puzzle()
            return False
        start = max(0, min(int(index), count - 1))
        target = start
        while target < count:
            puzzle = self._collection.get(target)
            if self._activate_puzzle(puzzle):
                break
            target += 1
        else:
            self._show_bad_puzzle()
            return False
        self._index = target
        self._train.set_session_info(
            _collection_name(self._collection, self._language),
            target,
            count,
            self._session.human_color,
        )
        if target != start:
            self._train.set_notice(
                t(
                    "puzzle_status_skipped",
                    self._language,
                    count=target - start,
                )
            )
        self._train.set_next_enabled(True)
        self._library.set_current(self._library_collection, self._library_index)
        self._start_challenge()
        return True

    def _show_bad_puzzle(self):
        self._clear_board()
        self._puzzle = None
        self._session = None
        self._train.hide_result()
        self._train.set_prompt(t("puzzle_status_bad_data", self._language))

    def _clear_board(self):
        self._train.board.clear()
        self._train.set_line("")

    def _activate_puzzle(self, puzzle):
        self._reset_attempt_state()
        self._history_moves = []
        self._history_start_fen = None
        self._history_applied = False
        self._puzzle = None
        self._session = None
        if not isinstance(puzzle, dict) or not puzzle.get("fen"):
            self._clear_board()
            self._train.hide_result()
            return False
        fen = puzzle.get("fen", "")
        moves = puzzle.get("moves", [])
        opponent_first = bool(puzzle.get("opponent_first"))
        if not validate_puzzle(fen, moves, opponent_first):
            self._clear_board()
            self._train.hide_result()
            return False
        try:
            session = PuzzleSession(fen, moves, opponent_first)
        except (ValueError, TypeError):
            self._clear_board()
            self._train.hide_result()
            return False
        self._puzzle = puzzle
        self._session = session
        self._started_at = time.monotonic()
        self._auto_next_timer.stop()
        self._replay_timer.stop()
        self._replay_moves = []
        board = self._train.board
        board.set_start_fen(fen)
        board.set_interactive(True, session.human_color)
        self._train.set_puzzle_info(puzzle.get("rating"))
        self._train.set_vote_enabled(
            bool(self._online and self._token and str(puzzle.get("id") or "").strip())
        )
        self._sync_board(animate=False)
        self._train.hide_result()
        self._train.set_notice("")
        self._client_attempt_id = uuid.uuid4().hex
        if self._online:
            self._load_game_history(puzzle)
        return True

    def _reset_attempt_state(self):
        self._attempt_recorded = False
        self._hinted = False
        self._revealing = False
        self._last_duration_ms = 0
        self._suspended_elapsed_ms = None

    def _sync_board(self, animate=False):
        if self._session is None:
            self._train.board.clear()
            self._train.set_line("")
            return
        moves = list(self._session.applied_moves)
        if self._history_applied:
            moves = self._history_moves + moves
        self._train.board.set_moves(moves, animate=animate)
        self._train.set_line(self._train.board.line_pgn())

    def _show_wrong_move(self, move):
        session = self._session
        if session is None:
            return
        moves = list(session.applied_moves)
        if self._history_applied:
            moves = self._history_moves + moves
        self._train.board.set_moves(moves + [move], animate=True)
        self._train.set_line(self._train.board.line_pgn())
        self._train.board.set_interactive(False, session.human_color)
        QTimer.singleShot(800, lambda s=session: self._revert_wrong_move(s))

    def _revert_wrong_move(self, session):
        if session is not self._session:
            return
        if self._stack.currentWidget() is not self._train:
            return
        if self._revealing:
            return
        self._sync_board(animate=False)
        self._train.board.set_interactive(True, session.human_color)

    def _load_game_history(self, puzzle):
        # Only puzzles served by our own catalogue are online. Local files hold
        # just the puzzle line, so fetching their source game from Lichess would
        # make "local" collections depend on the network (and leak which
        # puzzles were opened). Offline training must stay fully offline.
        if not self._online:
            return
        puzzle_id = str(puzzle.get("id") or "").strip()
        if not puzzle_id:
            return
        worker = PuzzleGameWorker(
            puzzle_id,
            puzzle.get("fen", ""),
            bool(puzzle.get("opponent_first")),
            parent=self,
        )
        self._game_workers.add(worker)
        worker.done.connect(self._on_game_history)
        worker.finished.connect(lambda w=worker: self._finish_game_worker(w))
        worker.start()

    def _finish_game_worker(self, worker):
        self._game_workers.discard(worker)
        worker.deleteLater()

    def _on_game_history(self, puzzle_id, moves, start_fen):
        if self._puzzle is None:
            return
        if str(self._puzzle.get("id") or "").strip() != puzzle_id:
            return
        if not moves:
            return
        if self._puzzle.get("opponent_first") and moves:
            moves = moves[:-1]
        if not self._history_is_legal(start_fen, moves):
            return
        self._history_moves = list(moves)
        self._history_start_fen = start_fen or None
        self._history_applied = True
        self._train.board.set_start_fen(self._history_start_fen)
        self._sync_board(animate=False)

    def _history_is_legal(self, start_fen, moves):
        if self._session is None or self._puzzle is None:
            return False
        try:
            board = RulesBoard(start_fen) if start_fen else RulesBoard()
            for move in moves:
                if move not in board.legal_moves:
                    return False
                board.push(move)
            solution = [Move.from_uci(str(uci)) for uci in (self._puzzle.get("moves") or [])]
        except (TypeError, ValueError):
            return False
        if self._puzzle.get("opponent_first"):
            if not solution or solution[0] not in board.legal_moves:
                return False
            board.push(solution[0])
            solution = solution[1:]
        for move in solution:
            if move not in board.legal_moves:
                return False
            board.push(move)
        return True

    def _on_move_requested(self, from_square, to_square):
        session = self._session
        if session is None or session.solved or not session.is_human_turn or self._revealing:
            self._train.board.clear_selection()
            return
        expected_index = len(session.applied_moves)
        if self._history_applied:
            expected_index += len(self._history_moves)
        if self._train.board.index != expected_index:
            self._train.board.last()
            self._train.board.clear_selection()
            return
        move = Move(from_square, to_square)
        piece = session.board.piece_at(from_square)
        if piece is not None and piece.piece_type == PAWN and square_rank(to_square) in (0, 7):
            promotion = self._train.board.promotion_choice(to_square, piece.color)
            if promotion is None:
                self._train.board.clear_selection()
                return
            move = Move(from_square, to_square, promotion=promotion)
        if move not in session.board.legal_moves:
            self._train.board.clear_selection()
            return
        status = session.play(move)
        self._train.board.clear_selection()
        if status == "wrong":
            self._streak = 0
            self._record_attempt("failed")
            if self._challenge_active and self._challenge_mode == "storm":
                self._challenge_mistakes += 1
                self._update_challenge_label()
                if self._challenge_mistakes >= 3:
                    self._end_challenge()
                    return
            self._show_wrong_move(move)
            self._train.show_wrong()
            return
        self._sync_board(animate=True)
        if session.solved:
            self._finish_solved()
        else:
            self._save_unfinished_puzzle()
            self._train.show_correct()
            self._schedule_opponent_reply(session)

    def _schedule_opponent_reply(self, session):
        QTimer.singleShot(220, lambda s=session: self._play_reply_if_visible(s))

    def _play_reply_if_visible(self, session):
        if self.isVisible():
            self._play_reply(session)

    def _play_reply(self, session):
        if self._stack.currentWidget() is not self._train:
            return
        if session is not self._session or session.solved or self._revealing:
            return
        if session.opponent_reply() is None:
            return
        self._sync_board(animate=True)
        if session.solved:
            self._finish_solved()
        else:
            self._save_unfinished_puzzle()

    def _finish_solved(self):
        if not self._attempt_recorded:
            self._streak += 1
        if self._challenge_active:
            self._challenge_solved += 1
            self._update_challenge_label()
        self._record_attempt("solved")
        self._mark_current_solved()
        self._train.show_result(
            "solved",
            t("puzzle_train_solved_title", self._language),
            "",
        )
        self._train.set_next_enabled(True)
        if self._auto_next:
            self._auto_next_timer.start(1500)

    def _show_hint(self):
        if self._session is None or self._session.solved or not self._session.is_human_turn:
            return
        uci = self._session.expected_move
        if not uci:
            return
        self._hinted = True
        self._train.board.set_hint(uci)
        self._save_unfinished_puzzle()

    def _reveal_solution(self):
        session = self._session
        if session is None or session.solved or self._revealing:
            return
        if not session.is_human_turn:
            return
        already_failed = self._attempt_recorded
        self._streak = 0
        self._revealing = True
        if not already_failed:
            self._record_attempt("failed")
        if self._challenge_active and self._challenge_mode == "storm" and not already_failed:
            self._challenge_mistakes += 1
            self._update_challenge_label()
            if self._challenge_mistakes >= 3:
                self._revealing = False
                self._end_challenge()
                return
        self._train.set_solving(False)
        self._auto_play_step(session)

    def _auto_play_step(self, session):
        if self._stack.currentWidget() is not self._train:
            return
        if session is not self._session or self._revealing is False:
            return
        if session.solved:
            self._train.show_result(
                "revealed",
                t("puzzle_train_revealed_title", self._language),
                "",
            )
            return
        if session.is_human_turn:
            expected = session.expected_move
            if not expected:
                return
            try:
                move = Move.from_uci(expected)
            except ValueError:
                return
            if session.play(move) == "wrong":
                return
        elif session.opponent_reply() is None:
            return
        self._sync_board(animate=True)
        if session.solved:
            self._train.show_result(
                "revealed",
                t("puzzle_train_revealed_title", self._language),
                "",
            )
            return
        QTimer.singleShot(320, lambda s=session: self._auto_play_step(s))

    def _retry(self):
        if self._online and self._puzzle is not None:
            self._load_online_puzzle(
                {
                    "puzzle": self._puzzle,
                    "rating": self._online_rating,
                    "rd": self._online_rd,
                },
                rated=False,
                origin=self._train_origin,
            )
        elif self._puzzle is not None:
            self._load_puzzle(self._index)

    def _replay_solution(self):
        if not self._puzzle or self._session is None:
            return
        moves = [str(move) for move in (self._puzzle.get("moves") or [])]
        if not moves:
            return
        self._auto_next_timer.stop()
        self._replay_timer.stop()
        history = [move.uci() for move in self._history_moves] if self._history_applied else []
        self._replay_moves = history + moves
        self._replay_index = len(history)
        self._train.board.set_interactive(False, self._session.human_color)
        start_fen = (
            self._history_start_fen if self._history_applied else self._puzzle.get("fen", "")
        )
        self._train.board.set_start_fen(start_fen)
        if history:
            self._train.board.set_moves(history, index=len(history))
            self._train.set_line(self._train.board.line_pgn())
        self._replay_timer.start()

    def _replay_step(self):
        if self._replay_index >= len(self._replay_moves):
            self._replay_timer.stop()
            return
        self._replay_index += 1
        self._train.board.set_moves(self._replay_moves[: self._replay_index], animate=True)
        self._train.set_line(self._train.board.line_pgn())
        if self._replay_index >= len(self._replay_moves):
            self._replay_timer.stop()

    def _next(self):
        self._auto_next_timer.stop()
        if self._review_puzzles:
            self._review_index += 1
            self._load_review_puzzle()
            return
        if self._online:
            if self._practice_mode:
                self._start_practice()
            else:
                self._start_online_training()
            return
        if self._collection is None:
            self.show_hub()
            return
        if self._index + 1 < self._collection.count and self._load_puzzle(self._index + 1):
            return
        self._show_train_origin()

    def _show_train_origin(self):
        if self._train_origin == "library":
            self.show_library()
        elif self._train_origin == "profile":
            self.show_profile()
        else:
            self.show_hub()

    def _back_from_train(self):
        self._save_unfinished_puzzle()
        self._auto_next_timer.stop()
        self._replay_timer.stop()
        self._stop_challenge()
        self._train.set_counter("")
        self._clear_retry_session()
        self._review_puzzles = []
        self._review_index = -1
        if self._online:
            self._forget_online_puzzle_memory()
        self._show_train_origin()

    def _mark_current_solved(self):
        if self._collection is None or self._puzzle is None:
            return
        key = puzzle_key(self._puzzle)
        if not key or key in self._solved_keys:
            return
        self._solved_keys.add(key)
        mark_solved_key(self._collection.id, key)

    def retranslate(self, language):
        self._language = language
        self._train.retranslate(language)
        self._train.board.retranslate(language)
        self._hub.retranslate(language)
        self._library.retranslate(language)
        self._profile.retranslate(language)
        if self._session is not None and self._online:
            self._train.set_online_info(
                t(
                    "puzzle_online_mode" if self._online_rated else "puzzle_online_practice",
                    language,
                ),
                self._online_rating if self._online_rated else None,
            )
            self._train.set_turn(self._session.human_color)
        elif self._session is not None and self._collection is not None:
            self._train.set_session_info(
                _collection_name(self._collection, language),
                self._index,
                self._collection.count,
                self._session.human_color,
            )
        self._hub.set_collections(self._collections, language)
        self._library.set_collections(
            self._collections,
            self._library_collection.id if self._library_collection else None,
        )
        self._refresh_library()

    def set_theme(self, theme):
        self._theme = theme
        self._train.set_theme(theme)
        self._hub.apply_icons(theme)
        self._library.apply_icons(theme)
        self._profile.apply_icons(theme)
        self._loading.set_theme(theme)

    def set_piece_set(self, name):
        self._hub.set_piece_set(name)
        self._train.set_piece_set(name)

    def set_board_theme(self, name):
        self._hub.set_board_theme(name)
        self._train.set_board_theme(name)

    def shutdown(self):
        self._set_loading(False)
        for timer in (
            self._challenge_timer,
            self._attempt_retry_timer,
            self._auto_next_timer,
            self._replay_timer,
        ):
            timer.stop()
        for name in (
            "_import_worker",
            "_next_worker",
            "_stats_worker",
            "_hub_stats_worker",
            "_attempt_worker",
            "_vote_worker",
            "_account_id_worker",
        ):
            worker = getattr(self, name)
            setattr(self, name, None)
            if worker is None or not worker.isRunning():
                continue
            if name == "_import_worker" and hasattr(worker, "cancel"):
                worker.cancel()
            _stop_worker(worker, 1000 if name == "_import_worker" else 100)
        for worker in list(self._game_workers):
            _stop_worker(worker)
        self._game_workers.clear()


def _stop_worker(worker, wait_ms=100):
    """Stop a thread quickly; waiting for a dead network can freeze the close."""
    if worker is None or not worker.isRunning():
        return
    worker.wait(wait_ms)
    if worker.isRunning():
        worker.terminate()
        worker.wait(500)
    if worker.isRunning():
        _keep_worker_alive(worker)


def _keep_worker_alive(worker):
    worker.setParent(None)
    _LINGERING_WORKERS.add(worker)
    worker.finished.connect(lambda: _LINGERING_WORKERS.discard(worker))
