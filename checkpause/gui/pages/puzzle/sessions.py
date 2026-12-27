import time
import uuid

from PySide6.QtWidgets import QMessageBox

from checkpause.core.puzzle import PuzzleSession, validate_puzzle
from checkpause.data.puzzles import (
    MISTAKES_ID,
    PuzzleListCollection,
    mistake_puzzles,
)
from checkpause.data.unfinished_puzzle import (
    clear_unfinished_puzzle,
    load_unfinished_puzzle,
    save_unfinished_puzzle,
)
from checkpause.gui.workers import PuzzleOnlineWorker
from checkpause.i18n import t


class SessionMixin:
    """Training, daily, practice, and online next-puzzle flows."""

    def _start_training(self):
        self._refresh_account()
        if self._is_online() and self.resume_unfinished_puzzle():
            return
        self._leave_challenge()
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
        self._refresh_account()
        self._profile.set_notice("")
        if self._is_online():
            if not self._confirm_replace_unfinished_puzzle():
                return
            self._leave_challenge()
            self._profile.set_retry_busy(True)
            self._start_online_retry()
            return
        self._leave_challenge()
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
        )

    def _start_online_retry(self):
        self._practice_mode = False
        self._clear_retry_session()
        self._streak = 0
        self._start_online_request("retry_list", {})

    def _set_difficulty(self, value):
        self._difficulty = value if value in ("easy", "normal", "hard") else "normal"

    def _set_theme_filter(self, value):
        self._theme_filter = str(value or "")

    def _set_auto_next(self, enabled):
        self._auto_next = bool(enabled)

    def _start_daily(self):
        if self._is_online() and not self._confirm_replace_unfinished_puzzle():
            return
        self._leave_challenge()
        self._clear_retry_session()
        self._practice_mode = False
        self._review_puzzles = []
        self._review_index = -1
        self._streak = 0
        self._start_online_request("daily", {"difficulty": self._difficulty})

    def _start_practice(self):
        self._refresh_account()
        if self._is_online() and not self._confirm_replace_unfinished_puzzle():
            return
        self._leave_challenge()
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
        )

    def has_unfinished_puzzle(self):
        return bool(
            self._online
            and self._puzzle is not None
            and self._session is not None
            and not self._session.solved
            and not self._attempt_recorded
            and not self._revealing
        )

    def unfinished_puzzle_snapshot(self):
        if not self.has_unfinished_puzzle():
            return None
        session_state = self._session.export_state()
        if session_state is None:
            return None
        challenge = None
        if self._challenge_active and self._challenge_mode in ("storm", "racer"):
            challenge = {
                "mode": self._challenge_mode,
                "remaining": int(self._challenge_remaining),
                "solved": int(self._challenge_solved),
                "mistakes": int(self._challenge_mistakes),
                "target": int(self._challenge_target),
            }
        review = [entry for entry in self._review_puzzles if isinstance(entry, dict)][:100]
        review_index = int(self._review_index) if review else -1
        if self._suspended_elapsed_ms is not None:
            elapsed_ms = self._suspended_elapsed_ms
        else:
            elapsed_ms = int(max(0.0, (time.monotonic() - self._started_at) * 1000.0))
        return {
            "puzzle": self._puzzle,
            "progress": int(session_state["progress"]),
            "online_rated": bool(self._online_rated),
            "practice_mode": bool(self._practice_mode),
            "retry_mode": bool(self._retry_mode),
            "review_puzzles": review,
            "review_index": review_index,
            "train_origin": "profile" if self._train_origin == "profile" else "hub",
            "client_attempt_id": str(self._client_attempt_id or ""),
            "hinted": bool(self._hinted),
            "elapsed_ms": elapsed_ms,
            "online_rating": self._online_rating,
            "online_rd": self._online_rd,
            "account": self._account_username,
            "account_id": self._account_id,
            "challenge": challenge,
        }

    def _save_unfinished_puzzle(self):
        snapshot = self.unfinished_puzzle_snapshot()
        if snapshot is None:
            return False
        return save_unfinished_puzzle(snapshot, self._storage_base_dir)

    def _clear_unfinished_puzzle_store(self):
        clear_unfinished_puzzle(self._storage_base_dir)

    def _snapshot_account_matches(self, snapshot):
        if not self._is_online():
            return False
        saved_account = str(snapshot.get("account") or "").strip().lower()
        if saved_account and saved_account != self._account_username:
            return False
        saved_id = snapshot.get("account_id")
        current_id = self._account_id
        if saved_id is not None and current_id is not None and str(saved_id) != str(current_id):
            return False
        return True

    def _snapshot_puzzle_is_valid(self, snapshot):
        puzzle = snapshot.get("puzzle")
        if not isinstance(puzzle, dict) or not puzzle.get("fen"):
            return False
        fen = puzzle.get("fen", "")
        moves = puzzle.get("moves", [])
        opponent_first = bool(puzzle.get("opponent_first"))
        if not validate_puzzle(fen, moves, opponent_first):
            return False
        try:
            session = PuzzleSession(fen, moves, opponent_first)
        except (ValueError, TypeError):
            return False
        return session.restore_state({"progress": snapshot.get("progress")})

    def pending_unfinished_puzzle_snapshot(self):
        if self.has_unfinished_puzzle():
            return self.unfinished_puzzle_snapshot()
        snapshot = load_unfinished_puzzle(self._storage_base_dir)
        if (
            snapshot is not None
            and self._snapshot_account_matches(snapshot)
            and self._snapshot_puzzle_is_valid(snapshot)
        ):
            return snapshot
        return None

    def _forget_online_puzzle_memory(self):
        self._auto_next_timer.stop()
        self._replay_timer.stop()
        self._stop_challenge()
        self._challenge_mode = ""
        self._puzzle = None
        self._session = None
        self._online = False
        self._practice_mode = False
        self._clear_retry_session()
        self._review_puzzles = []
        self._review_index = -1
        self._suspended_elapsed_ms = None
        self._reset_attempt_state()
        self._train.set_counter("")
        self._train.hide_result()
        self._clear_board()

    def _discard_unfinished_puzzle_state(self):
        clear_unfinished_puzzle(self._storage_base_dir)
        self._forget_online_puzzle_memory()

    def discard_unfinished_puzzle(self):
        self._discard_unfinished_puzzle_state()
        self._train_origin = "hub"
        self._stack.setCurrentWidget(self._hub)
        self._hub.set_online(self._is_online(), self._online_rating)

    def _confirm_replace_unfinished_puzzle(self):
        snapshot = self.pending_unfinished_puzzle_snapshot()
        if snapshot is None:
            return True
        answer = QMessageBox.question(
            self,
            t("puzzle_unfinished_title", self._language),
            t("puzzle_unfinished_confirm", self._language),
        )
        if answer == QMessageBox.StandardButton.Yes:
            self._discard_unfinished_puzzle_state()
            return True
        self.resume_unfinished_puzzle()
        return False

    def resume_unfinished_puzzle(self):
        if self.has_unfinished_puzzle():
            self._stack.setCurrentWidget(self._train)
            if self.isVisible():
                self._start_resumed_puzzle_side_effects()
            return True
        snapshot = self.pending_unfinished_puzzle_snapshot()
        if snapshot is None:
            return False
        return self.restore_unfinished_puzzle(snapshot)

    def restore_unfinished_puzzle(self, snapshot):
        if self.has_unfinished_puzzle() or not isinstance(snapshot, dict):
            return False
        self._refresh_account()
        if not self._snapshot_account_matches(snapshot):
            return False
        puzzle = snapshot.get("puzzle")
        if not isinstance(puzzle, dict) or not puzzle.get("fen"):
            return False
        if not self._snapshot_puzzle_is_valid(snapshot):
            return False
        fen = puzzle.get("fen", "")
        moves = puzzle.get("moves", [])
        opponent_first = bool(puzzle.get("opponent_first"))
        try:
            session = PuzzleSession(fen, moves, opponent_first)
        except (ValueError, TypeError):
            return False
        if not session.restore_state({"progress": snapshot.get("progress")}):
            return False
        review = snapshot.get("review_puzzles")
        review = (
            [entry for entry in review if isinstance(entry, dict)][:100]
            if isinstance(review, list)
            else []
        )
        review_index = snapshot.get("review_index")
        if isinstance(review_index, bool) or not isinstance(review_index, int):
            review_index = 0 if review else -1
        if not review or not 0 <= review_index < len(review):
            review_index = 0 if review else -1
        elapsed = snapshot.get("elapsed_ms")
        if isinstance(elapsed, bool) or not isinstance(elapsed, int | float) or elapsed < 0:
            elapsed = 0
        client_attempt_id = str(snapshot.get("client_attempt_id") or "") or uuid.uuid4().hex

        self._online = True
        self._online_rated = bool(snapshot.get("online_rated", True))
        self._practice_mode = bool(snapshot.get("practice_mode", False))
        self._retry_mode = bool(snapshot.get("retry_mode", False))
        self._review_puzzles = review
        self._review_index = review_index
        self._train_origin = "profile" if snapshot.get("train_origin") == "profile" else "hub"
        self._online_rating = snapshot.get("online_rating")
        self._online_rd = snapshot.get("online_rd")
        self._collection = None
        self._solved_keys = set()
        self._history_moves = []
        self._history_start_fen = None
        self._history_applied = False
        self._replay_moves = []
        self._puzzle = puzzle
        self._session = session
        self._reset_attempt_state()
        self._hinted = bool(snapshot.get("hinted", False))
        self._client_attempt_id = client_attempt_id
        elapsed_ms = int(elapsed)
        self._started_at = time.monotonic() - elapsed_ms / 1000.0
        self._suspended_elapsed_ms = elapsed_ms
        self._auto_next_timer.stop()
        self._replay_timer.stop()
        self._stop_challenge()
        self._challenge_mode = ""
        self._challenge_paused = False
        challenge = snapshot.get("challenge")
        if isinstance(challenge, dict) and challenge.get("mode") in ("storm", "racer"):
            self._challenge_mode = challenge["mode"]
            self._challenge_active = True
            self._challenge_paused = True
            self._challenge_remaining = max(0, int(challenge.get("remaining", 0) or 0))
            self._challenge_solved = max(0, int(challenge.get("solved", 0) or 0))
            self._challenge_mistakes = max(0, int(challenge.get("mistakes", 0) or 0))
            self._challenge_target = max(1, int(challenge.get("target", 12) or 12))
        board = self._train.board
        board.set_start_fen(fen)
        board.set_interactive(True, session.human_color)
        self._train.set_puzzle_info(puzzle.get("rating"))
        self._train.set_vote_enabled(bool(self._token and str(puzzle.get("id") or "").strip()))
        self._sync_board(animate=False)
        self._train.hide_result()
        self._train.set_notice("")
        self._train.set_next_enabled(True)
        self._train.set_online_info(
            t(
                "puzzle_online_mode" if self._online_rated else "puzzle_online_practice",
                self._language,
            ),
            self._online_rating if self._online_rated else None,
        )
        self._train.set_turn(session.human_color)
        if self._retry_mode and self._review_index >= 0:
            self._train.set_retry_session(self._review_index + 1, len(review))
        else:
            self._train.clear_retry_session()
        if self._challenge_active:
            self._update_challenge_label()
        else:
            self._train.set_counter("")
        if self._hinted and session.is_human_turn and session.expected_move:
            self._train.board.set_hint(session.expected_move)
        self._hub.set_online(True, self._online_rating)
        self._stack.setCurrentWidget(self._train)
        if self.isVisible():
            self._start_resumed_puzzle_side_effects()
        return True

    def _start_resumed_puzzle_side_effects(self):
        if self._suspended_elapsed_ms is not None and self.has_unfinished_puzzle():
            self._started_at = time.monotonic() - self._suspended_elapsed_ms / 1000.0
            self._suspended_elapsed_ms = None
        if self._challenge_active and self._challenge_paused:
            self._challenge_paused = False
            self._challenge_timer.start()
        if (
            self.has_unfinished_puzzle()
            and self._stack.currentWidget() is self._train
            and not self._session.is_human_turn
        ):
            self._schedule_opponent_reply(self._session)

    def _start_online_request(self, action, payload):
        if self._next_worker is not None and self._next_worker.isRunning():
            self._set_loading(True)
            return
        self._hub.set_train_enabled(False)
        self._set_loading(True)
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
        self._set_loading(False)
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
        self._set_loading(False)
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
        self._save_unfinished_puzzle()
