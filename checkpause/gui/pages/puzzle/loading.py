from PySide6.QtCore import QElapsedTimer, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from checkpause.gui.theme import LIGHT, token_color

_LOGO_STROKE = 1.0
_LOGO_SAMPLES = 180


def _puzzle_logo_path():
    """Outline from assets/icons/puzzle.svg, in its 24-unit view box."""
    path = QPainterPath()
    path.moveTo(5.0, 4.5)
    path.lineTo(9.2, 4.5)
    path.arcTo(QRectF(9.2, 2.2, 4.6, 4.6), 180.0, -180.0)
    path.lineTo(18.5, 4.5)
    path.lineTo(18.5, 8.7)
    path.arcTo(QRectF(16.2, 8.7, 4.6, 4.6), 90.0, -180.0)
    path.lineTo(18.5, 18.0)
    path.lineTo(5.0, 18.0)
    path.closeSubpath()
    return path


def _ease_in_out(value):
    value = max(0.0, min(1.0, value))
    if value < 0.5:
        return 2.0 * value * value
    return 1.0 - pow(-2.0 * value + 2.0, 2.0) / 2.0


class _PuzzleLoadingOverlay(QWidget):
    """Centered puzzle logo drawn stroke by stroke while data loads."""

    SHOW_DELAY_MS = 120
    FRAME_MS = 16
    DRAW_MS = 950
    HOLD_MS = 350
    FADE_MS = 350
    CYCLE_MS = DRAW_MS + HOLD_MS + FADE_MS
    LOGO_SIZE = 48

    def __init__(self, parent=None):
        super().__init__(parent)
        self._theme = LIGHT
        self._pending = False
        self._shown = False
        self._path = _puzzle_logo_path()
        self._points = [
            self._path.pointAtPercent(index / _LOGO_SAMPLES) for index in range(_LOGO_SAMPLES + 1)
        ]
        self._elapsed = QElapsedTimer()
        self._timer = QTimer(self)
        self._timer.setInterval(self.FRAME_MS)
        self._timer.timeout.connect(self._tick)
        self._delay = QTimer(self)
        self._delay.setSingleShot(True)
        self._delay.setInterval(self.SHOW_DELAY_MS)
        self._delay.timeout.connect(self._show_overlay)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setVisible(False)

    def is_loading(self):
        return bool(self._pending or self._shown)

    def set_loading(self, active):
        if active:
            if self.is_loading():
                return
            self._pending = True
            self._delay.start()
            return
        self._delay.stop()
        self._pending = False
        if not self._shown:
            return
        self._shown = False
        self._timer.stop()
        self.hide()

    def set_theme(self, theme):
        self._theme = theme
        self.update()

    def _show_overlay(self):
        if not self._pending:
            return
        self._pending = False
        self._shown = True
        parent = self.parentWidget()
        if parent is not None:
            self.setGeometry(parent.rect())
        self.raise_()
        self.show()

    def _tick(self):
        self.update()

    def showEvent(self, event):
        super().showEvent(event)
        if self._shown:
            self._elapsed.restart()
            self._timer.start()

    def hideEvent(self, event):
        self._timer.stop()
        super().hideEvent(event)

    def mousePressEvent(self, event):
        event.accept()

    def mouseReleaseEvent(self, event):
        event.accept()

    def mouseDoubleClickEvent(self, event):
        event.accept()

    def _frame(self):
        elapsed = self._elapsed.elapsed() % self.CYCLE_MS
        if elapsed < self.DRAW_MS:
            progress = _ease_in_out(elapsed / self.DRAW_MS)
            fill = 0.0
            if progress > 0.82:
                fill = 0.12 * (progress - 0.82) / 0.18
            return progress, 1.0, fill
        if elapsed < self.DRAW_MS + self.HOLD_MS:
            return 1.0, 1.0, 0.12
        fade = max(0.0, (self.CYCLE_MS - elapsed) / self.FADE_MS)
        return 1.0, fade, 0.12 * fade

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        accent = QColor(token_color(self._theme, "accent"))
        bounds = self._path.boundingRect()
        scale = self.LOGO_SIZE / max(bounds.width(), bounds.height())
        center = self.rect().center()
        painter.translate(
            center.x() - bounds.center().x() * scale,
            center.y() - bounds.center().y() * scale,
        )
        painter.scale(scale, scale)

        track = QColor(accent)
        track.setAlpha(34)
        track_pen = QPen(track, _LOGO_STROKE)
        track_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        track_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(track_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(self._path)

        progress, fade, fill = self._frame()
        if fill > 0:
            brush = QColor(accent)
            brush.setAlphaF(fill)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(brush)
            painter.drawPath(self._path)

        if progress > 0 and fade > 0:
            stroke = QColor(accent)
            stroke.setAlphaF(fade)
            pen = QPen(stroke, _LOGO_STROKE)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            upto = max(2, int(round(progress * _LOGO_SAMPLES)) + 1)
            painter.drawPolyline(QPolygonF(self._points[:upto]))
        painter.end()
