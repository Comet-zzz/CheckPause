import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    from checkpause.gui.widgets.variant_picker import VariantPicker

    _APP = QApplication.instance() or QApplication([])
except Exception:
    _APP = None


@unittest.skipUnless(_APP is not None, "Qt is not available")
class VariantPickerTests(unittest.TestCase):
    def test_the_default_variant_is_standard(self):
        picker = VariantPicker()
        self.assertEqual(picker.variant(), "standard")
        self.assertTrue(picker._rows["standard"].is_selected())
        self.assertFalse(picker._rows["chess960"].is_selected())

    def test_choosing_chess960_updates_the_picker_and_emits(self):
        picker = VariantPicker()
        seen = []
        picker.variant_selected.connect(seen.append)

        QTest.mouseClick(picker._rows["chess960"], Qt.MouseButton.LeftButton)

        self.assertEqual(seen, ["chess960"])
        self.assertEqual(picker.variant(), "chess960")
        self.assertTrue(picker._rows["chess960"].is_selected())
        self.assertFalse(picker._rows["standard"].is_selected())

    def test_choosing_the_current_variant_does_not_emit(self):
        picker = VariantPicker()
        seen = []
        picker.variant_selected.connect(seen.append)

        QTest.mouseClick(picker._rows["standard"], Qt.MouseButton.LeftButton)

        self.assertEqual(seen, [])
        self.assertTrue(picker._rows["standard"].is_selected())

    def test_labels_and_icons_follow_the_language_and_theme(self):
        picker = VariantPicker()
        picker.retranslate("en-US")
        self.assertEqual(picker.text(), "Standard")
        self.assertEqual(picker._rows["chess960"]._label.text(), "Chess960")

        picker.set_variant("chess960")
        self.assertEqual(picker.text(), "Chess960")
        self.assertFalse(picker.icon().isNull())
        for row in picker._rows.values():
            self.assertFalse(row._icon.pixmap().isNull())


if __name__ == "__main__":
    unittest.main()
