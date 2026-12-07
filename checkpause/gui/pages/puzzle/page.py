import time
import uuid
from datetime import UTC, datetime

import chess
from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QMessageBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from checkpause.core.puzzle import PuzzleSession, validate_puzzle
from checkpause.data.puzzles import (
    MISTAKES_ID,
    PuzzleCollection,
    PuzzleListCollection,
    append_outbox,
    attach_outbox_account_id,
    delete_collection,
    list_collections,
    load_outbox,
    mark_solved_key,
    mistake_puzzles,
    puzzle_key,
    record_attempt,
    remove_outbox,
    solved_keys,
)
from checkpause.data.settings import get_account, get_server_url, save_account
from checkpause.gui.pages.puzzle.hub_view import _HubView
from checkpause.gui.pages.puzzle.library_view import _LibraryView
from checkpause.gui.pages.puzzle.profile_view import _ProfileView
from checkpause.gui.pages.puzzle.shared import _collection_name
from checkpause.gui.pages.puzzle.train_view import _TrainView
from checkpause.gui.theme import LIGHT
from checkpause.gui.workers import PuzzleGameWorker, PuzzleImportWorker, PuzzleOnlineWorker
from checkpause.i18n import t

# A worker that outlives a closing window must stay referenced, otherwise Qt
# destroys a running QThread and aborts the process.
_LINGERING_WORKERS = set()


class PuzzlePage(QWidget):
    sign_in_requested = Signal()
    analysis_requested = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._language = "zh-CN"
        self._theme = LIGHT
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
        self._stack = QStackedWidget(self)
        for view in (self._hub, self._train, self._library, self._profile):
            self._stack.addWidget(view)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._stack)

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

    def _refresh_account(self):
        account = get_account()
        token = str(account.get("token") or "").strip()
        if token != self._token:
            self._online_stats = None
            self._online_stats_days = None
            self._hub_stats = None
            self._auth_expired = False
            self._account_id_attached = False
            self._account_id_checked = False
        self._token = token
        self._account_username = str(account.get("username") or "").strip().lower()
        self._account_id = account.get("id")
        self._server_url = get_server_url()
        if not self._token:
            self._online = False
            self._online_rating = None
            self._online_rd = None
        else:
            self._ensure_account_id()

    def _ensure_account_id(self):
        """Backfill the stable id for accounts saved before it existed."""
        if self._account_id is not None:
            if not self._account_id_attached:
                attach_outbox_account_id(self._account_id, self._account_username)
                self._account_id_attached = True
            return
        if self._account_id_checked or not self._token or not self._server_url:
            return
        if self._account_id_worker is not None and self._account_id_worker.isRunning():
            return
        worker = PuzzleOnlineWorker(
            "me",
            self._server_url,
            self._token,
            self._language,
            {},
            self,
        )
        self._account_id_worker = worker
        worker.done.connect(self._on_account_id_done)
        worker.failed.connect(self._on_account_id_failed)
        worker.finished.connect(lambda w=worker: self._clear_worker("me", w))
        worker.start()

    def _on_account_id_done(self, _action, result):
        self._account_id_checked = True
        account_id = result.get("id") if isinstance(result, dict) else None
        if account_id is None:
            return
        try:
            account_id = int(account_id)
        except (TypeError, ValueError):
            return
        self._account_id = account_id
        self._account_username = str(result.get("username") or self._account_username).lower()
        save_account(
            result.get("username", self._account_username),
            self._token,
            result.get("balance"),
            account_id,
        )
        attach_outbox_account_id(account_id, self._account_username)
        self._account_id_attached = True

    def _on_account_id_failed(self, _action, _message, _code):
        self._account_id_checked = True

    def _is_online(self):
        return bool(self._token and self._server_url and not self._auth_expired)

    def refresh_account(self):
        """Re-read the saved account after the sign-in dialog changed it."""
        self._refresh_account()
        current = self._stack.currentWidget()
        if current is self._hub or (
            not self._is_online() and current in (self._profile, self._train)
        ):
            self.show_hub()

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
        self._profile.set_notice(t("puzzle_online_loading", self._language))
        if self._stats_worker is not None and self._stats_worker.isRunning():
            self._stats_refresh_pending = True
        else:
            self._fetch_online_stats()

    def _start_training(self):
        self._leave_challenge()
        self._refresh_account()
        if self._is_online():
            self._start_online_training()
            return
        self._start_local_training()

    def _start_local_training(self):
        self._clear_retry_session()
        preferred = self._preferred_collection()
        if preferred is None:
            self.show_library()
            self._library.set_status(t("puzzle_empty", self._language))
            return
        self._start_collection_object(preferred)

    def _start_mistakes(self):
        self._leave_challenge()
        self._refresh_account()
        self._profile.set_notice("")
        if self._is_online():
            self._profile.set_retry_busy(True)
            self._profile.set_notice(t("puzzle_online_retry_loading", self._language))
            self._start_online_retry()
            return
        self._start_local_mistakes()

    def _start_local_mistakes(self):
        self._profile.set_retry_busy(False)
        failed = mistake_puzzles()
        if not failed:
            QMessageBox.information(
                self,
                t("puzzle_home_mistakes", self._language),
                t("puzzle_mistakes_empty", self._language),
            )
            return
        collection = PuzzleListCollection(
            {
                "id": MISTAKES_ID,
                "name": "",
                "format": "memory",
                "count": len(failed),
            },
            failed,
        )
        self._start_collection_object(collection, index=0, origin="profile")

    def _start_online_training(self):
        self._practice_mode = False
        self._clear_retry_session()
        self._review_puzzles = []
        self._review_index = -1
        self._streak = 0
        self._start_online_request(
            "next",
            {"theme": self._theme_filter, "difficulty": self._difficulty},
            t("puzzle_online_loading", self._language),
        )

    def _start_online_retry(self):
        self._practice_mode = False
        self._clear_retry_session()
        self._streak = 0
        self._start_online_request(
            "retry_list",
            {},
            t("puzzle_online_retry_loading", self._language),
        )

    def _set_difficulty(self, value):
        self._difficulty = value if value in ("easy", "normal", "hard") else "normal"

    def _set_theme_filter(self, value):
        self._theme_filter = str(value or "")

    def _set_auto_next(self, enabled):
        self._auto_next = bool(enabled)

    def _start_challenge_session(self, mode):
        self._challenge_mode = mode if mode in ("storm", "racer") else ""
        self._refresh_account()
        if self._is_online():
            self._start_online_training()
        else:
            self._start_local_training()

    def _leave_challenge(self):
        if self._challenge_active:
            self._stop_challenge()
            self._train.set_counter("")
        self._challenge_mode = ""

    def _start_challenge(self):
        if not self._challenge_mode or self._challenge_active:
            return
        self._challenge_active = True
        self._challenge_paused = False
        self._challenge_remaining = 180 if self._challenge_mode == "storm" else 60
        self._challenge_solved = 0
        self._challenge_mistakes = 0
        self._challenge_target = 12
        self._challenge_timer.start()
        self._update_challenge_label()

    def _challenge_time(self):
        minutes, seconds = divmod(max(0, self._challenge_remaining), 60)
        return f"{minutes}:{seconds:02d}"

    def _update_challenge_label(self):
        if self._challenge_mode == "storm":
            text = t(
                "puzzle_train_storm_time",
                self._language,
                time=self._challenge_time(),
                mistakes=self._challenge_mistakes,
            )
        else:
            text = t(
                "puzzle_train_racer_time",
                self._language,
                time=self._challenge_time(),
                solved=self._challenge_solved,
                target=self._challenge_target,
            )
        self._train.set_counter(text)

    def _challenge_tick(self):
        self._challenge_remaining -= 1
        self._update_challenge_label()
        if self._challenge_remaining <= 0:
            self._end_challenge()

    def _end_challenge(self):
        mode = self._challenge_mode
        self._stop_challenge()
        self._challenge_mode = ""
        self._auto_next_timer.stop()
        self._train.set_counter("")
        self._train.set_solving(False)
        if self._session is not None:
            self._train.board.set_interactive(False, self._session.human_color)
        if mode == "racer":
            outcome = t(
                "puzzle_train_racer_win"
                if self._challenge_solved >= self._challenge_target
                else "puzzle_train_racer_lose",
                self._language,
            )
            self._train.show_result(
                "challenge",
                t("puzzle_train_racer_title", self._language),
                t(
                    "puzzle_train_racer_detail",
                    self._language,
                    solved=self._challenge_solved,
                    target=self._challenge_target,
                    result=outcome,
                ),
            )
        else:
            self._train.show_result(
                "challenge",
                t("puzzle_train_storm_title", self._language),
                t(
                    "puzzle_train_storm_detail",
                    self._language,
                    solved=self._challenge_solved,
                    mistakes=self._challenge_mistakes,
                ),
            )
        self._train.set_next_enabled(True)

    def _stop_challenge(self):
        self._challenge_timer.stop()
        self._challenge_active = False
        self._challenge_paused = False

    def hideEvent(self, event):
        # Switching to another module must not let a timed challenge run down
        # (or auto-advance puzzles) behind the user's back.
        if self._challenge_active and self._challenge_timer.isActive():
            self._challenge_timer.stop()
            self._challenge_paused = True
        self._auto_next_timer.stop()
        self._replay_timer.stop()
        super().hideEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        if self._challenge_active and self._challenge_paused:
            self._challenge_paused = False
            self._challenge_timer.start()

    def _start_daily(self):
        self._leave_challenge()
        self._clear_retry_session()
        self._practice_mode = False
        self._review_puzzles = []
        self._review_index = -1
        self._streak = 0
        self._start_online_request(
            "daily",
            {"difficulty": self._difficulty},
            t("puzzle_online_daily_loading", self._language),
        )

    def _start_practice(self):
        self._leave_challenge()
        self._refresh_account()
        if not self._is_online():
            self._start_local_training()
            return
        self._practice_mode = True
        self._clear_retry_session()
        self._review_puzzles = []
        self._review_index = -1
        self._streak = 0
        self._start_online_request(
            "practice",
            {"theme": self._theme_filter, "difficulty": self._difficulty},
            t("puzzle_online_practice_loading", self._language),
        )

    def _start_online_request(self, action, payload, notice):
        if self._next_worker is not None and self._next_worker.isRunning():
            if self._stack.currentWidget() is self._train:
                self._train.set_notice(notice)
            return
        self._hub.set_train_enabled(False)
        self._hub.set_notice(notice)
        if self._stack.currentWidget() is self._train:
            self._train.set_notice(notice)
        worker = PuzzleOnlineWorker(
            action,
            self._server_url,
            self._token,
            self._language,
            payload,
            self,
        )
        self._next_request_id += 1
        request_id = self._next_request_id
        self._next_worker = worker
        worker.done.connect(
            lambda action, result, rid=request_id: self._on_online_next_done(action, result, rid)
        )
        worker.failed.connect(
            lambda action, message, code, rid=request_id: self._on_online_next_failed(
                action, message, code, rid
            )
        )
        worker.finished.connect(lambda w=worker: self._clear_worker("next", w))
        worker.start()

    def _on_online_next_done(self, action, result, request_id):
        if request_id != self._next_request_id:
            return
        self._hub.set_train_enabled(True)
        self._hub.set_notice("")
        self._profile.set_retry_busy(False)
        if action in ("retry", "retry_list"):
            self._profile.set_notice("")
        if not self.isVisible() or self._stack.currentWidget() not in (
            self._hub,
            self._train,
            self._profile,
        ):
            return
        if action == "retry_list":
            self._retry_mode = True
            self._review_puzzles = result.get("puzzles") or []
            self._review_index = 0
            self._online_rating = result.get("rating", self._online_rating)
            self._online_rd = result.get("rd", self._online_rd)
            if not self._review_puzzles:
                self._retry_mode = False
                self._review_index = -1
                self._profile.set_notice(t("puzzle_mistakes_empty", self._language))
                return
            self._load_review_puzzle()
            return
        if action == "solved":
            self._review_puzzles = result.get("puzzles") or []
            self._review_index = 0
            if not self._review_puzzles:
                self._hub.set_notice(t("puzzle_online_solved_empty", self._language))
                return
            self._load_review_puzzle()
            return
        self._review_puzzles = []
        self._review_index = -1
        self._load_online_puzzle(result, rated=action not in ("retry", "practice"))

    def _load_review_puzzle(self):
        if not (0 <= self._review_index < len(self._review_puzzles)):
            if self._retry_mode:
                self._clear_retry_session()
                self.show_profile()
                return
            self._hub.set_notice(t("puzzle_online_solved_empty", self._language))
            self.show_hub()
            return
        entry = self._review_puzzles[self._review_index]
        puzzle = entry.get("puzzle") if isinstance(entry, dict) else None
        if not isinstance(puzzle, dict):
            self._review_index += 1
            self._load_review_puzzle()
            return
        self._load_online_puzzle(
            {"puzzle": puzzle, "rating": self._online_rating, "rd": self._online_rd},
            rated=False,
            origin="profile" if self._retry_mode else "hub",
        )
        if self._retry_mode:
            self._train.set_retry_session(
                self._review_index + 1,
                len(self._review_puzzles),
            )

    def _on_online_next_failed(self, action, message, code, request_id):
        if request_id != self._next_request_id:
            return
        self._hub.set_train_enabled(True)
        self._profile.set_retry_busy(False)
        if code in ("missing_token", "unknown_token"):
            self._mark_online_expired()
        if action == "solved":
            self._hub.set_notice(t("puzzle_online_solved_empty", self._language))
            return
        if action == "daily":
            self._hub.set_notice(message)
            return
        if action in ("retry", "retry_list") and code == "no_mistakes":
            if self._stack.currentWidget() is self._profile:
                self._profile.set_notice(message)
            else:
                self._hub.set_notice(message)
            return
        if not self.isVisible() or self._stack.currentWidget() not in (
            self._hub,
            self._train,
            self._profile,
        ):
            return
        current = self._stack.currentWidget()
        if current is self._profile:
            self._profile.set_notice(message)
        elif current is self._train:
            self._train.set_notice(message)
        else:
            self._hub.set_notice(message)

    def _load_online_puzzle(self, result, rated=True, origin="hub"):
        puzzle = result.get("puzzle") if isinstance(result, dict) else None
        if not isinstance(puzzle, dict) or not puzzle.get("fen"):
            self.show_hub()
            self._hub.set_notice(t("puzzle_status_bad_data", self._language))
            return
        self._refresh_account()
        self._online = True
        self._online_rated = bool(rated)
        self._train_origin = origin
        self._online_rating = result.get("rating")
        self._online_rd = result.get("rd")
        self._collection = None
        self._solved_keys = set()
        if not self._activate_puzzle(puzzle):
            self.show_hub()
            self._hub.set_notice(t("puzzle_status_bad_data", self._language))
            return
        self._train.set_online_info(
            t(
                "puzzle_online_mode" if self._online_rated else "puzzle_online_practice",
                self._language,
            ),
            self._online_rating if self._online_rated else None,
        )
        self._train.set_turn(self._session.human_color)
        self._train.set_notice("")
        self._train.set_next_enabled(True)
        self._hub.set_online(True, self._online_rating)
        self._stack.setCurrentWidget(self._train)
        self._start_challenge()

    def _refresh_hub_stats(self):
        if not self._is_online():
            return
        if self._hub_stats_worker is not None and self._hub_stats_worker.isRunning():
            return
        worker = PuzzleOnlineWorker(
            "stats",
            self._server_url,
            self._token,
            self._language,
            {"days": 365},
            self,
        )
        self._hub_stats_worker = worker
        worker.done.connect(self._on_hub_stats_done)
        worker.failed.connect(self._on_hub_stats_failed)
        worker.finished.connect(lambda w=worker: self._clear_worker("hub_stats", w))
        worker.start()

    def _on_hub_stats_done(self, _action, result):
        self._hub_stats = result
        self._online_rating = result.get("rating", self._online_rating)
        self._hub.set_online(True, self._online_rating)

    def _on_hub_stats_failed(self, _action, _message, code):
        if code in ("missing_token", "unknown_token"):
            self._mark_online_expired()
            return
        # Keep the local numbers on screen; the profile page explains in detail.
        self._hub.set_online(self._is_online(), self._online_rating)

    def _mark_online_expired(self):
        self._auth_expired = True
        self._online = False
        self._practice_mode = False
        self._online_rating = None
        self._online_rd = None
        self._hub_stats = None
        self._hub.set_online(False)
        self._hub.set_notice(t("puzzle_online_signin_required", self._language))
        self._train.set_notice(t("puzzle_online_signin_required", self._language))
        if self._stack.currentWidget() in (self._profile, self._train):
            self.show_hub()

    def _fetch_online_stats(self):
        if self._stats_worker is not None and self._stats_worker.isRunning():
            return
        self._stats_refresh_pending = False
        self._profile.set_notice(t("puzzle_online_loading", self._language))
        self._stats_requested_days = self._profile_days
        worker = PuzzleOnlineWorker(
            "stats",
            self._server_url,
            self._token,
            self._language,
            {"days": self._profile_days},
            self,
        )
        self._stats_worker = worker
        worker.done.connect(self._on_online_stats_done)
        worker.failed.connect(self._on_online_stats_failed)
        worker.finished.connect(lambda w=worker: self._clear_worker("stats", w))
        worker.start()

    def _on_online_stats_done(self, _action, result):
        days = self._stats_requested_days
        if days != self._profile_days:
            return
        self._online_stats = result
        self._online_stats_days = days
        self._online_rating = result.get("rating")
        self._profile.refresh(result, self._language)
        self._profile.set_notice("")
        self._hub.set_online(True, self._online_rating)

    def _on_online_stats_failed(self, _action, _message, code):
        if self._stats_requested_days != self._profile_days:
            return
        if code in ("missing_token", "unknown_token"):
            self._mark_online_expired()
            return
        self._profile.set_notice(t("puzzle_online_profile_failed", self._language))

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
            board = chess.Board(start_fen) if start_fen else chess.Board()
            for move in moves:
                if move not in board.legal_moves:
                    return False
                board.push(move)
            solution = [chess.Move.from_uci(str(uci)) for uci in (self._puzzle.get("moves") or [])]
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

    def _record_attempt(self, result):
        if self._attempt_recorded or self._puzzle is None:
            return
        self._attempt_recorded = True
        self._last_duration_ms = int((time.monotonic() - self._started_at) * 1000)
        source_id = self._collection.id if self._collection is not None else ""
        record_attempt(
            self._puzzle,
            result,
            source_id=source_id,
            duration_ms=self._last_duration_ms,
            hinted=self._hinted,
            rated=bool(self._online and self._online_rated),
        )
        if self._online:
            self._queue_online_attempt(result)

    def _send_vote(self, value):
        if not self._online or not self._token or not self._server_url or self._puzzle is None:
            return
        puzzle_id = str(self._puzzle.get("id") or "").strip()
        if not puzzle_id:
            return
        if self._vote_worker is not None and self._vote_worker.isRunning():
            return
        worker = PuzzleOnlineWorker(
            "vote",
            self._server_url,
            self._token,
            self._language,
            {"puzzle_id": puzzle_id, "vote": value},
            self,
        )
        self._vote_worker = worker
        worker.failed.connect(self._on_vote_failed)
        worker.finished.connect(lambda w=worker: self._clear_worker("vote", w))
        worker.start()

    def _on_vote_failed(self, _action, _message, _code):
        self._train.set_notice(t("puzzle_vote_failed", self._language))

    def _queue_online_attempt(self, result):
        # A dead session must not throw away the attempt: the outbox is scoped
        # to this account, and a later sign-in can still upload it.
        if not self._client_attempt_id or not self._token or not self._server_url:
            return
        puzzle_id = str(self._puzzle.get("id") or "").strip()
        if not puzzle_id:
            return
        entry = {
            "puzzle_id": puzzle_id,
            "result": result,
            "duration_ms": self._last_duration_ms,
            "hinted": self._hinted,
            "rated": self._online_rated,
            "client_attempt_id": self._client_attempt_id,
            "account": self._account_username,
            "account_id": self._account_id,
            "server_url": self._server_url,
            "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        }
        # Written before the request, so closing the app or losing the network
        # cannot turn a recorded session into a silent gap in the rating.
        append_outbox(entry)
        if not any(
            item.get("client_attempt_id") == entry["client_attempt_id"]
            for item in self._pending_attempts
        ):
            self._pending_attempts.append(entry)
        self._drain_attempts()

    def _next_pending_attempt(self):
        server_url = self._server_url.rstrip("/")
        for entry in self._pending_attempts:
            entry_account_id = str(entry.get("account_id") or "").strip()
            if self._account_id is not None and entry_account_id:
                if entry_account_id != str(self._account_id):
                    continue
            elif str(entry.get("account") or "").lower() != self._account_username:
                continue
            if str(entry.get("server_url") or "").strip().rstrip("/") != server_url:
                continue
            return entry
        return None

    def _drain_attempts(self):
        if self._attempts_paused or not self._is_online():
            return
        if self._attempt_worker is not None and self._attempt_worker.isRunning():
            return
        payload = self._next_pending_attempt()
        if payload is None:
            return
        worker = PuzzleOnlineWorker(
            "attempt",
            self._server_url,
            self._token,
            self._language,
            payload,
            self,
        )
        self._attempt_worker = worker
        worker.done.connect(
            lambda action, result, entry=payload: self._on_online_attempt_done(
                action, result, entry
            )
        )
        worker.failed.connect(
            lambda action, message, code, entry=payload: self._on_online_attempt_failed(
                action, message, code, entry
            )
        )
        worker.finished.connect(lambda w=worker: self._after_attempt_worker(w))
        worker.start()

    def _forget_attempt(self, entry):
        attempt_id = str(entry.get("client_attempt_id") or "")
        self._pending_attempts = [
            item for item in self._pending_attempts if item.get("client_attempt_id") != attempt_id
        ]
        remove_outbox(attempt_id)

    def _on_online_attempt_done(self, _action, result, entry):
        self._forget_attempt(entry)
        rating = result.get("rating")
        if rating is None:
            return
        self._online_rating = rating
        self._online_rd = result.get("rd", self._online_rd)
        self._online_stats = None
        self._online_stats_days = None
        self._hub_stats = None
        if entry.get("rated", True):
            self._train.set_rating(rating, result.get("rating_delta"))
        self._hub.set_online(True, rating)

    def _on_online_attempt_failed(self, _action, _message, code, entry):
        if code == "puzzle_not_found":
            # The catalogue no longer has it; keeping it would block the queue.
            self._forget_attempt(entry)
            return
        if code in ("missing_token", "unknown_token"):
            self._mark_online_expired()
        self._attempts_paused = True
        self._train.set_notice(t("puzzle_online_sync_failed", self._language))
        self._schedule_attempt_retry(60000 if code == "too_many_attempts" else 30000)

    def _schedule_attempt_retry(self, delay_ms):
        self._attempt_retry_timer.start(max(1000, int(delay_ms)))

    def _resume_attempts(self):
        if self._attempt_worker is not None and self._attempt_worker.isRunning():
            return
        if self._auth_expired:
            return
        self._attempts_paused = False
        self._drain_attempts()

    def _after_attempt_worker(self, worker):
        self._clear_worker("attempt", worker)
        if not self._attempts_paused:
            self._drain_attempts()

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
        move = chess.Move(from_square, to_square)
        piece = session.board.piece_at(from_square)
        if (
            piece is not None
            and piece.piece_type == chess.PAWN
            and chess.square_rank(to_square) in (0, 7)
        ):
            promotion = self._train.board.promotion_choice(to_square, piece.color)
            if promotion is None:
                self._train.board.clear_selection()
                return
            move = chess.Move(from_square, to_square, promotion=promotion)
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
            self._train.show_correct()
            QTimer.singleShot(220, lambda s=session: self._play_reply(s))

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
                move = chess.Move.from_uci(expected)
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
        self._auto_next_timer.stop()
        self._replay_timer.stop()
        self._stop_challenge()
        self._train.set_counter("")
        self._clear_retry_session()
        self._review_puzzles = []
        self._review_index = -1
        self._show_train_origin()

    def _mark_current_solved(self):
        if self._collection is None or self._puzzle is None:
            return
        key = puzzle_key(self._puzzle)
        if not key or key in self._solved_keys:
            return
        self._solved_keys.add(key)
        mark_solved_key(self._collection.id, key)

    def _select_collection(self, collection_id):
        collection = self._find_collection(collection_id)
        self._library_collection = collection
        if collection is None:
            self._library_index = 0
        else:
            solved = solved_keys(collection)
            self._library_index = 0
            for index, puzzle in collection.iter_from():
                if puzzle_key(puzzle) not in solved:
                    self._library_index = index
                    break
        self._refresh_library()

    def _refresh_library(self):
        if self._library_collection is not None:
            current = self._find_collection(self._library_collection.id)
            self._library_collection = current
            if current is not None and current.count:
                self._library_index = max(0, min(self._library_index, current.count - 1))
        self._library.set_current(self._library_collection, self._library_index)

    def _browse(self, delta):
        collection = self._library_collection
        if collection is None or not collection.count:
            return
        self._library_index = max(0, min(self._library_index + delta, collection.count - 1))
        self._refresh_library()

    def _jump(self, value):
        collection = self._library_collection
        if collection is None or not collection.count:
            return
        self._library_index = max(0, min(int(value) - 1, collection.count - 1))
        self._refresh_library()

    def _choose_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            t("puzzle_import_title", self._language),
            "",
            t("puzzle_import_filter", self._language),
        )
        if path:
            self._start_import(path)

    def _start_import(self, path):
        if self._import_worker is not None and self._import_worker.isRunning():
            return
        self._library.set_import_enabled(False)
        self._library.set_status(t("puzzle_status_loading", self._language))
        self._import_worker = PuzzleImportWorker(path, parent=self)
        self._import_worker.progress.connect(self._on_import_progress)
        self._import_worker.done.connect(self._on_import_done)
        self._import_worker.failed.connect(self._on_import_failed)
        self._import_worker.finished.connect(self._on_import_finished)
        self._import_worker.start()

    def _on_import_progress(self, count):
        self._library.set_status(t("puzzle_status_importing", self._language, count=count))

    def _on_import_done(self, meta):
        self._library.set_status(
            t(
                "puzzle_status_imported",
                self._language,
                count=meta.get("count", 0),
            )
        )
        self.refresh_collections(select_id=meta.get("id"))

    def _on_import_failed(self, code, detail):
        key = "puzzle_import_error_" + (code or "read_error")
        if code == "read_error" and detail:
            message = t(key, self._language, error=detail)
        else:
            message = t(key, self._language)
        self._library.set_status(message)

    def _on_import_finished(self):
        self._library.set_import_enabled(True)
        worker = self._import_worker
        self._import_worker = None
        if worker is not None:
            worker.deleteLater()

    def _delete_collection(self, collection_id):
        collection = self._find_collection(collection_id)
        if collection is None:
            return
        answer = QMessageBox.question(
            self,
            t("puzzle_delete_title", self._language),
            t(
                "puzzle_delete_text",
                self._language,
                name=_collection_name(collection, self._language),
            ),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        delete_collection(collection_id)
        if self._collection is not None and self._collection.id == collection_id:
            self._collection = None
            self._puzzle = None
            self._session = None
        if self._library_collection is not None and self._library_collection.id == collection_id:
            self._library_collection = None
            self._library_index = 0
        self.refresh_collections()
        self._library.set_status("")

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

    def set_piece_set(self, name):
        self._train.set_piece_set(name)

    def set_board_theme(self, name):
        self._train.set_board_theme(name)

    def set_sound_enabled(self, enabled):
        self._train.set_sound_enabled(enabled)

    def set_sound_set(self, name):
        self._train.set_sound_set(name)

    def shutdown(self):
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
