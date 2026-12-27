import os
import tempfile
import unittest

from checkpause.data.unfinished_game import (
    clear_unfinished_game,
    load_unfinished_game,
    save_unfinished_game,
)


class UnfinishedGameTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = self._tmp.name

    def _snapshot(self):
        return {
            "setup": {
                "level": 1500,
                "time_id": "3+2",
                "start_mode": "standard",
                "variant": "standard",
                "chess960_index": 0,
                "opening_index": -1,
                "endgame_index": -1,
            },
            "session": {
                "human_color": "white",
                "start_fen": None,
                "chess960": False,
                "moves": ["e2e4", "e7e5"],
                "opening_ply": 0,
                "time_control": {"base": 180.0, "increment": 2.0},
                "clock_remaining": {"white": 176.0, "black": 180.0},
                "clock_started": True,
                "paused": True,
            },
        }

    def test_missing_file_returns_none(self):
        self.assertIsNone(load_unfinished_game(self.dir))

    def test_round_trip_and_clear(self):
        snapshot = self._snapshot()
        self.assertTrue(save_unfinished_game(snapshot, self.dir))
        self.assertEqual(load_unfinished_game(self.dir), snapshot)
        self.assertTrue(os.path.isfile(os.path.join(self.dir, "unfinished_game.json")))
        self.assertTrue(clear_unfinished_game(self.dir))
        self.assertIsNone(load_unfinished_game(self.dir))
        # Clearing an already absent file is harmless.
        self.assertTrue(clear_unfinished_game(self.dir))

    def test_corrupt_file_is_ignored(self):
        path = os.path.join(self.dir, "unfinished_game.json")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("{broken")
        self.assertIsNone(load_unfinished_game(self.dir))

    def test_wrong_shape_is_ignored(self):
        self.assertTrue(save_unfinished_game({"setup": {}, "session": {}}, self.dir))
        path = os.path.join(self.dir, "unfinished_game.json")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write('{"version": 1, "game": {"setup": []}}')
        self.assertIsNone(load_unfinished_game(self.dir))

    def test_invalid_snapshot_is_not_written(self):
        self.assertFalse(save_unfinished_game(None, self.dir))
        self.assertFalse(save_unfinished_game("game", self.dir))
        self.assertIsNone(load_unfinished_game(self.dir))


if __name__ == "__main__":
    unittest.main()
