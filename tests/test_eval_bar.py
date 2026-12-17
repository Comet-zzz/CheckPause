import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from checkpause.gui.widgets.eval_bar import EvalBar

_APP = QApplication.instance() or QApplication([])


class EvalBarTest(unittest.TestCase):
    def test_ratio_is_clamped(self):
        bar = EvalBar()
        bar.set_ratio(-1.0)
        self.assertEqual(bar._ratio, 0.0)
        bar.set_ratio(2.0)
        self.assertEqual(bar._ratio, 1.0)
        bar.set_ratio(0.25)
        self.assertEqual(bar._ratio, 0.25)

    def test_bar_is_a_textured_full_height_strip(self):
        bar = EvalBar()
        self.assertEqual(bar.width(), 18)
        bar.set_colors("#ffffff", "#000000", "#000000")
        self.assertEqual(bar._light, "#ffffff")
        bar.resize(18, 240)
        bar.set_ratio(0.54)
        image = bar.grab().toImage()
        self.assertEqual(image.width(), 18)
        self.assertLess(image.pixelColor(9, 40).lightness(), 90)
        self.assertGreater(image.pixelColor(9, 205).lightness(), 200)
        self.assertGreater(len({image.pixelColor(x, 50).name() for x in range(18)}), 2)
        self.assertGreater(len({image.pixelColor(x, 200).name() for x in range(18)}), 2)


if __name__ == "__main__":
    unittest.main()
