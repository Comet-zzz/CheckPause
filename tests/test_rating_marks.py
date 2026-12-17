import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtCore import QRect
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtWidgets import QApplication

    from checkpause.gui.widgets.rating_marks import (
        LABEL_KINDS,
        MARK_SIZE,
        paint_rating_mark,
    )

    _APP = QApplication.instance() or QApplication([])
except Exception:
    _APP = None


@unittest.skipUnless(_APP is not None, "Qt is not available")
class RatingMarksTests(unittest.TestCase):
    def render(self, label, on_dark=False):
        image = QImage(MARK_SIZE, MARK_SIZE, QImage.Format.Format_ARGB32)
        image.fill(0)
        painter = QPainter(image)
        paint_rating_mark(painter, label, QRect(0, 0, MARK_SIZE, MARK_SIZE), on_dark)
        painter.end()
        return image

    def test_every_review_label_has_a_visible_unique_mark(self):
        rendered = {}
        for label in LABEL_KINDS:
            image = self.render(label)
            opaque = sum(
                1
                for y in range(MARK_SIZE)
                for x in range(MARK_SIZE)
                if image.pixelColor(x, y).alpha() > 0
            )
            self.assertGreater(opaque, 20, label)
            rendered[label] = bytes(image.constBits())
        self.assertEqual(len(set(rendered.values())), len(LABEL_KINDS))

    def test_marks_switch_palette_for_dark_rows(self):
        for label in ("Brilliant", "Best", "Inaccuracy", "Blunder"):
            light = self.render(label, False)
            dark = self.render(label, True)
            self.assertNotEqual(bytes(light.constBits()), bytes(dark.constBits()))


if __name__ == "__main__":
    unittest.main()
