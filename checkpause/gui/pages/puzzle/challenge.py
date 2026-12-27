from checkpause.i18n import t


class ChallengeMixin:
    """Timed storm and racer challenge mode."""

    def _start_challenge_session(self, mode):
        self._refresh_account()
        if self._is_online() and not self._confirm_replace_unfinished_puzzle():
            return
        self._challenge_mode = mode if mode in ("storm", "racer") else ""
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
        if self._online:
            self._clear_unfinished_puzzle_store()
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
