import os
import unittest
from types import SimpleNamespace
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from checkpause.gui.main_window import MainWindow


class AnalysisVariantTests(unittest.TestCase):
    def _window(self, **attrs):
        values = {
            "_setup_spin": mock.Mock(),
            "_btn_load_setup": mock.Mock(),
            "variant_picker": mock.Mock(),
            "_language": "zh-CN",
            "_enter_chess960": mock.Mock(),
        }
        values.update(attrs)
        return SimpleNamespace(**values)

    def test_chess960_shows_the_setup_row_and_sets_the_number(self):
        window = self._window()

        MainWindow._sync_variant_bar.__get__(window)("chess960", 142)

        window.variant_picker.set_variant.assert_called_once_with("chess960")
        window._setup_spin.setVisible.assert_called_once_with(True)
        window._btn_load_setup.setVisible.assert_called_once_with(True)
        window._setup_spin.setValue.assert_called_once_with(142)

    def test_standard_hides_the_setup_row(self):
        window = self._window()

        MainWindow._sync_variant_bar.__get__(window)("standard")

        window._setup_spin.setVisible.assert_called_once_with(False)
        window._btn_load_setup.setVisible.assert_called_once_with(False)
        window._setup_spin.setValue.assert_not_called()

    def test_loading_reads_the_number_and_enters_chess960(self):
        window = self._window(_setup_spin=mock.Mock(value=mock.Mock(return_value=518)))

        MainWindow._load_chess960_setup.__get__(window)()

        window._enter_chess960.assert_called_once_with(518)


if __name__ == "__main__":
    unittest.main()
