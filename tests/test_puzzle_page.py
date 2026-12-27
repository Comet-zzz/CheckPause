import json
import os
import tempfile
import time
import unittest
from unittest import mock

import chess

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtCore import Qt, QThread
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    from checkpause.data import puzzles
    from checkpause.gui.pages.puzzle import PuzzlePage
    from checkpause.gui.pages.puzzle import account as puzzle_account_module
    from checkpause.gui.pages.puzzle import attempts as puzzle_attempts_module
    from checkpause.gui.pages.puzzle import sessions as puzzle_sessions_module
    from checkpause.gui.pages.puzzle.shared import _solution_text
    from checkpause.gui.workers import PuzzleOnlineWorker

    _APP = QApplication.instance() or QApplication([])
except Exception:
    _APP = None


def _mate_in_one_fen():
    board = chess.Board()
    for san in ("f3", "e5", "g4"):
        board.push_san(san)
    return board.fen()


def _puzzle():
    return {
        "id": "p-good",
        "fen": _mate_in_one_fen(),
        "moves": ["d8h4"],
        "rating": 800,
        "themes": ["mate"],
        "opponent_first": False,
    }


class _HangingWorker(QThread):
    def run(self):
        time.sleep(5)


@unittest.skipUnless(_APP is not None, "Qt is not available")
class PuzzlePageTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.base = self._tmp.name
        self._patch = mock.patch.object(puzzles, "PUZZLE_DIR", self.base)
        self._patch.start()
        self.addCleanup(self._patch.stop)
        self._account = mock.patch.object(puzzle_account_module, "get_account", return_value={})
        self._account.start()
        self.addCleanup(self._account.stop)
        self._server = mock.patch.object(puzzle_account_module, "get_server_url", return_value="")
        self._server.start()
        self.addCleanup(self._server.stop)
        self.page = PuzzlePage(storage_base_dir=self.base)
        self.addCleanup(self.page.deleteLater)

    def _write_collection(self, collection_id, rows):
        path = os.path.join(self.base, collection_id + ".jsonl")
        with open(path, "w", encoding="utf-8") as handle:
            for row in rows:
                if isinstance(row, str):
                    handle.write(row + "\n")
                else:
                    handle.write(json.dumps(row, separators=(",", ":")) + "\n")
        entries = puzzles.load_index(self.base)
        entries = [item for item in entries if item.get("id") != collection_id]
        entries.append(
            {
                "id": collection_id,
                "name": collection_id,
                "file": path,
                "format": "jsonl",
                "count": len(rows),
            }
        )
        puzzles.save_index(entries, self.base)
        self.page.refresh_collections()

    def _standard_collection(self):
        self._write_collection("test", [_puzzle(), "{not json", _puzzle()])

    def test_bad_row_is_skipped_instead_of_blocking_next(self):
        self._standard_collection()
        self.page._start_collection("test")
        self.page._on_move_requested(chess.D8, chess.H4)
        self.assertTrue(self.page._session.solved)

        self.page._next()

        self.assertEqual(self.page._index, 2)
        self.assertIsNotNone(self.page._session)
        self.assertIn("跳过", self.page._train._notice.text())

    def test_a_bad_first_row_is_skipped(self):
        self._write_collection("badfirst", ["{not json", _puzzle()])
        self.page._start_collection("badfirst")

        self.assertEqual(self.page._index, 1)
        self.assertIsNotNone(self.page._session)

    def test_bad_collection_clears_the_old_board(self):
        self._standard_collection()
        self.page._start_collection("test")
        self.page._on_move_requested(chess.D8, chess.H4)
        self.assertEqual(self.page._train.board.index, 1)

        self._write_collection("broken", ["{not json"])
        self.page._start_collection("broken")

        self.assertIsNone(self.page._session)
        self.assertEqual(self.page._train.board.index, 0)
        self.assertIn("无效", self.page._train._prompt.text())

    def test_wrong_move_reverts_and_revealed_result_offers_next(self):
        self._standard_collection()
        self.page._start_collection("test")
        self.page._on_move_requested(chess.F8, chess.C5)
        self.assertEqual(self.page._train.board.index, 1)
        self.assertEqual(self.page._train._play_card.property("state"), "wrong")
        self.assertTrue(self.page._train._btn_next.isHidden())

        QTest.qWait(900)
        self.assertEqual(self.page._train.board.index, 0)

        self.page._start_collection("test", 0)
        self.page._reveal_solution()
        self.assertEqual(self.page._train._play_card.property("state"), "revealed")
        self.assertFalse(self.page._train._btn_next.isHidden())

    def test_back_after_online_puzzle_returns_to_the_hub(self):
        self.page._train_origin = "library"

        self.page._load_online_puzzle(
            {"puzzle": dict(_puzzle(), id=""), "rating": 1500, "rd": 80},
            rated=True,
        )
        self.assertEqual(self.page._train_origin, "hub")

        self.page._back_from_train()
        self.assertIs(self.page._stack.currentWidget(), self.page._hub)

    def _start_retry_from_profile(self, count=2):
        self.page._token = "token"
        self.page._server_url = "http://server"
        self.page._online_stats = {}
        self.page._online_stats_days = 30
        self.page._refresh_account = mock.Mock()
        self._start_retry_list(count)

    def test_back_from_online_retry_returns_to_the_profile(self):
        self._start_retry_from_profile()

        self.assertIs(self.page._stack.currentWidget(), self.page._train)
        self.assertEqual(self.page._train_origin, "profile")

        self.page._back_from_train()

        self.assertIs(self.page._stack.currentWidget(), self.page._profile)

    def test_finishing_online_retry_returns_to_the_profile(self):
        self._start_retry_from_profile(count=1)

        self.page._next()

        self.assertIs(self.page._stack.currentWidget(), self.page._profile)

    def test_local_mistakes_remember_the_profile_origin(self):
        with mock.patch.object(puzzle_sessions_module, "mistake_puzzles", return_value=[_puzzle()]):
            self.page._start_local_mistakes()

        self.assertEqual(self.page._train_origin, "profile")

    def test_train_and_profile_share_the_floating_back_button(self):
        profile = self.page._profile
        for view in (self.page._train, profile):
            self.assertEqual(view._btn_back.objectName(), "puzzleBackButton")
            self.assertEqual(view._btn_back.text(), "")
            self.assertEqual(view._btn_back.width(), 32)

        self.page.resize(1200, 800)
        self.page._stack.setCurrentWidget(profile)
        self.page.show()
        _APP.processEvents()
        _APP.processEvents()

        self.assertIs(profile._btn_back.parentWidget(), profile._hero)
        self.assertTrue(profile._hero.rect().contains(profile._btn_back.geometry()))

    def test_local_puzzles_do_not_request_lichess_history(self):
        self._standard_collection()
        with mock.patch.object(self.page, "_load_game_history") as history:
            self.page._start_collection("test")
        self.assertFalse(history.called)

    def test_online_puzzles_still_load_history(self):
        self.page._online = True
        with mock.patch.object(self.page, "_load_game_history") as history:
            self.page._activate_puzzle(_puzzle())
        self.assertTrue(history.called)

    def test_a_matching_history_is_applied(self):
        self.page._activate_puzzle(_puzzle())
        moves = [
            chess.Move.from_uci("f2f3"),
            chess.Move.from_uci("e7e5"),
            chess.Move.from_uci("g2g4"),
        ]

        self.page._on_game_history("p-good", moves, None)

        self.assertTrue(self.page._history_applied)
        self.assertEqual(self.page._train.board.index, 3)

    def test_an_inconsistent_history_is_ignored(self):
        self.page._activate_puzzle(_puzzle())

        self.page._on_game_history(
            "p-good",
            [chess.Move.from_uci("e2e4")],
            None,
        )

        self.assertFalse(self.page._history_applied)
        self.assertEqual(self.page._train.board.index, 0)

    def test_challenge_timer_pauses_while_the_page_is_hidden(self):
        self.page.show()
        _APP.processEvents()
        self._standard_collection()
        self.page._start_collection("test")
        self.page._challenge_mode = "storm"
        self.page._start_challenge()
        self.assertTrue(self.page._challenge_timer.isActive())

        self.page.hide()
        _APP.processEvents()
        self.assertTrue(self.page._challenge_paused)
        self.assertFalse(self.page._challenge_timer.isActive())

        self.page.show()
        _APP.processEvents()
        self.assertFalse(self.page._challenge_paused)
        self.assertTrue(self.page._challenge_timer.isActive())

    def test_online_result_does_not_steal_focus_from_the_library(self):
        self.page.show_library()
        self.page._next_request_id = 7
        self.page._on_online_next_done(
            "next",
            {"puzzle": dict(_puzzle(), id=""), "rating": 1500},
            7,
        )
        self.assertIs(self.page._stack.currentWidget(), self.page._library)

    def _start_retry_list(self, count=2):
        self.page.show()
        _APP.processEvents()
        self.page._stack.setCurrentWidget(self.page._profile)
        self.page._next_request_id = 11
        rows = [{"puzzle": dict(_puzzle(), id=f"retry-{index}")} for index in range(count)]
        with mock.patch.object(self.page, "_load_game_history"):
            self.page._on_online_next_done(
                "retry_list",
                {"puzzles": rows, "rating": 1500, "rd": 80},
                11,
            )

    def test_retry_list_starts_an_unrated_session(self):
        self._start_retry_list()

        self.assertTrue(self.page._retry_mode)
        self.assertFalse(self.page._online_rated)
        self.assertEqual(self.page._review_index, 0)
        self.assertIs(self.page._stack.currentWidget(), self.page._train)
        self.assertFalse(self.page._train._retry_count.isHidden())
        self.assertTrue(self.page._train._rating_chip.isHidden())
        self.assertEqual(self.page._train._retry_count.text(), "1 / 2")

    def test_retry_session_keeps_loading_unrated_puzzles(self):
        self._start_retry_list()
        with mock.patch.object(self.page, "_load_review_puzzle") as load:
            self.page._next()

        self.assertEqual(self.page._review_index, 1)
        load.assert_called_once()

    def test_retry_attempts_are_queued_unrated(self):
        self._start_retry_list()
        self.page._online = True
        self.page._token = "token"
        self.page._server_url = "https://server"
        self.page._client_attempt_id = "retry-attempt"
        self.page._puzzle = _puzzle()
        self.page._started_at = time.monotonic()
        with mock.patch.object(self.page, "_drain_attempts"):
            self.page._record_attempt("failed")

        self.assertFalse(self.page._pending_attempts[-1]["rated"])

    def test_retry_result_keeps_the_rating_hidden(self):
        self._start_retry_list()
        self.page._online_rated = False
        self.page._train.clear_retry_session()
        self.page._train.set_rating(None)
        self.page._train.set_retry_session(1, 2)

        self.page._on_online_attempt_done(
            "attempt",
            {"rating": 1500, "rating_delta": 0, "rd": 80},
            {"rated": False, "client_attempt_id": "retry-attempt"},
        )

        self.assertTrue(self.page._train._rating_chip.isHidden())
        self.assertFalse(self.page._train._retry_count.isHidden())

    def test_solution_text_omits_the_opponent_setup(self):
        text = _solution_text(
            chess.STARTING_FEN,
            ["e2e4", "e7e5", "g1f3"],
            opponent_first=True,
        )
        self.assertNotIn("e4", text)
        self.assertIn("2.Nf3", text)

    def test_local_mistakes_are_derived_from_attempts(self):
        puzzles.record_attempt(_puzzle(), "failed", base_dir=self.base)
        self.page._start_local_mistakes()

        self.assertEqual(self.page._collection.id, puzzles.MISTAKES_ID)
        self.assertEqual(self.page._collection.count, 1)
        self.assertEqual(self.page._train_origin, "profile")
        self.assertIsNotNone(self.page._session)

    def test_an_expired_session_still_queues_the_attempt(self):
        self.page._online = True
        self.page._online_rated = True
        self.page._auth_expired = True
        self.page._token = "token"
        self.page._server_url = "https://server"
        self.page._account_username = "player"
        self.page._puzzle = _puzzle()
        self.page._client_attempt_id = "attempt-1"
        self.page._started_at = 0
        with mock.patch.object(puzzle_attempts_module, "append_outbox") as append:
            self.page._queue_online_attempt("failed")

        self.assertTrue(append.called)
        self.assertIn("created_at", append.call_args.args[0])

    def test_rating_area_shows_the_ladder_delta(self):
        self.page._train.set_rating(1046, 30.3)
        self.assertEqual(self.page._train._rating_value.text(), "1046")
        self.assertEqual(self.page._train._rating_delta.text(), "+30")

        self.page._train.set_rating(1030, -22)
        self.assertEqual(self.page._train._rating_value.text(), "1030")
        self.assertEqual(self.page._train._rating_delta.text(), "-22")

        self.page._train.set_rating(None)
        self.assertTrue(self.page._train._rating_value.isHidden())

    def test_hub_art_follows_board_and_piece_preferences(self):
        self.page.set_piece_set("merida")
        self.page.set_board_theme("green")

        self.assertEqual(self.page._hub._queen_art._piece_set, "merida")
        self.assertEqual(self.page._hub._daily_art._piece_set, "merida")
        self.assertEqual(self.page._hub._daily_art._board_theme, "green")

    def test_hub_offers_ladder_and_practice_when_online(self):
        self.page._hub.set_online(True, 1000)
        self.assertEqual(self.page._hub._btn_train.text(), "天梯模式")
        self.assertEqual(self.page._hub._btn_practice.text(), "练习模式")
        self.assertFalse(self.page._hub._btn_practice.isHidden())

        self.assertFalse(self.page._hub._records_card.isHidden())
        self.assertFalse(self.page._hub._daily_card.isHidden())
        self.assertFalse(self.page._hub._challenge_card.isHidden())

        self.page._hub.set_online(False, None)
        self.assertEqual(self.page._hub._btn_train.text(), "开始答题")
        self.assertTrue(self.page._hub._btn_practice.isHidden())
        self.assertTrue(self.page._hub._records_card.isHidden())
        self.assertTrue(self.page._hub._daily_card.isHidden())
        self.assertTrue(self.page._hub._challenge_card.isHidden())

    def test_online_request_shows_centered_loader_without_notice_text(self):
        self.page.show()
        _APP.processEvents()
        self.page._token = "token"
        self.page._server_url = "https://server"
        self.page._auth_expired = False
        worker = mock.Mock()
        worker.isRunning.return_value = False
        with mock.patch.object(puzzle_sessions_module, "PuzzleOnlineWorker", return_value=worker):
            self.page._start_online_training()

        loader = self.page._loading
        self.assertTrue(loader.is_loading())
        self.assertEqual(self.page._hub._notice.text(), "")
        self.assertTrue(worker.start.called)
        QTest.qWait(loader.SHOW_DELAY_MS + 60)
        self.assertTrue(loader.isVisible())
        self.assertEqual(loader.geometry(), self.page.rect())
        self.assertTrue(loader._timer.isActive())
        self.assertFalse(loader.grab().isNull())

        with mock.patch.object(self.page, "_load_online_puzzle"):
            self.page._on_online_next_done(
                "next",
                {"puzzle": dict(_puzzle(), id=""), "rating": 1500},
                self.page._next_request_id,
            )
        self.assertFalse(loader.is_loading())
        self.assertFalse(loader.isVisible())

    def test_online_failure_hides_loader_and_shows_notice(self):
        self.page.show()
        _APP.processEvents()
        self.page._token = "token"
        self.page._server_url = "https://server"
        self.page._auth_expired = False
        worker = mock.Mock()
        worker.isRunning.return_value = False
        with mock.patch.object(puzzle_sessions_module, "PuzzleOnlineWorker", return_value=worker):
            self.page._start_online_training()

        self.page._on_online_next_failed("next", "boom", "error", self.page._next_request_id)

        self.assertFalse(self.page._loading.is_loading())
        self.assertEqual(self.page._hub._notice.text(), "boom")

    def test_a_fast_online_reply_never_flashes_the_loader(self):
        self.page._set_loading(True)
        self.page._set_loading(False)
        QTest.qWait(self.page._loading.SHOW_DELAY_MS + 40)

        self.assertFalse(self.page._loading.is_loading())
        self.assertFalse(self.page._loading.isVisible())

    def test_starting_a_local_collection_cancels_the_loader(self):
        self.page.show()
        _APP.processEvents()
        self._standard_collection()
        self.page._set_loading(True)
        QTest.qWait(self.page._loading.SHOW_DELAY_MS + 40)
        self.assertTrue(self.page._loading.isVisible())

        self.page._start_collection("test")

        self.assertFalse(self.page._loading.is_loading())
        self.assertFalse(self.page._loading.isVisible())

    def test_profile_stats_loading_uses_the_loader(self):
        self.page._token = "token"
        self.page._server_url = "https://server"
        self.page._auth_expired = False
        self.page._profile_days = 30
        worker = mock.Mock()
        worker.isRunning.return_value = False
        with mock.patch.object(puzzle_account_module, "PuzzleOnlineWorker", return_value=worker):
            self.page._fetch_online_stats()

        self.assertTrue(self.page._loading.is_loading())
        self.assertEqual(self.page._profile._notice.text(), "")
        self.page._on_online_stats_done("stats", {"rating": 1510})
        self.assertFalse(self.page._loading.is_loading())

    def test_practice_mode_requests_unrated_puzzles(self):
        self.page._token = "token"
        self.page._server_url = "https://server"
        self.page._auth_expired = False
        with (
            mock.patch.object(self.page, "_refresh_account"),
            mock.patch.object(self.page, "_start_online_request") as request,
        ):
            self.page._start_practice()

        self.assertTrue(self.page._practice_mode)
        self.assertEqual(request.call_args.args[0], "practice")

    def test_next_keeps_practice_mode(self):
        self.page._online = True
        self.page._practice_mode = True
        self.page._review_puzzles = []
        with (
            mock.patch.object(self.page, "_start_practice") as practice,
            mock.patch.object(self.page, "_start_online_training") as ladder,
        ):
            self.page._next()

        practice.assert_called_once()
        ladder.assert_not_called()

    def test_user_imports_beat_the_builtin_sample(self):
        self._write_collection("test", [_puzzle()])
        preferred = self.page._preferred_collection()
        self.assertEqual(preferred.id, "test")

    def test_profile_drops_the_header_and_scope_copy(self):
        self.assertFalse(hasattr(self.page._profile, "_title"))
        self.assertFalse(hasattr(self.page._profile, "_scope_note"))
        self.assertFalse(hasattr(self.page._profile, "_rating_sub"))
        self.assertFalse(hasattr(self.page._profile, "_active_days"))
        self.assertFalse(hasattr(self.page._profile, "_themes_label"))
        self.assertFalse(hasattr(self.page._profile, "_themes_hint"))
        self.assertFalse(hasattr(self.page._profile, "_themes_box"))
        self.assertFalse(hasattr(self.page._profile, "_stats_column"))
        self.assertFalse(hasattr(self.page._profile, "_rating_hero"))

    def test_profile_splits_metrics_strip_above_dark_hero(self):
        profile = self.page._profile
        self.assertIs(profile._range_box.parentWidget(), profile._hero)
        self.assertIs(profile._radar.parentWidget(), profile._hero)
        self.assertTrue(profile._radar._dark)
        for card in (profile._attempted, profile._solved, profile._retryable):
            self.assertIs(card.parentWidget(), profile._metrics_strip)
        self.assertFalse(hasattr(profile._retryable, "arrow"))
        self.assertEqual(profile._attempted.value.objectName(), "puzzleProfileMetricValue")

    def test_profile_counts_mistakes_solved(self):
        profile = self.page._profile
        profile.refresh(
            {
                "rating": 1500,
                "rd": 80,
                "attempts": 9,
                "solved": 6,
                "mistake_solved": 4,
                "mistake_total": 7,
                "rating_attempts": 3,
            },
            "zh-CN",
        )

        self.assertFalse(hasattr(profile, "_best_streak"))
        self.assertEqual(profile._solved.value.text(), "57%")
        self.assertEqual(profile._attempted.value.text(), "9")
        self.assertEqual(profile._retryable.value.text(), "0")

        profile.refresh({"rating": 1500, "attempts": 0}, "zh-CN")
        self.assertEqual(profile._solved.value.text(), "—")

    def test_profile_theme_radar_only_shows_for_rated_profiles(self):
        entries = [
            {"theme": "mate", "attempts": 6, "solved": 3, "accuracy": 50, "performance": 1520},
            {"theme": "fork", "attempts": 5, "solved": 3, "accuracy": 60, "performance": 1480},
            {
                "theme": "rookEndgame",
                "attempts": 2,
                "solved": 1,
                "accuracy": 50,
                "performance": 1300,
            },
        ]
        self.page._profile.refresh({"rating": 1500, "attempts": 3, "theme_radar": entries}, "zh-CN")
        self.assertFalse(self.page._profile._radar.isHidden())
        self.assertFalse(self.page._profile._radar.is_placeholder())
        self.assertEqual(self.page._profile._radar._labels, ["将杀", "捉双", "车残局"])
        self.assertFalse(self.page._profile._radar.grab().isNull())
        self.assertFalse(self.page._profile._radar.hasMouseTracking())
        self.assertNotIn(">1400<", self.page._profile._radar._build_svg())

        self.page._profile.refresh({"attempts": 3, "theme_radar": entries}, "zh-CN")
        self.assertTrue(self.page._profile._radar.isHidden())

    def test_profile_radar_keeps_a_placeholder_for_short_samples(self):
        entries = [
            {"theme": "mate", "attempts": 2, "solved": 1, "accuracy": 50, "performance": 1200},
            {"theme": "fork", "attempts": 1, "solved": 0, "accuracy": 0, "performance": 900},
        ]
        self.page._profile.refresh({"rating": 1500, "attempts": 3, "theme_radar": entries}, "zh-CN")
        self.assertFalse(self.page._profile._radar.isHidden())
        self.assertTrue(self.page._profile._radar.is_placeholder())
        self.assertFalse(self.page._profile._radar.grab().isNull())

    def test_records_card_merges_stats_and_mistake_practice(self):
        card = self.page._hub._records_card
        self.assertEqual(card.title.text(), "记录")
        self.assertIsNone(card.button)

    def test_records_card_opens_the_profile_when_signed_in(self):
        self.page._token = "token"
        self.page._server_url = "https://server"
        self.page._auth_expired = False
        card = self.page._hub._records_card
        with (
            mock.patch.object(self.page, "_refresh_account"),
            mock.patch.object(self.page, "_fetch_online_stats"),
        ):
            QTest.mouseClick(
                card,
                Qt.MouseButton.LeftButton,
                Qt.KeyboardModifier.NoModifier,
                card.rect().center(),
            )

        self.assertIs(self.page._stack.currentWidget(), self.page._profile)

    def test_records_cannot_be_opened_offline(self):
        self.page.show_hub()
        card = self.page._hub._records_card
        QTest.mouseClick(
            card,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
            card.rect().center(),
        )

        self.assertIs(self.page._stack.currentWidget(), self.page._hub)

    def test_profile_range_uses_segmented_buttons(self):
        self.assertFalse(hasattr(self.page._profile, "_range"))
        self.page._profile._range_buttons[2][1].click()
        self.assertEqual(self.page._profile._range_days, 90)
        self.assertEqual(self.page._profile_days, 90)

    def test_challenge_combo_has_no_normal_mode(self):
        combo = self.page._hub._challenge
        modes = [combo.itemData(index) for index in range(combo.count())]
        self.assertEqual(modes, ["storm", "racer"])

    def test_ladder_start_clears_a_previous_challenge(self):
        self.page._challenge_mode = "storm"
        with (
            mock.patch.object(self.page, "_refresh_account"),
            mock.patch.object(self.page, "_is_online", return_value=False),
            mock.patch.object(self.page, "_start_local_training") as start,
        ):
            self.page._start_training()
        self.assertEqual(self.page._challenge_mode, "")
        start.assert_called_once()

    def test_challenge_start_scopes_the_mode_to_that_entry(self):
        with (
            mock.patch.object(self.page, "_refresh_account"),
            mock.patch.object(self.page, "_is_online", return_value=False),
            mock.patch.object(self.page, "_start_local_training") as start,
        ):
            self.page._start_challenge_session("racer")
        self.assertEqual(self.page._challenge_mode, "racer")
        start.assert_called_once()

    def test_library_box_hides_manage_when_empty(self):
        self.page._hub.set_collections([], "zh-CN")
        self.assertFalse(self.page._hub._empty_card.isHidden())
        self.assertTrue(self.page._hub._btn_library.isHidden())

    def test_library_expands_selected_collection_with_index_controls(self):
        self._write_collection("alpha", [_puzzle(), _puzzle()])
        self.page.resize(1400, 850)
        self.page.show()
        self.page.show_library()
        _APP.processEvents()
        _APP.processEvents()
        view = self.page._library
        block = next(item for item in view._blocks if item._id == "alpha")
        block.clicked.emit("alpha")
        _APP.processEvents()
        _APP.processEvents()
        self.assertTrue(block._selected)
        self.assertIs(view._detail_panel.parentWidget(), block)
        self.assertEqual(view._jump_edit.text(), "01")
        self.assertEqual(view._jump_total.text(), "/ 2")
        self.assertEqual(view._btn_start.height(), 58)

        view._jump_edit.setText("2")
        view._btn_jump.click()
        _APP.processEvents()
        self.assertEqual(view._jump_edit.text(), "02")

    def test_library_moves_expanded_panel_to_clicked_collection(self):
        self._write_collection("alpha", [_puzzle()])
        self._write_collection("beta", [_puzzle(), _puzzle()])
        self.page.resize(1400, 850)
        self.page.show()
        self.page.show_library()
        _APP.processEvents()
        view = self.page._library
        blocks = {block._id: block for block in view._blocks}
        alpha, beta = blocks["alpha"], blocks["beta"]
        alpha.clicked.emit("alpha")
        _APP.processEvents()
        _APP.processEvents()
        self.assertTrue(alpha._selected)
        self.assertIs(view._detail_panel.parentWidget(), alpha)
        self.assertEqual(view._jump_total.text(), "/ 1")

        beta.clicked.emit("beta")
        _APP.processEvents()
        _APP.processEvents()
        self.assertEqual(view._selected_id, "beta")
        self.assertTrue(beta._selected)
        self.assertFalse(alpha._selected)
        self.assertIs(view._detail_panel.parentWidget(), beta)
        self.assertGreater(beta.height(), alpha.height())
        self.assertEqual(view._jump_edit.text(), "01")
        self.assertEqual(view._jump_total.text(), "/ 2")

    def test_retry_card_waits_for_retryable_mistakes(self):
        self.page._profile.refresh({"attempts": 1, "retryable": 0}, "zh-CN")
        self.assertFalse(self.page._profile._retryable.isEnabled())
        self.assertEqual(self.page._profile._retryable.toolTip(), "")

        self.page._profile.refresh({"attempts": 1, "retryable": 2}, "zh-CN")
        self.assertTrue(self.page._profile._retryable.isEnabled())
        self.assertEqual(self.page._profile._retryable.toolTip(), "")

    def test_retry_card_triggers_mistakes(self):
        self.page._profile.refresh({"attempts": 1, "retryable": 2}, "zh-CN")
        with mock.patch.object(self.page, "_start_mistakes") as start:
            self.page._profile._retryable.clicked.emit()
        start.assert_called_once()

    def test_retry_failure_from_profile_is_visible(self):
        self.page._profile.set_retry_busy(True)
        self.page._stack.setCurrentWidget(self.page._profile)
        self.page._on_online_next_failed(
            "retry", "娌℃湁鍙噸缁冪殑閿欓", "no_mistakes", self.page._next_request_id
        )
        self.assertFalse(self.page._profile._notice.isHidden())
        self.assertFalse(self.page._profile._retry_busy)

    def test_retry_list_worker_passes_language_as_language(self):
        worker = PuzzleOnlineWorker("retry_list", "https://server", "token", "zh-CN")

        with mock.patch(
            "checkpause.gui.workers.cloud.retry_puzzles",
            return_value={"puzzles": []},
        ) as fetch:
            worker._request()

        fetch.assert_called_once_with("https://server", "token", language="zh-CN")

    def test_online_retry_failure_never_switches_to_local(self):
        self.page.show()
        _APP.processEvents()
        self.page._stack.setCurrentWidget(self.page._profile)
        with (
            mock.patch.object(self.page, "_start_local_mistakes") as local,
            mock.patch.object(self.page, "_start_local_training") as training,
        ):
            self.page._on_online_next_failed(
                "retry_list",
                "network down",
                "http_error",
                self.page._next_request_id,
            )

        local.assert_not_called()
        training.assert_not_called()
        self.assertFalse(self.page._profile._notice.isHidden())

    def test_shutdown_does_not_wait_for_a_hanging_online_worker(self):
        worker = _HangingWorker()
        self.page._next_worker = worker
        worker.start()
        time.sleep(0.05)

        started = time.monotonic()
        self.page.shutdown()
        elapsed = time.monotonic() - started

        self.assertLess(elapsed, 1.5)
        self.assertFalse(worker.isRunning())
        worker.deleteLater()


if __name__ == "__main__":
    unittest.main()
