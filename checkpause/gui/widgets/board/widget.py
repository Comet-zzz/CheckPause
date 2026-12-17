import contextlib
import os
import time

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSpacerItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from checkpause.assets import (
    BOARD_THEMES,
    DEFAULT_BOARD_THEME,
    DEFAULT_PIECE_SET,
    PIECE_SETS,
)
from checkpause.config import EVAL_DEPTH_OPTIONS
from checkpause.core.chess_board import Board as RulesBoard
from checkpause.core.chess_board import EditBoard
from checkpause.core.engine import format_eval
from checkpause.core.pgn import Game, parse_pgn_game, pgn_game_text, scan_pgn_games
from checkpause.core.pieces import (
    BB_A1,
    BB_A8,
    BB_EMPTY,
    BB_H1,
    BB_H8,
    BISHOP,
    BLACK,
    KING,
    KNIGHT,
    PAWN,
    QUEEN,
    ROOK,
    STARTING_FEN,
    WHITE,
    Move,
    Piece,
    parse_square,
    square,
    square_file,
    square_name,
    square_rank,
)
from checkpause.gui.icons import nav_icon
from checkpause.gui.sound import SoundPlayer, move_sound_kind
from checkpause.gui.theme import DARK
from checkpause.gui.widgets.analysis_controls import ToggleCheckBox
from checkpause.gui.widgets.board.canvas import _BoardCanvas
from checkpause.gui.widgets.board.constants import ANIMATION_MS, FRAME_MS
from checkpause.gui.widgets.board.promo import _PromotionPopup
from checkpause.i18n import t
from checkpause.resources import resource_path


class BoardWidget(QWidget):
    index_changed = Signal(int)
    move_requested = Signal(int, int)
    line_changed = Signal(bool)
    position_applied = Signal(str)
    position_changed = Signal(str)
    hint_toggled = Signal(bool)
    eval_depth_changed = Signal(int)
    eval_ratio_changed = Signal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._language = "zh-CN"
        self._theme = "light"
        self._piece_set = DEFAULT_PIECE_SET
        self._board_theme = DEFAULT_BOARD_THEME
        self._moves = []
        self._best_moves = {}
        self._board = RulesBoard()
        self._last_move = None
        self._index = 0
        self._flipped = False
        self._piece_cache = {}
        self._interactive = False
        self._free_line = False
        self._paused = False
        self._human_color = WHITE
        self._selected = None
        self._targets = set()
        self._animation = None
        self._drag_return = None
        self._start_fen = None
        self._chess960 = False
        self._editable = False
        self._edit_available = False
        self._edit_tool = None
        self._edit_backup = None
        self._nav_visible = True
        self._external_nav = False
        self._flush_frame = False
        self._frame_color = None
        self._frame_margin = None
        self._sound = SoundPlayer()
        self._hint_enabled = False
        self._eval_depth = 0
        self._eval_available = False
        self._live_eval = None
        self._last_position_fen = None
        self._lesson_marks = set()
        self._lesson_arrows = []
        self._lesson_mode = False
        self._shown = False
        self._tree_enabled = False
        self._tree_root = None
        self._node = None

        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(FRAME_MS)
        self._anim_timer.timeout.connect(self._on_animation_tick)

        self._canvas = _BoardCanvas(self)
        self._canvas.setMinimumSize(320, 320)
        self._canvas.eval_ratio_changed.connect(self.eval_ratio_changed.emit)

        # The evaluation controls and the evaluation bar live in the side panel.
        self._eval_controls = self._build_eval_controls()

        self._btn_first = QPushButton()
        self._btn_prev = QPushButton()
        self._btn_next = QPushButton()
        self._btn_last = QPushButton()
        self._btn_undo = QPushButton()
        self._btn_flip = QPushButton()
        for button in (
            self._btn_first,
            self._btn_prev,
            self._btn_next,
            self._btn_last,
            self._btn_undo,
        ):
            button.setEnabled(False)
            button.setMinimumWidth(44)
        self._btn_first.clicked.connect(self.first)
        self._btn_prev.clicked.connect(self.prev)
        self._btn_next.clicked.connect(self.next)
        self._btn_last.clicked.connect(self.last)
        self._btn_undo.clicked.connect(self.undo)
        self._btn_undo.setVisible(False)
        self._btn_flip.clicked.connect(self.flip)
        self._btn_flip.setEnabled(False)
        self._btn_edit = QPushButton()
        self._btn_edit.setCheckable(True)
        self._btn_edit.setProperty("emphasized", True)
        self._btn_edit.setMinimumWidth(44)
        self._btn_edit.clicked.connect(self._on_edit_clicked)
        self._btn_edit.setVisible(False)
        for button in (
            self._btn_first,
            self._btn_prev,
            self._btn_next,
            self._btn_last,
            self._btn_undo,
            self._btn_edit,
            self._btn_flip,
        ):
            button.setObjectName("boardNavButton")
        self._apply_nav_icons()

        self._nav = QWidget()
        nav_layout = QHBoxLayout(self._nav)
        nav_layout.setContentsMargins(0, 0, 0, 0)
        nav_layout.addWidget(self._btn_first)
        nav_layout.addWidget(self._btn_prev)
        nav_layout.addWidget(self._btn_next)
        nav_layout.addWidget(self._btn_last)
        nav_layout.addWidget(self._btn_undo)

        nav_row = QHBoxLayout()
        self._nav_row = nav_row
        nav_row.addWidget(self._nav, 1)
        left_spacer = QSpacerItem(0, 0, QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Minimum)
        right_spacer = QSpacerItem(0, 0, QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Minimum)
        self._nav_spacers = (left_spacer, right_spacer)
        nav_row.addItem(left_spacer)
        nav_row.addWidget(self._btn_edit)
        nav_row.addWidget(self._btn_flip)
        nav_row.addItem(right_spacer)

        self._nav_host = QWidget(self)
        self._nav_host.setObjectName("boardNavHost")
        self._nav_host.setLayout(nav_row)

        self._edit_bar = self._build_edit_bar()
        self._edit_bar.setVisible(False)

        layout = QVBoxLayout(self)
        layout.addStretch(1)
        layout.addWidget(self._canvas)
        layout.addWidget(self._nav_host)
        layout.addWidget(self._edit_bar)
        layout.addStretch(1)

        self.retranslate(self._language)

    def _build_eval_controls(self):
        controls = QWidget(self)
        controls.setObjectName("evalControls")
        row = QHBoxLayout(controls)
        row.setContentsMargins(10, 3, 8, 3)
        row.setSpacing(8)

        self._eval_check = ToggleCheckBox()
        self._eval_check.toggled.connect(self._on_hint_check)
        self._eval_value_label = QLabel()
        self._eval_value_label.setObjectName("evalValue")
        self._eval_value_label.setVisible(False)
        self._eval_depth_label = QLabel()
        self._eval_depth_label.setObjectName("depthLabel")
        self._eval_depth_combo = QComboBox()
        self._eval_depth_combo.setObjectName("depthCombo")
        for depth in EVAL_DEPTH_OPTIONS:
            self._eval_depth_combo.addItem(str(depth), depth)
        self._eval_depth_combo.currentIndexChanged.connect(self._on_eval_depth_index)

        row.addWidget(self._eval_value_label)
        row.addStretch(1)
        row.addWidget(self._eval_check, 0, Qt.AlignmentFlag.AlignVCenter)
        controls.setVisible(False)
        return controls

    def _build_edit_bar(self):
        bar = QWidget()
        bar.setObjectName("boardEditBar")
        layout = QVBoxLayout(bar)
        layout.setContentsMargins(0, 6, 0, 0)
        layout.setSpacing(4)

        self._palette_group = QButtonGroup(self)
        self._palette_group.setExclusive(True)
        self._palette_buttons = {}
        pieces_row = QHBoxLayout()
        pieces_row.setSpacing(2)
        for color in (WHITE, BLACK):
            if color == BLACK:
                pieces_row.addSpacing(10)
            for piece_type in (
                KING,
                QUEEN,
                ROOK,
                BISHOP,
                KNIGHT,
                PAWN,
            ):
                button = QToolButton()
                button.setCheckable(True)
                button.setFixedSize(28, 28)
                button.setIconSize(QSize(22, 22))
                button.clicked.connect(
                    lambda _checked=False, piece_type=piece_type, color=color: (
                        self._on_palette(Piece(piece_type, color))
                    )
                )
                self._palette_group.addButton(button)
                self._palette_buttons[(color, piece_type)] = button
                pieces_row.addWidget(button)
        self._erase_button = QToolButton()
        self._erase_button.setCheckable(True)
        self._erase_button.setFixedSize(28, 28)
        self._erase_button.setIconSize(QSize(18, 18))
        self._erase_button.clicked.connect(lambda _checked=False: self._on_palette("erase"))
        self._palette_group.addButton(self._erase_button)
        pieces_row.addSpacing(10)
        pieces_row.addWidget(self._erase_button)
        pieces_row.addStretch(1)
        layout.addLayout(pieces_row)

        self._edit_turn = QComboBox()
        self._edit_turn.currentIndexChanged.connect(self._on_edit_turn)
        self._castling_boxes = []
        castling_row = QHBoxLayout()
        castling_row.setSpacing(4)
        for label, right in (
            ("K", BB_H1),
            ("Q", BB_A1),
            ("k", BB_H8),
            ("q", BB_A8),
        ):
            box = QCheckBox(label)
            box.toggled.connect(self._on_edit_castling)
            self._castling_boxes.append((box, right))
            castling_row.addWidget(box)
        self._ep_combo = QComboBox()
        self._ep_combo.setMinimumWidth(72)
        self._ep_combo.currentIndexChanged.connect(self._on_edit_ep)

        self._edit_turn_label = QLabel()
        self._castling_label = QLabel()
        self._ep_label = QLabel()
        position_row = QHBoxLayout()
        position_row.setSpacing(4)
        position_row.addWidget(self._edit_turn_label)
        position_row.addWidget(self._edit_turn)
        position_row.addSpacing(10)
        position_row.addWidget(self._castling_label)
        position_row.addLayout(castling_row)
        position_row.addSpacing(10)
        position_row.addWidget(self._ep_label)
        position_row.addWidget(self._ep_combo)
        position_row.addStretch(1)
        layout.addLayout(position_row)

        self._btn_edit_start = QPushButton()
        self._btn_edit_start.clicked.connect(self._edit_start)
        self._btn_edit_empty = QPushButton()
        self._btn_edit_empty.clicked.connect(self._edit_empty)
        self._btn_edit_copy = QPushButton()
        self._btn_edit_copy.clicked.connect(self._edit_copy_fen)
        self._btn_edit_apply = QPushButton()
        self._btn_edit_apply.clicked.connect(self.apply_edit)
        self._btn_edit_cancel = QPushButton()
        self._btn_edit_cancel.clicked.connect(self.cancel_edit)
        buttons_row = QHBoxLayout()
        buttons_row.setSpacing(4)
        buttons_row.addWidget(self._btn_edit_start)
        buttons_row.addWidget(self._btn_edit_empty)
        buttons_row.addWidget(self._btn_edit_copy)
        buttons_row.addStretch(1)
        buttons_row.addWidget(self._btn_edit_apply)
        buttons_row.addWidget(self._btn_edit_cancel)
        layout.addLayout(buttons_row)

        self._edit_hint = QLabel()
        self._edit_hint.setWordWrap(True)
        self._edit_note = QLabel()
        note_row = QHBoxLayout()
        note_row.setSpacing(8)
        note_row.addWidget(self._edit_hint, 1)
        note_row.addWidget(self._edit_note)
        layout.addLayout(note_row)
        self._ep_combo.setEnabled(False)
        self._refresh_palette_icons()
        return bar

    def _retranslate_edit_bar(self, language):
        for (color, piece_type), button in self._palette_buttons.items():
            name = {
                KING: "piece_king",
                QUEEN: "piece_queen",
                ROOK: "piece_rook",
                BISHOP: "piece_bishop",
                KNIGHT: "piece_knight",
                PAWN: "piece_pawn",
            }[piece_type]
            color_key = "play_side_white" if color == WHITE else "play_side_black"
            button.setAccessibleName(t(color_key, language) + " " + t(name, language))
        self._erase_button.setAccessibleName(t("edit_erase", language))
        self._edit_turn_label.setText(t("edit_turn_label", language))
        self._castling_label.setText(t("edit_castling_label", language))
        self._ep_label.setText(t("edit_ep_label", language))
        self._btn_edit_start.setText(t("btn_edit_start", language))
        self._btn_edit_empty.setText(t("btn_edit_empty", language))
        self._btn_edit_copy.setText(t("btn_edit_copy_fen", language))
        self._btn_edit_apply.setText(t("btn_edit_apply", language))
        self._btn_edit_cancel.setText(t("btn_edit_cancel", language))
        self._edit_hint.setText(t("edit_hint", language))
        self._edit_turn.blockSignals(True)
        current = self._edit_turn.currentData()
        self._edit_turn.clear()
        self._edit_turn.addItem(t("edit_side_white", language), WHITE)
        self._edit_turn.addItem(t("edit_side_black", language), BLACK)
        index = self._edit_turn.findData(current)
        self._edit_turn.setCurrentIndex(max(0, index))
        self._edit_turn.blockSignals(False)
        self._refresh_ep_options()

    def _refresh_palette_icons(self):
        for (color, piece_type), button in self._palette_buttons.items():
            pixmap = self._piece_pixmap(Piece(piece_type, color), 22)
            button.setIcon(QIcon(pixmap) if pixmap is not None else QIcon())
        self._erase_button.setIcon(QIcon(self._erase_pixmap()))

    def _erase_pixmap(self):
        pixmap = QPixmap(22, 22)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pen = QPen(QColor("#33363b"))
        pen.setWidthF(2.4)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawLine(QPointF(6.0, 6.0), QPointF(16.0, 16.0))
        painter.drawLine(QPointF(16.0, 6.0), QPointF(6.0, 16.0))
        painter.end()
        return pixmap

    def load_pgn(self, pgn_text):
        games = scan_pgn_games(pgn_text)
        if len(games) > 1:
            return False, t("pgn_multiple_games", self._language)
        if not games:
            return False, t("pgn_invalid", self._language)
        game = parse_pgn_game(pgn_game_text(pgn_text, games[0]))
        if game is None:
            return False, t("pgn_invalid", self._language)
        return self.load_game(game)

    def load_game(self, game):
        self._end_edit()
        try:
            start_board = game.board()
        except ValueError:
            return False, t("pgn_invalid", self._language)
        moves = list(game.mainline_moves())
        if not moves:
            return False, t("pgn_no_moves", self._language)
        self._chess960 = bool(start_board.chess960)
        if game.headers.get("SetUp") == "1" and game.headers.get("FEN"):
            self._start_fen = game.headers["FEN"]
        else:
            self._start_fen = None
        self._moves = moves
        self._best_moves = {}
        self._live_eval = None
        self._last_position_fen = None
        self._index = 0
        if self._tree_enabled:
            # Keep the parsed game's variations, but detach from the caller's
            # object so exploring on the board never mutates the loaded game.
            self._tree_root = self._clone_game(game)
            self._node = self._tree_root
            self._moves = []
        self.render()
        return True, None

    def set_start_fen(self, fen):
        self._end_edit()
        self.clear_lesson_marks()
        self._start_fen = fen or None
        self._moves = []
        self._best_moves = {}
        self._live_eval = None
        self._last_position_fen = None
        self._index = 0
        self._reset_tree()
        self.render()

    def set_chess960(self, enabled):
        """Replay future positions as Chess960, where castling is king-to-rook.

        The flag only affects the next ``render``; callers set it before the
        starting position so the board is rebuilt once with the right rules.
        """
        self._chess960 = bool(enabled)

    @property
    def chess960(self):
        return self._chess960

    def set_navigation_visible(self, visible):
        visible = bool(visible)
        self._nav_visible = visible
        if not visible and self._editable:
            self.cancel_edit()
        self._btn_edit.setVisible(visible and self._edit_available)
        self._nav.setVisible(visible)
        self._btn_flip.setMinimumWidth(44 if visible else 180)
        policy = QSizePolicy.Policy.Fixed if visible else QSizePolicy.Policy.Expanding
        for spacer in self._nav_spacers:
            spacer.changeSize(0, 0, policy, QSizePolicy.Policy.Minimum)
        self._sync_canvas_height()

    def set_undo_visible(self, visible):
        self._btn_undo.setVisible(visible)

    def detach_navigation(self):
        """Move the navigation buttons out so a side panel can host them.

        The buttons keep their signals and state updates inside the board;
        the caller only places them in its own layout.
        """
        self._external_nav = True
        nav_layout = self._nav.layout()
        for button in (
            self._btn_first,
            self._btn_prev,
            self._btn_next,
            self._btn_last,
            self._btn_undo,
        ):
            if nav_layout is not None:
                nav_layout.removeWidget(button)
        for button in (self._btn_edit, self._btn_flip):
            if self._nav_row is not None:
                self._nav_row.removeWidget(button)
        self._nav_host.setVisible(False)
        self._nav_host.setMaximumHeight(0)
        for button in (
            self._btn_first,
            self._btn_prev,
            self._btn_next,
            self._btn_last,
            self._btn_undo,
            self._btn_edit,
            self._btn_flip,
        ):
            button.setMinimumWidth(0)
            button.setFixedHeight(40)
            button.setIconSize(QSize(18, 18))
        self._sync_canvas_height()
        return {
            "first": self._btn_first,
            "prev": self._btn_prev,
            "next": self._btn_next,
            "last": self._btn_last,
            "undo": self._btn_undo,
            "edit": self._btn_edit,
            "flip": self._btn_flip,
        }

    def set_flush_frame(self, color=None, margin=12):
        """Draw the board edge to edge with a solid frame."""
        layout = self.layout()
        if layout is not None:
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(0)
        self._flush_frame = True
        self._frame_color = color
        self._frame_margin = margin
        self._canvas.update()
        self._sync_canvas_height()

    def set_frame_color(self, color=None):
        self._frame_color = color or None
        self._canvas.update()

    def chrome_height(self):
        """Height of the board widget outside its square canvas."""
        if self._external_nav:
            return 0
        layout = self.layout()
        if layout is None:
            return 0
        margins = layout.contentsMargins()
        spacing = max(0, layout.spacing())
        height = self._nav.sizeHint().height() + spacing
        height += margins.top() + margins.bottom()
        if self._edit_bar.isVisible():
            height += self._edit_bar.sizeHint().height() + spacing
        return height

    def natural_height(self):
        """Height of the board block: canvas, navigation and edit bar."""
        if self._flush_frame and self._edit_bar.isHidden():
            return max(1, self.width())
        layout = self.layout()
        if layout is None:
            return max(1, self.height())
        margins = layout.contentsMargins()
        width = max(1, self.width() - margins.left() - margins.right())
        spacing = max(0, layout.spacing())
        extra = 2 if not self._edit_bar.isHidden() else 3
        return self._canvas.natural_height(width) + self.chrome_height() + spacing * extra

    def eval_colors(self):
        palette = self._palette()
        return palette["eval_light"], palette["eval_dark"], palette["eval_border"]

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._sync_canvas_height()

    def showEvent(self, event):
        super().showEvent(event)
        self._shown = True
        self._sync_canvas_height()

    def _sync_canvas_height(self):
        """Keep the canvas at its natural height and centre the whole block.

        The pane can be much taller than the board. Letting the canvas stretch
        left a blank strip between the board and the navigation buttons; here
        the canvas takes only what the board plus the eval row need, and the
        layout's stretches share the remaining height above and below.
        """
        if not self._shown:
            return
        layout = self.layout()
        if layout is None:
            return
        margins = layout.contentsMargins()
        spacing = max(0, layout.spacing())
        width = max(1, self.width() - margins.left() - margins.right())
        natural = self._canvas.natural_height(width)

        nav_h = 0
        if not self._external_nav and not self._nav.isHidden():
            nav_h = max(self._nav.sizeHint().height(), self._btn_flip.sizeHint().height())
        edit_h = 0
        if not self._edit_bar.isHidden():
            edit_h = self._edit_bar.sizeHint().height()
        if self._flush_frame:
            target = self.height() - margins.top() - margins.bottom() - edit_h
            self._canvas.setFixedHeight(max(1, int(target)))
            return
        available = self.height() - margins.top() - margins.bottom() - nav_h - edit_h - spacing * 4
        target = max(1, min(natural, available))
        self._canvas.setFixedHeight(int(target))

    def set_hint(self, uci):
        if uci:
            self._best_moves[self._index] = uci
            self._canvas.update()

    def clear_hint(self):
        if self._best_moves.pop(self._index, None) is not None:
            self._canvas.update()

    def set_lesson_mode(self, enabled):
        """Trim the board chrome for the lesson viewer."""
        enabled = bool(enabled)
        self._lesson_mode = enabled
        self.set_navigation_visible(not enabled)
        self._btn_flip.setVisible(not enabled)
        self.set_eval_available(not enabled)
        layout = self.layout()
        if enabled and layout is not None:
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(0)
        self._sync_canvas_height()

    def set_lesson_marks(self, squares=(), arrows=()):
        """Draw target squares and teaching arrows over the current position."""
        self._lesson_marks = set()
        for name in squares or ():
            try:
                self._lesson_marks.add(parse_square(name))
            except ValueError:
                continue
        self._lesson_arrows = []
        for uci in arrows or ():
            try:
                Move.from_uci(uci)
            except ValueError:
                continue
            self._lesson_arrows.append(uci)
        self._canvas.update()

    def clear_lesson_marks(self):
        if self._lesson_marks or self._lesson_arrows:
            self._lesson_marks = set()
            self._lesson_arrows = []
            self._canvas.update()

    def set_results(self, results):
        self._best_moves = {}
        for i, record in enumerate(results or [], start=1):
            best = record.get("best_move")
            if best:
                self._best_moves[i] = best
        self.render()

    def clear(self):
        self._end_edit()
        self.clear_lesson_marks()
        self._start_fen = None
        self._chess960 = False
        self._moves = []
        self._best_moves = {}
        self._live_eval = None
        self._eval_value_label.clear()
        self._eval_value_label.setVisible(False)
        self._last_position_fen = None
        self._index = 0
        self._reset_tree()
        self.render()

    def set_eval_available(self, available):
        self._eval_available = bool(available)
        self._sync_eval_controls_visibility()

    def eval_controls(self):
        """The evaluation header widget, hosted by the analysis side panel."""
        return self._eval_controls

    def _sync_eval_controls_visibility(self):
        # The evaluation row is hidden while editing the board so it does not
        # crowd the palette and its stale score cannot mislead.
        visible = self._eval_available and not self._editable
        self._eval_controls.setVisible(visible)
        self._sync_canvas_height()

    def set_hint_enabled(self, enabled):
        enabled = bool(enabled)
        self._hint_enabled = enabled
        self._eval_check.blockSignals(True)
        self._eval_check.setChecked(enabled)
        self._eval_check.blockSignals(False)
        self._canvas.update()

    def set_eval_depth(self, depth):
        self._eval_depth = int(depth)
        index = self._eval_depth_combo.findData(self._eval_depth)
        if index >= 0:
            self._eval_depth_combo.blockSignals(True)
            self._eval_depth_combo.setCurrentIndex(index)
            self._eval_depth_combo.blockSignals(False)

    def eval_depth(self):
        return self._eval_depth

    def current_fen(self):
        return self._board.fen()

    def apply_live_eval(self, lines, depth=None):
        lines = [line for line in (lines or []) if line.get("uci")]
        self._live_eval = {
            "index": self._index,
            "lines": lines,
            "depth": depth,
        }
        top = lines[0] if lines else {}
        self._eval_value_label.setText(format_eval(top.get("margin"), top.get("mate")))
        self._eval_value_label.setVisible(bool(self._eval_value_label.text()))
        self._canvas.animate_eval(top.get("margin"), top.get("mate"))

    def clear_live_eval(self):
        self._live_eval = None
        self._eval_value_label.clear()
        self._eval_value_label.setVisible(False)
        self._canvas.animate_eval(None, None)

    def _on_hint_check(self, checked):
        self.set_hint_enabled(checked)
        self.hint_toggled.emit(bool(checked))

    def _on_eval_depth_index(self, index):
        depth = self._eval_depth_combo.itemData(index)
        if depth is None:
            return
        self._eval_depth = int(depth)
        self.eval_depth_changed.emit(self._eval_depth)

    @property
    def index(self):
        return self._index

    def set_moves(self, moves, index=None, animate=False, sound=True):
        self._end_edit()
        previous_count = len(self._moves)
        self._moves = list(moves)
        self._best_moves = {}
        self._live_eval = None
        self._last_position_fen = None
        if index is None:
            self._index = len(self._moves)
        else:
            self._index = max(0, min(index, len(self._moves)))
        self._reset_tree()
        self.render()
        if animate and self._index == len(self._moves) and len(self._moves) > previous_count:
            self._start_animation(self._moves[-1], forward=True, sound=sound)

    def set_sound_enabled(self, enabled):
        self._sound.set_enabled(enabled)

    def set_sound_set(self, name):
        self._sound.set_set(name)

    def _play_sound(self, move, forward=True):
        self._sound.play(move_sound_kind(self._board, move, forward))

    def set_interactive(self, enabled, human_color=None):
        self._interactive = enabled
        self._free_line = human_color is None
        if human_color is not None:
            self._human_color = human_color
            self._flipped = human_color == BLACK
        else:
            self._human_color = None
        self.render()

    def set_edit_available(self, available):
        self._edit_available = bool(available)
        if not self._edit_available and self._editable:
            self.cancel_edit()
        self._btn_edit.setVisible(self._nav_visible and self._edit_available)

    def set_edit_enabled(self, enabled):
        self._btn_edit.setEnabled(bool(enabled))

    def is_editing(self):
        return self._editable

    def start_edit(self):
        if self._editable:
            return
        self._stop_animation()
        self._edit_backup = (
            self._start_fen,
            list(self._moves),
            self._index,
            self._tree_root,
            self._node,
        )
        try:
            self._board = EditBoard(self._board.fen(), chess960=self._chess960)
        except ValueError:
            self._board = EditBoard(STARTING_FEN, chess960=self._chess960)
        self._editable = True
        self._edit_tool = None
        self._selected = None
        self._targets = set()
        self._board.halfmove_clock = 0
        self._board.fullmove_number = 1
        self._palette_group.setExclusive(False)
        for button in self._palette_group.buttons():
            button.setChecked(False)
        self._palette_group.setExclusive(True)
        self._sync_edit_controls()
        self._edit_bar.setVisible(True)
        self._btn_edit.setChecked(True)
        self._sync_eval_controls_visibility()
        self.render()

    def apply_edit(self):
        if not self._editable:
            return None
        fen = self._board.fen()
        self._end_edit()
        self.set_start_fen(None if fen == STARTING_FEN else fen)
        self.position_applied.emit(fen)
        return fen

    def cancel_edit(self):
        if not self._editable:
            return
        backup = self._edit_backup
        self._end_edit()
        if backup is not None:
            (
                self._start_fen,
                moves,
                index,
                self._tree_root,
                self._node,
            ) = backup
            self._moves = list(moves)
            self._index = index
        self.render()
        self.index_changed.emit(self._index)

    def _end_edit(self):
        self._editable = False
        self._edit_tool = None
        self._edit_backup = None
        self._selected = None
        self._targets = set()
        self._edit_bar.setVisible(False)
        self._btn_edit.setChecked(False)
        self._sync_eval_controls_visibility()

    def _on_edit_clicked(self, checked):
        if checked:
            self.start_edit()
        else:
            self.cancel_edit()

    def piece_at(self, square):
        return self._board.piece_at(square)

    def edit_place(self, square):
        tool = self._edit_tool
        if tool is None:
            return
        if tool == "erase":
            if self._board.piece_at(square) is not None:
                self._board.remove_piece_at(square)
        else:
            self._board.set_piece_at(square, Piece(tool.piece_type, tool.color))
        self._canvas.update()

    def edit_move_piece(self, from_square, to_square):
        piece = self._board.piece_at(from_square)
        if piece is None:
            return
        self._board.remove_piece_at(from_square)
        self._board.set_piece_at(to_square, piece)
        self._canvas.update()

    def edit_remove(self, square):
        if self._board.piece_at(square) is not None:
            self._board.remove_piece_at(square)
            self._canvas.update()

    def _on_palette(self, tool):
        self._edit_tool = tool

    def _on_edit_turn(self, _index):
        color = self._edit_turn.currentData()
        if color is None:
            return
        self._board.turn = color
        self._refresh_ep_options()
        self._canvas.update()

    def _on_edit_castling(self, _checked):
        rights = BB_EMPTY
        for box, right in self._castling_boxes:
            if box.isChecked():
                rights |= right
        self._board.castling_rights = rights
        self._canvas.update()

    def _on_edit_ep(self, _index):
        self._board.ep_square = self._ep_combo.currentData()
        self._canvas.update()

    def _edit_start(self):
        self._board = EditBoard(STARTING_FEN)
        self._sync_edit_controls()
        self._canvas.update()

    def _edit_empty(self):
        self._board = EditBoard(None)
        self._sync_edit_controls()
        self._canvas.update()

    def _edit_copy_fen(self):
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(self._board.fen())
            self._edit_note.setText(t("edit_fen_copied", self._language))
            QTimer.singleShot(2000, self._clear_edit_note)

    def _clear_edit_note(self):
        self._edit_note.clear()

    def _sync_edit_controls(self):
        board = self._board
        self._edit_turn.blockSignals(True)
        self._edit_turn.setCurrentIndex(0 if board.turn == WHITE else 1)
        self._edit_turn.blockSignals(False)
        for box, right in self._castling_boxes:
            box.blockSignals(True)
            box.setChecked(bool(board.castling_rights & right))
            box.blockSignals(False)
        self._refresh_ep_options()

    def _refresh_ep_options(self):
        board = self._board
        self._ep_combo.blockSignals(True)
        self._ep_combo.clear()
        self._ep_combo.addItem(t("edit_ep_none", self._language), None)
        ep_index = 0
        turn = board.turn
        rank = 5 if turn == WHITE else 2
        pawn_rank = rank - 1 if turn == WHITE else rank + 1
        enemy_pawn = Piece(PAWN, not turn)
        for file_index in range(8):
            ep_square = square(file_index, rank)
            if board.piece_at(square(file_index, pawn_rank)) != enemy_pawn:
                continue
            if not any(
                board.piece_at(square(neighbour, pawn_rank)) == Piece(PAWN, turn)
                for neighbour in (file_index - 1, file_index + 1)
                if 0 <= neighbour <= 7
            ):
                continue
            probe = board.copy()
            probe.ep_square = ep_square
            if not probe.has_legal_en_passant():
                continue
            self._ep_combo.addItem(square_name(ep_square), ep_square)
            if ep_square == board.ep_square:
                ep_index = self._ep_combo.count() - 1
        self._ep_combo.setCurrentIndex(ep_index)
        self._ep_combo.blockSignals(False)
        self._ep_combo.setEnabled(self._ep_combo.count() > 1)

    def play_move(self, from_square, to_square):
        piece = self._board.piece_at(from_square)
        if piece is None:
            return False
        promotion = None
        if piece.piece_type == PAWN and square_rank(to_square) in (0, 7):
            promotion = self.promotion_choice(to_square, piece.color)
            if promotion is None:
                self.clear_selection()
                return False
        move = Move(from_square, to_square, promotion=promotion)
        if move not in self._board.legal_moves:
            castling = None
            if self._chess960 and hasattr(self._board, "castling_move"):
                castling = self._board.castling_move(from_square, to_square)
            if castling is None:
                self.clear_selection()
                return False
            move = castling
        if self._tree_enabled and self._tree_root is not None and self._node is not None:
            return self._play_tree_move(move)
        if self._index < len(self._moves) and self._moves[self._index] == move:
            self._index += 1
            self.render()
            self._play_sound(move, forward=True)
            self.index_changed.emit(self._index)
            return True
        replaced = self._index < len(self._moves)
        del self._moves[self._index :]
        self._moves.append(move)
        self._index = len(self._moves)
        self.render()
        self._play_sound(move, forward=True)
        self.line_changed.emit(replaced)
        self.index_changed.emit(self._index)
        return True

    def line_game(self, up_to=None):
        game = Game()
        if self._start_fen:
            try:
                start = RulesBoard(self._start_fen, chess960=self._chess960)
            except ValueError:
                start = None
            if start is not None:
                game.setup(start)
        node = game
        moves = self._moves if up_to is None else self._moves[: max(0, int(up_to))]
        for move in moves:
            node = node.add_main_variation(move)
        return game

    def line_pgn(self, up_to=None):
        return str(self.line_game(up_to))

    # -- variations -----------------------------------------------------
    def set_variations_enabled(self, enabled):
        """Keep every explored line as a branch instead of replacing it.

        Off by default so the play, puzzle and lesson pages keep their single
        line behaviour. The analysis page turns it on.
        """
        enabled = bool(enabled)
        if enabled == self._tree_enabled:
            return
        self._tree_enabled = enabled
        if enabled:
            self._reset_tree()
        else:
            self._tree_root = None
            self._node = None

    def variation_root(self):
        return self._tree_root

    def current_node(self):
        return self._node

    def current_line_uci(self):
        return tuple(move.uci() for move in self._moves)

    def contains_line(self, uci_moves):
        """Whether every move of ``uci_moves`` still exists as one path."""
        node = self._tree_root
        if node is None:
            return False
        for uci in uci_moves:
            try:
                move = Move.from_uci(uci)
            except ValueError:
                return False
            node = next((child for child in node.variations if child.move == move), None)
            if node is None:
                return False
        return True

    def goto_node(self, node):
        if not self._tree_enabled or not self._is_tree_node(node):
            return False
        if node is self._node:
            return True
        self._node = node
        self._sync_moves_from_tree()
        self.render()
        self.index_changed.emit(self._index)
        return True

    def _play_tree_move(self, move):
        child = next((child for child in self._node.variations if child.move == move), None)
        created = child is None
        if created:
            child = self._node.add_variation(move)
        self._node = child
        self._sync_moves_from_tree()
        self.render()
        self._play_sound(move, forward=True)
        if created:
            self.line_changed.emit(True)
        self.index_changed.emit(self._index)
        return True

    def _is_tree_node(self, node):
        while node is not None:
            if node is self._tree_root:
                return True
            node = node.parent
        return False

    def _sync_moves_from_tree(self):
        moves = []
        node = self._node
        while node is not None and node.parent is not None:
            moves.append(node.move)
            node = node.parent
        moves.reverse()
        self._moves = moves
        self._index = len(moves)

    def _reset_tree(self):
        if not self._tree_enabled:
            self._tree_root = None
            self._node = None
            return
        root = Game()
        if self._start_fen:
            with contextlib.suppress(ValueError):
                root.setup(RulesBoard(self._start_fen, chess960=self._chess960))
        node = root
        for move in self._moves:
            node = node.add_variation(move)
        depth = max(0, min(self._index, len(self._moves)))
        current = root
        for _ in range(depth):
            if not current.variations:
                break
            current = current.variations[0]
        self._tree_root = root
        self._node = current

    def _clone_game(self, game):
        root = Game()
        if self._start_fen:
            with contextlib.suppress(ValueError):
                root.setup(RulesBoard(self._start_fen, chess960=self._chess960))
        self._copy_variations(game, root)
        return root

    def _copy_variations(self, source, target):
        for child in source.variations:
            copied = target.add_variation(child.move)
            self._copy_variations(child, copied)

    def clear_selection(self):
        self._selected = None
        self._targets = set()
        self._canvas.update()

    def set_paused(self, paused):
        self._paused = bool(paused)
        if self._paused:
            self.clear_selection()

    def can_pick(self, square):
        if not self._interactive or self._paused or self._editable:
            return False
        if not self._free_line and self._index != len(self._moves):
            return False
        board = self._board
        if not self._lesson_mode and board.is_game_over():
            return False
        if self._human_color is not None and board.turn != self._human_color:
            return False
        piece = board.piece_at(square)
        if piece is None:
            return False
        if self._human_color is not None and piece.color != self._human_color:
            return False
        return piece.color == board.turn

    def select_square(self, square_index):
        if not self.can_pick(square_index):
            return False
        self._selected = square_index
        moves = [move for move in self._board.legal_moves if move.from_square == square_index]
        targets = {move.to_square for move in moves}
        if self._chess960:
            # Chess960 encodes castling as king-to-rook, but players also drag
            # the king two squares, so accept the usual g1/c1 destination too.
            rank = square_rank(square_index)
            for move in moves:
                if not self._board.is_castling(move):
                    continue
                kingside = self._board.is_kingside_castling(move)
                targets.add(square(6 if kingside else 2, rank))
        self._targets = targets
        self._canvas.update()
        return True

    def try_move(self, from_square, to_square):
        if self._selected != from_square or to_square not in self._targets:
            return False
        self.clear_selection()
        self.move_requested.emit(from_square, to_square)
        return True

    def _start_animation(self, move, forward=True, sound=True):
        board = self._board
        if forward:
            before = board.copy()
            try:
                before.pop()
            except IndexError:
                return
            piece = board.piece_at(move.to_square)
        else:
            before = board
            after = board.copy()
            try:
                after.push(move)
            except (ValueError, AssertionError):
                return
            piece = board.piece_at(move.from_square)

        captured_square = move.to_square
        if before.is_en_passant(move):
            captured_square = square(
                square_file(move.to_square),
                square_rank(move.from_square),
            )
        captured_piece = before.piece_at(captured_square)

        path_from, path_to = move.from_square, move.to_square
        rook = None
        if before.is_castling(move):
            # Chess960 encodes the move as king-to-rook, so the king's real
            # destination and the rook's squares come from the castling side.
            rank = square_rank(move.from_square)
            kingside = before.is_kingside_castling(move)
            piece = before.piece_at(move.from_square)
            path_to = square(6 if kingside else 2, rank)
            rook_from = move.to_square if before.chess960 else square(7 if kingside else 0, rank)
            rook = (rook_from, square(5 if kingside else 3, rank))
        if piece is None:
            return

        if not forward:
            path_from, path_to = path_to, path_from
            if rook is not None:
                rook = (rook[1], rook[0])

        self._animation = {
            "piece": piece,
            "from": path_from,
            "to": path_to,
            "rook": rook,
            "captured_square": captured_square,
            "captured_piece": captured_piece,
            "fade_in": not forward,
            "start": time.monotonic(),
            "duration": ANIMATION_MS / 1000.0,
        }
        self._anim_timer.start()
        self._canvas.update()
        if sound:
            self._play_sound(move, forward)

    def start_drag_return(self, from_pos, square):
        piece = self._board.piece_at(square)
        if piece is None:
            return
        self._drag_return = {
            "piece": piece,
            "origin": square,
            "from_pos": QPointF(from_pos),
            "start": time.monotonic(),
            "duration": ANIMATION_MS / 1000.0,
        }
        self._anim_timer.start()
        self._canvas.update()

    def _stop_animation(self):
        self._animation = None
        self._drag_return = None
        if self._anim_timer.isActive():
            self._anim_timer.stop()

    def _on_animation_tick(self):
        now = time.monotonic()
        if (
            self._animation is not None
            and now - self._animation["start"] >= self._animation["duration"]
        ):
            self._animation = None
        if (
            self._drag_return is not None
            and now - self._drag_return["start"] >= self._drag_return["duration"]
        ):
            self._drag_return = None
        if self._animation is None and self._drag_return is None:
            self._anim_timer.stop()
        self._canvas.update()

    def goto(self, index, animate=True, sound=True):
        if self._editable:
            return
        if self._tree_enabled and self._tree_root is not None:
            self._goto_tree(index, animate=animate, sound=sound)
            return
        if not self._moves:
            return
        index = max(0, min(index, len(self._moves)))
        if index == self._index:
            return
        step = index - self._index
        self._index = index
        self.render()
        if animate and step in (1, -1):
            move = self._moves[index - 1] if step > 0 else self._moves[index]
            self._start_animation(move, forward=step > 0, sound=sound)
        self.index_changed.emit(self._index)

    def _goto_tree(self, index, animate=True, sound=True):
        if self._node is None:
            return
        index = max(0, index)
        depth = len(self._moves)
        if index == depth:
            return
        old = self._node
        node = old
        step = 1 if index > depth else -1
        if step < 0:
            for _ in range(depth - index):
                if node.parent is None:
                    break
                node = node.parent
        else:
            for _ in range(index - depth):
                if not node.variations:
                    break
                node = node.variations[0]
        if node is old:
            return
        self._node = node
        self._sync_moves_from_tree()
        self.render()
        if animate and abs(self._index - depth) == 1:
            move = node.move if step > 0 else old.move
            self._start_animation(move, forward=step > 0, sound=sound)
        self.index_changed.emit(self._index)

    def first(self):
        self.goto(0)

    def prev(self):
        self.goto(self._index - 1)

    def next(self):
        self.goto(self._index + 1)

    def last(self):
        if self._tree_enabled and self._node is not None:
            extra = 0
            node = self._node
            while node.variations:
                node = node.variations[0]
                extra += 1
            self.goto(len(self._moves) + extra)
            return
        self.goto(len(self._moves))

    def undo(self):
        """Take back the last move of the line."""
        if not self._interactive or self._editable:
            return
        if self._tree_enabled and self._tree_root is not None:
            self._undo_branch()
            return
        if not self._moves:
            return
        at_end = self._index == len(self._moves)
        removed = self._moves.pop()
        self._index = min(self._index, len(self._moves))
        self.render()
        self.line_changed.emit(True)
        if at_end:
            self._start_animation(removed, forward=False)
        self.index_changed.emit(self._index)

    def _undo_branch(self):
        """Delete the latest move of the current line, wherever the cursor is.

        The latest move is the leaf reached by following the line forward from
        the current node. The cursor stays put unless it was standing on that
        leaf, in which case it steps back to the parent.
        """
        if self._node is None or self._node.parent is None:
            return
        tip = self._node
        while tip.variations:
            tip = tip.variations[0]
        at_tip = tip is self._node
        parent = tip.parent
        parent.variations.remove(tip)
        move = tip.move
        tip.parent = None
        if at_tip:
            self._node = parent
        self._sync_moves_from_tree()
        self.render()
        self.line_changed.emit(True)
        if at_tip:
            self._start_animation(move, forward=False)
        self.index_changed.emit(self._index)

    def flip(self):
        self._flipped = not self._flipped
        self.render()

    def _palette(self):
        if self._theme == DARK:
            palette = {
                "margin": "#0DFFFFFF",
                "arrow": "#15781b",
                "eval_light": "#eef0f2",
                "eval_dark": "#0f1114",
                "eval_border": "#59FFFFFF",
            }
            if self._frame_color:
                palette["margin"] = self._frame_color
            return palette
        palette = {
            "margin": "#8CFFFFFF",
            "arrow": "#15781b",
            "eval_light": "#ffffff",
            "eval_dark": "#2b2f34",
            "eval_border": "#59000000",
        }
        if self._frame_color:
            palette["margin"] = self._frame_color
        return palette

    def _piece_renderer(self, piece):
        color = "w" if piece.color == WHITE else "b"
        code = color + piece.symbol().upper()
        cache_key = self._piece_set + ":" + code
        if cache_key not in self._piece_cache:
            path = resource_path("assets", "pieces", self._piece_set, code + ".svg")
            renderer = None
            if os.path.isfile(path):
                renderer = QSvgRenderer(path)
                if not renderer.isValid():
                    renderer = None
            self._piece_cache[cache_key] = renderer
        return self._piece_cache[cache_key]

    def _piece_pixmap(self, piece, size):
        renderer = self._piece_renderer(piece)
        if renderer is None:
            return None
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        renderer.render(painter, QRectF(0, 0, size, size))
        painter.end()
        return pixmap

    def promotion_choice(self, to_square, color):
        popup = _PromotionPopup(self, to_square, color)
        choice = popup.choose()
        popup.deleteLater()
        return choice

    def _square_colors(self):
        return BOARD_THEMES.get(self._board_theme, BOARD_THEMES[DEFAULT_BOARD_THEME])

    def _apply_nav_icons(self):
        for button, name in (
            (self._btn_first, "nav_first"),
            (self._btn_prev, "nav_prev"),
            (self._btn_next, "nav_next"),
            (self._btn_last, "nav_last"),
            (self._btn_undo, "undo"),
            (self._btn_flip, "nav_flip"),
            (self._btn_edit, "edit"),
        ):
            button.setIcon(nav_icon(self._theme, name))
            button.setIconSize(QSize(18, 18))

    def set_theme(self, theme):
        self._theme = theme
        self._apply_nav_icons()
        self.render()

    def set_piece_set(self, name):
        if name in PIECE_SETS:
            self._piece_set = name
            self._refresh_palette_icons()
            self.render()

    def set_board_theme(self, name):
        if name in BOARD_THEMES:
            self._board_theme = name
            self.render()

    def render(self):
        self._stop_animation()
        self._selected = None
        self._targets = set()
        if not self._editable:
            if self._start_fen:
                try:
                    self._board = RulesBoard(self._start_fen, chess960=self._chess960)
                except ValueError:
                    # The editor allows setups cozy-chess rejects (for example
                    # more than 16 pieces on one side). Keep rendering them.
                    try:
                        self._board = EditBoard(self._start_fen, chess960=self._chess960)
                    except ValueError:
                        self._board = EditBoard(None, chess960=self._chess960)
            else:
                self._board = RulesBoard(chess960=self._chess960)
            if isinstance(self._board, EditBoard):
                self._last_move = None
            else:
                for move in self._moves[: self._index]:
                    self._board.push(move)
                self._last_move = self._moves[self._index - 1] if self._index > 0 else None

        self._canvas.update()

        self._nav.setEnabled(not self._editable)
        if self._tree_enabled and self._node is not None:
            has_prev = self._node.parent is not None
            has_next = bool(self._node.variations)
            has_undo = has_prev
        else:
            has_prev = bool(self._moves) and self._index > 0
            has_next = bool(self._moves) and self._index < len(self._moves)
            has_undo = bool(self._moves)
        self._btn_first.setEnabled(has_prev)
        self._btn_prev.setEnabled(has_prev)
        self._btn_next.setEnabled(has_next)
        self._btn_last.setEnabled(has_next)
        self._btn_undo.setEnabled(self._interactive and has_undo)
        self._btn_flip.setEnabled(self._editable or has_prev or has_next)

        self._emit_position_changed()

    def _emit_position_changed(self):
        if self._editable:
            return
        fen = self._board.fen()
        if fen == self._last_position_fen:
            return
        self._last_position_fen = fen
        self.position_changed.emit(fen)

    def retranslate(self, language):
        self._language = language
        self._btn_first.setAccessibleName(t("btn_first", language))
        self._btn_prev.setAccessibleName(t("btn_prev", language))
        self._btn_next.setAccessibleName(t("btn_next", language))
        self._btn_last.setAccessibleName(t("btn_last", language))
        self._btn_undo.setAccessibleName(t("btn_undo_move", language))
        self._btn_flip.setAccessibleName(t("btn_flip", language))
        self._btn_edit.setAccessibleName(t("btn_edit_board", language))
        self._eval_check.setText(t("hint_toggle", language))
        self._eval_check.updateGeometry()
        self._eval_depth_label.setText(t("eval_depth", language))
        self._retranslate_edit_bar(language)
        self.render()
