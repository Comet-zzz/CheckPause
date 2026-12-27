import time
from datetime import UTC, datetime

from checkpause.data.puzzles import (
    append_outbox,
    record_attempt,
    remove_outbox,
)
from checkpause.gui.workers import PuzzleOnlineWorker
from checkpause.i18n import t


class AttemptMixin:
    """Local attempt recording, votes, and the online outbox."""

    def _record_attempt(self, result):
        if self._attempt_recorded or self._puzzle is None:
            return
        self._attempt_recorded = True
        if self._online:
            self._clear_unfinished_puzzle_store()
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
