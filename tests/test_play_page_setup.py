import os
import tempfile
import unittest
from unittest import mock

import chess

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication

    from checkpause.gui.pages import play_page as play_page_module
    from checkpause.gui.pages.play_page import PlayPage

    _APP = QApplication.instance() or QApplication([])
except Exception:
    _APP = None


@unittest.skipUnless(_APP is not None, "Qt is not available")
class PlaySetupTests(unittest.TestCase):
    def setUp(self):
        self._storage = tempfile.TemporaryDirectory()
        self.addCleanup(self._storage.cleanup)
        self.page = PlayPage(storage_base_dir=self._storage.name)
        if not self.page._openings or not self.page._endgames:
            self.skipTest("bundled openings or endgames are not present")

    def tearDown(self):
        self.page.shutdown()

    def test_standard_mode_hides_the_extra_selectors(self):
        self.assertEqual(self.page._start_mode, "standard")
        self.assertTrue(self.page._opening_card.isHidden())
        self.assertTrue(self.page._endgame_combo.isHidden())

    def test_stockfish_avatar_takes_the_opponent_side(self):
        self.assertEqual(self.page._avatar_label.property("side"), "black")
        self.assertFalse(self.page._avatar_label.pixmap().isNull())

        self.page._side_buttons[chess.BLACK].click()
        self.assertEqual(self.page._avatar_label.property("side"), "white")
        self.assertFalse(self.page._avatar_label.pixmap().isNull())

    def test_board_is_disabled_until_start_button_is_clicked(self):
        self.assertFalse(self.page.board.can_pick(chess.E2))

        with mock.patch.object(self.page, "_warm_engine"):
            self.page._btn_start.click()

        self.assertTrue(self.page.board.can_pick(chess.E2))

    def test_cancelling_the_opening_picker_keeps_standard_mode(self):
        with mock.patch.object(play_page_module, "choose_opening_dialog", return_value=None):
            self.page._mode_buttons["opening"].click()
        self.assertEqual(self.page._start_mode, "standard")
        self.assertTrue(self.page._mode_buttons["standard"].isChecked())

    def test_choosing_an_opening_applies_its_moves(self):
        opening = self.page._openings[0]
        with mock.patch.object(play_page_module, "choose_opening_dialog", return_value=opening):
            self.page._mode_buttons["opening"].click()
        self.assertEqual(self.page._start_mode, "opening")
        self.assertEqual(len(self.page._session.moves), len(opening["moves"]))
        self.assertEqual(self.page._opening_name.text(), opening["name_zh"])
        self.assertFalse(self.page._opening_card.isHidden())

    def test_endgame_mode_selects_the_first_endgame(self):
        endgame = self.page._endgames[0]
        self.page._mode_buttons["endgame"].click()
        self.assertEqual(self.page._start_mode, "endgame")
        self.assertEqual(self.page._session.start_fen, endgame["fen"])
        self.assertFalse(self.page._endgame_combo.isHidden())

    def test_switching_back_to_opening_keeps_the_previous_choice(self):
        opening = self.page._openings[0]
        with mock.patch.object(play_page_module, "choose_opening_dialog", return_value=opening):
            self.page._mode_buttons["opening"].click()
        self.page._mode_buttons["standard"].click()
        with mock.patch.object(
            play_page_module,
            "choose_opening_dialog",
            side_effect=AssertionError("the picker should not reopen"),
        ):
            self.page._mode_buttons["opening"].click()
        self.assertEqual(self.page._start_mode, "opening")
        self.assertEqual(self.page._opening_index, 0)

    def test_chess960_variant_shows_its_own_setup(self):
        self.page._on_variant_clicked("chess960")
        self.assertEqual(self.page._variant, "chess960")
        self.assertTrue(self.page._variant_buttons["chess960"].isChecked())
        self.assertTrue(self.page._session.chess960)
        self.assertTrue(self.page._standard_block.isHidden())
        self.assertFalse(self.page._chess960_block.isHidden())
        self.assertEqual(
            self.page._session.start_fen,
            chess.Board.from_chess960_pos(self.page._chess960_index).fen(),
        )
        self.assertFalse(self.page._btn_start.isHidden())

    def test_typing_a_number_waits_for_the_load_button(self):
        self.page._on_variant_clicked("chess960")
        before = self.page._chess960_index
        target = (before + 1) % 960
        self.page._chess960_spin.setValue(target)

        self.assertEqual(self.page._chess960_index, before)
        self.assertEqual(
            self.page._session.start_fen,
            chess.Board.from_chess960_pos(before).fen(),
        )

        self.page._btn_load_960.click()

        self.assertEqual(self.page._chess960_index, target)
        self.assertEqual(
            self.page._session.start_fen,
            chess.Board.from_chess960_pos(target).fen(),
        )

    def test_switching_back_to_standard_restores_the_board(self):
        self.page._on_variant_clicked("chess960")
        self.page._on_variant_clicked("standard")
        self.assertFalse(self.page._session.chess960)
        self.assertFalse(self.page.board._chess960)
        self.assertIsNone(self.page._session.start_fen)

    def test_clicking_the_active_variant_keeps_the_setup_visible(self):
        self.assertTrue(self.page._variant_buttons["standard"].isChecked())
        self.page._on_variant_clicked("standard")
        self.assertEqual(self.page._variant, "standard")
        self.assertTrue(self.page._variant_buttons["standard"].isChecked())
        self.assertFalse(self.page._setup_body.isHidden())

    def test_game_finish_emits_the_result(self):
        results = []
        self.page.game_finished.connect(results.append)
        with mock.patch.object(self.page._session, "finish_if_over", return_value=True):
            self.page._session.result_kind = "win"
            self.assertTrue(self.page._finish_if_over())
        self.assertEqual(results, ["win"])

    def test_engine_timeout_loss_for_it_emits_a_timeout_win(self):
        results = []
        self.page.game_finished.connect(results.append)
        with mock.patch.object(self.page._session, "tick", return_value=chess.BLACK):
            self.page._on_clock_tick()
        self.assertEqual(results, ["timeout_win"])

    def test_winning_unlocks_the_stockfish_avatar_in_the_profile(self):
        from checkpause.data import profile
        from checkpause.gui.main_window import MainWindow

        window = mock.Mock()
        window._language = "zh-CN"
        window.profile = {"avatar": "pawn", "unlocked_avatars": ["pawn"]}
        with (
            mock.patch.object(profile, "save_profile") as save,
            mock.patch(
                "checkpause.gui.main_window.avatar_unlocked_dialog",
                return_value=False,
            ) as prompt,
        ):
            MainWindow._on_play_finished(window, "resign")
            self.assertEqual(window.profile["unlocked_avatars"], ["pawn"])
            MainWindow._on_play_finished(window, "win")
            MainWindow._on_play_finished(window, "timeout_win")
        self.assertEqual(window.profile["unlocked_avatars"], ["pawn", "fish"])
        self.assertEqual(save.call_count, 1)
        prompt.assert_called_once_with(window, "zh-CN")

    def test_first_win_prompts_and_equips_the_unlocked_avatar(self):
        from checkpause.data import profile
        from checkpause.gui.main_window import MainWindow

        window = mock.Mock()
        window._language = "zh-CN"
        window.profile = {"avatar": "pawn", "unlocked_avatars": ["pawn"]}
        with (
            mock.patch.object(profile, "save_profile"),
            mock.patch(
                "checkpause.gui.main_window.avatar_unlocked_dialog",
                return_value=True,
            ) as prompt,
        ):
            MainWindow._on_play_finished(window, "win")
        prompt.assert_called_once_with(window, "zh-CN")
        window._change_avatar.assert_called_once_with("fish")

    def test_draw_button_sits_between_undo_and_resign_and_ends_as_draw(self):
        layout = self.page._action_row.layout()
        self.assertEqual(
            layout.indexOf(self.page._btn_draw),
            layout.indexOf(self.page._btn_undo) + 1,
        )
        self.assertEqual(
            layout.indexOf(self.page._btn_resign),
            layout.indexOf(self.page._btn_draw) + 1,
        )
        self.assertEqual(self.page._btn_draw.text(), "½")

        self.page._started = True
        self.page._session.moves.append(chess.Move.from_uci("e2e4"))
        self.page._update_buttons()
        self.assertTrue(self.page._btn_draw.isEnabled())
        self.page._btn_draw.click()
        self.assertTrue(self.page._session.game_over)
        self.assertEqual(self.page._session.result_kind, "draw")


if __name__ == "__main__":
    unittest.main()
