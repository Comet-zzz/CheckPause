import os
import tempfile
import unittest

from checkpause.data.unfinished_puzzle import (
    clear_unfinished_puzzle,
    load_unfinished_puzzle,
    save_unfinished_puzzle,
)


class UnfinishedPuzzleTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = self._tmp.name

    def _state(self):
        return {
            "puzzle": {"id": "p1", "fen": "fen", "moves": ["a1a2"], "rating": 1500},
            "progress": 0,
            "online_rated": True,
            "practice_mode": False,
            "review_puzzles": [],
            "review_index": -1,
            "retry_mode": False,
            "train_origin": "hub",
            "client_attempt_id": "abc",
            "hinted": False,
            "elapsed_ms": 2300,
            "online_rating": 1500,
            "online_rd": 80,
            "account": "alice",
            "account_id": 7,
            "challenge": None,
        }

    def test_missing_file_is_none(self):
        self.assertIsNone(load_unfinished_puzzle(self.dir))

    def test_round_trip_and_clear(self):
        state = self._state()
        self.assertTrue(save_unfinished_puzzle(state, self.dir))
        self.assertEqual(load_unfinished_puzzle(self.dir), state)
        self.assertTrue(os.path.isfile(os.path.join(self.dir, "unfinished_puzzle.json")))
        self.assertTrue(clear_unfinished_puzzle(self.dir))
        self.assertIsNone(load_unfinished_puzzle(self.dir))
        self.assertTrue(clear_unfinished_puzzle(self.dir))

    def test_corrupt_or_wrong_shape_is_ignored(self):
        path = os.path.join(self.dir, "unfinished_puzzle.json")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("{broken")
        self.assertIsNone(load_unfinished_puzzle(self.dir))
        self.assertFalse(save_unfinished_puzzle({"puzzle": [], "progress": 0}, self.dir))
        path = os.path.join(self.dir, "unfinished_puzzle.json")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write('{"version": 1, "state": {"puzzle": {"fen": "x"}, "progress": -1}}')
        self.assertIsNone(load_unfinished_puzzle(self.dir))
        self.assertFalse(save_unfinished_puzzle(None, self.dir))
        self.assertFalse(save_unfinished_puzzle({"progress": 0}, self.dir))


if __name__ == "__main__":
    unittest.main()
