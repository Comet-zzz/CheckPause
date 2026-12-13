from datetime import datetime

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from checkpause.core.rating import rating_key
from checkpause.data.profile import get_avg_accuracy
from checkpause.gui.icons import action_icon, apply_action_icon
from checkpause.gui.theme import LIGHT, danger_color, token_color
from checkpause.i18n import t

_NO_VALUE = "—"
_RING_SIZE = 88
_BAR_HEIGHT = 4


def _parse_date(date_text):
    text = str(date_text or "")
    for fmt, size in (("%Y-%m-%d %H:%M:%S", 19), ("%Y-%m-%d", 10)):
        try:
            return datetime.strptime(text[:size], fmt)
        except ValueError:
            continue
    return None


class _AccuracyRing(QWidget):
    """A neutral ring gauge with the accuracy in the middle."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._value = None
        self._fill = QColor()
        self._track = QColor()
        self.setFixedSize(_RING_SIZE, _RING_SIZE)
        self._label = QLabel(self)
        self._label.setObjectName("ringValue")
        self._label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._label)

    def set_theme(self, theme):
        self._fill = QColor(token_color(theme, "text"))
        self._track = QColor(token_color(theme, "text_disabled"))
        self._track.setAlpha(45)
        self.update()

    def set_value(self, value):
        self._value = value
        self._label.setText(_NO_VALUE if value is None else f"{value:.1f}%")
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(5, 5, _RING_SIZE - 10, _RING_SIZE - 10)
        track = QPen(self._track, 6)
        track.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(track)
        painter.drawArc(rect, 0, 360 * 16)
        if self._value is None:
            return
        fill = QPen(self._fill, 6)
        fill.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(fill)
        span = int(360 * 16 * max(0.0, min(100.0, self._value)) / 100.0)
        painter.drawArc(rect, 90 * 16, -span)


class _TimelineMarker(QWidget):
    def __init__(self, first=False, last=False, parent=None):
        super().__init__(parent)
        self._first = first
        self._last = last
        self._line = QColor()
        self._node = QColor()
        self.setFixedWidth(14)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)

    def set_theme(self, theme):
        self._line = QColor(token_color(theme, "text_disabled"))
        self._line.setAlpha(90)
        self._node = QColor(token_color(theme, "text_muted"))
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        x = self.width() / 2
        node_y = 18
        painter.setPen(QPen(self._line, 1))
        if not self._first:
            painter.drawLine(QPointF(x, 0), QPointF(x, node_y))
        if not self._last:
            painter.drawLine(QPointF(x, node_y), QPointF(x, self.height()))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self._node)
        painter.drawEllipse(QPointF(x, node_y), 3, 3)


class _AccuracyBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._value = 0.0
        self._fill = QColor()
        self._track = QColor()
        self.setFixedHeight(_BAR_HEIGHT)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_values(self, value, fill, track):
        self._value = max(0.0, min(100.0, float(value or 0)))
        self._fill = QColor(fill)
        self._track = QColor(track)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        rect = QRectF(self.rect())
        radius = rect.height() / 2
        painter.setBrush(self._track)
        painter.drawRoundedRect(rect, radius, radius)
        if self._value <= 0:
            return
        width = rect.width() * self._value / 100.0
        filled = QRectF(rect.left(), rect.top(), max(rect.height(), width), rect.height())
        painter.setBrush(self._fill)
        painter.drawRoundedRect(filled, radius, radius)


class _LogCard(QFrame):
    toggled = Signal()

    def __init__(self, record, index, language, theme, parent=None):
        super().__init__(parent)
        self.index = index
        self._language = language
        self._theme = theme
        self._accuracy = record.get("accuracy")
        self._selecting = False
        self.setObjectName("logCard")
        self.setProperty("selected", False)
        self.setProperty("selecting", False)
        self.setCursor(Qt.CursorShape.ArrowCursor)

        parsed = _parse_date(record.get("date", ""))
        if parsed is None:
            day = "—"
            month = str(record.get("date", ""))[:10]
            clock = ""
        else:
            day = str(parsed.day)
            month = parsed.strftime("%m/%Y")
            clock = parsed.strftime("%H:%M")

        self._day_label = QLabel(day)
        self._day_label.setObjectName("logDay")
        self._month_label = QLabel(month)
        self._month_label.setObjectName("logMonth")
        self._time_label = QLabel(clock)
        self._time_label.setObjectName("logTime")
        self._day_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._month_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._time_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        date_column = QVBoxLayout()
        date_column.setContentsMargins(0, 0, 0, 0)
        date_column.setSpacing(0)
        date_column.addWidget(self._day_label)
        date_column.addWidget(self._month_label)
        date_column.addWidget(self._time_label)
        date_column.addStretch(1)

        self._accuracy_label = QLabel()
        self._accuracy_label.setObjectName("logAccuracy")
        self._accuracy_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._rating_label = QLabel()
        self._rating_label.setObjectName("logRating")
        self._rating_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._check = QCheckBox()
        self._check.setObjectName("historyCheck")
        self._check.setAccessibleName(str(record.get("date", "")))
        self._check.setVisible(False)
        self._bar = _AccuracyBar()

        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(6)
        head.addWidget(self._accuracy_label, 1)
        head.addWidget(self._check)
        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(1)
        right.addLayout(head)
        right.addWidget(self._rating_label)
        right.addWidget(self._bar)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 8, 12, 8)
        layout.setSpacing(10)
        layout.addLayout(date_column)
        layout.addLayout(right, 1)

        self._check.toggled.connect(self._on_toggled)
        self._apply_performance()

    def _apply_performance(self):
        key = rating_key(self._accuracy)
        if key is None:
            self._bar.setVisible(False)
            self._accuracy_label.setText("")
            self._rating_label.setText("")
            return
        name = t("rating_" + key, self._language)
        track = QColor(token_color(self._theme, "text_disabled"))
        track.setAlpha(45)
        fill = QColor(token_color(self._theme, "text_muted"))
        self._bar.set_values(self._accuracy, fill, track)
        self._accuracy_label.setText(f"{self._accuracy}%")
        self._rating_label.setText(name)
        self._bar.setVisible(True)

    def set_theme(self, theme):
        self._theme = theme
        self._apply_performance()

    def is_checked(self):
        return self._check.isChecked()

    def set_checked(self, checked):
        self._check.setChecked(checked)

    def set_selecting(self, selecting):
        self._selecting = selecting
        self._check.setVisible(selecting)
        if not selecting:
            self._check.setChecked(False)
        self.setCursor(
            Qt.CursorShape.PointingHandCursor if selecting else Qt.CursorShape.ArrowCursor
        )
        self.setProperty("selecting", selecting)
        self._refresh_style()

    def _refresh_style(self):
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def _on_toggled(self, checked):
        self.setProperty("selected", checked)
        self._refresh_style()
        self.toggled.emit()

    def mousePressEvent(self, event):
        if self._selecting and event.button() == Qt.MouseButton.LeftButton:
            self._check.toggle()
            event.accept()
            return
        super().mousePressEvent(event)


class StatsPage(QWidget):
    history_delete_requested = Signal(list)
    analyze_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._theme = LIGHT
        self._language = "zh-CN"
        self._history = []
        self._history_rows = []
        self._markers = []
        self._selecting = False
        self._username = ""

        self._avatar_label = QLabel()
        self._avatar_label.setObjectName("coverAvatar")
        self._avatar_label.setFixedSize(36, 36)
        self._avatar_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._username_label = QLabel()
        self._username_label.setObjectName("coverName")
        self._username_label.setMaximumWidth(130)
        self._username_label.setMinimumWidth(0)

        self._select_button = self._cover_action()
        self._select_button.clicked.connect(self._toggle_selection)
        self._select_all_button = self._cover_action()
        self._select_all_button.clicked.connect(self._toggle_select_all)
        self._select_all_button.setVisible(False)
        self._delete_selected_button = self._cover_action()
        self._delete_selected_button.clicked.connect(self._emit_delete_selected)
        self._delete_selected_button.setVisible(False)

        self._ring = _AccuracyRing()
        self._avg_value = self._ring._label

        identity = QHBoxLayout()
        identity.setSpacing(8)
        identity.addWidget(self._avatar_label)
        identity.addWidget(self._username_label)
        identity.addStretch(1)
        name_block = QVBoxLayout()
        name_block.setContentsMargins(0, 0, 0, 0)
        name_block.addStretch(1)
        name_block.addLayout(identity)
        name_block.addStretch(1)

        actions = QVBoxLayout()
        actions.setContentsMargins(0, 0, 0, 0)
        actions.setSpacing(4)
        actions.addWidget(self._select_button)
        actions.addWidget(self._select_all_button)
        actions.addWidget(self._delete_selected_button)
        actions.addStretch(1)

        self._cover_card = QFrame()
        self._cover_card.setObjectName("coverCard")
        cover_layout = QHBoxLayout(self._cover_card)
        cover_layout.setContentsMargins(14, 10, 14, 10)
        cover_layout.setSpacing(10)
        cover_layout.addWidget(self._ring, 0, Qt.AlignmentFlag.AlignVCenter)
        cover_layout.addLayout(name_block, 1)
        cover_layout.addLayout(actions)

        self._flow_container = QWidget()
        self._flow_layout = QVBoxLayout(self._flow_container)
        self._flow_layout.setContentsMargins(0, 0, 0, 0)
        self._flow_layout.setSpacing(2)

        self._scroll = QScrollArea()
        self._scroll.setObjectName("historyScroll")
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setWidget(self._flow_container)

        self._empty_box = QWidget()
        self._empty_icon = QLabel()
        self._empty_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_title = QLabel()
        self._empty_title.setObjectName("statEmptyTitle")
        self._empty_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._analyze_button = QPushButton()
        self._analyze_button.setObjectName("primaryButton")
        self._analyze_button.clicked.connect(self.analyze_requested.emit)
        empty_layout = QVBoxLayout(self._empty_box)
        empty_layout.setContentsMargins(12, 16, 12, 16)
        empty_layout.setSpacing(10)
        empty_layout.addStretch(1)
        empty_layout.addWidget(self._empty_icon)
        empty_layout.addWidget(self._empty_title)
        empty_layout.addWidget(self._analyze_button, 0, Qt.AlignmentFlag.AlignHCenter)
        empty_layout.addStretch(1)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(10)
        layout.addWidget(self._cover_card)
        layout.addWidget(self._scroll, 1)
        layout.addWidget(self._empty_box, 1)

        self._scroll.setVisible(False)
        self._cover_card.setVisible(False)
        self._apply_icons()
        self.retranslate(self._language)

    def _cover_action(self):
        button = QPushButton()
        button.setObjectName("iconButton")
        button.setFixedSize(28, 28)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        return button

    def set_theme(self, theme):
        self._theme = theme
        self._ring.set_theme(theme)
        self._apply_icons()
        for card in self._history_rows:
            card.set_theme(theme)
        for marker in self._markers:
            marker.set_theme(theme)

    def _apply_icons(self):
        tint = token_color(self._theme, "text_muted")
        self._empty_icon.setPixmap(
            action_icon(self._theme, "analyze", size=30, color=tint).pixmap(30, 30)
        )
        apply_action_icon(self._select_all_button, self._theme, "select_all", 15)
        apply_action_icon(
            self._delete_selected_button,
            self._theme,
            "trash",
            14,
            color=danger_color(self._theme),
        )
        self._applied_select_icon = None
        self._apply_select_icon()

    def _apply_select_icon(self):
        name = "x" if self._selecting else "list"
        if name == self._applied_select_icon:
            return
        self._applied_select_icon = name
        apply_action_icon(self._select_button, self._theme, name, 15)

    def _sync_profile(self, username):
        username = username or ""
        self._username = username
        elided = self._username_label.fontMetrics().elidedText(
            username, Qt.TextElideMode.ElideRight, self._username_label.maximumWidth() - 2
        )
        self._username_label.setText(elided)
        self._avatar_label.setText(username[:1].upper() if username else "?")

    def refresh(self, profile):
        self._selecting = False
        self._clear_rows()
        if not profile:
            self._history = []
            self._sync_profile("")
            self._set_values(None)
            self._cover_card.setVisible(False)
            self._scroll.setVisible(False)
            self._empty_box.setVisible(True)
            self._sync_selection_mode()
            return

        self._sync_profile(profile.get("username", ""))
        self._set_values(get_avg_accuracy(profile))
        self._cover_card.setVisible(True)

        history = profile.get("history", [])
        self._history = list(history)
        self._build_rows(history)
        self._empty_box.setVisible(not history)
        self._scroll.setVisible(bool(history))
        self._sync_selection_mode()
        self._scroll.verticalScrollBar().setValue(0)

    def _build_rows(self, history):
        total = len(history)
        for position, record in enumerate(reversed(history)):
            history_index = total - 1 - position
            marker = _TimelineMarker(first=position == 0, last=position == total - 1)
            marker.set_theme(self._theme)
            card = _LogCard(record, history_index, self._language, self._theme)
            card.toggled.connect(self._update_delete_selected)
            row = QWidget()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 0, 0, 0)
            row_layout.setSpacing(8)
            row_layout.addWidget(marker)
            row_layout.addWidget(card, 1)
            self._history_rows.append(card)
            self._markers.append(marker)
            self._flow_layout.addWidget(row)
        self._flow_layout.addStretch(1)

    def _clear_rows(self):
        self._history_rows = []
        self._markers = []
        while self._flow_layout.count():
            item = self._flow_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()

    def _selected_history_indices(self):
        return [row.index for row in self._history_rows if row.is_checked()]

    def _toggle_selection(self):
        self._selecting = not self._selecting
        self._sync_selection_mode()

    def _sync_selection_mode(self):
        has_history = bool(self._history_rows)
        for card in self._history_rows:
            card.set_selecting(self._selecting)
        select_label = t("btn_no" if self._selecting else "stat_select", self._language)
        self._select_button.setAccessibleName(select_label)
        self._select_button.setVisible(has_history)
        self._select_all_button.setVisible(has_history and self._selecting)
        self._select_all_button.setAccessibleName(t("stat_select_all", self._language))
        self._delete_selected_button.setVisible(has_history and self._selecting)
        self._delete_selected_button.setAccessibleName(t("stat_delete_selected", self._language))
        selected = self._selected_history_indices()
        self._delete_selected_button.setEnabled(bool(selected))
        self._apply_select_icon()

    def _update_delete_selected(self):
        selected = self._selected_history_indices()
        self._delete_selected_button.setEnabled(self._selecting and bool(selected))

    def _toggle_select_all(self):
        if not self._history_rows:
            return
        target = not all(row.is_checked() for row in self._history_rows)
        for row in self._history_rows:
            row.set_checked(target)
        self._update_delete_selected()

    def _emit_delete_selected(self):
        if not self._selecting:
            return
        indices = self._selected_history_indices()
        if indices:
            self.history_delete_requested.emit(indices)

    def _set_values(self, avg):
        self._ring.set_value(avg)

    def retranslate(self, language):
        self._language = language
        self._empty_title.setText(t("stat_no_data", language))
        self._analyze_button.setText(t("stat_go_analyze", language))
        self._sync_selection_mode()
