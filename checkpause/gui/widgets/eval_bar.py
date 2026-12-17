import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

_SQRT2 = math.sqrt(2.0)
_PERIOD = 7.0
_DARK_BASE = "#040506"
_DARK_BANDS = (
    ("#1d2228", 2.0, 4.0),
    ("#0a0c0f", 1.0, 5.5),
    ("#39424b", 1.0, 6.5),
)
_LIGHT_BASE = "#ffffff"
_LIGHT_BANDS = (
    ("#eef1f4", 2.0, 4.0),
    ("#fafbfc", 1.0, 5.5),
    ("#c5ced6", 1.0, 6.5),
)


class EvalBar(QWidget):
    """Full-height ink-weave evaluation rail beside the analysis board."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("evalBar")
        self.setFixedWidth(18)
        self.setMinimumHeight(80)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        self._ratio = 0.5
        self._light = "#ffffff"
        self._dark = "#040506"
        self._border = "#3f4852"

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
        split_y = height * (1.0 - self._ratio)

        dark_rect = QRectF(0.0, 0.0, width, split_y)
        light_rect = QRectF(0.0, split_y, width, height - split_y)
        if dark_rect.height() > 0.0:
            self._paint_weave(painter, dark_rect, 0.0, _DARK_BASE, _DARK_BANDS)
        if light_rect.height() > 0.0:
            self._paint_weave(painter, light_rect, split_y, _LIGHT_BASE, _LIGHT_BANDS)

        self._paint_ticks(painter, width, height, split_y)
        self._paint_frame(painter, width, height)
        self._paint_notch(painter, width, height, split_y)
        painter.end()

    def _paint_weave(self, painter, rect, origin_y, base, bands):
        painter.save()
        painter.setClipRect(rect)
        painter.fillRect(rect, QColor(base))
        painter.translate(0.0, origin_y)
        left = rect.left()
        right = rect.right()
        top = rect.top() - origin_y
        bottom = rect.bottom() - origin_y
        min_sum = left + top
        max_sum = right + bottom
        step = _PERIOD * _SQRT2
        first = math.floor(min_sum / step) - 1
        last = math.ceil(max_sum / step) + 1
        reach = rect.height() + rect.width() + 80.0
        x1 = left - reach
        x2 = right + reach
        for index in range(first, last + 1):
            base_sum = index * step
            for color, pen_width, offset in bands:
                line_sum = base_sum + offset * _SQRT2
                pen = QPen(QColor(color), pen_width)
                pen.setCapStyle(Qt.PenCapStyle.FlatCap)
                painter.setPen(pen)
                painter.drawLine(QPointF(x1, line_sum - x1), QPointF(x2, line_sum - x2))
        painter.restore()

    def _paint_ticks(self, painter, width, height, split_y):
        for percent, center in ((25, False), (50, True), (75, False)):
            y = height * (1.0 - percent / 100.0)
            in_white = split_y <= y
            if in_white:
                alpha = 140 if center else 102
                color = QColor(5, 7, 9, alpha)
            else:
                alpha = 140 if center else 102
                color = QColor(255, 255, 255, alpha)
            pen = QPen(color, 2.0 if center else 1.0)
            pen.setCapStyle(Qt.PenCapStyle.FlatCap)
            painter.setPen(pen)
            painter.drawLine(QPointF(1.0, y), QPointF(width - 1.0, y))

    def _paint_frame(self, painter, width, height):
        outer = QPen(QColor("#040506"), 1.0)
        outer.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
        painter.setPen(outer)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(QRectF(0.5, 0.5, width - 1.0, height - 1.0))
        inner = QPen(QColor("#3f4852"), 1.0)
        inner.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
        painter.setPen(inner)
        painter.drawRect(QRectF(1.5, 1.5, width - 3.0, height - 3.0))

    def _paint_notch(self, painter, width, height, split_y):
        y = split_y + 1.0
        if y + 2.0 > height - 2.0:
            y = height - 4.0
        y = max(2.0, y)
        color = QColor("#050709") if self._ratio > 0.02 else QColor("#ffffff")
        painter.fillRect(QRectF(width - 5.5, y, 3.5, 2.0), color)
