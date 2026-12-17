import math

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QLinearGradient,
    QPainter,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from checkpause.data.puzzles import solved_keys
from checkpause.gui.icons import action_icon
from checkpause.gui.pages.puzzle.shared import _collection_name
from checkpause.gui.theme import LIGHT, token_color
from checkpause.i18n import t


def _token_qcolor(theme, name):
    raw = token_color(theme, name)
    if raw.startswith("rgba(") and raw.endswith(")"):
        parts = [part.strip() for part in raw[5:-1].split(",")]
        if len(parts) == 4:
            red, green, blue = (int(part) for part in parts[:3])
            return QColor(red, green, blue, round(float(parts[3]) * 255))
    return QColor(raw)


class _ProgressLine(QWidget):
    def __init__(self, height=5, parent=None):
        super().__init__(parent)
        self._value = 0
        self._selected = False
        self._theme = LIGHT
        self._bar_height = height
        self.setFixedHeight(height)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_value(self, value):
        self._value = max(0, min(100, int(value)))
        self.update()

    def set_style(self, theme, selected):
        self._theme = theme
        self._selected = bool(selected)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        height = min(self._bar_height, self.height())
        top = (self.height() - height) / 2.0
        full = QRectF(0, top, self.width(), height)
        radius = height / 2.0
        if self._selected:
            track = QColor(255, 255, 255, 43)
            fill = QColor("#ffffff")
        else:
            track = _token_qcolor(self._theme, "bw_border")
            fill = _token_qcolor(self._theme, "bw_text")
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(track)
        painter.drawRoundedRect(full, radius, radius)
        if self._value > 0:
            width = self.width() * self._value / 100.0
            painter.setBrush(fill)
            painter.drawRoundedRect(QRectF(0, top, width, height), radius, radius)
        painter.end()


class _PercentArt(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._value = 0
        self._px = 164
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        self._update_height()

    def set_percent(self, value):
        self._value = max(0, min(100, int(round(value))))
        self.setAccessibleName(f"{self._value}%")
        self.updateGeometry()
        self.update()

    def set_font_px(self, px):
        self._px = max(48, int(px))
        self._update_height()
        self.updateGeometry()
        self.update()

    def _font(self, scale, weight):
        font = QFont("Bahnschrift")
        font.setPixelSize(max(10, round(self._px * scale)))
        font.setWeight(weight)
        font.setLetterSpacing(
            QFont.SpacingType.AbsoluteSpacing,
            -max(0.5, self._px * 0.02 * scale),
        )
        return font

    def _number_font(self):
        return self._font(1.0, QFont.Weight.Bold)

    def _percent_font(self):
        return self._font(0.44, QFont.Weight.DemiBold)

    def _update_height(self):
        self.setFixedHeight(max(36, round(self._px * 0.82)))

    def sizeHint(self):
        number = str(self._value)
        nw = QFontMetrics(self._number_font()).horizontalAdvance(number)
        pw = QFontMetrics(self._percent_font()).horizontalAdvance("%")
        gap = max(2, round(self._px * 0.035))
        return QSize(nw + gap + pw + 4, self.height())

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        number = str(self._value)
        number_font = self._number_font()
        percent_font = self._percent_font()
        nw = QFontMetrics(number_font).horizontalAdvance(number)
        gap = max(2, round(self._px * 0.035))
        baseline = self.height() - round(self._px * 0.055)
        painter.setFont(number_font)
        painter.setPen(QColor("#ffffff"))
        painter.drawText(QPointF(0, baseline), number)
        painter.setFont(percent_font)
        painter.setPen(QColor("#d2d7dc"))
        painter.drawText(QPointF(nw + gap, baseline - round(self._px * 0.33)), "%")
        painter.end()


class _LibraryHeader(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("puzzleLibraryHead")

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w = max(1, self.width())
        h = max(1, self.height())
        rect = self.rect()
        base = QLinearGradient(0, 0, w, h)
        base.setColorAt(0.0, QColor("#17191d"))
        base.setColorAt(1.0, QColor("#0c0e10"))
        painter.fillRect(rect, base)
        glow = QRadialGradient(QPointF(w * 0.82, h * 0.5), w * 0.4)
        glow.setColorAt(0.0, QColor(255, 255, 255, 11))
        glow.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.fillRect(rect, glow)
        pen = QPen(QColor(255, 255, 255, 8))
        pen.setWidth(1)
        painter.setPen(pen)
        for offset in range(0, w + h + 1, 9):
            painter.drawLine(offset, 0, offset - h, h)
        painter.setPen(QPen(QColor(255, 255, 255, 28)))
        painter.drawLine(0, h - 1, w, h - 1)
        painter.end()


class _CollectionBlock(QFrame):
    clicked = Signal(str)

    def __init__(
        self,
        collection_id,
        index,
        name,
        meta,
        percent,
        language,
        parent=None,
    ):
        super().__init__(parent)
        self._id = collection_id
        self._index = index
        self._name = name
        self._meta = meta
        self._percent = percent
        self._language = language
        self._selected = False
        self._hover = False
        self._theme = LIGHT
        self._header_h = 88
        self.setObjectName("puzzleLibraryItem")
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)

        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(0)
        self._header = QWidget(self)
        self._header.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._header_layout = QHBoxLayout(self._header)
        self._header_layout.setContentsMargins(0, 0, 0, 0)
        self._header_layout.setSpacing(0)

        self._index_label = QLabel(f"{index + 1:02d}")
        self._index_label.setObjectName("puzzleLibraryIndex")
        self._index_label.setFixedWidth(68)
        info = QVBoxLayout()
        info.setContentsMargins(0, 0, 0, 0)
        info.setSpacing(5)
        self._name_label = QLabel(name)
        self._name_label.setObjectName("puzzleLibraryName")
        self._meta_label = QLabel(meta)
        self._meta_label.setObjectName("puzzleLibraryMeta")
        info.addStretch(1)
        info.addWidget(self._name_label)
        info.addWidget(self._meta_label)
        info.addStretch(1)

        self._metric = QWidget(self._header)
        self._metric.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        metric_layout = QHBoxLayout(self._metric)
        metric_layout.setContentsMargins(0, 0, 16, 0)
        metric_layout.setSpacing(12)
        self._bar = _ProgressLine(5)
        self._bar.set_value(percent)
        self._percent_label = QLabel(f"{percent}%")
        self._percent_label.setObjectName("puzzleLibraryPercent")
        self._percent_label.setFixedWidth(38)
        self._percent_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        metric_layout.addWidget(self._bar, 1)
        metric_layout.addWidget(self._percent_label)

        self._chevron = QLabel()
        self._chevron.setFixedWidth(28)
        self._chevron.setAlignment(Qt.AlignmentFlag.AlignCenter)
        for widget in (
            self._header,
            self._index_label,
            self._name_label,
            self._meta_label,
            self._metric,
            self._percent_label,
            self._chevron,
        ):
            widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        self._header_layout.addWidget(self._index_label)
        self._header_layout.addLayout(info, 1)
        self._header_layout.addWidget(self._metric)
        self._header_layout.addWidget(self._chevron)
        self._layout.addWidget(self._header)
        self.setAccessibleName(name)
        self.set_selected(False)

    def set_selected(self, selected):
        self._selected = bool(selected)
        self.setProperty("selected", self._selected)
        self.setCursor(
            Qt.CursorShape.ArrowCursor if self._selected else Qt.CursorShape.PointingHandCursor
        )
        for widget in (
            self._index_label,
            self._name_label,
            self._meta_label,
            self._percent_label,
        ):
            widget.style().unpolish(widget)
            widget.style().polish(widget)
            widget.update()
        self._bar.set_style(self._theme, self._selected)
        self._apply_chevron()
        self.update()

    def apply_theme(self, theme):
        self._theme = theme
        self._bar.set_style(theme, self._selected)
        self._apply_chevron()
        self.update()

    def _apply_chevron(self):
        name = "chevron_up" if self._selected else "nav_next"
        color = "#eef1f4" if self._selected else token_color(self._theme, "bw_muted")
        icon = action_icon(self._theme, name, size=15, color=color)
        self._chevron.setPixmap(icon.pixmap(QSize(15, 15), 1.0))

    def set_layout(self, header_h, pad_x, metric_w, height):
        header_h = max(48, int(header_h))
        self._header_h = header_h
        self._header.setFixedHeight(header_h)
        self._header_layout.setContentsMargins(pad_x, 0, pad_x, 0)
        self._metric.setFixedWidth(metric_w)
        if self.height() != height:
            self.setFixedHeight(height)

    def set_texts(self, name, meta):
        self._name = name
        self._meta = meta
        self._name_label.setText(name)
        self._meta_label.setText(meta)
        self.setAccessibleName(name)

    def enterEvent(self, event):
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(
            event.position().toPoint()
        ):
            self.clicked.emit(self._id)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):
        if event.key() in (
            Qt.Key.Key_Return,
            Qt.Key.Key_Enter,
            Qt.Key.Key_Space,
        ):
            self.clicked.emit(self._id)
            event.accept()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w = max(1, self.width())
        h = max(1, self.height())
        rect = self.rect()
        if self._selected:
            base = QLinearGradient(0, 0, w, h)
            base.setColorAt(0.0, QColor("#17191d"))
            base.setColorAt(0.58, QColor("#0d0f12"))
            base.setColorAt(1.0, QColor("#0a0c0e"))
            painter.fillRect(rect, base)
            glow = QRadialGradient(QPointF(w * 0.86, h * 0.78), w * 0.42)
            glow.setColorAt(0.0, QColor(255, 255, 255, 14))
            glow.setColorAt(0.7, QColor(255, 255, 255, 0))
            painter.fillRect(rect, glow)
            pen = QPen(QColor(255, 255, 255, 7))
            pen.setWidth(1)
            painter.setPen(pen)
            for offset in range(0, w + h + 1, 9):
                painter.drawLine(offset, 0, offset - h, h)
            self._paint_checker(painter, w, h)
        elif self._hover:
            tint = QColor(15, 19, 24, 10) if self._theme == LIGHT else QColor(255, 255, 255, 14)
            painter.fillRect(rect, tint)
            painter.setPen(QPen(_token_qcolor(self._theme, "bw_border")))
            painter.drawLine(0, h - 1, w, h - 1)
        else:
            painter.setPen(QPen(_token_qcolor(self._theme, "bw_border")))
            painter.drawLine(0, h - 1, w, h - 1)
        painter.end()

    def _paint_checker(self, painter, w, h):
        painter.save()
        painter.setClipRect(self.rect())
        painter.translate(w - 82, -108)
        painter.rotate(17)
        cell = 74
        cos_a = math.cos(math.radians(17))
        sin_a = math.sin(math.radians(17))
        anchor_x = w - 42
        anchor_y = 44
        for row in range(-1, 7):
            for col in range(-11, 5):
                if (row + col) % 2:
                    continue
                cx = (col + 0.5) * cell
                cy = (row + 0.5) * cell
                sx = (w - 82) + cx * cos_a - cy * sin_a
                sy = -108 + cx * sin_a + cy * cos_a
                dist = math.hypot(sx - anchor_x, sy - anchor_y)
                fade = max(0.0, 1.0 - dist / 360.0)
                if fade <= 0:
                    continue
                painter.fillRect(
                    QRectF(cx - cell / 2.0, cy - cell / 2.0, cell, cell),
                    QColor(255, 255, 255, int(36 * fade)),
                )
        painter.restore()


class _LibraryDetail(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("puzzleLibraryDetail")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(40, 30, 40, 32)
        self._layout.setSpacing(46)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(0)
        left_layout.addStretch(1)
        self.percent = _PercentArt()
        left_layout.addWidget(self.percent, 0, Qt.AlignmentFlag.AlignLeft)
        left_layout.addSpacing(16)
        self.bar = _ProgressLine(6)
        self.bar.set_style(LIGHT, True)
        left_layout.addWidget(self.bar, 0, Qt.AlignmentFlag.AlignLeft)
        left_layout.addStretch(1)

        self.right = QWidget()
        right_layout = QVBoxLayout(self.right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)
        right_layout.addStretch(1)
        self.step_label = QLabel()
        self.step_label.setObjectName("puzzleLibraryStepLabel")
        right_layout.addWidget(self.step_label)
        right_layout.addSpacing(10)
        stepper = QHBoxLayout()
        stepper.setContentsMargins(0, 0, 0, 0)
        stepper.setSpacing(9)
        self.btn_prev = QPushButton()
        self.btn_prev.setObjectName("puzzleLibraryNav")
        self.btn_prev.setFixedSize(46, 46)
        self.btn_prev.setIconSize(QSize(18, 18))
        self.btn_prev.setCursor(Qt.CursorShape.PointingHandCursor)
        self.jump_edit = QLineEdit()
        self.jump_edit.setObjectName("puzzleLibraryJumpEdit")
        self.jump_edit.setFixedSize(74, 46)
        self.jump_edit.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.jump_total = QLabel()
        self.jump_total.setObjectName("puzzleLibraryJumpTotal")
        self.btn_jump = QPushButton()
        self.btn_jump.setObjectName("puzzleLibraryJump")
        self.btn_jump.setFixedHeight(46)
        self.btn_jump.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_next = QPushButton()
        self.btn_next.setObjectName("puzzleLibraryNav")
        self.btn_next.setFixedSize(46, 46)
        self.btn_next.setIconSize(QSize(18, 18))
        self.btn_next.setCursor(Qt.CursorShape.PointingHandCursor)
        stepper.addWidget(self.btn_prev)
        stepper.addWidget(self.jump_edit)
        stepper.addWidget(self.jump_total)
        stepper.addWidget(self.btn_jump)
        stepper.addWidget(self.btn_next)
        stepper.addStretch(1)
        right_layout.addLayout(stepper)
        right_layout.addSpacing(17)
        self.btn_start = QPushButton()
        self.btn_start.setObjectName("puzzleLibraryStart")
        self.btn_start.setFixedHeight(58)
        self.btn_start.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.btn_start.setCursor(Qt.CursorShape.PointingHandCursor)
        right_layout.addWidget(self.btn_start)
        right_layout.addStretch(1)

        self._layout.addWidget(left, 1)
        self._layout.addWidget(self.right)

    def set_metrics(self, pad_x, top, bottom, gap, right_w, bar_w, percent_px):
        self._layout.setContentsMargins(pad_x, top, pad_x, bottom)
        self._layout.setSpacing(gap)
        self.right.setFixedWidth(right_w)
        self.bar.setFixedWidth(bar_w)
        self.percent.set_font_px(percent_px)


class _LibraryView(QWidget):
    back_requested = Signal()
    import_requested = Signal()
    delete_requested = Signal(str)
    start_requested = Signal(str)
    prev_requested = Signal()
    next_requested = Signal()
    jump_requested = Signal(int)
    selection_changed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._language = "zh-CN"
        self._theme = LIGHT
        self._collections = []
        self._blocks = []
        self._selected_id = ""
        self._detail_host = None
        self.setObjectName("puzzleLibrary")

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self._header = _LibraryHeader()
        self._header_layout = QHBoxLayout(self._header)
        self._header_layout.setContentsMargins(40, 0, 40, 0)
        self._header_layout.setSpacing(0)
        self._btn_back = QPushButton()
        self._btn_back.setObjectName("puzzleLibraryBack")
        self._btn_back.setFixedSize(36, 36)
        self._btn_back.setIconSize(QSize(18, 18))
        self._btn_back.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_back.clicked.connect(self.back_requested.emit)
        self._title = QLabel()
        self._title.setObjectName("puzzleLibraryTitle")
        self._btn_import = QPushButton()
        self._btn_import.setObjectName("puzzleLibraryImport")
        self._btn_import.setFixedHeight(40)
        self._btn_import.setIconSize(QSize(17, 17))
        self._btn_import.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_import.clicked.connect(self.import_requested.emit)
        self._btn_delete = QPushButton()
        self._btn_delete.setObjectName("puzzleLibraryDelete")
        self._btn_delete.setFixedHeight(40)
        self._btn_delete.setIconSize(QSize(16, 16))
        self._btn_delete.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_delete.clicked.connect(self._emit_delete)
        self._header_layout.addWidget(self._btn_back)
        self._header_layout.addSpacing(18)
        self._header_layout.addWidget(self._title)
        self._header_layout.addStretch(1)
        self._header_layout.addWidget(self._btn_import)
        self._header_layout.addSpacing(10)
        self._header_layout.addWidget(self._btn_delete)
        root.addWidget(self._header)

        self._status_wrap = QFrame()
        self._status_wrap.setObjectName("puzzleLibraryStatusBar")
        self._status_layout = QHBoxLayout(self._status_wrap)
        self._status_layout.setContentsMargins(40, 6, 40, 6)
        self._status_layout.setSpacing(0)
        self._status = QLabel()
        self._status.setObjectName("puzzleLibraryStatus")
        self._status.setWordWrap(True)
        self._status_layout.addWidget(self._status)
        self._status_wrap.setVisible(False)
        self._status.setVisible(False)
        root.addWidget(self._status_wrap)

        self._scroll = QScrollArea()
        self._scroll.setObjectName("puzzleLibraryScroll")
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.viewport().setObjectName("puzzleLibraryViewport")
        self._content = QWidget()
        self._content.setObjectName("puzzleLibraryContent")
        content_layout = QVBoxLayout(self._content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        self._empty_box = QFrame()
        self._empty_box.setObjectName("puzzleLibraryEmptyState")
        self._empty_layout = QVBoxLayout(self._empty_box)
        self._empty_layout.setContentsMargins(40, 80, 40, 20)
        self._empty_layout.setSpacing(8)
        self._info = QLabel()
        self._info.setObjectName("puzzleLibraryInfo")
        self._info.setWordWrap(True)
        self._hint = QLabel()
        self._hint.setObjectName("puzzleLibraryHint")
        self._hint.setWordWrap(True)
        self._empty_layout.addWidget(self._info)
        self._empty_layout.addWidget(self._hint)

        self._rows_box = QWidget()
        self._rows_layout = QVBoxLayout(self._rows_box)
        self._rows_layout.setContentsMargins(0, 0, 0, 0)
        self._rows_layout.setSpacing(0)
        self._rows_layout.addStretch(1)
        content_layout.addWidget(self._empty_box)
        content_layout.addWidget(self._rows_box, 1)
        self._scroll.setWidget(self._content)
        root.addWidget(self._scroll, 1)

        self._detail_panel = _LibraryDetail()
        self._btn_prev = self._detail_panel.btn_prev
        self._btn_next = self._detail_panel.btn_next
        self._jump_edit = self._detail_panel.jump_edit
        self._jump_total = self._detail_panel.jump_total
        self._btn_jump = self._detail_panel.btn_jump
        self._btn_start = self._detail_panel.btn_start
        self._detail_bar = self._detail_panel.bar
        self._detail_percent = self._detail_panel.percent
        self._btn_prev.clicked.connect(self.prev_requested.emit)
        self._btn_next.clicked.connect(self.next_requested.emit)
        self._btn_jump.clicked.connect(self._emit_jump)
        self._jump_edit.returnPressed.connect(self._emit_jump)
        self._btn_start.clicked.connect(self._emit_start)
        self._detail_panel.hide()

        self._detail_panel.step_label.setText(t("puzzle_library_start_at", self._language))
        self.retranslate(self._language)
        self.set_current(None, 0)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._layout_library()

    def showEvent(self, event):
        super().showEvent(event)
        self._layout_library()

    def _layout_library(self):
        width = max(1, self.width())
        height = max(1, self.height())
        header_h = max(84, min(116, round(height * 0.1327)))
        pad_x = max(20, min(40, round(width * 0.032)))
        compact_h = max(64, min(88, round(height * 0.1007)))
        detail_h = max(250, min(360, round(height * 0.412)))
        metric_w = max(140, min(214, round(width * 0.1707)))
        right_w = max(300, min(420, round(width * 0.335)))
        bar_w = max(180, min(430, round(width * 0.343)))
        gap = max(24, min(46, round(width * 0.0367)))
        top = max(14, min(30, round(height * 0.034)))
        bottom = max(16, min(32, round(height * 0.0366)))
        percent_px = max(
            84,
            min(
                164,
                round(min(width * 0.1308, max(1, detail_h) * 0.46)),
            ),
        )

        self._header.setFixedHeight(header_h)
        self._header_layout.setContentsMargins(pad_x, 0, pad_x, 0)
        self._status_layout.setContentsMargins(pad_x, 6, pad_x, 6)
        self._empty_layout.setContentsMargins(pad_x, max(56, round(height * 0.10)), pad_x, 20)
        for block in self._blocks:
            selected = block._id == self._selected_id
            block.set_layout(
                compact_h,
                pad_x,
                metric_w,
                compact_h + detail_h if selected else compact_h,
            )
        self._detail_panel.set_metrics(pad_x, top, bottom, gap, right_w, bar_w, percent_px)

    def _apply_selection_layout(self):
        selected = None
        for block in self._blocks:
            if block._id == self._selected_id:
                selected = block
                break
        old = self._detail_host
        if old is not None and old is not selected:
            old.layout().removeWidget(self._detail_panel)
        if selected is not None:
            if self._detail_panel.parentWidget() is not selected:
                selected.layout().addWidget(self._detail_panel)
            self._detail_panel.show()
        else:
            self._detail_panel.hide()
            self._detail_panel.setParent(self._content)
        self._detail_host = selected
        for block in self._blocks:
            block.set_selected(block is selected)
        self._empty_box.setVisible(selected is None)
        self._layout_library()

    def _on_block_clicked(self, collection_id):
        if collection_id == self._selected_id:
            return
        self._selected_id = collection_id
        self._apply_selection_layout()
        self.selection_changed.emit(collection_id)

    def set_collections(self, collections, current_id=None):
        if self._detail_host is not None:
            self._detail_host.layout().removeWidget(self._detail_panel)
            self._detail_host = None
        self._detail_panel.hide()
        self._detail_panel.setParent(self._content)
        for block in self._blocks:
            self._rows_layout.removeWidget(block)
            block.deleteLater()
        self._blocks = []
        self._collections = list(collections)
        self._selected_id = ""
        insert_at = self._rows_layout.count() - 1
        for index, collection in enumerate(collections):
            solved = len(solved_keys(collection))
            total = collection.count or 0
            percent = min(100, round(solved / total * 100)) if total else 0
            meta = t(
                "puzzle_collection_progress",
                self._language,
                solved=solved,
                total=total,
            )
            block = _CollectionBlock(
                collection.id,
                index,
                _collection_name(collection, self._language),
                meta,
                percent,
                self._language,
            )
            block.clicked.connect(self._on_block_clicked)
            block.apply_theme(self._theme)
            self._blocks.append(block)
            self._rows_layout.insertWidget(insert_at + index, block)
        if current_id is not None and any(b._id == current_id for b in self._blocks):
            self._selected_id = current_id
        self._apply_selection_layout()

    def set_current(self, collection, index):
        has_collection = collection is not None
        self._btn_delete.setEnabled(has_collection)
        self._btn_start.setEnabled(has_collection and collection.count > 0)
        self._btn_prev.setEnabled(has_collection)
        self._btn_next.setEnabled(has_collection)
        self._btn_jump.setEnabled(has_collection)
        self._jump_edit.setEnabled(has_collection)
        if not has_collection:
            self._selected_id = ""
            self._apply_selection_layout()
            self._info.setText(t("puzzle_library_select", self._language))
            self._jump_edit.clear()
            self._jump_total.clear()
            self._detail_percent.set_percent(0)
            self._detail_bar.set_value(0)
            return
        self._selected_id = collection.id
        self._apply_selection_layout()
        solved = len(solved_keys(collection))
        total = collection.count or 0
        percent = min(100, round(solved / total * 100)) if total else 0
        self._detail_percent.set_percent(percent)
        self._detail_bar.set_value(percent)
        self._info.setText(_collection_name(collection, self._language))
        self._jump_edit.setText(f"{index + 1:02d}" if collection.count else "")
        self._jump_total.setText(f"/ {collection.count}")
        self._btn_prev.setEnabled(index > 0)
        self._btn_next.setEnabled(collection.count > 0 and index + 1 < collection.count)

    def set_status(self, text):
        self._status.setText(text)
        visible = bool(text)
        self._status.setVisible(visible)
        self._status_wrap.setVisible(visible)

    def set_import_enabled(self, enabled):
        self._btn_import.setEnabled(enabled)

    def select_row(self, collection_id):
        if collection_id == self._selected_id:
            return
        for block in self._blocks:
            if block._id == collection_id:
                self._selected_id = collection_id
                self._apply_selection_layout()
                return

    def _current_id(self):
        return self._selected_id

    def _emit_delete(self):
        collection_id = self._current_id()
        if collection_id:
            self.delete_requested.emit(collection_id)

    def _emit_start(self):
        collection_id = self._current_id()
        if collection_id:
            self.start_requested.emit(collection_id)

    def _emit_jump(self):
        try:
            value = int(self._jump_edit.text().strip())
        except ValueError:
            return
        self.jump_requested.emit(value)

    def apply_icons(self, theme):
        self._theme = theme
        for button, name, color, size in (
            (self._btn_back, "exit", "#0c0e11", 18),
            (self._btn_import, "import", "#0c0e11", 17),
            (self._btn_delete, "trash", "#e3e7eb", 16),
            (self._btn_prev, "nav_prev", "#0c0e11", 18),
            (self._btn_next, "nav_next", "#0c0e11", 18),
        ):
            button.setIcon(action_icon(theme, name, size=size, color=color))
            button.setIconSize(QSize(size, size))
        for block in self._blocks:
            block.apply_theme(theme)
        self._detail_bar.set_style(theme, True)

    def retranslate(self, language):
        self._language = language
        self._btn_back.setAccessibleName(t("puzzle_train_back", language))
        self._btn_back.setToolTip(t("puzzle_train_back", language))
        self._title.setText(t("puzzle_library_title", language))
        self._btn_import.setText(t("puzzle_import", language))
        self._btn_delete.setText(t("puzzle_delete", language))
        self._btn_prev.setAccessibleName(t("puzzle_prev", language))
        self._btn_prev.setToolTip(t("puzzle_prev", language))
        self._btn_next.setAccessibleName(t("puzzle_next", language))
        self._btn_next.setToolTip(t("puzzle_next", language))
        self._btn_jump.setText(t("puzzle_jump", language))
        self._btn_start.setText(f"{t('puzzle_library_start', language)}  →")
        self._detail_panel.step_label.setText(t("puzzle_library_start_at", language))
        self._hint.setText(t("puzzle_library_hint", language))
        if not self._selected_id:
            self._info.setText(t("puzzle_library_select", language))
        self._jump_edit.setAccessibleName(t("puzzle_jump_tip", language))
