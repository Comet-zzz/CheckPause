import os
import tempfile
import unittest
from unittest import mock

from checkpause.assets import (
    DEFAULT_AVATAR,
    DEFAULT_BOARD_THEME,
    DEFAULT_PIECE_SET,
    DEFAULT_SOUND_SET,
    SOUND_OFF,
    STOCKFISH_AVATAR,
)
from checkpause.config import DEFAULT_ANALYSIS_DEPTH, DEFAULT_EVAL_DEPTH, DEFAULT_HINT_ENABLED
from checkpause.data import profile


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.path = os.path.join(self._tmp.name, "profile.json")
        patches = [
            mock.patch.object(profile, "PROFILE_FILE", self.path),
            mock.patch.object(
                profile,
                "LEGACY_PROFILE_FILE",
                os.path.join(self._tmp.name, "legacy.json"),
            ),
            mock.patch.object(profile, "ensure_data_dir", lambda: self._tmp.name),
        ]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)

    def test_missing_profile_returns_none(self):
        self.assertIsNone(profile.load_profile())

    def test_create_and_load_profile(self):
        profile.create_profile("Tester", "en-US")
        loaded = profile.load_profile()
        self.assertEqual(loaded["username"], "Tester")
        self.assertEqual(loaded["language"], "en-US")
        self.assertEqual(loaded["piece_set"], DEFAULT_PIECE_SET)
        self.assertEqual(loaded["board_theme"], DEFAULT_BOARD_THEME)
        self.assertEqual(loaded["sound_set"], DEFAULT_SOUND_SET)

    def test_open_profile_keeps_history_when_reopening(self):
        created = profile.create_profile("Tester")
        profile.update_profile(created, 80, "1. e4 e5")

        reopened = profile.open_profile("player", "en-US")
        self.assertEqual(reopened["username"], "Tester")
        self.assertEqual(reopened["language"], "en-US")
        self.assertEqual(reopened["history"], created["history"])

        cloud = profile.open_profile("CloudName", "zh-CN", use_username=True)
        self.assertEqual(cloud["username"], "CloudName")
        self.assertEqual(cloud["history"], created["history"])

    def test_avatar_defaults_and_legacy_profiles_get_the_pawn(self):
        created = profile.create_profile("Tester")
        self.assertEqual(created["avatar"], DEFAULT_AVATAR)
        self.assertEqual(created["unlocked_avatars"], [DEFAULT_AVATAR])

        legacy = os.path.join(self._tmp.name, "legacy.json")
        with open(legacy, "w", encoding="utf-8") as handle:
            handle.write('{"username": "Legacy"}')
        loaded = profile.load_profile()
        self.assertEqual(loaded["avatar"], DEFAULT_AVATAR)
        self.assertEqual(loaded["unlocked_avatars"], [DEFAULT_AVATAR])

    def test_avatar_unlock_and_selection_persist(self):
        created = profile.create_profile("Tester")
        profile.set_avatar(created, STOCKFISH_AVATAR)
        self.assertEqual(profile.load_profile()["avatar"], DEFAULT_AVATAR)

        profile.unlock_avatar(created, STOCKFISH_AVATAR)
        loaded = profile.load_profile()
        self.assertEqual(loaded["unlocked_avatars"], [DEFAULT_AVATAR, STOCKFISH_AVATAR])

        profile.set_avatar(created, STOCKFISH_AVATAR)
        self.assertEqual(profile.load_profile()["avatar"], STOCKFISH_AVATAR)

    def test_sound_set_can_be_changed_and_persists(self):
        created = profile.create_profile("Tester")
        profile.set_sound_set(created, SOUND_OFF)
        self.assertEqual(profile.load_profile()["sound_set"], SOUND_OFF)
        profile.set_sound_set(created, DEFAULT_SOUND_SET)
        self.assertEqual(profile.load_profile()["sound_set"], DEFAULT_SOUND_SET)

    def test_eval_preferences_default_and_persist(self):
        created = profile.create_profile("Tester")
        self.assertEqual(created["hint_enabled"], DEFAULT_HINT_ENABLED)
        self.assertEqual(created["eval_depth"], DEFAULT_EVAL_DEPTH)

        profile.set_hint_enabled(created, False)
        profile.set_eval_depth(created, 20)
        loaded = profile.load_profile()
        self.assertFalse(loaded["hint_enabled"])
        self.assertEqual(loaded["eval_depth"], 20)

    def test_unknown_eval_depth_falls_back_to_the_default(self):
        created = profile.create_profile("Tester")
        profile.set_eval_depth(created, 999)
        self.assertEqual(profile.load_profile()["eval_depth"], DEFAULT_EVAL_DEPTH)

    def test_analysis_depth_defaults_persists_and_falls_back(self):
        created = profile.create_profile("Tester")
        self.assertEqual(created["analysis_depth"], DEFAULT_ANALYSIS_DEPTH)

        profile.set_analysis_depth(created, 18)
        self.assertEqual(profile.load_profile()["analysis_depth"], 18)

        profile.set_analysis_depth(created, 999)
        self.assertEqual(profile.load_profile()["analysis_depth"], DEFAULT_ANALYSIS_DEPTH)

    def test_legacy_profile_gets_the_default_eval_preferences(self):
        legacy = os.path.join(self._tmp.name, "legacy.json")
        with open(legacy, "w", encoding="utf-8") as handle:
            handle.write('{"username": "Legacy"}')
        loaded = profile.load_profile()
        self.assertEqual(loaded["hint_enabled"], DEFAULT_HINT_ENABLED)
        self.assertEqual(loaded["eval_depth"], DEFAULT_EVAL_DEPTH)
        self.assertEqual(loaded["analysis_depth"], DEFAULT_ANALYSIS_DEPTH)

    def test_unknown_sound_set_falls_back_to_the_default(self):
        created = profile.create_profile("Tester")
        profile.set_sound_set(created, "nonsense")
        self.assertEqual(profile.load_profile()["sound_set"], DEFAULT_SOUND_SET)

    def test_legacy_profile_gets_the_default_sound_set(self):
        legacy = os.path.join(self._tmp.name, "legacy.json")
        with open(legacy, "w", encoding="utf-8") as handle:
            handle.write('{"username": "Legacy"}')
        self.assertEqual(profile.load_profile()["sound_set"], DEFAULT_SOUND_SET)

    def test_boolean_sound_preference_is_migrated(self):
        legacy = os.path.join(self._tmp.name, "legacy.json")
        with open(legacy, "w", encoding="utf-8") as handle:
            handle.write('{"username": "Legacy", "sound": false}')
        loaded = profile.load_profile()
        self.assertEqual(loaded["sound_set"], SOUND_OFF)
        self.assertNotIn("sound", loaded)

    def test_update_profile_records_history(self):
        created = profile.create_profile("Tester")
        updated = profile.update_profile(created, 88.0, "1. e4 e5")
        self.assertEqual(updated["total_games"], 1)
        self.assertEqual(updated["latest_accuracy"], 88.0)
        self.assertEqual(len(updated["history"]), 1)
        self.assertEqual(updated["history"][0]["accuracy"], 88.0)

    def test_clear_history_keeps_the_profile_but_forgets_games(self):
        created = profile.create_profile("Tester")
        profile.update_profile(created, 88.0, "1. e4 e5")
        cleared = profile.clear_history(created)
        self.assertEqual(cleared["username"], "Tester")
        self.assertEqual(cleared["total_games"], 0)
        self.assertIsNone(cleared["latest_accuracy"])
        self.assertEqual(cleared["history"], [])

    def test_delete_history_record_removes_only_that_game(self):
        created = profile.create_profile("Tester")
        profile.update_profile(created, 70.0, "1. e4")
        profile.update_profile(created, 80.0, "1. d4")
        profile.update_profile(created, 90.0, "1. c4")
        deleted = profile.delete_history_record(created, 1)
        self.assertEqual([record["accuracy"] for record in deleted["history"]], [70.0, 90.0])
        self.assertEqual(deleted["total_games"], 2)
        self.assertEqual(deleted["latest_accuracy"], 90.0)
        self.assertEqual(profile.load_profile()["history"], deleted["history"])

    def test_delete_history_record_recalculates_latest_accuracy(self):
        created = profile.create_profile("Tester")
        profile.update_profile(created, 70.0, "1. e4")
        profile.update_profile(created, 90.0, "1. d4")
        deleted = profile.delete_history_record(created, 1)
        self.assertEqual(deleted["latest_accuracy"], 70.0)

    def test_delete_history_records_removes_several_games(self):
        created = profile.create_profile("Tester")
        profile.update_profile(created, 70.0, "1. e4")
        profile.update_profile(created, 80.0, "1. d4")
        profile.update_profile(created, 90.0, "1. c4")
        deleted = profile.delete_history_records(created, [0, 2, 2, 99])
        self.assertEqual([record["accuracy"] for record in deleted["history"]], [80.0])
        self.assertEqual(deleted["total_games"], 1)
        self.assertEqual(deleted["latest_accuracy"], 80.0)

    def test_deleting_last_history_record_clears_latest_accuracy(self):
        created = profile.create_profile("Tester")
        profile.update_profile(created, 88.0, "1. e4 e5")
        deleted = profile.delete_history_record(created, 0)
        self.assertEqual(deleted["history"], [])
        self.assertEqual(deleted["total_games"], 0)
        self.assertIsNone(deleted["latest_accuracy"])

    def test_delete_history_record_ignores_an_invalid_index(self):
        created = profile.create_profile("Tester")
        profile.update_profile(created, 88.0, "1. e4 e5")
        unchanged = profile.delete_history_record(created, 5)
        self.assertEqual(len(unchanged["history"]), 1)
        self.assertEqual(unchanged["total_games"], 1)

    def test_history_and_average_are_kept_per_rule_variant(self):
        created = profile.create_profile("Tester")
        profile.update_profile(created, 70.0, "1. e4", "standard")
        profile.update_profile(created, 90.0, "1. d4", "chess960")
        profile.update_profile(created, 80.0, "1. c4")
        self.assertEqual(
            [record["variant"] for record in created["history"]],
            ["standard", "chess960", "standard"],
        )
        self.assertAlmostEqual(profile.get_avg_accuracy(created, "standard"), 75.0)
        self.assertAlmostEqual(profile.get_avg_accuracy(created, "chess960"), 90.0)
        self.assertAlmostEqual(profile.get_avg_accuracy(created), 80.0)

    def test_records_without_a_variant_count_as_standard(self):
        self.assertEqual(profile.record_variant({"accuracy": 80}), "standard")
        legacy = {"history": [{"accuracy": 60}, {"accuracy": 90}]}
        self.assertEqual(len(profile.history_for_variant(legacy, "standard")), 2)
        self.assertEqual(profile.history_for_variant(legacy, "chess960"), [])
        self.assertAlmostEqual(profile.get_avg_accuracy(legacy, "standard"), 75.0)

    def test_legacy_profile_is_migrated(self):
        legacy = os.path.join(self._tmp.name, "legacy.json")
        with open(legacy, "w", encoding="utf-8") as handle:
            handle.write('{"username": "Legacy"}')
        loaded = profile.load_profile()
        self.assertEqual(loaded["username"], "Legacy")
        self.assertTrue(os.path.exists(self.path))
        self.assertFalse(os.path.exists(legacy))


if __name__ == "__main__":
    unittest.main()
