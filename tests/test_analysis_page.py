import os
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication

    from checkpause.core.pgn import parse_single_game
    from checkpause.gui.pages import analysis_page
    from checkpause.gui.pages.analysis_page import AnalysisPage

    _APP = QApplication.instance() or QApplication([])
except Exception:
    _APP = None


@unittest.skipUnless(_APP is not None, "Qt is not available")
class ImageRecognitionGateTests(unittest.TestCase):
    def test_image_button_is_disabled_when_recognition_is_off(self):
        with mock.patch.object(analysis_page, "IMAGE_RECOGNITION_ENABLED", False):
            page = AnalysisPage()
        self.assertFalse(page._btn_image.isEnabled())

    def test_image_button_is_enabled_when_recognition_is_on(self):
        with mock.patch.object(analysis_page, "IMAGE_RECOGNITION_ENABLED", True):
            page = AnalysisPage()
        self.assertTrue(page._btn_image.isEnabled())

    def test_busy_never_enables_the_image_button_when_recognition_is_off(self):
        with mock.patch.object(analysis_page, "IMAGE_RECOGNITION_ENABLED", False):
            page = AnalysisPage()
            page.set_busy(False)
        self.assertFalse(page._btn_image.isEnabled())

    def test_busy_toggles_the_image_button_when_recognition_is_on(self):
        with mock.patch.object(analysis_page, "IMAGE_RECOGNITION_ENABLED", True):
            page = AnalysisPage()
            page.set_busy(True)
            self.assertFalse(page._btn_image.isEnabled())
            page.set_busy(False)
        self.assertTrue(page._btn_image.isEnabled())

    def test_the_primary_action_lives_in_the_bottom_action_bar(self):
        page = AnalysisPage()
        self.assertIs(page._btn_analyze.parentWidget(), page._action_bar)

    def test_the_move_list_is_wrapped_in_its_own_card(self):
        page = AnalysisPage()
        self.assertIs(page._move_list.parentWidget(), page._moves_card)

    def test_input_tools_are_icon_buttons_without_tooltips(self):
        page = AnalysisPage()
        for button in (
            page._btn_open,
            page._btn_paste,
            page._btn_image,
            page._btn_clear,
        ):
            self.assertEqual(button.text(), "")
            self.assertFalse(button.icon().isNull())
            self.assertTrue(button.accessibleName())
            self.assertEqual(button.toolTip(), "")

    def test_accuracy_and_rating_live_in_the_result_strip(self):
        from checkpause.i18n import t

        page = AnalysisPage()
        page.set_accuracy(90)

        self.assertEqual(page._accuracy_label.text(), "90%")
        self.assertEqual(page._rating_label.text(), t("rating_optimal", "zh-CN"))
        self.assertFalse(page._result_strip.isHidden())

        page.set_accuracy(None)

        self.assertEqual(page._accuracy_label.text(), "—")
        self.assertEqual(page._rating_label.text(), "")
        self.assertTrue(page._result_strip.isHidden())

    def test_chat_is_only_offered_after_results(self):
        page = AnalysisPage()
        self.assertTrue(page._btn_chat.isHidden())

        page.set_review([{"side": "white", "label": "Best"}])
        self.assertFalse(page._btn_chat.isHidden())

        page.set_review([])
        self.assertTrue(page._btn_chat.isHidden())

    def test_review_tally_uses_the_new_rating_marks(self):
        page = AnalysisPage()
        page.set_review(
            [
                {"side": "white", "label": "Best"},
                {"side": "white", "label": "Blunder"},
            ]
        )

        best_item, best_icon, best_count = page._tally._items["Best"]
        self.assertIsInstance(best_icon, analysis_page._RatingMark)
        self.assertEqual(best_icon._label, "Best")
        self.assertEqual(best_count.text(), "1")
        self.assertFalse(best_item.isHidden())
        self.assertTrue(page._tally._items["Good"][0].isHidden())
        self.assertFalse(best_icon.grab().isNull())

    def test_error_status_uses_the_alert_style(self):
        page = AnalysisPage()
        page.set_status("boom", error=True)

        self.assertFalse(page._status_band.isHidden())
        self.assertTrue(page._status_label.property("error"))

        page.set_status("")

        self.assertTrue(page._status_band.isHidden())

    def test_paste_button_requests_a_paste(self):
        page = AnalysisPage()
        seen = []
        page.paste_requested.connect(lambda: seen.append("paste"))

        page._btn_paste.click()

        self.assertEqual(seen, ["paste"])

    def test_primary_action_waits_until_a_game_can_be_reviewed(self):
        page = AnalysisPage()
        page.set_can_analyze(False)
        self.assertFalse(page._btn_analyze.isEnabled())

        page.set_can_analyze(True)
        self.assertTrue(page._btn_analyze.isEnabled())

    def test_stop_stays_available_without_a_reviewable_game(self):
        page = AnalysisPage()
        page.set_can_analyze(False)

        page.set_busy(True)

        self.assertTrue(page._btn_analyze.isEnabled())

    def test_primary_action_turns_into_stop_while_busy(self):
        page = AnalysisPage()
        seen = []
        page.analyze_requested.connect(lambda: seen.append("analyze"))
        page.stop_requested.connect(lambda: seen.append("stop"))

        page.set_busy(True)
        page._btn_analyze.click()
        self.assertEqual(seen, ["stop"])

        page.set_busy(False)
        page._btn_analyze.click()
        self.assertEqual(seen, ["stop", "analyze"])

    def test_primary_action_offers_reanalysis_after_results(self):
        from checkpause.i18n import t

        page = AnalysisPage()
        page.set_review([{"side": "white", "label": "Best"}])
        self.assertEqual(page._btn_analyze.text(), t("btn_reanalyze_short", "zh-CN"))
        self.assertFalse(page._review_filter.isHidden())

        page.set_review([])
        self.assertEqual(page._btn_analyze.text(), t("btn_analyze_short", "zh-CN"))
        self.assertTrue(page._review_filter.isHidden())

    def test_english_action_labels_fit_the_side_panel_width(self):
        from checkpause.gui.layouts import SIDE_PANEL_WIDTH

        page = AnalysisPage()
        page.retranslate("en-US")
        self.assertLessEqual(page.minimumSizeHint().width(), SIDE_PANEL_WIDTH)
        self.assertLessEqual(page._review_filter.sizeHint().width(), SIDE_PANEL_WIDTH)

    def test_show_moves_clears_the_list_when_the_line_becomes_empty(self):
        page = AnalysisPage()
        self.assertTrue(page.show_moves("1. e4 *"))
        self.assertEqual(page._move_list._ply_count, 1)

        self.assertFalse(page.show_moves(""))

        self.assertEqual(page._move_list._ply_count, 0)

    def test_the_list_is_blank_until_a_game_is_loaded(self):
        page = AnalysisPage()
        self.assertEqual(page._move_list._ply_count, 0)

        page.show_moves("1. e4 *")
        page.show_empty()

        self.assertEqual(page._move_list._ply_count, 0)

    def test_show_game_reuses_a_parsed_game(self):
        page = AnalysisPage()
        game = parse_single_game("1. e4 e5 *")

        self.assertTrue(page.show_game(game))

        self.assertEqual(page._move_list._ply_count, 2)

    def test_busy_disables_paste_too(self):
        page = AnalysisPage()
        page.set_busy(True)
        self.assertFalse(page._btn_paste.isEnabled())

        page.set_busy(False)
        self.assertTrue(page._btn_paste.isEnabled())


if __name__ == "__main__":
    unittest.main()
