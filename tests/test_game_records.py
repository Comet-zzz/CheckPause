import os
import tempfile
import unittest

from checkpause.data.game_records import (
    RECORD_LIMIT,
    RESULT_DRAW,
    RESULT_LOSS,
    RESULT_WIN,
    append_game_record,
    load_game_records,
    outcome_for_result_kind,
)


class GameRecordsTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = self._tmp.name

    def _append(self, result_kind="win", **overrides):
        kwargs = {
            "result_kind": result_kind,
            "reason": "checkmate",
            "human_color": "white",
            "variant": "standard",
            "mode": "standard",
            "level": 1500,
            "move_count": 32,
            "pgn": "1. e4 e5 2. Qh5 Nc6 3. Bc4 Nf6 4. Qxf7#",
            "time_control": {"base": 180, "increment": 2},
            "base_dir": self.dir,
            "now": "2026-12-26 14:30:00",
        }
        kwargs.update(overrides)
        return append_game_record(**kwargs)

    def test_missing_file_is_empty(self):
        self.assertEqual(
            load_game_records(self.dir),
            {"totals": {"win": 0, "loss": 0, "draw": 0}, "games": []},
        )

    def test_outcome_mapping(self):
        self.assertEqual(outcome_for_result_kind("win"), RESULT_WIN)
        self.assertEqual(outcome_for_result_kind("timeout_win"), RESULT_WIN)
        self.assertEqual(outcome_for_result_kind("lose"), RESULT_LOSS)
        self.assertEqual(outcome_for_result_kind("timeout_lose"), RESULT_LOSS)
        self.assertEqual(outcome_for_result_kind("resign"), RESULT_LOSS)
        self.assertEqual(outcome_for_result_kind("draw"), RESULT_DRAW)
        self.assertIsNone(outcome_for_result_kind("unknown"))

    def test_records_results_totals_and_newest_first(self):
        first = self._append("win", now="2026-12-26 14:30:00")
        second = self._append("resign", reason="resign", now="2026-12-26 14:35:00")
        third = self._append("draw", reason="agreement", now="2026-12-26 14:40:00")
        self.assertIsNotNone(first)
        self.assertIsNotNone(second)
        self.assertIsNotNone(third)
        data = load_game_records(self.dir)
        self.assertEqual(data["totals"], {"win": 1, "loss": 1, "draw": 1})
        self.assertEqual(
            [record["id"] for record in data["games"]], [third["id"], second["id"], first["id"]]
        )
        latest = data["games"][0]
        self.assertEqual(latest["result"], RESULT_DRAW)
        self.assertEqual(latest["reason"], "agreement")
        self.assertEqual(latest["date"], "2026-12-26 14:40:00")
        self.assertEqual(latest["human_color"], "white")
        self.assertEqual(latest["level"], 1500)
        self.assertEqual(latest["move_count"], 32)
        self.assertEqual(latest["time_control"], {"base": 180.0, "increment": 2.0})
        self.assertIn("Qxf7#", latest["pgn"])

    def test_invalid_result_is_rejected(self):
        self.assertIsNone(self._append("weird"))
        self.assertEqual(load_game_records(self.dir)["totals"]["win"], 0)

    def test_lifetime_totals_survive_game_cap(self):
        for index in range(RECORD_LIMIT + 2):
            self.assertTrue(self._append("win", move_count=index))
        data = load_game_records(self.dir)
        self.assertEqual(len(data["games"]), RECORD_LIMIT)
        self.assertEqual(data["totals"]["win"], RECORD_LIMIT + 2)
        self.assertEqual(data["games"][0]["move_count"], RECORD_LIMIT + 1)
        self.assertEqual(data["games"][-1]["move_count"], 2)
        self.assertNotIn(0, [record["move_count"] for record in data["games"]])
        self.assertNotIn(1, [record["move_count"] for record in data["games"]])

    def test_corrupt_file_falls_back_to_empty(self):
        path = os.path.join(self.dir, "play_records.json")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("[not json")
        self.assertEqual(
            load_game_records(self.dir),
            {"totals": {"win": 0, "loss": 0, "draw": 0}, "games": []},
        )
        self.assertIsNotNone(self._append("win"))

    def test_missing_totals_are_recomputed_from_games(self):
        path = os.path.join(self.dir, "play_records.json")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(
                '{"version": 1, "games": ['
                '{"id": "a", "date": "d", "result": "draw", "reason": "unknown"},'
                '{"id": "b", "date": "d", "result": "win", "reason": "resign"}'
                "]}"
            )
        data = load_game_records(self.dir)
        self.assertEqual(data["totals"], {"win": 1, "loss": 0, "draw": 1})
        self.assertEqual(data["games"][0]["reason"], "other")
        self.assertEqual(data["games"][0]["time_control"], {"base": None, "increment": 0.0})


if __name__ == "__main__":
    unittest.main()
