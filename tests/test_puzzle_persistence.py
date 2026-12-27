import os
import tempfile
import unittest
from unittest import mock

import chess

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication, QMessageBox

    from checkpause.data import puzzles
    from checkpause.data.unfinished_puzzle import load_unfinished_puzzle
    from checkpause.gui.pages.puzzle import PuzzlePage
    from checkpause.gui.pages.puzzle import account as puzzle_account_module
    from checkpause.gui.pages.puzzle import sessions as puzzle_sessions_module

    _APP = QApplication.instance() or QApplication([])
except Exception:
    _APP = None


def _multi_puzzle():
    return {
        "id": "p-multi",
        "fen": chess.STARTING_FEN,
        "moves": ["e2e4", "e7e5", "g1f3", "b8c6", "f1c4", "g8f6"],
        "rating": 1500,
        "themes": ["opening"],
        "opponent_first": False,
    }


def _mate_in_one():
    board = chess.Board()
    for san in ("f3", "e5", "g4"):
        board.push_san(san)
    return {
        "id": "p-mate",
        "fen": board.fen(),
        "moves": ["d8h4"],
        "rating": 900,
        "themes": ["mate"],
        "opponent_first": False,
    }


@unittest.skipUnless(_APP is not None, "Qt is not available")
class PuzzlePersistenceTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = self._tmp.name
        self._puzzle_dir = mock.patch.object(puzzles, "PUZZLE_DIR", self.dir)
        self._puzzle_dir.start()
        self.addCleanup(self._puzzle_dir.stop)
        self.account = {"token": "tok", "username": "Alice", "id": 7, "balance": 0}
        self._account = mock.patch.object(
            puzzle_account_module,
            "get_account",
            side_effect=lambda: dict(self.account),
        )
        self._account.start()
        self.addCleanup(self._account.stop)
        self._server = mock.patch.object(
            puzzle_account_module, "get_server_url", return_value="http://server"
        )
        self._server.start()
        self.addCleanup(self._server.stop)
        self._stats = mock.patch.object(PuzzlePage, "_refresh_hub_stats")
        self._stats.start()
        self.addCleanup(self._stats.stop)
        self._history = mock.patch.object(PuzzlePage, "_load_game_history")
        self._history.start()
        self.addCleanup(self._history.stop)
        self.page = self._new_page()

    def _new_page(self):
        page = PuzzlePage(storage_base_dir=self.dir)
        self.addCleanup(page.deleteLater)
        self.addCleanup(page.shutdown)
        return page

    def _load(self, page, puzzle=None, rated=True):
        return page._load_online_puzzle(
            {"puzzle": dict(puzzle or _multi_puzzle()), "rating": 1500, "rd": 80},
            rated=rated,
        )

    def test_online_puzzle_saves_progress_hint_and_restores_into_new_page(self):
        self._load(self.page)
        snapshot = load_unfinished_puzzle(self.dir)
        self.assertIsNotNone(snapshot)
        self.assertEqual(snapshot["puzzle"]["id"], "p-multi")
        self.assertEqual(snapshot["progress"], 0)
        self.assertTrue(snapshot["online_rated"])
        self.assertEqual(snapshot["account"], "alice")
        self.assertEqual(snapshot["client_attempt_id"], self.page._client_attempt_id)

        self.page._on_move_requested(chess.E2, chess.E4)
        self.page._play_reply(self.page._session)
        self.assertEqual(self.page._session.progress, 2)
        snapshot = load_unfinished_puzzle(self.dir)
        self.assertEqual(snapshot["progress"], 2)

        self.page._show_hint()
        snapshot = load_unfinished_puzzle(self.dir)
        self.assertTrue(snapshot["hinted"])
        self.assertEqual(self.page._session.expected_move, "g1f3")

        client_id = self.page._client_attempt_id
        self.page._back_from_train()
        self.assertFalse(self.page.has_unfinished_puzzle())
        self.assertIs(self.page._stack.currentWidget(), self.page._hub)
        snapshot = load_unfinished_puzzle(self.dir)
        self.assertIsNotNone(snapshot)
        self.assertEqual(snapshot["progress"], 2)
        self.assertTrue(snapshot["hinted"])

        fresh = self._new_page()
        self.assertTrue(fresh.resume_unfinished_puzzle())
        self.assertIs(fresh._stack.currentWidget(), fresh._train)
        self.assertTrue(fresh.has_unfinished_puzzle())
        self.assertEqual(fresh._puzzle["id"], "p-multi")
        self.assertEqual(fresh._session.progress, 2)
        self.assertEqual(
            [move.uci() for move in fresh._session.applied_moves],
            ["e2e4", "e7e5"],
        )
        self.assertTrue(fresh._hinted)
        self.assertEqual(fresh._client_attempt_id, client_id)
        self.assertEqual(fresh._online_rating, 1500)
        self.assertEqual(fresh._train_origin, "hub")

    def test_solving_clears_unfinished_snapshot_and_records_attempt(self):
        page = self._new_page()
        with mock.patch.object(page, "_queue_online_attempt") as queue:
            self._load(page, puzzle=_mate_in_one())
            self.assertIsNotNone(load_unfinished_puzzle(self.dir))
            self.assertTrue(page.has_unfinished_puzzle())
            page._on_move_requested(chess.D8, chess.H4)
            self.assertTrue(page._session.solved)
            queue.assert_called_once_with("solved")
        self.assertFalse(page.has_unfinished_puzzle())
        self.assertIsNone(load_unfinished_puzzle(self.dir))

    def test_wrong_attempt_or_reveal_clears_unfinished_snapshot(self):
        page = self._new_page()
        with mock.patch.object(page, "_queue_online_attempt"):
            self._load(page)
            page._record_attempt("failed")
        self.assertIsNone(load_unfinished_puzzle(self.dir))
        self.assertTrue(page._attempt_recorded)

    def test_corrupt_puzzle_snapshot_is_not_offered_for_resume(self):
        from checkpause.data.unfinished_puzzle import save_unfinished_puzzle

        state = {
            "puzzle": {
                "id": "bad",
                "fen": chess.STARTING_FEN,
                "moves": ["e2e5"],
                "opponent_first": False,
            },
            "progress": 0,
            "online_rated": True,
            "account": "alice",
            "account_id": 7,
        }
        self.assertTrue(save_unfinished_puzzle(state, self.dir))
        self.assertIsNone(self.page.pending_unfinished_puzzle_snapshot())
        self.assertFalse(self.page.resume_unfinished_puzzle())

    def test_discard_removes_snapshot_and_resets_to_hub(self):
        self._load(self.page)
        self.assertTrue(self.page.has_unfinished_puzzle())
        self.page.discard_unfinished_puzzle()
        self.assertFalse(self.page.has_unfinished_puzzle())
        self.assertIsNone(self.page._puzzle)
        self.assertIs(self.page._stack.currentWidget(), self.page._hub)
        self.assertIsNone(load_unfinished_puzzle(self.dir))

    def test_other_account_cannot_resume_saved_puzzle(self):
        self._load(self.page)
        self.account = {"token": "tok2", "username": "Bob", "id": 8, "balance": 0}
        fresh = self._new_page()
        self.assertIsNone(fresh.pending_unfinished_puzzle_snapshot())
        self.assertFalse(fresh.resume_unfinished_puzzle())
        self.assertIsNotNone(load_unfinished_puzzle(self.dir))

    def test_challenge_state_is_saved_and_restored_paused_until_visible(self):
        self.page._challenge_mode = "racer"
        self.page._load_online_puzzle(
            {"puzzle": dict(_multi_puzzle()), "rating": 1500, "rd": 80},
            rated=True,
        )
        self.assertTrue(self.page._challenge_active)
        self.page._challenge_tick()
        self.page.suspend_active_puzzle()
        snapshot = load_unfinished_puzzle(self.dir)
        self.assertEqual(snapshot["challenge"]["mode"], "racer")
        self.assertEqual(snapshot["challenge"]["remaining"], 59)

        fresh = self._new_page()
        self.assertTrue(fresh.resume_unfinished_puzzle())
        self.assertTrue(fresh._challenge_active)
        self.assertTrue(fresh._challenge_paused)
        self.assertEqual(fresh._challenge_remaining, 59)

    def test_starting_training_resumes_saved_puzzle_without_network_request(self):
        self._load(self.page)
        self.page._back_from_train()
        with mock.patch.object(self.page, "_start_online_request") as request:
            self.page._start_training()
        request.assert_not_called()
        self.assertIs(self.page._stack.currentWidget(), self.page._train)
        self.assertTrue(self.page.has_unfinished_puzzle())

    def test_daily_asks_before_replacing_an_unfinished_puzzle(self):
        self._load(self.page)
        with (
            mock.patch.object(
                puzzle_sessions_module.QMessageBox,
                "question",
                return_value=QMessageBox.StandardButton.No,
            ) as question,
            mock.patch.object(self.page, "_start_online_request") as request,
        ):
            self.page._start_daily()
        question.assert_called_once_with(
            self.page,
            "未完成的谜题",
            "有一道未完成的谜题，是否放弃并开始新题目？",
        )
        request.assert_not_called()
        self.assertIs(self.page._stack.currentWidget(), self.page._train)

        with (
            mock.patch.object(
                puzzle_sessions_module.QMessageBox,
                "question",
                return_value=QMessageBox.StandardButton.Yes,
            ),
            mock.patch.object(self.page, "_start_online_request") as request,
        ):
            self.page._start_daily()
        request.assert_called_once_with("daily", {"difficulty": self.page._difficulty})
        self.assertIsNone(load_unfinished_puzzle(self.dir))


if __name__ == "__main__":
    unittest.main()
