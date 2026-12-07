from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from checkpause.gui.layouts import HOME_MAX_WIDTH
from checkpause.gui.pages.puzzle.shared import (
    _ActionCard,
    _FloatingBackButton,
    _StatCard,
    _theme_name,
    _ThemeRadar,
)
from checkpause.gui.theme import LIGHT
from checkpause.i18n import t


class _ProfileView(QWidget):
    back_requested = Signal()
    range_changed = Signal(int)
    mistakes_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._language = "zh-CN"
        self._summary = {}
        self._range_days = 30

        scroll = QScrollArea()
        scroll.setObjectName("puzzleScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        host = QWidget()
        host_layout = QHBoxLayout(host)
        host_layout.setContentsMargins(0, 0, 0, 0)
        host_layout.addStretch(1)
        inner = QWidget()
        inner.setObjectName("puzzleProfile")
        inner.setMaximumWidth(HOME_MAX_WIDTH)
        self._inner = inner
        layout = QVBoxLayout(inner)
        layout.setContentsMargins(32, 24, 32, 32)
        layout.setSpacing(14)

        self._btn_back = _FloatingBackButton(self)
        self._btn_back.clicked.connect(self.back_requested.emit)
        self._range_box = QFrame()
        self._range_box.setObjectName("puzzleRangeGroup")
        range_layout = QHBoxLayout(self._range_box)
        range_layout.setContentsMargins(2, 2, 2, 2)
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

        self._notice = QLabel()
        self._notice.setObjectName("puzzleNotice")
        self._notice.setWordWrap(True)
        self._notice.setVisible(False)
        layout.addWidget(self._notice)

        self._rating_hero = QFrame()
        self._rating_hero.setObjectName("puzzleRatingHero")
        hero_layout = QHBoxLayout(self._rating_hero)
        hero_layout.setContentsMargins(20, 16, 20, 16)
        hero_layout.setSpacing(18)
        hero_text = QVBoxLayout()
        hero_text.setSpacing(2)
        self._rating_caption = QLabel()
        self._rating_caption.setObjectName("puzzleRatingCaption")
        self._rating_value = QLabel("—")
        self._rating_value.setObjectName("puzzleRatingValue")
        self._rating_sub = QLabel()
        self._rating_sub.setObjectName("puzzleRatingSub")
        self._rating_sub.setWordWrap(True)
        hero_text.addWidget(self._rating_caption)
        hero_text.addWidget(self._rating_value)
        hero_text.addWidget(self._rating_sub)
        hero_layout.addLayout(hero_text, 1)
        hero_layout.addWidget(
            self._range_box,
            0,
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight,
        )
        layout.addWidget(self._rating_hero)

        metrics = QHBoxLayout()
        metrics.setSpacing(10)
        self._attempted = _StatCard("puzzle_profile_attempts")
        self._active_days = _StatCard("puzzle_profile_active_days")
        self._solved = _StatCard("puzzle_profile_solved")
        self._retryable = _ActionCard("puzzle_profile_retryable")
        self._retryable.clicked.connect(self.mistakes_requested.emit)
        self._retryable_count = 0
        self._retry_busy = False
        for card in (self._attempted, self._active_days, self._solved, self._retryable):
            metrics.addWidget(card, 1)
        layout.addLayout(metrics)

        self._themes_label = QLabel()
        self._themes_label.setObjectName("puzzleSectionLabel")
        self._themes_box = QFrame()
        self._themes_box.setObjectName("puzzleThemesBox")
        themes_layout = QVBoxLayout(self._themes_box)
        themes_layout.setContentsMargins(16, 14, 16, 10)
        themes_layout.setSpacing(8)
        themes_layout.addWidget(self._themes_label)
        self._radar = _ThemeRadar()
        themes_layout.addWidget(self._radar, 0, Qt.AlignmentFlag.AlignHCenter)
        self._themes_hint = QLabel()
        self._themes_hint.setObjectName("puzzleThemesHint")
        self._themes_hint.setWordWrap(True)
        themes_layout.addWidget(self._themes_hint)
        layout.addWidget(self._themes_box)
        self._themes_shadow = QGraphicsDropShadowEffect(self._themes_box)
        self._themes_shadow.setBlurRadius(34)
        self._themes_shadow.setOffset(0, 10)
        self._themes_shadow.setColor(QColor(16, 20, 26, 36))
        self._themes_box.setGraphicsEffect(self._themes_shadow)

        self._empty = QLabel()
        self._empty.setObjectName("puzzleEmptyLabel")
        self._empty.setWordWrap(True)
        layout.addWidget(self._empty)
        layout.addStretch(1)
        host_layout.addWidget(inner)
        host_layout.addStretch(1)
        scroll.setWidget(host)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)
        scroll.verticalScrollBar().rangeChanged.connect(self._place_back_button)
        self._btn_back.raise_()
        self.retranslate(self._language)
        self.refresh({}, self._language)
        self.set_range(self._range_days)
        QTimer.singleShot(0, self._place_back_button)

    def _place_back_button(self, *_args):
        content_left = self._inner.mapTo(self, self._inner.rect().topLeft()).x()
        self._btn_back.move(max(8, content_left - 40), 12)
        self._btn_back.raise_()

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self._place_back_button)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        width = max(0, min(1040, self.width() - 64))
        if self._inner.width() != width:
            self._inner.setFixedWidth(width)
        QTimer.singleShot(0, self._place_back_button)

    def _on_range_button(self, days):
        self._range_days = int(days)
        self.range_changed.emit(self._range_days)

    def set_range(self, days):
        for value, button in self._range_buttons:
            if value == days:
                button.setChecked(True)
                self._range_days = days
                return

    def set_notice(self, text=""):
        self._notice.setText(text or "")
        self._notice.setVisible(bool(text))

    def refresh(self, summary, language):
        self._language = language
        self._summary = summary or {}
        rating = self._summary.get("rating")
        self._rating_hero.setVisible(True)
        if rating is not None:
            self._rating_value.setText(f"{float(rating):.1f}")
            parts = []
            rd = self._summary.get("rd")
            if rd is not None:
                parts.append(t("puzzle_profile_rd", language, rd=round(float(rd))))
            rated = self._summary.get("rating_attempts")
            if rated:
                parts.append(t("puzzle_profile_rated_count", language, count=rated))
            self._rating_sub.setText(" · ".join(parts))
        else:
            self._rating_value.setText("—")
            self._rating_sub.setText("")

        attempts = int(self._summary.get("attempts") or 0)
        self._attempted.set_value(attempts)
        self._active_days.set_value(self._summary.get("active_days", 0))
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
        self._themes_box.setVisible(rating is not None)
        hint = (
            "puzzle_profile_theme_hint_empty"
            if self._radar.is_placeholder()
            else "puzzle_profile_theme_hint"
        )
        self._themes_hint.setText(t(hint, self._language))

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
        self._themes_label.setText(t("puzzle_profile_themes", language))
        self._themes_hint.setText(t("puzzle_profile_theme_hint", language))
        self._empty.setText(t("puzzle_profile_empty", language))
        for card in (self._attempted, self._active_days, self._solved, self._retryable):
            card.retranslate(language)
        self._sync_retry_card()
        if self._summary:
            self.refresh(self._summary, language)

    def apply_icons(self, theme):
        self._btn_back.apply_icons(theme)
        self._radar.set_theme(theme)
        tint = QColor(16, 20, 26, 36) if theme == LIGHT else QColor(0, 0, 0, 110)
        self._themes_shadow.setColor(tint)
