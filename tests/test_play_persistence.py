import os
import tempfile
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    import chess
    from PySide6.QtWidgets import QApplication

    from checkpause.config import PLAY_TIME_CONTROLS
    from checkpause.data.game_records import load_game_records
    from checkpause.data.unfinished_game import load_unfinished_game
    from checkpause.gui.pages.play_page import PlayPage

    _APP = QApplication.instance() or QApplication([])
except Exception:
    _APP = None


@unittest.skipUnless(_APP is not None, "Qt is not available")
class PlayPersistenceTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = self._tmp.name
        self.page = PlayPage(storage_base_dir=self.dir)
        if not self.page._openings or not self.page._endgames:
            self.skipTest("bundled openings or endgames are not present")
        self._engine_patches = [
            mock.patch.object(self.page, "_start_engine"),
            mock.patch.object(self.page, "_warm_engine"),
        ]
        for patcher in self._engine_patches:
            patcher.start()
            self.addCleanup(patcher.stop)

    def tearDown(self):
        self.page.shutdown()

    def _start_and_move(self):
        self.page._start_game()
        self.page._push_move(chess.Move.from_uci("e2e4"))

    def test_starting_saves_snapshot_and_moves_update_it(self):
        with mock.patch.object(self.page, "_start_engine"):
            self.page._start_game()
        snapshot = load_unfinished_game(self.dir)
        self.assertIsNotNone(snapshot)
        self.assertEqual(snapshot["session"]["moves"], [])
        self.assertEqual(snapshot["setup"]["level"], self.page._level_rating)

        with mock.patch.object(self.page, "_start_engine"):
            self.page._push_move(chess.Move.from_uci("e2e4"))
        snapshot = load_unfinished_game(self.dir)
        self.assertEqual(snapshot["session"]["moves"], ["e2e4"])
        self.assertEqual(snapshot["session"]["human_color"], "white")
        self.assertEqual(snapshot["setup"]["time_id"], self.page._time_id)
        self.assertEqual(
            snapshot["session"]["clock_remaining"] is not None, self.page._session.clock_enabled
        )

    def test_suspend_on_hide_pauses_and_writes_snapshot(self):
        self.page.show()
        _APP.processEvents()
        self._start_and_move()
        self.page.hide()
        _APP.processEvents()
        self.assertTrue(self.page._session.paused)
        snapshot = load_unfinished_game(self.dir)
        self.assertIsNotNone(snapshot)
        self.assertTrue(snapshot["session"]["paused"])
        self.assertEqual(snapshot["session"]["moves"], ["e2e4"])

    def test_restore_snapshot_into_fresh_page_and_resume(self):
        self.page._level_rating = 1800
        self.page._time_id = PLAY_TIME_CONTROLS[1]["id"]
        self.page._start_mode = "endgame"
        self.page._endgame_index = 0
        self.page._prepare_game()
        self.page._start_game()
        self.page.suspend_active_game()
        snapshot = load_unfinished_game(self.dir)
        self.assertEqual(snapshot["setup"]["start_mode"], "endgame")
        self.assertEqual(snapshot["setup"]["level"], 1800)
        self.assertEqual(snapshot["session"]["moves"], [])

        fresh = PlayPage(storage_base_dir=self.dir)
        self.addCleanup(fresh.shutdown)
        with (
            mock.patch.object(fresh, "_start_engine") as start_engine,
            mock.patch.object(fresh, "_warm_engine"),
        ):
            self.assertTrue(fresh.restore_unfinished_game(snapshot))
            self.assertTrue(fresh.has_unfinished_game())
            self.assertTrue(fresh._session.paused)
            self.assertEqual(fresh._level_rating, 1800)
            self.assertEqual(fresh._start_mode, "endgame")
            self.assertEqual(fresh._endgame_index, 0)
            self.assertEqual(fresh._time_id, PLAY_TIME_CONTROLS[1]["id"])
            self.assertEqual(fresh._session.start_fen, self.page._session.start_fen)
            self.assertTrue(fresh.resume_game())
            self.assertFalse(fresh._session.paused)
            if fresh._session.board.turn != fresh._session.human_color:
                start_engine.assert_called_once_with()
            else:
                start_engine.assert_not_called()

    def test_resume_restarts_engine_after_restoring_human_move(self):
        self._start_and_move()
        self.page.suspend_active_game()
        snapshot = load_unfinished_game(self.dir)
        fresh = PlayPage(storage_base_dir=self.dir)
        self.addCleanup(fresh.shutdown)
        with (
            mock.patch.object(fresh, "_start_engine") as start_engine,
            mock.patch.object(fresh, "_warm_engine"),
        ):
            self.assertTrue(fresh.restore_unfinished_game(snapshot))
            self.assertEqual([move.uci() for move in fresh._session.moves], ["e2e4"])
            self.assertEqual(fresh._session.board.fen(), self.page._session.board.fen())
            self.assertEqual(fresh._session.clock_remaining, self.page._session.clock_remaining)
            self.assertTrue(fresh.resume_game())
            start_engine.assert_called_once_with()

    def test_restore_rejects_malformed_or_duplicate_snapshot(self):
        fresh = PlayPage(storage_base_dir=self.dir)
        self.addCleanup(fresh.shutdown)
        self.assertFalse(fresh.restore_unfinished_game(None))
        self.assertFalse(fresh.restore_unfinished_game({"setup": {}, "session": {}}))
        self.assertFalse(fresh.has_unfinished_game())
        with mock.patch.object(self.page, "_warm_engine"):
            self.page._start_game()
        snapshot = load_unfinished_game(self.dir)
        self.assertTrue(fresh.restore_unfinished_game(snapshot))
        self.assertFalse(fresh.restore_unfinished_game(snapshot))

    def test_discard_clears_snapshot_and_writes_no_record(self):
        self._start_and_move()
        self.assertTrue(self.page.has_unfinished_game())
        self.page.discard_unfinished_game()
        self.assertFalse(self.page.has_unfinished_game())
        self.assertIsNone(load_unfinished_game(self.dir))
        records = load_game_records(self.dir)
        self.assertEqual(records["totals"], {"win": 0, "loss": 0, "draw": 0})
        self.assertEqual(records["games"], [])

    def test_finished_game_records_once_and_clears_unfinished(self):
        self._start_and_move()
        self.page._draw()
        self.assertFalse(self.page.has_unfinished_game())
        self.assertIsNone(load_unfinished_game(self.dir))
        records = load_game_records(self.dir)
        self.assertEqual(records["totals"], {"win": 0, "loss": 0, "draw": 1})
        self.assertEqual(len(records["games"]), 1)
        record = records["games"][0]
        self.assertEqual(record["result"], "draw")
        self.assertEqual(record["reason"], "agreement")
        self.assertEqual(record["move_count"], 1)
        self.assertEqual(record["human_color"], "white")
        self.assertEqual(record["mode"], "standard")
        self.assertIn("e4", record["pgn"])
        # A repeated end-of-game callback must not create a second record.
        self.page._after_game_end("agreement")
        self.assertEqual(len(load_game_records(self.dir)["games"]), 1)

    def test_resign_and_timeout_are_recorded_as_loss_and_win(self):
        self._start_and_move()
        self.page._resign()
        records = load_game_records(self.dir)
        self.assertEqual(records["totals"], {"win": 0, "loss": 1, "draw": 0})
        self.assertEqual(records["games"][0]["reason"], "resign")

        self.page._prepare_game()
        with mock.patch.object(self.page, "_start_engine"):
            self.page._start_game()
            self.page._push_move(chess.Move.from_uci("d2d4"))
        with mock.patch.object(self.page._session, "tick", return_value=chess.BLACK):
            self.page._on_clock_tick()
        records = load_game_records(self.dir)
        self.assertEqual(records["totals"], {"win": 1, "loss": 1, "draw": 0})
        self.assertEqual(records["games"][0]["result"], "win")
        self.assertEqual(records["games"][0]["reason"], "timeout")

    def test_chess960_setup_round_trips(self):
        self.page._on_variant_clicked("chess960")
        with mock.patch.object(self.page, "_start_engine"):
            self.page._start_game()
        snapshot = load_unfinished_game(self.dir)
        self.assertTrue(snapshot["session"]["chess960"])
        fresh = PlayPage(storage_base_dir=self.dir)
        self.addCleanup(fresh.shutdown)
        self.assertTrue(fresh.restore_unfinished_game(snapshot))
        self.assertEqual(fresh._variant, "chess960")
        self.assertTrue(fresh._session.chess960)
        self.assertEqual(fresh._chess960_index, self.page._chess960_index)


if __name__ == "__main__":
    unittest.main()
