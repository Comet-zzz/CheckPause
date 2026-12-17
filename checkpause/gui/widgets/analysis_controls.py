from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QLinearGradient,
    QPainter,
    QPen,
    QRadialGradient,
    QValidator,
)
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSpinBox,
)

from checkpause.i18n import t


class AnalysisHud(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("analysisHud")

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        width = max(1, self.width())
        height = max(1, self.height())
        rect = self.rect()
        base = QLinearGradient(0, 0, width, height)
        base.setColorAt(0.0, QColor("#17191d"))
        base.setColorAt(0.55, QColor("#0d0f12"))
        base.setColorAt(1.0, QColor("#0a0c0e"))
        painter.fillRect(rect, base)
        glow = QRadialGradient(QPointF(width * 0.84, height * 0.28), width * 0.42)
        glow.setColorAt(0.0, QColor(255, 255, 255, 12))
        glow.setColorAt(0.7, QColor(255, 255, 255, 0))
        painter.fillRect(rect, glow)
        pen = QPen(QColor(255, 255, 255, 7))
        pen.setWidth(1)
        painter.setPen(pen)
        for offset in range(0, width + height + 1, 9):
            painter.drawLine(offset, 0, offset - height, height)
        painter.setPen(QPen(QColor(255, 255, 255, 20)))
        painter.drawLine(0, height - 1, width, height - 1)
        painter.end()


class PositionSpinBox(QSpinBox):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("analysisSetupNumber")
        self.setRange(0, 959)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setKeyboardTracking(False)
        self.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.UpDownArrows)
        self.setAccelerated(True)

    def textFromValue(self, value):
        return f"{int(value):03d}"

    def valueFromText(self, text):
        digits = "".join(ch for ch in str(text) if ch.isdigit())
        value = int(digits) if digits else self.minimum()
        return max(self.minimum(), min(self.maximum(), value))

    def validate(self, text, pos):
        stripped = text.strip()
        if not stripped:
            return QValidator.State.Intermediate, text, pos
        if len(stripped) <= 3 and stripped.isdigit():
            return QValidator.State.Acceptable, text, pos
        return QValidator.State.Invalid, text, pos


class DepthStepper(QFrame):
    def __init__(self, combo, parent=None):
        super().__init__(parent)
        self._combo = combo
        self.setObjectName("analysisDepthStep")
        self.setFixedSize(96, 36)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(7, 0, 4, 0)
        layout.setSpacing(2)
        self.caption = QLabel()
        self.caption.setObjectName("analysisDepthCaption")
        layout.addWidget(self.caption)
        self.minus = QPushButton("−")
        self.minus.setObjectName("analysisDepthButton")
        self.minus.setFixedSize(18, 22)
        self.minus.setCursor(Qt.CursorShape.PointingHandCursor)
        self.minus.clicked.connect(lambda: self._step(-1))
        self.value = QLabel()
        self.value.setObjectName("analysisDepthValue")
        self.value.setFixedWidth(22)
        self.value.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.plus = QPushButton("+")
        self.plus.setObjectName("analysisDepthButton")
        self.plus.setFixedSize(18, 22)
        self.plus.setCursor(Qt.CursorShape.PointingHandCursor)
        self.plus.clicked.connect(lambda: self._step(1))
        layout.addWidget(self.minus)
        layout.addWidget(self.value)
        layout.addWidget(self.plus)
        self.minus.setAccessibleName("−")
        self.plus.setAccessibleName("+")
        if combo is not None:
            combo.setParent(self)
            combo.hide()
            combo.currentIndexChanged.connect(self._sync)
        self._sync()

    def _step(self, delta):
        if self._combo is None:
            return
        index = self._combo.currentIndex() + delta
        index = max(0, min(self._combo.count() - 1, index))
        self._combo.setCurrentIndex(index)
        self.sync()

    def sync(self):
        if self._combo is None:
            return
        index = self._combo.currentIndex()
        value = self._combo.currentData()
        self.value.setText("" if value is None else str(value))
        self.minus.setEnabled(index > 0)
        self.plus.setEnabled(index < self._combo.count() - 1)

    def _sync(self, *_args):
        self.sync()

    def retranslate(self, language):
        self.caption.setText(t("eval_depth", language))
        self.sync()
        self.value.setAccessibleName(f"{t('eval_depth', language)} {self.value.text()}")


class ToggleCheckBox(QCheckBox):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("analysisToggle")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        font = QFont(self.font())
        font.setPixelSize(13)
        font.setWeight(QFont.Weight.Medium)
        self.setFont(font)
        self.setFixedHeight(24)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    def sizeHint(self):
        metrics = QFontMetrics(self.font())
        text_width = metrics.horizontalAdvance(self.text())
        return QSize(text_width + 9 + 38, 24)

    def minimumSizeHint(self):
        return self.sizeHint()

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        metrics = QFontMetrics(self.font())
        height = self.height()
        width = self.width()
        text = self.text()
        painter.setFont(self.font())
        painter.setPen(QColor("#f0f2f4"))
        baseline = (height + metrics.ascent() - metrics.descent()) / 2.0
        painter.drawText(QPointF(0, baseline), text)
        track_x = width - 38
        track_y = (height - 22) / 2.0
        track = QRectF(track_x, track_y, 38, 22)
        if self.isChecked():
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#ffffff"))
            painter.drawRoundedRect(track, 11, 11)
            painter.setBrush(QColor("#0c0e11"))
            painter.drawEllipse(QRectF(track_x + 38 - 3 - 16, track_y + 3, 16, 16))
        else:
            painter.setPen(QPen(QColor(255, 255, 255, 46), 1))
            painter.setBrush(QColor(255, 255, 255, 20))
            painter.drawRoundedRect(track.adjusted(0.5, 0.5, -0.5, -0.5), 11, 11)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#aeb5bd"))
            painter.drawEllipse(QRectF(track_x + 3, track_y + 3, 16, 16))
        painter.end()
