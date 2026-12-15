import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QWidget

    from checkpause.gui.pages.puzzle.loading import (
        _LOGO_SAMPLES,
        _puzzle_logo_path,
        _PuzzleLoadingOverlay,
    )

    _APP = QApplication.instance() or QApplication([])
except Exception:
    _APP = None


@unittest.skipUnless(_APP is not None, "Qt is not available")
class PuzzleLoadingOverlayTests(unittest.TestCase):
    def setUp(self):
        self.host = QWidget()
        self.host.resize(640, 420)
        self.host.show()
        _APP.processEvents()
        self.addCleanup(self.host.deleteLater)
        self.overlay = _PuzzleLoadingOverlay(self.host)
        self.overlay.setGeometry(self.host.rect())

    def test_logo_path_matches_the_puzzle_icon(self):
        path = _puzzle_logo_path()
        rect = path.boundingRect()

        self.assertAlmostEqual(rect.left(), 5.0, places=2)
        self.assertAlmostEqual(rect.right(), 20.8, places=2)
        self.assertAlmostEqual(rect.top(), 2.2, places=2)
        self.assertAlmostEqual(rect.bottom(), 18.0, places=2)
        self.assertAlmostEqual(rect.width(), rect.height(), places=2)
        start = path.pointAtPercent(0.0)
        end = path.pointAtPercent(1.0)
        self.assertAlmostEqual(start.x(), end.x(), places=2)
        self.assertAlmostEqual(start.y(), end.y(), places=2)

    def test_loader_waits_briefly_then_draws_in_the_center(self):
        self.overlay.set_loading(True)
        self.assertTrue(self.overlay.is_loading())
        self.assertFalse(self.overlay.isVisible())

        QTest.qWait(self.overlay.SHOW_DELAY_MS + 60)

        self.assertTrue(self.overlay.isVisible())
        self.assertTrue(self.overlay._timer.isActive())
        image = self.overlay.grab().toImage()
        background = image.pixelColor(2, 2)
        center_box = [
            (x, y)
            for x in range(image.width() // 2 - 60, image.width() // 2 + 60, 4)
            for y in range(image.height() // 2 - 60, image.height() // 2 + 60, 4)
        ]
        self.assertTrue(any(image.pixelColor(x, y) != background for x, y in center_box))
        self.assertEqual(len(self.overlay._points), _LOGO_SAMPLES + 1)

    def test_hiding_stops_the_animation(self):
        self.overlay.set_loading(True)
        QTest.qWait(self.overlay.SHOW_DELAY_MS + 40)
        self.assertTrue(self.overlay.isVisible())

        self.overlay.set_loading(False)

        self.assertFalse(self.overlay.is_loading())
        self.assertFalse(self.overlay.isVisible())
        self.assertFalse(self.overlay._timer.isActive())

    def test_theme_switch_repaints(self):
        self.overlay.set_theme("dark")
        self.assertEqual(self.overlay._theme, "dark")
        self.overlay.resize(640, 420)
        self.assertFalse(self.overlay.grab().isNull())


if __name__ == "__main__":
    unittest.main()
