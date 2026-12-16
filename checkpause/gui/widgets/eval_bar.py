from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget


class EvalBar(QWidget):
    """Thin vertical evaluation bar hosted by the analysis side panel."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("evalBar")
        self.setFixedWidth(12)
        self.setMinimumHeight(80)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        self._ratio = 0.5
        self._light = "#ffffff"
        self._dark = "#2b2f34"
        self._border = "#59000000"

    def set_ratio(self, ratio):
        ratio = max(0.0, min(1.0, float(ratio)))
        if abs(ratio - self._ratio) < 0.001:
            return
        self._ratio = ratio
        self.update()

    def set_colors(self, light, dark, border):
        self._light = light
        self._dark = dark
        self._border = border
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        width = float(self.width())
        height = float(self.height())

        gutter = QLinearGradient(0.0, 0.0, 0.0, height)
        gutter.setColorAt(0.0, QColor("#15171a"))
        gutter.setColorAt(1.0, QColor("#0b0c0e"))
        painter.fillRect(self.rect(), gutter)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#101215"))
        painter.drawRect(self.rect())

        track = QRectF((width - 8.0) / 2.0, 16.0, 8.0, max(16.0, height - 32.0))
        radius = track.width() / 2.0
        shape = QPainterPath()
        shape.addRoundedRect(track, radius, radius)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#090a0b"))
        painter.drawPath(shape)

        painter.setClipPath(shape)
        fill_height = track.height() * self._ratio
        fill_rect = QRectF(
            track.left(),
            track.bottom() - fill_height,
            track.width(),
            fill_height,
        )
        fill = QLinearGradient(0.0, fill_rect.top(), 0.0, fill_rect.bottom())
        light = QColor(self._light)
        soft = QColor(self._light).darker(112)
        fill.setColorAt(0.0, light)
        fill.setColorAt(1.0, soft)
        painter.fillRect(fill_rect, fill)
        painter.setClipping(False)

        notch_y = track.bottom() - fill_height
        notch = QColor("#9aa3ad")
        notch.setAlpha(220)
        pen = QPen(notch)
        pen.setWidthF(2.0)
        painter.setPen(pen)
        painter.drawLine(
            QPointF(track.left() - 1.0, notch_y),
            QPointF(track.right() + 1.0, notch_y),
        )

        border = QColor(self._border)
        border.setAlpha(70)
        pen = QPen(border)
        pen.setWidthF(1.0)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(track, radius, radius)
