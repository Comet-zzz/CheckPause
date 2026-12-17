import os
import unittest
from datetime import date, timedelta

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication

    from checkpause.gui.pages.stats_page import StatsPage

    _APP = QApplication.instance() or QApplication([])
except Exception:
    _APP = None


@unittest.skipUnless(_APP is not None, "Qt is not available")
class StatsPageTests(unittest.TestCase):
    def _profile(self):
        today = date.today().strftime("%Y-%m-%d")
        older = (date.today() - timedelta(days=40)).strftime("%Y-%m-%d")
        return {
            "username": "Tester",
            "total_games": 3,
            "latest_accuracy": 90,
            "history": [
                {"date": f"{older} 10:00:00", "accuracy": 60},
                {"date": f"{today} 11:00:00", "accuracy": 80},
                {"date": f"{today} 12:00:00", "accuracy": 90},
            ],
        }

    def test_rows_are_newest_first_and_keep_history_indices(self):
        page = StatsPage()
        page.refresh(self._profile())
        self.assertEqual([row.index for row in page._history_rows], [2, 1, 0])

    def test_cards_are_laid_out_as_a_timeline(self):
        page = StatsPage()
        page.refresh(self._profile())

        self.assertFalse(page._cover_card.isHidden())
        self.assertFalse(page._scroll.isHidden())
        self.assertTrue(page._select_all_button.isHidden())
        self.assertTrue(page._delete_selected_button.isHidden())
        self.assertEqual(len(page._markers), len(page._history_rows))
        self.assertEqual(len(page._markers), 3)

    def test_history_rows_show_a_compact_date_and_bare_percentage(self):
        page = StatsPage()
        page.refresh(self._profile())

        newest = page._history_rows[0]
        self.assertEqual(newest._accuracy_label.text(), "90%")
        self.assertIn("12:00", newest._date_label.text())

    def test_the_cover_carries_the_average_accuracy(self):
        page = StatsPage()
        page.refresh(self._profile())

        self.assertFalse(page._cover_card.isHidden())
        self.assertEqual(page._avg_value.text(), "76.7%")

    def test_profile_shows_an_avatar_and_a_bare_name(self):
        page = StatsPage()
        page.refresh(self._profile())

        self.assertFalse(page._avatar_label.pixmap().isNull())
        self.assertEqual(page._username_label.text(), "Tester")

    def test_profile_avatar_uses_the_selected_avatar(self):
        from unittest import mock

        from checkpause.gui.pages import stats_page as stats_module

        profile_data = self._profile()
        profile_data["avatar"] = "fish"
        profile_data["unlocked_avatars"] = ["pawn", "fish"]
        page = StatsPage()
        with mock.patch.object(
            stats_module, "avatar_image", wraps=stats_module.avatar_image
        ) as avatar_image:
            page.refresh(profile_data)

        avatar_image.assert_any_call("fish", 48)
        self.assertFalse(page._avatar_label.pixmap().isNull())

    def test_english_layout_fits_a_long_username_in_the_side_panel(self):
        from checkpause.gui.layouts import SIDE_PANEL_WIDTH

        profile = self._profile()
        profile["username"] = "VeryLongUsernameExample"
        page = StatsPage()
        page.retranslate("en-US")
        page.refresh(profile)

        self.assertLessEqual(page.minimumSizeHint().width(), SIDE_PANEL_WIDTH)

    def test_selection_circles_are_hidden_until_the_select_button_is_clicked(self):
        page = StatsPage()
        page.refresh(self._profile())
        self.assertFalse(page._history_rows[0]._check.isVisibleTo(page))
        self.assertFalse(page._delete_selected_button.isVisibleTo(page))

        page._select_button.click()
        self.assertTrue(page._history_rows[0]._check.isVisibleTo(page))
        self.assertTrue(page._delete_selected_button.isVisibleTo(page))

        page._history_rows[0].set_checked(True)
        page._select_button.click()
        self.assertFalse(page._history_rows[0].is_checked())
        self.assertFalse(page._history_rows[0]._check.isVisibleTo(page))
        self.assertFalse(page._delete_selected_button.isVisibleTo(page))

    def test_select_all_toggles_every_record(self):
        page = StatsPage()
        page.refresh(self._profile())
        page._select_button.click()

        page._select_all_button.click()

        self.assertTrue(all(row.is_checked() for row in page._history_rows))
        self.assertTrue(page._delete_selected_button.isEnabled())

        page._select_all_button.click()

        self.assertFalse(any(row.is_checked() for row in page._history_rows))
        self.assertFalse(page._delete_selected_button.isEnabled())

    def test_delete_button_tracks_the_checked_rows(self):
        page = StatsPage()
        page.refresh(self._profile())
        page._select_button.click()
        self.assertFalse(page._delete_selected_button.isEnabled())

        page._history_rows[0].set_checked(True)
        page._history_rows[2].set_checked(True)
        self.assertTrue(page._delete_selected_button.isEnabled())

        page._history_rows[0].set_checked(False)
        page._history_rows[2].set_checked(False)
        self.assertFalse(page._delete_selected_button.isEnabled())

    def test_emits_every_checked_history_index(self):
        page = StatsPage()
        page.refresh(self._profile())
        page._select_button.click()
        page._history_rows[0].set_checked(True)
        page._history_rows[2].set_checked(True)
        received = []
        page.history_delete_requested.connect(received.append)
        page._emit_delete_selected()
        self.assertEqual(received, [[2, 0]])

    def test_history_is_filtered_by_rule_variant(self):
        page = StatsPage()
        profile = self._profile()
        profile["history"][1]["variant"] = "chess960"
        profile["history"][2]["variant"] = "chess960"

        page.refresh(profile, "standard")
        self.assertEqual([row.index for row in page._history_rows], [0])
        self.assertEqual(page._avg_value.text(), "60.0%")
        self.assertFalse(hasattr(page, "_variant_label"))

        page.refresh(profile, "chess960")
        self.assertEqual([row.index for row in page._history_rows], [2, 1])
        self.assertEqual(page._avg_value.text(), "85.0%")
        self.assertFalse(page._scroll.isHidden())

        page.refresh({"username": "Tester", "history": profile["history"][:1]}, "chess960")
        self.assertEqual(page._history_rows, [])
        self.assertEqual(page._avg_value.text(), "—")
        self.assertFalse(page._empty_box.isHidden())
        self.assertTrue(page._scroll.isHidden())

    def test_filtered_delete_keeps_global_history_indices(self):
        page = StatsPage()
        profile = self._profile()
        profile["history"][0]["variant"] = "chess960"
        page.refresh(profile, "standard")
        page._select_button.click()
        page._history_rows[0].set_checked(True)
        received = []
        page.history_delete_requested.connect(received.append)
        page._emit_delete_selected()
        self.assertEqual(received, [[2]])

    def test_back_tab_is_attached_to_the_cover_card(self):
        page = StatsPage()
        page.refresh(self._profile())
        self.assertIs(page._btn_back.parentWidget(), page._back_bar)
        self.assertIs(page._back_bar.layout().itemAt(0).widget(), page._btn_back)
        self.assertIsNot(page._btn_back.parentWidget(), page._cover_card)
        page.resize(392, 600)
        page.show()
        _APP.processEvents()
        self.assertEqual(page._back_bar.geometry().bottom() + 1, page._cover_card.y())
        self.assertFalse(page._cover_card.isHidden())
        received = []
        page.back_requested.connect(lambda: received.append(True))
        page._btn_back.click()
        self.assertEqual(received, [True])


if __name__ == "__main__":
    unittest.main()
