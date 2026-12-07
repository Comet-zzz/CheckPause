from PySide6.QtWidgets import QMessageBox

from checkpause.data.puzzles import (
    MISTAKES_ID,
    PuzzleListCollection,
    mistake_puzzles,
)
from checkpause.gui.workers import PuzzleOnlineWorker
from checkpause.i18n import t


class SessionMixin:
    """Training, daily, practice, and online next-puzzle flows."""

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
