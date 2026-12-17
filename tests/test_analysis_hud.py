import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QValidator
    from PySide6.QtWidgets import QApplication, QComboBox

    from checkpause.gui.widgets.analysis_controls import (
        DepthStepper,
        PositionSpinBox,
        ToggleCheckBox,
    )

    _APP = QApplication.instance() or QApplication([])
except Exception:
    _APP = None


@unittest.skipUnless(_APP is not None, "Qt is not available")
class AnalysisHudControlsTests(unittest.TestCase):
    def test_position_box_shows_three_digits_and_clamps_input(self):
        spin = PositionSpinBox()
        spin.setValue(93)
        self.assertEqual(spin.text(), "093")
        spin.setValue(959)
        self.assertEqual(spin.text(), "959")
        self.assertEqual(spin.valueFromText("042"), 42)
        self.assertEqual(spin.valueFromText("999"), 959)
        self.assertEqual(spin.validate("093", 0)[0], QValidator.State.Acceptable)
        self.assertEqual(spin.validate("12x", 0)[0], QValidator.State.Invalid)

    def test_depth_stepper_steps_the_combo_and_resyncs(self):
        combo = QComboBox()
        for depth in (10, 12, 14, 16, 18, 20, 22):
            combo.addItem(str(depth), depth)
        stepper = DepthStepper(combo)
        self.assertEqual(stepper.value.text(), "10")
        self.assertFalse(stepper.minus.isEnabled())
        self.assertTrue(stepper.plus.isEnabled())

        stepper.plus.click()
        self.assertEqual(combo.currentData(), 12)
        self.assertEqual(stepper.value.text(), "12")
        self.assertTrue(stepper.minus.isEnabled())

        combo.blockSignals(True)
        combo.setCurrentIndex(combo.count() - 1)
        combo.blockSignals(False)
        stepper.sync()
        self.assertEqual(stepper.value.text(), "22")
        self.assertTrue(stepper.minus.isEnabled())
        self.assertFalse(stepper.plus.isEnabled())

        stepper.minus.click()
        self.assertEqual(combo.currentData(), 20)
        self.assertEqual(stepper.value.text(), "20")

    def test_toggle_keeps_checkbox_behaviour_with_a_track(self):
        toggle = ToggleCheckBox()
        toggle.setText("显示推荐着法")
        self.assertEqual(toggle.height(), 24)
        self.assertGreater(toggle.sizeHint().width(), 100)
        self.assertTrue(toggle.hitButton(QPoint(2, 2)))
        toggle.setChecked(True)
        self.assertTrue(toggle.isChecked())


if __name__ == "__main__":
    unittest.main()
