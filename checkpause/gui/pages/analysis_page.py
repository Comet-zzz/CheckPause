from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from checkpause.config import IMAGE_RECOGNITION_ENABLED
from checkpause.core.rating import rating_key
from checkpause.core.review import MOVE_LABELS, labels_for, summary_for
from checkpause.gui.icons import action_icon, apply_action_icon
from checkpause.gui.theme import (
    LIGHT,
    danger_color,
)
from checkpause.gui.widgets.move_list import MoveListWidget
from checkpause.gui.widgets.rating_marks import MARK_SIZE, paint_rating_mark
from checkpause.i18n import t

REVIEW_SIDES = ("all", "white", "black")

_TOOL_SIZE = 40
_TALLY_ICON = MARK_SIZE


class _RatingMark(QWidget):
    def __init__(self, label, size, parent=None):
        super().__init__(parent)
        self._label = label
        self._on_dark = False
        self.setFixedSize(size, size)

    def set_on_dark(self, on_dark):
        self._on_dark = bool(on_dark)
        self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        paint_rating_mark(painter, self._label, self.rect(), self._on_dark)
        painter.end()


class _ReviewTally(QWidget):
    """The review result as one mark and a count per move label."""

    def __init__(self, columns=4, icon_size=_TALLY_ICON, parent=None):
        super().__init__(parent)
        self._theme = LIGHT
        self._icon_size = icon_size
        self._columns = max(1, columns)
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setHorizontalSpacing(10)
        self._grid.setVerticalSpacing(3)
        self._items = {}
        for label in MOVE_LABELS:
            item = QWidget(self)
            row = QHBoxLayout(item)
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(2)
            icon = _RatingMark(label, self._icon_size, item)
            count = QLabel(item)
            count.setObjectName("tallyCount")
            row.addWidget(icon)
            row.addWidget(count)
            item.setAccessibleName(label)
            item.setVisible(False)
            self._items[label] = (item, icon, count)
        self.setVisible(False)

    def set_theme(self, theme):
        self._theme = theme
        on_dark = self._theme != LIGHT
        for _, icon, _ in self._items.values():
            icon.set_on_dark(on_dark)

    def set_summary(self, summary):
        counts = (summary or {}).get("counts") or {}
        present = [label for label in MOVE_LABELS if counts.get(label)]
        for label, (item, _, count) in self._items.items():
            self._grid.removeWidget(item)
            count.setText(str(counts.get(label, 0)))
            item.setVisible(label in present)
        for index, label in enumerate(present):
            item = self._items[label][0]
            self._grid.addWidget(item, index // self._columns, index % self._columns)
        self.setVisible(bool(present))


class AnalysisPage(QWidget):
    analyze_requested = Signal()
    stop_requested = Signal()
    open_file_requested = Signal()
    paste_requested = Signal()
    image_requested = Signal()
    clear_requested = Signal()
    stats_requested = Signal()
    chat_requested = Signal()
    ply_selected = Signal(int)
    node_selected = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("analysisPage")
        self._language = "zh-CN"
        self._theme = LIGHT
        self._annotated = []
        self._review_side = "all"
        self._review_visible = True
        self._busy = False
        self._can_analyze = True
        self._accuracy = None

        self._move_list = MoveListWidget()
        self._move_list.ply_selected.connect(self.ply_selected.emit)
        self._move_list.node_selected.connect(self.node_selected.emit)

        self._btn_open = self._tool_button()
        self._btn_open.clicked.connect(self.open_file_requested.emit)
        self._btn_paste = self._tool_button()
        self._btn_paste.clicked.connect(self.paste_requested.emit)
        self._btn_image = self._tool_button()
        self._btn_image.setEnabled(IMAGE_RECOGNITION_ENABLED)
        self._btn_image.clicked.connect(self.image_requested.emit)
        self._btn_clear = self._tool_button("dangerTool")
        self._btn_clear.clicked.connect(self.clear)

        self._btn_stats = QPushButton()
        self._btn_stats.setObjectName("iconButton")
        self._btn_stats.setFixedHeight(_TOOL_SIZE)
        self._btn_stats.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._btn_stats.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_stats.clicked.connect(self.stats_requested.emit)

        self._btn_analyze = QPushButton()
        self._btn_analyze.setObjectName("primaryButton")
        self._btn_analyze.setFixedHeight(44)
        self._btn_analyze.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_analyze.clicked.connect(self._on_primary_action)

        self._toolbar = QWidget()
        self._toolbar.setObjectName("analysisToolbar")
        toolbar = self._toolbar
        toolbar_layout = QHBoxLayout(toolbar)
        toolbar_layout.setContentsMargins(0, 0, 0, 0)
        toolbar_layout.setSpacing(8)
        for button in (
            self._btn_open,
            self._btn_paste,
            self._btn_image,
            self._btn_clear,
            self._btn_stats,
        ):
            toolbar_layout.addWidget(button, 1)

        self._accuracy_label = QLabel("—")
        self._accuracy_label.setObjectName("resultAccuracy")
        self._rating_label = QLabel()
        self._rating_label.setObjectName("resultRating")

        self._review_group = QButtonGroup(self)
        self._review_group.setExclusive(True)
        self._review_buttons = {}
        self._review_filter = QWidget()
        self._review_filter.setObjectName("resultFilter")
        filter_layout = QHBoxLayout(self._review_filter)
        filter_layout.setContentsMargins(0, 0, 0, 0)
        filter_layout.setSpacing(1)
        for index, side in enumerate(REVIEW_SIDES):
            button = QPushButton()
            button.setCheckable(True)
            button.setObjectName("resultFilterButton")
            button.setFixedHeight(22)
            self._review_group.addButton(button, index)
            filter_layout.addWidget(button)
            self._review_buttons[side] = button
        self._review_buttons["all"].setChecked(True)
        self._review_group.idClicked.connect(self._on_review_side_clicked)
        self._review_filter.setVisible(False)

        self._btn_chat = QPushButton()
        self._btn_chat.setObjectName("resultChat")
        self._btn_chat.setFixedHeight(24)
        self._btn_chat.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_chat.clicked.connect(self.chat_requested.emit)
        self._btn_chat.setVisible(False)

        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(8)
        head.addWidget(self._accuracy_label)
        head.addWidget(self._rating_label)
        head.addStretch(1)
        head.addWidget(self._review_filter)
        head.addWidget(self._btn_chat)

        self._tally = _ReviewTally(columns=4)
        self._result_strip = QFrame()
        self._result_strip.setObjectName("resultStrip")
        strip_layout = QVBoxLayout(self._result_strip)
        strip_layout.setContentsMargins(10, 8, 10, 8)
        strip_layout.setSpacing(6)
        strip_layout.addLayout(head)
        strip_layout.addWidget(self._tally)
        self._result_strip.setVisible(False)

        self._progress = QProgressBar()
        self._progress.setRange(0, 100)
        self._progress.setValue(0)
        self._progress.setTextVisible(False)
        self._progress.setFixedSize(96, 4)
        self._progress.setVisible(False)

        self._status_icon = QLabel()
        self._status_icon.setFixedSize(16, 16)
        self._status_icon.setVisible(False)
        self._status_label = QLabel()
        self._status_label.setObjectName("statusText")
        self._status_label.setWordWrap(True)
        self._status_band = QFrame()
        self._status_band.setObjectName("statusBand")
        status_row = QHBoxLayout(self._status_band)
        status_row.setContentsMargins(10, 6, 10, 6)
        status_row.setSpacing(6)
        status_row.addWidget(self._status_icon)
        status_row.addWidget(self._status_label, 1)
        self._status_band.setVisible(False)

        self._moves_card = QFrame()
        self._moves_card.setObjectName("movesCard")
        moves_layout = QVBoxLayout(self._moves_card)
        moves_layout.setContentsMargins(4, 4, 4, 4)
        moves_layout.addWidget(self._move_list, 1)

        self._action_bar = QWidget()
        self._action_bar.setObjectName("analysisActionBar")
        action_layout = QHBoxLayout(self._action_bar)
        action_layout.setContentsMargins(0, 0, 0, 0)
        action_layout.setSpacing(8)
        action_layout.addWidget(self._progress)
        action_layout.addWidget(self._btn_analyze, 1)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        layout.addWidget(toolbar)
        layout.addWidget(self._status_band)
        layout.addWidget(self._result_strip)
        layout.addWidget(self._moves_card, 1)
        layout.addWidget(self._action_bar)

        self._apply_icons()
        self.retranslate(self._language)

    def _tool_button(self, name="toolButton"):
        button = QPushButton()
        button.setObjectName(name)
        button.setFixedHeight(_TOOL_SIZE)
        button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        return button

    def show_moves(self, pgn_text):
        if self._move_list.set_moves(pgn_text):
            return True
        self._move_list.clear()
        return False

    def show_game(self, game):
        if self._move_list.set_game(game):
            return True
        self._move_list.clear()
        return False

    def show_tree(self, root, current=None):
        return self._move_list.set_tree(root, current)

    def show_empty(self):
        self._move_list.clear()

    def set_current_ply(self, ply):
        self._move_list.set_current_ply(ply)

    def set_current_node(self, node):
        self._move_list.set_current_node(node)

    def clear(self):
        self.show_empty()
        self.set_review([])
        self.clear_requested.emit()

    def set_theme(self, theme):
        self._theme = theme
        self._move_list.set_theme(theme)
        self._tally.set_theme(theme)
        self._apply_icons()

    def _apply_icons(self):
        for button, name in (
            (self._btn_open, "open"),
            (self._btn_paste, "paste"),
            (self._btn_image, "image"),
        ):
            apply_action_icon(button, self._theme, name, 18)
        apply_action_icon(self._btn_clear, self._theme, "trash", 18)
        apply_action_icon(self._btn_stats, self._theme, "chart", 18)
        apply_action_icon(self._btn_chat, self._theme, "chat", 14)
        self._tally.set_theme(self._theme)
        self._apply_status_icon()
        self._sync_primary_action()

    def _apply_status_icon(self):
        if not self._status_label.property("error"):
            self._status_icon.clear()
            self._status_icon.setVisible(False)
            return
        self._status_icon.setPixmap(
            action_icon(
                self._theme,
                "x",
                size=16,
                color=danger_color(self._theme),
            ).pixmap(16, 16)
        )
        self._status_icon.setVisible(True)

    def set_progress(self, percent):
        self._progress.setValue(percent)

    def set_accuracy(self, accuracy):
        self._accuracy = accuracy
        if accuracy is None:
            self._accuracy_label.setText("—")
            self._rating_label.clear()
        else:
            self._accuracy_label.setText(f"{accuracy}%")
            key = rating_key(accuracy)
            self._rating_label.setText(t("rating_" + key, self._language) if key else "")
        self._sync_report()

    def set_review(self, annotated):
        """Show the review labels and stats, honouring the current side filter."""
        self._annotated = list(annotated or [])
        self._review_visible = bool(self._annotated)
        self._refresh_review()
        self._sync_primary_action()

    def set_review_visible(self, visible):
        """Hide the per-move labels while the board explores a variation.

        The analysed mainline is kept, so returning to it restores the labels.
        """
        visible = bool(visible)
        if visible == self._review_visible:
            return
        self._review_visible = visible
        self._refresh_review()

    def _refresh_review(self):
        self._review_filter.setVisible(bool(self._annotated))
        self._btn_chat.setVisible(bool(self._annotated))
        if self._review_visible and self._annotated:
            self.set_move_labels(labels_for(self._annotated, self._review_side))
        else:
            self._move_list.clear_labels()
        summary = summary_for(self._annotated, self._review_side) if self._annotated else None
        self._tally.set_summary(summary)
        self._sync_report()

    def _sync_report(self):
        self._result_strip.setVisible(bool(self._annotated) or self._accuracy is not None)

    def _on_review_side_clicked(self, index):
        self._review_side = REVIEW_SIDES[index]
        self._refresh_review()

    def set_move_labels(self, labels):
        self._move_list.set_labels(labels)

    def set_status(self, text, error=False):
        text = text or ""
        is_error = bool(error) and bool(text)
        self._status_label.setText(text)
        self._status_label.setProperty("error", is_error)
        self._status_label.style().unpolish(self._status_label)
        self._status_label.style().polish(self._status_label)
        self._apply_status_icon()
        self._status_band.setVisible(bool(text))

    def set_can_analyze(self, enabled):
        """Enable the primary action only when there is a game to review.

        A fresh Chess960 position has no moves yet, and the full review needs
        a move list; the live evaluation on the right keeps working either way.
        """
        enabled = bool(enabled)
        if enabled == self._can_analyze:
            return
        self._can_analyze = enabled
        self._sync_primary_action()

    def set_busy(self, busy):
        self._busy = busy
        for button in (self._btn_open, self._btn_paste, self._btn_clear):
            button.setEnabled(not busy)
        self._btn_image.setEnabled(not busy and IMAGE_RECOGNITION_ENABLED)
        self._move_list.setEnabled(not busy)
        self._sync_primary_action()
        self._progress.setVisible(busy)
        if not busy:
            self._progress.setValue(0)

    def _on_primary_action(self):
        if self._busy:
            self.stop_requested.emit()
            return
        self.analyze_requested.emit()

    def _sync_primary_action(self):
        if self._busy:
            short_key = "btn_stop"
            full_key = "btn_stop"
            object_name = "dangerButton"
            icon = action_icon(self._theme, "stop", color=danger_color(self._theme))
        elif self._annotated:
            short_key = "btn_reanalyze_short"
            full_key = "btn_reanalyze"
            object_name = "primaryButton"
            icon = action_icon(self._theme, "analyze", on_accent=True)
        else:
            short_key = "btn_analyze_short"
            full_key = "btn_analyze"
            object_name = "primaryButton"
            icon = action_icon(self._theme, "analyze", on_accent=True)
        self._btn_analyze.setText(t(short_key, self._language))
        self._btn_analyze.setAccessibleName(t(full_key, self._language))
        self._btn_analyze.setEnabled(self._busy or self._can_analyze)
        self._btn_analyze.setObjectName(object_name)
        self._btn_analyze.setIcon(icon)
        self._btn_analyze.setIconSize(QSize(15, 15))
        self._btn_analyze.style().unpolish(self._btn_analyze)
        self._btn_analyze.style().polish(self._btn_analyze)

    def retranslate(self, language):
        self._language = language
        for button, name_key in (
            (self._btn_open, "btn_open_pgn"),
            (self._btn_paste, "btn_paste_pgn"),
            (self._btn_image, "btn_image"),
        ):
            button.setText("")
            button.setAccessibleName(t(name_key, language))
        self._btn_clear.setText("")
        self._btn_clear.setAccessibleName(t("btn_clear_pgn", language))
        self._btn_stats.setAccessibleName(t("tab_stats", language))
        chat_label = t("btn_explain", language)
        self._btn_chat.setText(chat_label)
        self._btn_chat.setAccessibleName(chat_label)
        for side in REVIEW_SIDES:
            self._review_buttons[side].setText(t("review_side_" + side, language))
        if self._accuracy is not None:
            key = rating_key(self._accuracy)
            self._rating_label.setText(t("rating_" + key, language) if key else "")
        self._sync_primary_action()
        self.set_status("")
