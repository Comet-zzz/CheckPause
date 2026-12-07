from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from checkpause.data.puzzles import (
    solved_keys,
)
from checkpause.gui.icons import action_icon
from checkpause.gui.pages.puzzle.shared import (
    _collection_name,
)
from checkpause.i18n import t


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
        self._collections = []
        self.setObjectName("puzzleLibrary")

        self._btn_back = QPushButton()
        self._btn_back.setObjectName("puzzleGhostButton")
        self._btn_back.clicked.connect(self.back_requested.emit)
        self._title = QLabel()
        self._title.setObjectName("puzzleHeaderTitle")
        self._btn_import = QPushButton()
        self._btn_import.setObjectName("puzzleSecondaryButton")
        self._btn_import.clicked.connect(self.import_requested.emit)
        self._btn_delete = QPushButton()
        self._btn_delete.setObjectName("puzzleSecondaryButton")
        self._btn_delete.clicked.connect(self._emit_delete)
        header = QHBoxLayout()
        header.setSpacing(8)
        header.addWidget(self._btn_back)
        header.addWidget(self._title)
        header.addStretch(1)
        header.addWidget(self._btn_import)
        header.addWidget(self._btn_delete)

        self._info = QLabel()
        self._info.setObjectName("puzzleLibraryInfo")
        self._info.setWordWrap(True)
        self._info_meta = QLabel()
        self._info_meta.setObjectName("puzzleLibraryStatus")
        self._info_meta.setWordWrap(True)
        self._hint = QLabel()
        self._hint.setObjectName("puzzleLibraryStatus")
        self._hint.setWordWrap(True)
        self._current_label = QLabel()
        self._current_label.setObjectName("puzzleSectionLabel")
        self._status = QLabel()
        self._status.setObjectName("puzzleLibraryStatus")
        self._status.setWordWrap(True)
        self._progress = QProgressBar()
        self._progress.setObjectName("puzzleLibraryBar")
        self._progress.setTextVisible(False)
        self._progress.setFixedHeight(6)
        self._progress.setRange(0, 100)

        self._list = QListWidget()
        self._list.setObjectName("puzzleLibraryList")
        self._list.setSpacing(2)
        self._list.currentRowChanged.connect(self._on_row_changed)

        self._btn_prev = QPushButton()
        self._btn_prev.setObjectName("puzzleSecondaryButton")
        self._btn_prev.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_prev.clicked.connect(self.prev_requested.emit)
        self._jump_edit = QLineEdit()
        self._jump_edit.setFixedWidth(56)
        self._jump_edit.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._jump_edit.returnPressed.connect(self._emit_jump)
        self._jump_total = QLabel()
        self._jump_total.setObjectName("puzzleCounterLabel")
        self._btn_jump = QPushButton()
        self._btn_jump.setObjectName("puzzleSecondaryButton")
        self._btn_jump.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_jump.clicked.connect(self._emit_jump)
        self._btn_next = QPushButton()
        self._btn_next.setObjectName("puzzleSecondaryButton")
        self._btn_next.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_next.clicked.connect(self.next_requested.emit)
        nav = QHBoxLayout()
        nav.setSpacing(8)
        nav.addWidget(self._btn_prev)
        nav.addWidget(self._jump_edit)
        nav.addWidget(self._jump_total)
        nav.addWidget(self._btn_jump)
        nav.addWidget(self._btn_next)
        nav.addStretch(1)

        self._btn_start = QPushButton()
        self._btn_start.setObjectName("puzzlePrimaryButton")
        self._btn_start.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_start.clicked.connect(self._emit_start)

        left = QFrame()
        left.setObjectName("puzzleLibraryCard")
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(12, 12, 12, 12)
        left_layout.setSpacing(10)
        left_layout.addWidget(self._list, 1)
        left_layout.addLayout(nav)

        right = QFrame()
        right.setObjectName("puzzleLibraryCard")
        right.setFixedWidth(300)
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(20, 18, 20, 18)
        right_layout.setSpacing(10)
        right_layout.addWidget(self._current_label)
        right_layout.addWidget(self._info)
        right_layout.addWidget(self._info_meta)
        right_layout.addWidget(self._progress)
        right_layout.addWidget(self._status)
        right_layout.addWidget(self._hint)
        right_layout.addStretch(1)
        right_layout.addWidget(self._btn_start)

        content = QHBoxLayout()
        content.setSpacing(14)
        content.addWidget(left, 1)
        content.addWidget(right)

        self._workspace = QWidget()
        self._workspace.setMaximumWidth(1040)
        workspace_layout = QVBoxLayout(self._workspace)
        workspace_layout.setContentsMargins(0, 0, 0, 0)
        workspace_layout.setSpacing(12)
        workspace_layout.addLayout(header)
        workspace_layout.addLayout(content, 1)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(32, 24, 32, 28)
        layout.addStretch(1)
        layout.addWidget(self._workspace)
        layout.addStretch(1)
        self.retranslate(self._language)
        self.set_current(None, 0)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        width = max(0, min(1040, self.width() - 64))
        if self._workspace.width() != width:
            self._workspace.setFixedWidth(width)

    def set_collections(self, collections, current_id=None):
        self._collections = list(collections)
        self._list.blockSignals(True)
        self._list.clear()
        for collection in collections:
            name = _collection_name(collection, self._language)
            meta = t(
                "puzzle_collection_progress",
                self._language,
                solved=len(solved_keys(collection)),
                total=collection.count,
            )
            item = QListWidgetItem(f"{name}\n{meta}")
            item.setData(Qt.ItemDataRole.UserRole, collection.id)
            item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            item.setSizeHint(QSize(0, 54))
            self._list.addItem(item)
        self._list.blockSignals(False)
        if current_id is not None:
            for row in range(self._list.count()):
                item = self._list.item(row)
                if item.data(Qt.ItemDataRole.UserRole) == current_id:
                    self._list.setCurrentRow(row)
                    return

    def set_current(self, collection, index):
        has_collection = collection is not None
        self._btn_delete.setEnabled(has_collection)
        self._btn_start.setEnabled(has_collection and collection.count > 0)
        self._btn_prev.setEnabled(has_collection)
        self._btn_next.setEnabled(has_collection)
        self._btn_jump.setEnabled(has_collection)
        self._jump_edit.setEnabled(has_collection)
        self._progress.setVisible(has_collection)
        if not has_collection:
            self._info.setText(t("puzzle_library_select", self._language))
            self._info_meta.clear()
            self._current_label.setVisible(False)
            self._progress.setValue(0)
            self._jump_edit.clear()
            self._jump_total.clear()
            return
        solved = len(solved_keys(collection))
        total = collection.count or 0
        self._current_label.setVisible(True)
        self._progress.setValue(min(100, round(solved / total * 100)) if total else 0)
        self._info.setText(_collection_name(collection, self._language))
        self._info_meta.setText(
            t(
                "puzzle_collection_progress",
                self._language,
                solved=solved,
                total=total,
            )
        )
        self._jump_edit.setText(str(index + 1) if collection.count else "")
        self._jump_total.setText(f"/{collection.count}")
        self._btn_prev.setEnabled(index > 0)
        self._btn_next.setEnabled(collection.count > 0 and index + 1 < collection.count)

    def set_status(self, text):
        self._status.setText(text)
        self._status.setVisible(bool(text))

    def set_import_enabled(self, enabled):
        self._btn_import.setEnabled(enabled)

    def select_row(self, collection_id):
        for row in range(self._list.count()):
            item = self._list.item(row)
            if item.data(Qt.ItemDataRole.UserRole) == collection_id:
                self._list.blockSignals(True)
                self._list.setCurrentRow(row)
                self._list.blockSignals(False)
                return

    def _current_id(self):
        item = self._list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else ""

    def _on_row_changed(self, row):
        item = self._list.item(row) if row >= 0 else None
        if item is not None:
            self.selection_changed.emit(item.data(Qt.ItemDataRole.UserRole))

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
        for button, name in (
            (self._btn_back, "nav_prev"),
            (self._btn_import, "import"),
            (self._btn_delete, "trash"),
            (self._btn_prev, "nav_prev"),
            (self._btn_next, "nav_next"),
        ):
            button.setIcon(action_icon(theme, name))
            button.setIconSize(QSize(18, 18))

    def retranslate(self, language):
        self._language = language
        self._btn_back.setText(t("puzzle_train_back", language))
        self._title.setText(t("puzzle_library_title", language))
        self._btn_import.setText(t("puzzle_import", language))
        self._btn_delete.setText(t("puzzle_delete", language))
        self._btn_prev.setText(t("puzzle_prev", language))
        self._btn_next.setText(t("puzzle_next", language))
        self._btn_jump.setText(t("puzzle_jump", language))
        self._btn_start.setText(t("puzzle_library_start", language))
        self._current_label.setText(t("puzzle_library_current", language))
        self._hint.setText(t("puzzle_library_hint", language))
        self._jump_edit.setAccessibleName(t("puzzle_jump_tip", language))
