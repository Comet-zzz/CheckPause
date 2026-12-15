from checkpause.data.puzzles import attach_outbox_account_id
from checkpause.data.settings import get_account, get_server_url, save_account
from checkpause.gui.workers import PuzzleOnlineWorker
from checkpause.i18n import t


class AccountMixin:
    """Account and online-stat helpers."""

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
        self._set_loading(False)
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
        self._set_loading(True)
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
        self._set_loading(False)
        self._online_stats = result
        self._online_stats_days = days
        self._online_rating = result.get("rating")
        self._profile.refresh(result, self._language)
        self._profile.set_notice("")
        self._hub.set_online(True, self._online_rating)

    def _on_online_stats_failed(self, _action, _message, code):
        if self._stats_requested_days != self._profile_days:
            return
        self._set_loading(False)
        if code in ("missing_token", "unknown_token"):
            self._mark_online_expired()
            return
        self._profile.set_notice(t("puzzle_online_profile_failed", self._language))
