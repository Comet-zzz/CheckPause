import math

from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, Signal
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
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from checkpause.gui.icons import action_icon
from checkpause.gui.pages.puzzle.shared import (
    _FloatingBackButton,
    _NoticeMixin,
    _theme_name,
    _ThemeRadar,
)
from checkpause.gui.theme import LIGHT, token_color
from checkpause.i18n import t


class _ProfileMetric(QFrame):
    clicked = Signal()

    def __init__(self, caption_key, icon_name, clickable=False, parent=None):
        super().__init__(parent)
        self._caption_key = caption_key
        self._icon_name = icon_name
        self._clickable = clickable
        self._theme = LIGHT
        self.setObjectName("puzzleProfileMetric")
        self.setProperty("action", clickable)
        self.setProperty("last", False)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(36, 32, 36, 28)
        self._layout.setSpacing(0)
        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(12)
        self.icon_box = QLabel()
        self.icon_box.setObjectName("puzzleProfileMetricIcon")
        self.icon_box.setFixedSize(30, 30)
        self.icon_box.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title = QLabel()
        self.title.setObjectName("puzzleProfileMetricTitle")
        for widget in (self.icon_box, self.title):
            widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        head.addWidget(self.icon_box)
        head.addWidget(self.title)
        head.addStretch(1)
        if clickable:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._layout.addLayout(head)
        self._layout.addStretch(1)
        self.value = QLabel("—")
        self.value.setObjectName("puzzleProfileMetricValue")
        self.value.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom)
        self.value.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.value.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._layout.addWidget(self.value)

    def set_value(self, value):
        self.value.setText("—" if value is None else str(value))

    def retranslate(self, language):
        self.title.setText(t(self._caption_key, language))

    def apply_icons(self, theme):
        self._theme = theme
        icon = action_icon(theme, self._icon_name, size=16, color="#ffffff")
        self.icon_box.setPixmap(icon.pixmap(QSize(16, 16), 1.0))

    def _repolish(self):
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, event):
        if self._clickable and event.button() == Qt.MouseButton.LeftButton and self.isEnabled():
            self.setProperty("pressed", True)
            self._repolish()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if self._clickable and event.button() == Qt.MouseButton.LeftButton:
            pressed = bool(self.property("pressed"))
            if pressed:
                self.setProperty("pressed", False)
                self._repolish()
            if pressed and self.isEnabled() and self.rect().contains(event.position().toPoint()):
                self.clicked.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):
        if self._clickable and event.key() in (
            Qt.Key.Key_Return,
            Qt.Key.Key_Enter,
            Qt.Key.Key_Space,
        ):
            if self.isEnabled():
                self.clicked.emit()
            event.accept()
            return
        super().keyPressEvent(event)


class _ProfileHero(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("puzzleProfileHero")
        self.setMinimumHeight(260)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w = max(1, self.width())
        h = max(1, self.height())
        rect = self.rect()

        base = QLinearGradient(0, 0, w * 0.55, h)
        base.setColorAt(0.0, QColor("#16181c"))
        base.setColorAt(0.55, QColor("#0d0f12"))
        base.setColorAt(1.0, QColor("#0a0c0e"))
        painter.fillRect(rect, base)

        glow = QRadialGradient(QPointF(w * 0.72, h * 0.9), max(w, h) * 0.62)
        glow.setColorAt(0.0, QColor(255, 255, 255, 12))
        glow.setColorAt(0.64, QColor(255, 255, 255, 0))
        glow.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.fillRect(rect, glow)

        pen = QPen(QColor(255, 255, 255, 9))
        pen.setWidth(1)
        painter.setPen(pen)
        for offset in range(0, w + h + 1, 9):
            painter.drawLine(offset, 0, offset - h, h)

        painter.save()
        painter.setClipRect(rect)
        painter.translate(w - 70, -78)
        painter.rotate(17)
        cell = 74
        cos_a = math.cos(math.radians(17))
        sin_a = math.sin(math.radians(17))
        anchor_x = w - 30
        anchor_y = 40
        for row in range(-1, 8):
            for col in range(-8, 5):
                if (row + col) % 2:
                    continue
                cx = (col + 0.5) * cell
                cy = (row + 0.5) * cell
                sx = (w - 70) + cx * cos_a - cy * sin_a
                sy = -78 + cx * sin_a + cy * cos_a
                dist = math.hypot(sx - anchor_x, sy - anchor_y)
                fade = max(0.0, 1.0 - dist / 460.0)
                if fade <= 0:
                    continue
                painter.fillRect(
                    QRectF(cx - cell / 2.0, cy - cell / 2.0, cell, cell),
                    QColor(255, 255, 255, int(38 * fade)),
                )
        painter.restore()
        painter.end()


class _ProfileView(_NoticeMixin, QWidget):
    back_requested = Signal()
    range_changed = Signal(int)
    mistakes_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._language = "zh-CN"
        self._theme = LIGHT
        self._summary = {}
        self._range_days = 30

        self._attempted = _ProfileMetric("puzzle_profile_attempts", "puzzle")
        self._solved = _ProfileMetric("puzzle_profile_solved", "check")
        self._retryable = _ProfileMetric("puzzle_profile_retryable", "reset", clickable=True)
        self._retryable.setProperty("last", True)
        self._retryable.clicked.connect(self.mistakes_requested.emit)
        self._metric_cards = (self._attempted, self._solved, self._retryable)
        self._retryable_count = 0
        self._retry_busy = False

        self._metrics_strip = QFrame()
        self._metrics_strip.setObjectName("puzzleProfileMetrics")
        strip_layout = QHBoxLayout(self._metrics_strip)
        strip_layout.setContentsMargins(0, 0, 0, 0)
        strip_layout.setSpacing(0)
        for card in self._metric_cards:
            strip_layout.addWidget(card, 1)

        self._hero = _ProfileHero()
        self._hero.installEventFilter(self)

        self._btn_back = _FloatingBackButton(self._hero)
        self._btn_back.clicked.connect(self.back_requested.emit)

        self._range_box = QFrame(self._hero)
        self._range_box.setObjectName("puzzleRangeGroup")
        self._range_box.setFixedHeight(36)
        range_layout = QHBoxLayout(self._range_box)
        range_layout.setContentsMargins(3, 3, 3, 3)
        range_layout.setSpacing(0)
        self._range_group = QButtonGroup(self._range_box)
        self._range_group.setExclusive(True)
        self._range_buttons = []
        for days in (7, 30, 90, 0):
            button = QPushButton()
            button.setObjectName("puzzleRangeButton")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _checked=False, value=days: self._on_range_button(value))
            self._range_group.addButton(button)
            range_layout.addWidget(button)
            self._range_buttons.append((days, button))

        self._rating_caption = QLabel(self._hero)
        self._rating_caption.setObjectName("puzzleRatingCaption")
        self._rating_value = QLabel("—", self._hero)
        self._rating_value.setObjectName("puzzleRatingValue")

        self._radar = _ThemeRadar(self._hero)
        self._radar.set_dark(True)
        self._radar.setVisible(False)

        self._empty = QLabel(self._hero)
        self._empty.setObjectName("puzzleEmptyLabel")
        self._empty.setWordWrap(True)
        self._empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty.setVisible(False)

        self._notice = QLabel(self)
        self._notice.setObjectName("puzzleProfileNotice")
        self._notice.setWordWrap(True)
        self._notice.setVisible(False)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._metrics_strip)
        root.addWidget(self._hero, 1)
        self._metrics_strip.setFixedHeight(max(150, min(270, round(self.height() * 0.309))))

        self.apply_icons(LIGHT)
        self.retranslate(self._language)
        self.refresh({}, self._language)
        self.set_range(self._range_days)
        self._layout_profile()

    def eventFilter(self, watched, event):
        if watched is self._hero and event.type() == QEvent.Type.Resize:
            self._layout_hero()
        return super().eventFilter(watched, event)

    def showEvent(self, event):
        super().showEvent(event)
        self._layout_profile()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._layout_profile()

    def _layout_profile(self):
        width = max(1, self.width())
        height = max(1, self.height())
        strip_h = max(150, min(270, round(height * 0.309)))
        if self._metrics_strip.height() != strip_h:
            self._metrics_strip.setFixedHeight(strip_h)
        pad_x = max(20, min(36, round(width * 0.0287)))
        pad_top = max(16, min(32, round(strip_h * 0.118)))
        pad_bottom = max(14, min(28, round(strip_h * 0.104)))
        value_px = max(58, min(100, round(strip_h * 0.37)))
        for card in self._metric_cards:
            card._layout.setContentsMargins(pad_x, pad_top, pad_x, pad_bottom)
            card.value.setStyleSheet(f"font-size: {value_px}px;")
        self._layout_hero()
        self._layout_notice()

    def _layout_hero(self):
        w = self._hero.width()
        h = self._hero.height()
        if w < 10 or h < 10:
            return
        margin_x = max(16, min(40, round(w * 0.032)))
        top = max(14, min(34, round(h * 34 / 604)))
        scale = min(w / 1254.0, h / 604.0)

        self._btn_back.move(margin_x, top + 2)
        self._range_box.ensurePolished()
        range_size = self._range_box.sizeHint()
        self._range_box.setGeometry(w - margin_x - range_size.width(), top, range_size.width(), 36)

        radar_h = max(210, min(510, round(h * 0.845)))
        radar_w = max(220, min(560, round(radar_h * 560 / 510)))
        if radar_w > w - 2 * margin_x - 80:
            radar_w = max(180, w - 2 * margin_x - 80)
            radar_h = max(180, round(radar_w * 510 / 560))
        radar_x = w - margin_x - radar_w
        radar_y = top + 34
        if radar_y + radar_h > h - 8:
            radar_h = max(170, h - 8 - radar_y)
            radar_w = min(radar_w, round(radar_h * 560 / 510))
            radar_x = w - margin_x - radar_w
        self._radar.setFixedSize(radar_w, radar_h)
        self._radar.move(radar_x, radar_y)

        font_px = max(52, min(138, round(138 * scale)))
        max_width = max(120, radar_x - margin_x - 16)
        rating_text = self._rating_value.text()
        for _ in range(4):
            font = QFont("Bahnschrift")
            font.setPixelSize(font_px)
            font.setWeight(QFont.Weight.Bold)
            font.setLetterSpacing(
                QFont.SpacingType.AbsoluteSpacing, -2.0 if font_px >= 80 else -1.0
            )
            text_width = QFontMetrics(font).horizontalAdvance(rating_text)
            if text_width <= max_width or font_px <= 44:
                break
            font_px = max(44, int(font_px * max_width / max(1, text_width)))
        self._rating_value.setFont(font)
        self._rating_value.adjustSize()
        self._rating_caption.ensurePolished()
        self._rating_caption.adjustSize()
        gap = max(4, round(10 * min(1.0, scale)))
        bottom = max(12, round(38 * min(1.0, h / 604.0)))
        total_h = self._rating_caption.height() + gap + self._rating_value.height()
        caption_y = h - bottom - total_h
        self._rating_caption.move(margin_x, caption_y)
        self._rating_value.move(margin_x, caption_y + self._rating_caption.height() + gap)

        self._empty.setGeometry(
            margin_x, top + 64, max(60, w - 2 * margin_x), max(40, h - top - 96)
        )
        self._btn_back.raise_()
        self._range_box.raise_()

    def _layout_notice(self):
        if self._notice.isHidden():
            return
        margin = max(20, round(self.width() * 0.032))
        width = max(120, self.width() - 2 * margin)
        self._notice.setFixedWidth(width)
        self._notice.adjustSize()
        self._notice.move(
            margin,
            self._metrics_strip.height() + max(16, round(self.height() * 0.03)),
        )
        self._notice.raise_()

    def set_notice(self, text=""):
        super().set_notice(text)
        self._layout_notice()

    def _on_range_button(self, days):
        self._range_days = int(days)
        self.range_changed.emit(self._range_days)

    def set_range(self, days):
        for value, button in self._range_buttons:
            if value == days:
                button.setChecked(True)
                self._range_days = days
                return

    def refresh(self, summary, language):
        self._language = language
        self._summary = summary or {}
        rating = self._summary.get("rating")
        if rating is not None:
            self._rating_value.setText(f"{float(rating):.1f}")
        else:
            self._rating_value.setText("—")

        attempts = int(self._summary.get("attempts") or 0)
        self._attempted.set_value(attempts)
        mistakes = int(self._summary.get("mistake_total") or 0)
        if mistakes:
            solved_mistakes = int(self._summary.get("mistake_solved") or 0)
            self._solved.set_value(f"{round(100 * solved_mistakes / mistakes)}%")
        else:
            self._solved.set_value(None)
        self._retryable_count = int(self._summary.get("retryable") or 0)
        self._retryable.set_value(self._retryable_count)
        self._sync_retry_card()

        has_data = bool(self._summary.get("attempts"))
        self._empty.setVisible(not has_data and rating is None)
        self._refresh_themes(rating)
        self._layout_profile()

    def _sync_retry_card(self):
        enabled = self._retryable_count > 0 and not self._retry_busy
        self._retryable.setEnabled(enabled)
        self._retryable.setToolTip(
            "" if enabled else t("puzzle_profile_retry_empty", self._language)
        )

    def set_retry_busy(self, busy):
        self._retry_busy = bool(busy)
        self._sync_retry_card()

    def _refresh_themes(self, rating):
        entries = [
            entry
            for entry in (self._summary.get("theme_radar") or [])
            if entry.get("performance") is not None
        ]
        labels = [_theme_name(entry.get("theme"), self._language) for entry in entries]
        order = sorted(range(len(entries)), key=lambda index: labels[index].casefold())
        entries = [entries[index] for index in order]
        labels = [labels[index] for index in order]
        self._radar.set_entries(entries, labels, self._language)
        self._radar.setVisible(rating is not None)

    def retranslate(self, language):
        self._language = language
        self._btn_back.retranslate(language)
        range_keys = (
            "puzzle_profile_range_7",
            "puzzle_profile_range_30",
            "puzzle_profile_range_90",
            "puzzle_profile_range_all",
        )
        for (_days, button), key in zip(self._range_buttons, range_keys, strict=False):
            button.setText(t(key, language))
        self._rating_caption.setText(t("puzzle_profile_rating", language))
        self._empty.setText(t("puzzle_profile_empty", language))
        for card in self._metric_cards:
            card.retranslate(language)
        self._sync_retry_card()
        if self._summary:
            self.refresh(self._summary, language)
        self._layout_profile()

    def apply_icons(self, theme):
        self._theme = theme
        self._btn_back.setIcon(
            action_icon(
                theme,
                "exit",
                size=18,
                color=token_color(theme, "bw_tile_text"),
            )
        )
        self._btn_back.setIconSize(QSize(18, 18))
        for card in self._metric_cards:
            card.apply_icons(theme)
        self._radar.set_theme(theme)
