from PySide6.QtCore import QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPalette
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHeaderView,
    QStyle,
    QStyledItemDelegate,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from checkpause.core.chess_board import Board as RulesBoard
from checkpause.core.pgn import parse_single_game
from checkpause.core.pieces import BLACK, WHITE
from checkpause.gui.theme import (
    LIGHT,
    MOVE_ROW_COLORS,
    accent_color,
    muted_color,
)
from checkpause.gui.widgets.rating_marks import MARK_SIZE, paint_rating_mark

_MARK_PIXELS = MARK_SIZE
_MARK_SLOT = 24
_MARK_RIGHT = 3
_NUMBER_MARGIN = 6
_MOVE_MARGIN = 12
_ROW_HEIGHT = 34
_INDENT_PIXELS = 14

NODE_ROLE = int(Qt.ItemDataRole.UserRole) + 1
INDENT_ROLE = int(Qt.ItemDataRole.UserRole) + 2


class _MoveDelegate(QStyledItemDelegate):
    """Paints one cell of the move list.

    The move numbers are de-emphasised, the current row gets a soft wash and a
    left accent bar, the cell under the cursor a lighter wash, and the review
    mark is drawn just after the move text so it reads as belonging to it.
    """

    def __init__(self, owner):
        super().__init__(owner)
        self._owner = owner

    def sizeHint(self, option, index):
        return QSize(option.rect.width(), _ROW_HEIGHT)

    def paint(self, painter, option, index):
        owner = self._owner
        rect = option.rect
        column = index.column()
        text = index.data(Qt.ItemDataRole.DisplayRole) or ""
        mark = index.data(Qt.ItemDataRole.UserRole) if column != 0 else None
        current = owner.is_current_cell(index.row(), column)
        current_row = owner.is_current_row(index.row())

        font = QFont(option.font)
        if current:
            font.setBold(True)
        metrics = QFontMetrics(font)
        light_theme = owner._theme == LIGHT

        painter.save()
        if current_row:
            painter.fillRect(
                rect,
                QColor("#12151a") if light_theme else QColor("#f0f2f4"),
            )
        elif option.state & QStyle.StateFlag.State_MouseOver:
            painter.fillRect(rect, owner.row_color("hover"))

        painter.setFont(font)
        if column == 0:
            if current_row:
                painter.setPen(
                    QColor(255, 255, 255, 155) if light_theme else QColor(18, 21, 26, 155)
                )
            else:
                painter.setPen(owner.number_color())
            text_rect = rect.adjusted(_NUMBER_MARGIN, 0, -6, 0)
            align = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        else:
            if current_row:
                painter.setPen(QColor("#ffffff") if light_theme else QColor("#12151a"))
            else:
                painter.setPen(option.palette.color(QPalette.ColorRole.Text))
            indent = index.data(INDENT_ROLE) or 0
            text_rect = rect.adjusted(_MOVE_MARGIN + indent * _INDENT_PIXELS, 0, -_MARK_SLOT, 0)
            align = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        if column != 0 and metrics.horizontalAdvance(text) > text_rect.width():
            text = metrics.elidedText(text, Qt.TextElideMode.ElideRight, text_rect.width())
        painter.drawText(text_rect, align, text)

        if mark:
            mark_rect = QRect(
                rect.x() + rect.width() - _MARK_RIGHT - _MARK_PIXELS,
                rect.y() + (rect.height() - _MARK_PIXELS) // 2,
                _MARK_PIXELS,
                _MARK_PIXELS,
            )
            dark_surface = light_theme == bool(current_row)
            paint_rating_mark(painter, mark, mark_rect, dark_surface)
        painter.restore()


class MoveListWidget(QWidget):
    ply_selected = Signal(int)
    node_selected = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._theme = LIGHT
        self._ply_count = 0
        self._current = 0
        self._offset = 0
        self._first_number = 1
        self._sans = []
        self._labels = []
        self._tree_mode = False
        self._tree_root = None
        self._current_node = None
        self._node_cells = {}
        self._mainline_nodes = []

        self._table = QTableWidget(0, 3)
        self._table.setObjectName("moveTable")
        self._table.setHorizontalHeaderLabels(["#", "W", "B"])
        self._table.horizontalHeader().setVisible(False)
        self._table.verticalHeader().setVisible(False)
        self._table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        self._table.verticalHeader().setDefaultSectionSize(_ROW_HEIGHT)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self._table.setShowGrid(False)
        self._table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._table.setMouseTracking(True)
        self._table.viewport().setMouseTracking(True)
        self._table.viewport().setCursor(Qt.CursorShape.PointingHandCursor)
        self._table.setItemDelegate(_MoveDelegate(self))
        header = self._table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self._table.cellClicked.connect(self._on_click)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._table)

    def set_moves(self, pgn_text):
        game = parse_single_game(pgn_text)
        if game is None:
            return False
        return self.set_game(game)

    def set_game(self, game):
        self._tree_mode = False
        self._tree_root = None
        self._current_node = None
        self._node_cells = {}
        self._mainline_nodes = []
        start_board = game.board()
        start = RulesBoard(start_board.fen(), chess960=bool(start_board.chess960))
        board = start.copy()
        sans = []
        for move in game.mainline_moves():
            sans.append(board.san(move))
            board.push(move)
        if not sans:
            return False

        self._offset = 0 if start.turn == WHITE else 1
        self._first_number = start.fullmove_number
        self._ply_count = len(sans)
        self._sans = sans
        self._labels = []
        rows = (self._ply_count + 1 + self._offset) // 2
        self._table.clearContents()
        self._table.setRowCount(rows)
        for ply, san in enumerate(sans, start=1):
            index = ply - 1 + self._offset
            row = index // 2
            col = 1 if index % 2 == 0 else 2
            if col == 1 or row == 0:
                number = QTableWidgetItem(f"{self._first_number + row}.")
                self._table.setItem(row, 0, number)
            item = QTableWidgetItem(san)
            self._table.setItem(row, col, item)

        self._current = 0
        self._apply_highlight()
        return True

    def set_tree(self, root, current=None):
        """Render a move tree with its variations indented under the mainline."""
        self._tree_mode = True
        self._tree_root = root
        self._current_node = current if current is not None else root
        self._node_cells = {}
        self._mainline_nodes = []
        self._table.clearContents()
        self._table.setRowCount(0)
        if root is None:
            self._ply_count = 0
            return False

        start = root.board()
        self._offset = 0 if start.turn == WHITE else 1
        self._first_number = start.fullmove_number
        node = root
        while node.variations:
            node = node.variations[0]
            self._mainline_nodes.append(node)

        rows = []
        self._emit_line(self._mainline_nodes, 0, True, rows)
        for alternative in root.variations[1:]:
            self._emit_line(self._chain_from(alternative), 1, False, rows)

        self._fill_rows(rows)
        self._ply_count = len(self._mainline_nodes)
        self._sans = [node.san() for node in self._mainline_nodes]
        self.set_labels(self._labels)
        self._apply_highlight()
        self.set_current_node(self._current_node)
        return True

    def set_current_node(self, node):
        self._current_node = node
        self._table.viewport().update()
        item = self._node_cells.get(node)
        if item is not None:
            self._table.scrollToItem(item, QAbstractItemView.ScrollHint.EnsureVisible)

    def _emit_line(self, nodes, depth, mainline, rows):
        if not nodes:
            return
        line_rows, placements = self._build_rows(nodes, depth, mainline)
        for local_index, row in enumerate(line_rows):
            rows.append(row)
            for node, row_index in placements:
                if row_index != local_index:
                    continue
                for alternative in node.variations[1:]:
                    self._emit_line(self._chain_from(alternative), depth + 1, False, rows)

    def _build_rows(self, nodes, depth, mainline):
        rows = []
        placements = []
        if mainline:
            position = self._offset
            for node in nodes:
                column = 1 if position % 2 == 0 else 2
                number = f"{self._first_number + position // 2}."
                if column == 1 or not rows:
                    rows.append({"number": number, "cells": {}, "indent": 0})
                rows[-1]["cells"][column] = (node, node.san())
                placements.append((node, len(rows) - 1))
                position += 1
        else:
            for start in range(0, len(nodes), 2):
                row = {"number": "", "cells": {}, "indent": depth}
                rows.append(row)
                for offset in (0, 1):
                    index = start + offset
                    if index >= len(nodes):
                        break
                    node = nodes[index]
                    text = self._variation_text(node, index == 0, index == len(nodes) - 1)
                    row["cells"][1 + offset] = (node, text)
                    placements.append((node, len(rows) - 1))
        return rows, placements

    def _fill_rows(self, rows):
        self._table.setRowCount(len(rows))
        for row_index, row in enumerate(rows):
            if row["number"]:
                item = QTableWidgetItem(row["number"])
                if row["indent"]:
                    item.setData(INDENT_ROLE, row["indent"])
                self._table.setItem(row_index, 0, item)
            for column, (node, text) in row["cells"].items():
                item = QTableWidgetItem(text)
                item.setData(NODE_ROLE, node)
                if row["indent"]:
                    item.setData(INDENT_ROLE, row["indent"])
                self._table.setItem(row_index, column, item)
                self._node_cells[node] = item

    def _variation_text(self, node, first, last):
        parent_board = node.parent.board()
        number = f"{parent_board.fullmove_number}."
        if parent_board.turn == BLACK:
            number = f"{parent_board.fullmove_number}..."
        text = node.san()
        if first or parent_board.turn == WHITE:
            text = f"{number} {text}"
        if first:
            text = f"({text}"
        if last:
            text = f"{text})"
        return text

    def _chain_from(self, node):
        chain = [node]
        while chain[-1].variations:
            chain.append(chain[-1].variations[0])
        return chain

    def clear(self):
        self._table.clearContents()
        self._table.setRowCount(0)
        self._ply_count = 0
        self._current = 0
        self._offset = 0
        self._first_number = 1
        self._sans = []
        self._labels = []
        self._tree_mode = False
        self._tree_root = None
        self._current_node = None
        self._node_cells = {}
        self._mainline_nodes = []

    def set_labels(self, labels):
        """Attach a review label to each move; the delegate draws its mark."""
        self._labels = list(labels or [])
        if self._tree_mode:
            for item in self._node_cells.values():
                item.setData(Qt.ItemDataRole.UserRole, None)
                item.setToolTip("")
            for ply, node in enumerate(self._mainline_nodes, start=1):
                label = self._labels[ply - 1] if ply - 1 < len(self._labels) else None
                item = self._node_cells.get(node)
                if item is None:
                    continue
                item.setData(Qt.ItemDataRole.UserRole, label)
                item.setToolTip(label or "")
            self._table.viewport().update()
            return
        for ply, san in enumerate(self._sans, start=1):
            item = self._item_for_ply(ply)
            if item is None:
                continue
            label = self._labels[ply - 1] if ply - 1 < len(self._labels) else None
            item.setText(san)
            item.setData(Qt.ItemDataRole.UserRole, label)
            item.setToolTip(label or "")
        self._table.viewport().update()

    def clear_labels(self):
        self._labels = []
        if self._tree_mode:
            for item in self._node_cells.values():
                item.setData(Qt.ItemDataRole.UserRole, None)
                item.setToolTip("")
        else:
            for ply in range(1, len(self._sans) + 1):
                item = self._item_for_ply(ply)
                if item is None:
                    continue
                item.setData(Qt.ItemDataRole.UserRole, None)
                item.setToolTip("")
        self._table.viewport().update()

    def row_color(self, kind):
        values = MOVE_ROW_COLORS.get(self._theme, MOVE_ROW_COLORS[LIGHT])[kind]
        return QColor(*values)

    def number_color(self):
        return QColor(muted_color(self._theme))

    def current_accent_color(self):
        return QColor(accent_color(self._theme))

    def is_current_cell(self, row, column):
        if self._tree_mode:
            item = self._table.item(row, column)
            if item is None:
                return False
            return item.data(NODE_ROLE) is self._current_node
        if column == 0:
            return False
        return self._ply_for_cell(row, column) == self._current

    def is_current_row(self, row):
        if self._tree_mode:
            return any(self.is_current_cell(row, column) for column in (1, 2))
        if self._current <= 0:
            return False
        return any(self._ply_for_cell(row, column) == self._current for column in (1, 2))

    def set_current_ply(self, ply):
        if self._tree_mode:
            if 1 <= ply <= len(self._mainline_nodes):
                self.set_current_node(self._mainline_nodes[ply - 1])
            return
        self._current = ply
        self._apply_highlight()
        item = self._item_for_ply(ply)
        if item is not None:
            self._table.scrollToItem(item, QAbstractItemView.ScrollHint.EnsureVisible)

    def set_theme(self, theme):
        self._theme = theme
        self._apply_highlight()

    def _item_for_ply(self, ply):
        if ply <= 0 or ply > self._ply_count:
            return None
        index = ply - 1 + self._offset
        row = index // 2
        col = 1 if index % 2 == 0 else 2
        return self._table.item(row, col)

    def _ply_for_cell(self, row, column):
        if column == 0:
            index = row * 2
        else:
            index = row * 2 + (0 if column == 1 else 1)
        ply = index + 1 - self._offset
        return ply if 1 <= ply <= self._ply_count else None

    def _apply_highlight(self):
        self._table.viewport().update()

    def _on_click(self, row, col):
        if self._tree_mode:
            item = self._table.item(row, col)
            node = item.data(NODE_ROLE) if item is not None else None
            if node is not None:
                self.node_selected.emit(node)
            return
        ply = self._ply_for_cell(row, col)
        if ply is not None:
            self.ply_selected.emit(ply)
