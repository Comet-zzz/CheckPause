import random
import time

from PySide6.QtCore import (
    QEasingCurve,
    QPoint,
    QPointF,
    QRectF,
    QSize,
    Qt,
    QTimer,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
)
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from checkpause.assets import DEFAULT_BOARD_THEME, DEFAULT_PIECE_SET
from checkpause.config import (
    DEFAULT_PLAY_TIME,
    PLAY_RATING_DEFAULT,
    PLAY_RATING_MAX,
    PLAY_RATING_MIN,
    PLAY_RATING_STEP,
    PLAY_TIME_CONTROLS,
    clamp_play_rating,
)
from checkpause.core.chess_board import Board as RulesBoard
from checkpause.core.chess_board import chess960_start_fen
from checkpause.core.endgames import load_endgames
from checkpause.core.openings import load_openings, opening_display_name, opening_san
from checkpause.core.pgn import game_from_moves
from checkpause.core.pieces import BLACK, PAWN, WHITE, Move, square, square_rank
from checkpause.core.play_session import PlaySession
from checkpause.data.game_records import append_game_record
from checkpause.data.unfinished_game import clear_unfinished_game, save_unfinished_game
from checkpause.gui.icons import action_icon, apply_action_icon, avatar_fish, piece_pixmap
from checkpause.gui.layouts import BoardWorkspace
from checkpause.gui.opening_picker import choose_opening_dialog
from checkpause.gui.sound import SoundSettingsMixin
from checkpause.gui.theme import LIGHT, danger_color, token_color
from checkpause.gui.widgets.board import BoardWidget
from checkpause.gui.widgets.move_list import MoveListWidget
from checkpause.gui.widgets.variant_picker import VARIANT_ICONS, VARIANTS
from checkpause.gui.workers import PlayEngineWorker
from checkpause.i18n import t

CLOCK_TICK_MS = 100
CONTROL_HEIGHT = 40
CLOCK_LOW_SECONDS = 20

START_MODES = ("standard", "opening", "endgame")
CHESS960_COUNT = 960
SIDE_ORDER = (WHITE, BLACK)

_RESULT_TEXT_KEYS = {
    "draw": "play_result_draw",
    "win": "play_result_win",
    "timeout_win": "play_result_timeout_win",
    "resign": "play_result_resign",
    "timeout_lose": "play_result_timeout_lose",
}
_RESULT_ICONS = {
    "draw": ("equals", "text_muted"),
    "win": ("check", "success"),
    "timeout_win": ("check", "success"),
    "resign": ("flag", "danger"),
}


def _shorten(text, limit=48):
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


class _Chess960Rank(QWidget):
    """Eight back-rank pieces, spread evenly across the available width."""

    PIECE_SIZE = 18
    MIN_WIDTH = 96

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pixmaps = []
        self.setFixedHeight(24)
        self.setMinimumWidth(self.MIN_WIDTH)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_pieces(self, piece_set, codes):
        self._pixmaps = [piece_pixmap(piece_set, code, self.PIECE_SIZE) for code in codes]
        self.update()

    def paintEvent(self, event):
        if not self._pixmaps:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        count = len(self._pixmaps)
        cell = self.width() / count
        if cell >= self.PIECE_SIZE + 0.5:
            size = self.PIECE_SIZE
        else:
            size = max(8, int(cell - 1))
        top = (self.height() - size) / 2
        for index, pixmap in enumerate(self._pixmaps):
            left = index * cell + (cell - size) / 2
            painter.drawPixmap(QRectF(left, top, size, size), pixmap, QRectF(pixmap.rect()))
        painter.end()


class _TimeCombo(QComboBox):
    """The time-control picker.

    Two quirks are handled here: the popup always drops straight down under the
    field (Qt normally realigns it around the current selection, so the list
    jumps around), and a fixed clock icon is painted inside the closed field so
    the box reads as a timer while the list itself stays plain.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._prefix = QIcon()

    def set_prefix_icon(self, icon):
        self._prefix = icon
        self.update()

    def showPopup(self):
        super().showPopup()
        view = self.view()
        if view is None:
            return
        popup = view.window()
        anchor = self.mapToGlobal(QPoint(0, self.height()))
        width = max(self.width(), popup.width())
        popup.setGeometry(anchor.x(), anchor.y(), width, popup.height())

    def paintEvent(self, event):
        super().paintEvent(event)
        if self._prefix.isNull():
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        painter.drawPixmap(8, (self.height() - 16) // 2, self._prefix.pixmap(16, 16))
        painter.end()


class _ChessClock(QWidget):
    """Two whole keys, white and black, with a subtle physical press.

    A side is raised while its clock runs and pressed down once that player
    has moved, mirroring a real chess clock. ``depth`` is positive when the
    key stands proud and negative when it is pushed in.
    """

    RAISED = 3.0
    PRESSED = -2.0
    FLAT = 0.0
    GAP = 6.0
    PAD_X = 2.0
    PAD_Y = 6.0
    RADIUS = 10.0

    def __init__(self, parent=None):
        super().__init__(parent)
        self._times = {WHITE: "0:00", BLACK: "0:00"}
        self._low = {WHITE: False, BLACK: False}
        self._depth = {WHITE: self.FLAT, BLACK: self.FLAT}
        self._target = {WHITE: self.FLAT, BLACK: self.FLAT}
        self._anims = {}
        for color in (WHITE, BLACK):
            anim = QVariantAnimation(self)
            anim.setDuration(150)
            anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            anim.valueChanged.connect(lambda value, c=color: self._set_depth(c, value))
            self._anims[color] = anim

        font = QFont("Consolas")
        font.setStyleHint(QFont.StyleHint.Monospace)
        font.setPointSizeF(self.font().pointSizeF() + 8)
        font.setBold(True)
        self.setFont(font)

    def set_times(self, times, low):
        changed = False
        for color in (WHITE, BLACK):
            if self._times[color] != times[color] or self._low[color] != low[color]:
                changed = True
            self._times[color] = times[color]
            self._low[color] = low[color]
        if changed:
            self.update()

    def set_running(self, color):
        if color == WHITE:
            target = {WHITE: self.RAISED, BLACK: self.PRESSED}
        elif color == BLACK:
            target = {WHITE: self.PRESSED, BLACK: self.RAISED}
        else:
            target = {WHITE: self.FLAT, BLACK: self.FLAT}
        if target == self._target:
            return
        self._target = target
        for side in (WHITE, BLACK):
            anim = self._anims[side]
            anim.stop()
            anim.setStartValue(float(self._depth[side]))
            anim.setEndValue(float(target[side]))
            anim.start()

    def _set_depth(self, color, value):
        self._depth[color] = float(value)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        area = QRectF(self.rect()).adjusted(self.PAD_X, self.PAD_Y, -self.PAD_X, -self.PAD_Y)
        width = (area.width() - self.GAP) / 2
        left = QRectF(area.left(), area.top(), width, area.height())
        right = QRectF(area.left() + width + self.GAP, area.top(), width, area.height())
        self._paint_key(painter, left, WHITE)
        self._paint_key(painter, right, BLACK)
        painter.end()

    def _paint_key(self, painter, base, color):
        depth = self._depth[color]
        face = base.translated(0.0, -depth)
        radius = self.RADIUS

        if depth > 0.05:
            strength = depth / self.RAISED
            painter.setPen(Qt.PenStyle.NoPen)
            for spread, alpha in ((3.0, 16), (2.0, 22), (1.0, 30)):
                shadow = QPainterPath()
                shadow.addRoundedRect(
                    face.adjusted(-spread, 1.5, spread, 1.5 + spread * 0.6),
                    radius + spread,
                    radius + spread,
                )
                painter.fillPath(shadow, QColor(0, 0, 0, int(alpha * strength)))

            wall = QColor("#d4d4d4") if color == WHITE else QColor("#26282b")
            painter.setBrush(wall)
            painter.drawRoundedRect(base, radius, radius)

        gradient = QLinearGradient(face.topLeft(), face.bottomLeft())
        if color == WHITE:
            gradient.setColorAt(0.0, QColor("#ffffff"))
            gradient.setColorAt(1.0, QColor("#f0f0f0"))
            border = QColor(0, 0, 0, 34)
        else:
            gradient.setColorAt(0.0, QColor("#1c1d1f"))
            gradient.setColorAt(1.0, QColor("#000000"))
            border = QColor(255, 255, 255, 48)
        painter.setBrush(QBrush(gradient))
        painter.setPen(border)
        painter.drawRoundedRect(face, radius, radius)

        if depth < -0.05 and color == WHITE:
            painter.save()
            clip = QPainterPath()
            clip.addRoundedRect(face, radius, radius)
            painter.setClipPath(clip)
            painter.setPen(Qt.PenStyle.NoPen)
            inset = QLinearGradient(face.topLeft(), QPointF(face.left(), face.top() + 12.0))
            inset.setColorAt(0.0, QColor(0, 0, 0, 64))
            inset.setColorAt(1.0, QColor(0, 0, 0, 0))
            painter.setBrush(QBrush(inset))
            painter.drawRect(QRectF(face.left(), face.top(), face.width(), 12.0))
            painter.restore()

        painter.setPen(self._text_color(color))
        painter.drawText(face, int(Qt.AlignmentFlag.AlignCenter), self._times[color])

    def _text_color(self, color):
        if self._low[color]:
            return QColor("#c22f2f") if color == WHITE else QColor("#ff7b72")
        return QColor("#101114") if color == WHITE else QColor("#f4f5f6")


class PlayPage(SoundSettingsMixin, QWidget):
    analysis_requested = Signal(str)
    game_finished = Signal(str)
    leave_requested = Signal()

    def __init__(self, parent=None, storage_base_dir=None):
        super().__init__(parent)
        self.setObjectName("playPage")
        self._storage_base_dir = storage_base_dir
        self._language = "zh-CN"
        self._theme = LIGHT
        self._level_rating = PLAY_RATING_DEFAULT
        self._time_id = DEFAULT_PLAY_TIME
        self._start_mode = "standard"
        self._variant = "standard"
        self._chess960_index = random.randrange(CHESS960_COUNT)
        self._opening_index = -1
        self._endgame_index = -1
        self._openings = load_openings()
        self._endgames = load_endgames()
        self._piece_set = DEFAULT_PIECE_SET
        self._board_theme = DEFAULT_BOARD_THEME
        self._session = PlaySession()
        self._engine_worker = None
        self._engine_error = None
        self._pending_token = 0
        self._game_id = 0
        self._recorded_game_id = None
        self._started = False

        self._clock_timer = QTimer(self)
        self._clock_timer.setInterval(CLOCK_TICK_MS)
        self._clock_timer.timeout.connect(self._on_clock_tick)

        self.board = BoardWidget()
        self.board.setObjectName("playBoard")
        self.board.set_flush_frame(token_color(self._theme, "bw_board_frame"), 0)
        self._nav_buttons = self.board.detach_navigation()
        self._sound_target = self.board
        self.board.move_requested.connect(self._on_move_requested)
        self._move_list = MoveListWidget()
        self._move_list.ply_selected.connect(self.board.goto)
        self.board.index_changed.connect(self._move_list.set_current_ply)

        workspace = BoardWorkspace(self.board, self._build_panel(), fill_height=True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(workspace)

        self._apply_icons()
        self.retranslate(self._language)
        self._prepare_game()

    def _apply_icons(self):
        for button, name, size, on_accent in (
            (self._btn_start, "play", 16, True),
            (self._btn_undo, "undo", 18, False),
            (self._btn_rematch, "reset", 16, False),
            (self._btn_import, "import", 16, False),
            (self._btn_leave, "exit", 18, False),
        ):
            apply_action_icon(button, self._theme, name, size, on_accent)
        apply_action_icon(self._btn_resign, self._theme, "flag", 18)
        apply_action_icon(self._btn_choose_opening, self._theme, "list", 14)
        self._set_board_icon(self._start_label)
        self._set_board_icon(self._chess960_label)
        self._refresh_setup_icons()
        self._update_pause_button()

    def _set_board_icon(self, label):
        label.setPixmap(
            action_icon(
                self._theme,
                "chessboard",
                size=18,
                color=token_color(self._theme, "text_muted"),
            ).pixmap(18, 18)
        )

    def _refresh_setup_icons(self):
        for variant, button in self._variant_buttons.items():
            button.setIcon(action_icon(self._theme, VARIANT_ICONS[variant], size=16))
            button.setIconSize(QSize(16, 16))
        for color, code in ((WHITE, "wK"), (BLACK, "bK")):
            button = self._side_buttons[color]
            button.setIcon(QIcon(piece_pixmap(self._piece_set, code, 18)))
            button.setIconSize(QSize(18, 18))
        self._update_identity()
        self._refresh_time_icons()

    def _update_identity(self):
        self._chip_elo.setText(str(self._level_rating))
        opponent = BLACK if self._session.human_color == WHITE else WHITE
        black_side = opponent == BLACK
        self._avatar_label.setProperty("side", "black" if black_side else "white")
        self._avatar_label.style().unpolish(self._avatar_label)
        self._avatar_label.style().polish(self._avatar_label)
        self._avatar_label.setPixmap(avatar_fish(48))

    def _refresh_time_icons(self):
        infinity = action_icon(
            self._theme, "infinity", size=18, color=token_color(self._theme, "text")
        )
        for index, control in enumerate(PLAY_TIME_CONTROLS):
            if index < self._time_combo.count():
                self._time_combo.setItemIcon(
                    index, infinity if control["base"] is None else QIcon()
                )
        muted = token_color(self._theme, "text_muted")
        self._time_combo.set_prefix_icon(action_icon(self._theme, "clock", size=16, color=muted))

    def _build_panel(self):
        panel = QWidget()
        panel.setObjectName("playPanel")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self._clock = _ChessClock()
        self._clock.setFixedHeight(68)
        self._clock_row = QWidget()
        self._clock_row.setObjectName("clockBody")
        clock_row = QVBoxLayout(self._clock_row)
        clock_row.setContentsMargins(4, 4, 4, 4)
        clock_row.addWidget(self._clock)

        self._btn_leave = QPushButton()
        self._btn_leave.clicked.connect(self._leave_game)

        self._setup_section = self._build_setup_section()
        self._game_section = self._build_game_section()
        self._moves_section = self._build_moves_section()
        self._setup_section.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        self._game_section.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)

        self._panel_nav = QWidget()
        self._panel_nav.setObjectName("playNavHost")
        nav_row = QHBoxLayout(self._panel_nav)
        nav_row.setContentsMargins(18, 10, 18, 16)
        nav_row.setSpacing(6)
        for key in ("first", "prev", "next", "last"):
            button = self._nav_buttons[key]
            button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            nav_row.addWidget(button, 1)
        flip = self._nav_buttons["flip"]
        flip.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        flip.setFixedWidth(52)
        nav_row.addWidget(flip, 0)
        self._panel_nav.setVisible(False)

        layout.addWidget(self._game_section)
        layout.addWidget(self._setup_section)
        layout.addWidget(self._moves_section, 1)
        layout.addWidget(self._panel_nav)
        self.panel = panel
        return panel

    def _build_game_section(self):
        card = QWidget()
        card.setObjectName("playGameCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 16, 14, 14)
        layout.setSpacing(12)
        layout.addWidget(self._build_header())
        layout.addWidget(self._build_status_band())
        layout.addWidget(self._clock_row)
        layout.addWidget(self._build_action_row())
        layout.addWidget(self._build_result_area())
        self._result_area.setVisible(False)
        return card

    def _build_header(self):
        header = QWidget()
        header.setObjectName("gameHeader")
        row = QHBoxLayout(header)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)

        self._avatar_label = QLabel()
        self._avatar_label.setObjectName("avatarChip")
        self._avatar_label.setFixedSize(52, 52)
        self._avatar_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._opponent_name = QLabel()
        self._opponent_name.setObjectName("opponentName")

        self._chip_elo = QLabel()
        self._chip_elo.setObjectName("eloBadge")

        row.addWidget(self._avatar_label, 0, Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(self._opponent_name, 0, Qt.AlignmentFlag.AlignVCenter)
        row.addStretch(1)
        row.addWidget(self._chip_elo, 0, Qt.AlignmentFlag.AlignVCenter)
        return header

    def _build_status_band(self):
        band = QWidget()
        band.setObjectName("statusBand")
        row = QHBoxLayout(band)
        row.setContentsMargins(10, 7, 10, 7)
        row.setSpacing(6)
        self._status_band = band

        self._status_icon = QLabel()
        self._status_icon.setFixedSize(16, 16)
        self._status_text = QLabel()
        self._status_text.setObjectName("statusText")

        row.addWidget(self._status_icon)
        row.addWidget(self._status_text)
        row.addStretch(1)
        return band

    def _build_action_row(self):
        row = QWidget()
        row.setObjectName("actionRow")
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self._btn_pause = QPushButton()
        self._btn_pause.clicked.connect(self._on_pause_clicked)
        self._btn_undo = QPushButton()
        self._btn_undo.clicked.connect(self._undo)
        self._btn_draw = QPushButton()
        self._btn_draw.setObjectName("drawButton")
        self._btn_draw.clicked.connect(self._draw)
        self._btn_resign = QPushButton()
        self._btn_resign.setObjectName("dangerButton")
        self._btn_resign.clicked.connect(self._resign)

        for button in (
            self._btn_pause,
            self._btn_undo,
            self._btn_draw,
            self._btn_resign,
            self._btn_leave,
        ):
            button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            layout.addWidget(button, 1)
        self._action_row = row
        return row

    def _build_result_area(self):
        area = QWidget()
        area.setObjectName("resultArea")
        layout = QVBoxLayout(area)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        head = QHBoxLayout()
        head.setSpacing(8)
        self._result_icon_label = QLabel()
        self._result_icon_label.setFixedSize(30, 30)
        self._result_text = QLabel()
        self._result_text.setObjectName("resultText")
        head.addStretch(1)
        head.addWidget(self._result_icon_label, 0, Qt.AlignmentFlag.AlignVCenter)
        head.addWidget(self._result_text, 0, Qt.AlignmentFlag.AlignVCenter)
        head.addStretch(1)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self._btn_rematch = QPushButton()
        self._btn_rematch.setObjectName("primaryButton")
        self._btn_rematch.clicked.connect(self._rematch)
        self._btn_import = QPushButton()
        self._btn_import.clicked.connect(self._import_to_analysis)
        for button in (self._btn_rematch, self._btn_import):
            button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            buttons.addWidget(button, 1)

        layout.addLayout(head)
        layout.addLayout(buttons)
        self._result_area = area
        return area

    def _build_leave_row(self):
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self._btn_leave.setObjectName("linkButton")
        self._btn_leave.setCursor(Qt.CursorShape.PointingHandCursor)
        layout.addStretch(1)
        layout.addWidget(self._btn_leave)
        return row

    def _build_moves_section(self):
        card = QWidget()
        card.setObjectName("playMovesCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(10, 8, 10, 4)
        layout.setSpacing(0)
        layout.addWidget(self._move_list, 1)
        return card

    def _build_setup_section(self):
        card = QWidget()
        card.setObjectName("playSetupCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        self._variant_group = QButtonGroup(self)
        self._variant_group.setExclusive(True)
        self._variant_buttons = {}
        layout.addWidget(self._build_variant_segments())

        self._setup_body = self._build_setup_body()
        layout.addWidget(self._setup_body)
        return card

    def _build_segments(self, values, group, on_clicked, store):
        container = QWidget()
        container.setObjectName("segmentedControl")
        row = QHBoxLayout(container)
        row.setContentsMargins(3, 3, 3, 3)
        row.setSpacing(3)
        for index, value in enumerate(values):
            button = QPushButton()
            button.setCheckable(True)
            button.setObjectName("segmentButton")
            button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            group.addButton(button, index)
            store[value] = button
            row.addWidget(button)
        group.idClicked.connect(on_clicked)
        return container

    def _build_variant_segments(self):
        return self._build_segments(
            VARIANTS, self._variant_group, self._on_variant_id_clicked, self._variant_buttons
        )

    def _build_setup_body(self):
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 2, 0, 0)
        layout.setSpacing(12)

        self._side_buttons = {}
        self._side_group = QButtonGroup(self)
        self._side_group.setExclusive(True)
        side_segments = self._build_side_segments()

        self._time_combo = _TimeCombo()
        self._time_combo.setObjectName("timeCombo")
        self._time_combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._time_combo.setFixedHeight(CONTROL_HEIGHT)
        self._time_combo.setIconSize(QSize(18, 18))
        self._time_combo.currentIndexChanged.connect(self._on_time_changed)

        side_segments.setFixedHeight(CONTROL_HEIGHT)
        fields = QGridLayout()
        fields.setHorizontalSpacing(12)
        fields.setVerticalSpacing(6)
        fields.addWidget(side_segments, 0, 0)
        fields.addWidget(self._time_combo, 0, 1)
        fields.setColumnStretch(0, 1)
        fields.setColumnStretch(1, 1)
        layout.addLayout(fields)

        self._level_label = QLabel()
        self._level_label.setObjectName("fieldLabel")
        self._level_value = QLabel()
        self._level_value.setObjectName("playEloValue")
        self._level_value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self._level_value.setMinimumWidth(44)
        level_row = QHBoxLayout()
        level_row.setContentsMargins(0, 0, 0, 0)
        level_row.setSpacing(8)
        level_row.addWidget(self._level_label)
        level_row.addStretch(1)
        level_row.addWidget(self._level_value)

        self._level_slider = QSlider(Qt.Orientation.Horizontal)
        self._level_slider.setRange(PLAY_RATING_MIN, PLAY_RATING_MAX)
        self._level_slider.setSingleStep(PLAY_RATING_STEP)
        self._level_slider.setPageStep(PLAY_RATING_STEP * 2)
        self._level_slider.setValue(self._level_rating)
        self._level_slider.setFixedHeight(22)
        self._level_slider.valueChanged.connect(self._on_level_changed)

        elo_card = QWidget()
        elo_card.setObjectName("playEloCard")
        elo_card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        elo_layout = QVBoxLayout(elo_card)
        elo_layout.setContentsMargins(14, 12, 14, 12)
        elo_layout.setSpacing(8)
        elo_layout.addLayout(level_row)
        elo_layout.addWidget(self._level_slider)
        layout.addWidget(elo_card)

        self._standard_block = self._build_standard_block()
        layout.addWidget(self._standard_block)

        self._chess960_block = self._build_chess960_block()
        layout.addWidget(self._chess960_block)

        self._btn_start = QPushButton()
        self._btn_start.setObjectName("primaryButton")
        self._btn_start.clicked.connect(self._start_game)
        layout.addWidget(self._btn_start)
        return body

    def _build_standard_block(self):
        block = QWidget()
        layout = QVBoxLayout(block)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        self._start_label = QLabel()
        self._start_label.setObjectName("fieldLabel")
        self._start_label.setFixedSize(18, 18)
        layout.addWidget(self._start_label)
        self._mode_buttons = {}
        self._mode_group = QButtonGroup(self)
        self._mode_group.setExclusive(True)
        layout.addWidget(self._build_mode_segments())

        self._opening_card = self._build_opening_card()
        layout.addWidget(self._opening_card)

        self._endgame_combo = QComboBox()
        self._endgame_combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._endgame_combo.currentIndexChanged.connect(self._on_endgame_changed)
        layout.addWidget(self._endgame_combo)
        return block

    def _build_chess960_block(self):
        block = QWidget()
        layout = QVBoxLayout(block)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        self._chess960_label = QLabel()
        self._chess960_label.setObjectName("fieldLabel")
        self._chess960_label.setFixedSize(18, 18)
        layout.addWidget(self._chess960_label)

        card = QWidget()
        card.setObjectName("positionCard")
        row = QHBoxLayout(card)
        row.setContentsMargins(10, 10, 10, 10)
        row.setSpacing(8)

        self._chess960_spin = QSpinBox()
        self._chess960_spin.setObjectName("variantSetupSpin")
        self._chess960_spin.setRange(0, CHESS960_COUNT - 1)
        self._chess960_spin.setFixedSize(56, 32)
        self._chess960_spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._chess960_spin.setKeyboardTracking(False)
        self._chess960_spin.lineEdit().returnPressed.connect(self._load_960)
        self._chess960_rank = _Chess960Rank()
        self._btn_load_960 = QPushButton()
        self._btn_load_960.clicked.connect(self._load_960)

        row.addWidget(self._chess960_spin, 0, Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(self._chess960_rank, 1, Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(self._btn_load_960, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(card)
        return block

    def _build_side_segments(self):
        return self._build_segments(
            SIDE_ORDER, self._side_group, self._on_side_id_clicked, self._side_buttons
        )

    def _build_mode_segments(self):
        return self._build_segments(
            START_MODES, self._mode_group, self._on_mode_id_clicked, self._mode_buttons
        )

    def _build_opening_card(self):
        card = QWidget()
        card.setObjectName("positionCard")
        row = QHBoxLayout(card)
        row.setContentsMargins(12, 10, 12, 10)
        row.setSpacing(10)

        text = QVBoxLayout()
        text.setSpacing(2)
        self._opening_name = QLabel()
        self._opening_name.setObjectName("positionName")
        self._opening_name.setWordWrap(True)
        self._opening_meta = QLabel()
        self._opening_meta.setObjectName("positionMeta")
        self._opening_meta.setWordWrap(True)
        text.addWidget(self._opening_name)
        text.addWidget(self._opening_meta)

        self._btn_choose_opening = QPushButton()
        self._btn_choose_opening.clicked.connect(self._choose_opening)

        row.addLayout(text, 1)
        row.addWidget(self._btn_choose_opening, 0, Qt.AlignmentFlag.AlignVCenter)
        return card

    def _prepare_game(self):
        self._cancel_engine()
        self._engine_error = None
        self._started = False
        self._game_id += 1
        self._recorded_game_id = None
        if self._variant == "chess960":
            start_fen = chess960_start_fen(self._chess960_index)
            self._session.new_game(
                human_color=self._session.human_color,
                start_fen=start_fen,
                time_control=self._time_control(),
                now=time.monotonic(),
                chess960=True,
            )
            self.board.set_chess960(True)
            self.board.set_start_fen(start_fen)
        else:
            endgame = self._selected_endgame() if self._start_mode == "endgame" else None
            opening = self._selected_opening() if self._start_mode == "opening" else None
            self._session.new_game(
                human_color=self._session.human_color,
                start_fen=endgame["fen"] if endgame is not None else None,
                opening_moves=opening["moves"] if opening is not None else (),
                time_control=self._time_control(),
                now=time.monotonic(),
                chess960=False,
            )
            self.board.set_chess960(False)
            self.board.set_start_fen(self._session.start_fen)
        self.board.set_paused(False)
        self.board.set_interactive(False, self._session.human_color)
        self._sync_views()
        self._update_panel_state()

    def _start_game(self):
        if self._started:
            return
        self._started = True
        self.board.set_interactive(True, self._session.human_color)
        self._update_panel_state()
        self._sync_clock_timer()
        if self._session.board.turn != self._session.human_color:
            self._start_engine()
        else:
            # Load Stockfish while the player thinks about the first move.
            # Starting it only after that move let a 100 MB engine launch
            # compete with the 130 ms move animation.
            self._warm_engine()
        self._persist_unfinished()

    def _leave_game(self):
        self.leave_requested.emit()

    def has_unfinished_game(self):
        return bool(self._started and not self._session.game_over)

    def _snapshot_setup(self):
        return {
            "level": int(self._level_rating),
            "time_id": self._time_id,
            "start_mode": self._start_mode,
            "variant": self._variant,
            "chess960_index": int(self._chess960_index),
            "opening_index": int(self._opening_index),
            "endgame_index": int(self._endgame_index),
        }

    def unfinished_snapshot(self):
        if not self.has_unfinished_game():
            return None
        session_state = self._session.export_state()
        if session_state is None:
            return None
        return {"setup": self._snapshot_setup(), "session": session_state}

    def _persist_unfinished(self):
        snapshot = self.unfinished_snapshot()
        if snapshot is None:
            return False
        return save_unfinished_game(snapshot, self._storage_base_dir)

    def suspend_active_game(self):
        if not self.has_unfinished_game():
            return
        self._cancel_engine()
        self._session.paused = True
        self._clock_timer.stop()
        self.board.set_paused(True)
        self._update_pause_button()
        self._update_clock_labels()
        self._update_buttons()
        self._persist_unfinished()

    def resume_game(self):
        if not self.has_unfinished_game():
            return False
        self._engine_error = None
        self._session.paused = False
        self.board.set_paused(False)
        self._sync_clock_timer()
        self._update_pause_button()
        self._update_clock_labels()
        if self._session.board.turn != self._session.human_color:
            self._start_engine()
        else:
            self._warm_engine()
            self._update_buttons()
        return True

    def discard_unfinished_game(self):
        self._cancel_engine()
        self._clock_timer.stop()
        self._recorded_game_id = self._game_id
        clear_unfinished_game(self._storage_base_dir)
        self._prepare_game()

    @staticmethod
    def _valid_saved_index(value, size):
        if isinstance(value, bool) or not isinstance(value, int):
            return -1
        if not -1 <= value < size:
            return -1
        return value

    def _parse_saved_setup(self, setup, session):
        if not isinstance(setup, dict):
            return None
        try:
            level = clamp_play_rating(int(setup.get("level", PLAY_RATING_DEFAULT)))
        except (TypeError, ValueError):
            level = PLAY_RATING_DEFAULT
        time_id = setup.get("time_id", DEFAULT_PLAY_TIME)
        if time_id not in {control["id"] for control in PLAY_TIME_CONTROLS}:
            time_id = DEFAULT_PLAY_TIME
        start_mode = setup.get("start_mode", "standard")
        if start_mode not in START_MODES:
            start_mode = "standard"
        chess960_index = self._valid_saved_index(setup.get("chess960_index", 0), CHESS960_COUNT)
        if chess960_index < 0:
            chess960_index = 0
        opening_index = self._valid_saved_index(setup.get("opening_index", -1), len(self._openings))
        endgame_index = self._valid_saved_index(setup.get("endgame_index", -1), len(self._endgames))
        if start_mode == "opening" and opening_index < 0:
            start_mode = "standard"
        if start_mode == "endgame" and endgame_index < 0:
            start_mode = "standard"
        return {
            "level": level,
            "time_id": time_id,
            "start_mode": start_mode,
            "variant": "chess960" if session.chess960 else "standard",
            "chess960_index": chess960_index,
            "opening_index": opening_index,
            "endgame_index": endgame_index,
        }

    def _apply_restored_setup(self, setup):
        self._level_rating = setup["level"]
        self._time_id = setup["time_id"]
        self._start_mode = setup["start_mode"]
        self._variant = setup["variant"]
        self._chess960_index = setup["chess960_index"]
        self._opening_index = setup["opening_index"]
        self._endgame_index = setup["endgame_index"]

        self._level_slider.blockSignals(True)
        self._level_slider.setValue(self._level_rating)
        self._level_slider.blockSignals(False)
        self._update_level_display()
        self._time_combo.blockSignals(True)
        time_index = self._time_combo.findData(self._time_id)
        if time_index >= 0:
            self._time_combo.setCurrentIndex(time_index)
        self._time_combo.blockSignals(False)
        self._endgame_combo.blockSignals(True)
        if self._endgame_combo.count():
            selected = self._endgame_index if self._endgame_index >= 0 else 0
            self._endgame_combo.setCurrentIndex(selected)
        self._endgame_combo.blockSignals(False)
        for color in SIDE_ORDER:
            self._side_buttons[color].setChecked(color == self._session.human_color)
        self._sync_variant_ui()
        self._sync_start_mode()

    def restore_unfinished_game(self, snapshot):
        if self.has_unfinished_game() or not isinstance(snapshot, dict):
            return False
        session = PlaySession()
        if not session.restore_state(snapshot.get("session")):
            return False
        setup = self._parse_saved_setup(snapshot.get("setup"), session)
        if setup is None:
            return False

        self._cancel_engine()
        self._clock_timer.stop()
        self._session = session
        self._started = True
        self._engine_error = None
        self._pending_token = 0
        self._game_id += 1
        self._recorded_game_id = None
        self._apply_restored_setup(setup)

        self.board.set_chess960(self._session.chess960)
        self.board.set_start_fen(self._session.start_fen)
        self.board.set_paused(True)
        self.board.set_interactive(True, self._session.human_color)
        self._sync_views()
        self._update_panel_state()
        return True

    def _record_finished_game(self, reason):
        if self._recorded_game_id == self._game_id:
            return
        self._recorded_game_id = self._game_id
        session = self._session
        chess960 = bool(session.chess960 or self._variant == "chess960")
        append_game_record(
            result_kind=session.result_kind,
            reason=reason,
            human_color="white" if session.human_color == WHITE else "black",
            variant="chess960" if chess960 else "standard",
            mode="standard" if chess960 else self._start_mode,
            level=self._level_rating,
            move_count=len(session.moves),
            pgn=self._pgn(),
            time_control=self._time_control(),
            base_dir=self._storage_base_dir,
        )

    def _board_end_reason(self):
        board = self._session.board
        if self._session.result_kind == "draw":
            if board.is_stalemate():
                return "stalemate"
            if board.is_insufficient_material():
                return "insufficient"
            if board.is_fivefold_repetition() or board.is_repetition(3):
                return "repetition"
            if board.is_seventyfive_moves():
                return "fifty_moves"
            return "other"
        if board.is_checkmate():
            return "checkmate"
        return "other"

    def _rematch(self):
        if not self._session.game_over:
            return
        self._prepare_game()
        self._start_game()

    def _update_panel_state(self):
        self._setup_section.setVisible(not self._started)
        self._game_section.setVisible(self._started)
        self._moves_section.setVisible(self._started)
        self._panel_nav.setVisible(self._started)
        self._update_identity()
        self._update_clock_labels()
        self._update_buttons()

    def _thinking(self):
        return self._pending_token != 0

    def _update_status(self):
        session = self._session
        error = self._engine_error
        show = self._started and not session.game_over and error is not None
        self._status_band.setVisible(show)
        self._status_icon.setVisible(show)
        self._status_text.setVisible(show)
        if show:
            tint = danger_color(self._theme)
            self._status_icon.setPixmap(
                action_icon(self._theme, "x", size=16, color=tint).pixmap(16, 16)
            )
            self._status_text.setText(t("play_engine_error", self._language, error=error))

    def _result_full_key(self, kind):
        return _RESULT_TEXT_KEYS.get(kind, "play_result_lose")

    def _result_icon(self, kind, size=16):
        name, token = _RESULT_ICONS.get(kind, ("x", "danger"))
        tint = token_color(self._theme, token)
        return action_icon(self._theme, name, size=size, color=tint).pixmap(size, size)

    def _sync_views(self, animate=False):
        moves = self._session.moves
        self.board.clear_selection()
        self.board.set_moves(moves, animate=animate)
        if moves:
            self._move_list.set_moves(self._pgn())
            self._move_list.set_current_ply(len(moves))
        else:
            self._move_list.clear()

    def _pgn(self):
        session = self._session
        game = game_from_moves(
            session.start_fen,
            session.moves,
            chess960=session.chess960,
        )
        return str(game)

    def _time_control(self):
        for control in PLAY_TIME_CONTROLS:
            if control["id"] == self._time_id:
                return control
        return PLAY_TIME_CONTROLS[0]

    def _time_text(self, control):
        if control["base"] is None:
            return ""
        return f"{control['base'] // 60}+{control['increment']}"

    def _selected_opening(self):
        if 0 <= self._opening_index < len(self._openings):
            return self._openings[self._opening_index]
        return None

    def _selected_endgame(self):
        if 0 <= self._endgame_index < len(self._endgames):
            return self._endgames[self._endgame_index]
        return None

    def _on_variant_id_clicked(self, button_id):
        variant = VARIANTS[button_id]
        if variant == self._variant:
            return
        self._variant = variant
        self._sync_variant_ui()
        self._prepare_game()

    def _on_variant_clicked(self, variant):
        if variant not in VARIANTS:
            return
        self._variant_group.button(VARIANTS.index(variant)).click()

    def _sync_variant_ui(self):
        for variant, button in self._variant_buttons.items():
            button.setChecked(variant == self._variant)
        self._standard_block.setVisible(self._variant == "standard")
        self._chess960_block.setVisible(self._variant == "chess960")
        self._update_chess960_card()

    def _update_chess960_card(self):
        board = RulesBoard(chess960_start_fen(self._chess960_index), chess960=True)
        codes = []
        for file in range(8):
            piece = board.piece_at(square(file, 0))
            if piece is not None:
                codes.append("w" + piece.symbol().upper())
        self._chess960_rank.set_pieces(self._piece_set, codes)
        self._chess960_spin.blockSignals(True)
        self._chess960_spin.setValue(self._chess960_index)
        self._chess960_spin.blockSignals(False)

    def _load_960(self):
        self._chess960_spin.interpretText()
        self._chess960_index = int(self._chess960_spin.value())
        self._update_chess960_card()
        if self._variant == "chess960":
            self._prepare_game()

    def _sync_start_mode(self):
        for mode, button in self._mode_buttons.items():
            button.setChecked(mode == self._start_mode)
        self._opening_card.setVisible(self._start_mode == "opening")
        self._endgame_combo.setVisible(self._start_mode == "endgame")
        self._update_opening_card()

    def _update_opening_card(self):
        opening = self._selected_opening()
        if opening is None:
            name = t("play_opening_none", self._language)
            meta = t("play_opening_hint", self._language)
        else:
            name = opening_display_name(opening, self._language)
            meta = _shorten(opening_san(opening))
        self._opening_name.setText(name)
        self._opening_meta.setText(meta)

    def _sync_clock_timer(self):
        if not self.isVisible() or not self._started or not self._session.clock_should_run():
            self._clock_timer.stop()
            return
        if not self._clock_timer.isActive():
            self._session.start_clock(time.monotonic())
            self._clock_timer.start()

    def _on_clock_tick(self):
        flagged = self._session.tick(time.monotonic())
        if flagged is not None:
            self._session.timeout(flagged)
            self._after_game_end("timeout")
            return
        self._update_clock_labels()

    def _update_clock_labels(self):
        session = self._session
        visible = self._started and session.clock_enabled
        self._clock_row.setVisible(visible)
        if not visible:
            return
        running = not session.game_over and not session.paused
        active = (
            session.board.turn if running and (session.moves or session.clock_started) else None
        )
        times = {}
        low = {}
        for color in (WHITE, BLACK):
            remaining = session.clock_remaining[color]
            times[color] = PlaySession.format_clock(remaining)
            low[color] = (
                session.clock_started and remaining is not None and remaining <= CLOCK_LOW_SECONDS
            )
        self._clock.set_times(times, low)
        self._clock.set_running(active)

    def _toggle_pause(self):
        self._session.toggle_pause()
        if self._session.paused:
            self._clock_timer.stop()
        else:
            self._engine_error = None
            self._sync_clock_timer()
        self.board.set_paused(self._session.paused)
        self._update_pause_button()
        self._update_clock_labels()
        self._update_buttons()
        if (
            not self._session.paused
            and not self._session.game_over
            and self._session.board.turn != self._session.human_color
            and not self._thinking()
        ):
            self._start_engine()
        self._persist_unfinished()

    def _on_pause_clicked(self):
        session = self._session
        # A timed game whose clock has not begun yet: the button starts the
        # clock instead of pausing, so no time is lost before the first move.
        if session.clock_enabled and not session.moves and not session.clock_started:
            self._start_clock()
            return
        self._toggle_pause()

    def _start_clock(self):
        self._session.start_clock_early()
        self._sync_clock_timer()
        self._update_clock_labels()
        self._update_buttons()
        self._persist_unfinished()

    def _clock_waiting_to_start(self):
        session = self._session
        return session.clock_enabled and not session.moves and not session.clock_started

    def _set_icon_button_label(self, button, label):
        button.setText("")
        button.setAccessibleName(label)

    def _update_pause_button(self):
        if self._clock_waiting_to_start():
            key = "play_start"
            icon = "play"
        else:
            key = "play_resume" if self._session.paused else "play_pause"
            icon = "resume" if self._session.paused else "pause"
        self._set_icon_button_label(self._btn_pause, t(key, self._language))
        self._btn_pause.setIcon(action_icon(self._theme, icon))
        self._btn_pause.setIconSize(QSize(18, 18))

    def _on_time_changed(self, _index):
        time_id = self._time_combo.currentData()
        if time_id and time_id != self._time_id:
            self._time_id = time_id
            self._prepare_game()

    def _on_side_id_clicked(self, button_id):
        if not 0 <= button_id < len(SIDE_ORDER):
            return
        color = SIDE_ORDER[button_id]
        if color == self._session.human_color:
            return
        self._session.human_color = color
        self._prepare_game()

    def _on_mode_id_clicked(self, button_id):
        if not 0 <= button_id < len(START_MODES):
            return
        mode = START_MODES[button_id]
        if mode == self._start_mode:
            return
        if mode == "opening" and self._selected_opening() is None:
            if not self._choose_opening():
                self._sync_start_mode()
            return
        self._start_mode = mode
        if mode == "endgame" and self._selected_endgame() is None:
            self._endgame_combo.blockSignals(True)
            if self._endgame_combo.count():
                self._endgame_combo.setCurrentIndex(0)
                self._endgame_index = 0
            self._endgame_combo.blockSignals(False)
        self._sync_start_mode()
        self._prepare_game()

    def _choose_opening(self):
        current = self._selected_opening()
        opening = choose_opening_dialog(
            self,
            self._openings,
            self._language,
            piece_set=self._piece_set,
            board_theme=self._board_theme,
            selected_name=current["name"] if current is not None else None,
        )
        if opening is None:
            return False
        index = next(
            (
                candidate_index
                for candidate_index, candidate in enumerate(self._openings)
                if candidate["name"] == opening["name"]
            ),
            None,
        )
        if index is None:
            return False
        self._opening_index = index
        self._start_mode = "opening"
        self._sync_start_mode()
        self._prepare_game()
        return True

    def _on_endgame_changed(self, index):
        if index < 0:
            return
        self._endgame_index = index
        if self._start_mode == "endgame":
            self._prepare_game()

    def _on_level_changed(self, value):
        rating = clamp_play_rating(int(round(value / PLAY_RATING_STEP)) * PLAY_RATING_STEP)
        if rating != value:
            self._level_slider.blockSignals(True)
            self._level_slider.setValue(rating)
            self._level_slider.blockSignals(False)
        self._level_rating = rating
        self._update_level_display()

    def _update_level_display(self):
        self._level_value.setText(str(self._level_rating))

    def _on_move_requested(self, from_square, to_square):
        session = self._session
        if not self._started or session.paused or session.game_over or self._thinking():
            return
        if session.board.turn != session.human_color:
            return

        move = Move(from_square, to_square)
        piece = session.board.piece_at(from_square)
        if piece is not None and piece.piece_type == PAWN and square_rank(to_square) in (0, 7):
            promotion = self.board.promotion_choice(to_square, piece.color)
            if promotion is None:
                self.board.clear_selection()
                return
            move = Move(from_square, to_square, promotion=promotion)

        if move not in session.board.legal_moves and session.chess960:
            castling = session.board.castling_move(from_square, to_square)
            if castling is not None:
                move = castling
        if move not in session.board.legal_moves:
            self.board.clear_selection()
            return
        self._push_move(move)

    def _push_move(self, move):
        self._start_game()
        self._session.push(move)
        self._sync_clock_timer()
        self._update_clock_labels()
        self._sync_views(animate=True)
        if self._finish_if_over():
            return
        self._persist_unfinished()
        if self._session.board.turn != self._session.human_color:
            self._start_engine()
        else:
            self._update_buttons()

    def _start_engine(self):
        self._engine_error = None
        worker = self._ensure_engine_worker()
        self._pending_token = worker.request(
            self._session.board.fen(),
            self._level_rating,
            self._game_id,
            self._session.chess960,
        )
        self._update_buttons()

    def _ensure_engine_worker(self):
        worker = self._engine_worker
        if worker is None or not worker.isRunning():
            worker = PlayEngineWorker(self._language, self)
            worker.move_ready.connect(self._on_engine_move)
            worker.failed.connect(self._on_engine_failed)
            worker.finished.connect(self._on_engine_finished)
            self._engine_worker = worker
            worker.start()
        return worker

    def _warm_engine(self):
        if self._engine_error is not None:
            return
        self._ensure_engine_worker().warmup()

    def _on_engine_move(self, token, uci):
        if token != self._pending_token:
            return
        self._pending_token = 0
        if self._session.game_over:
            self._update_buttons()
            return
        try:
            move = Move.from_uci(uci)
        except ValueError:
            self._update_buttons()
            return
        if move not in self._session.board.legal_moves:
            self._update_buttons()
            return
        self._session.push(move)
        self._sync_clock_timer()
        self._update_clock_labels()
        self._sync_views(animate=True)
        if self._finish_if_over():
            return
        self._persist_unfinished()
        self._update_buttons()

    def _on_engine_failed(self, token, error):
        if token != self._pending_token:
            return
        self._pending_token = 0
        self._engine_error = error
        self._clock_timer.stop()
        self._update_clock_labels()
        self._update_buttons()
        QMessageBox.warning(
            self,
            t("app_title", self._language),
            t("play_engine_error", self._language, error=error),
        )

    def _on_engine_finished(self):
        worker = self.sender()
        if worker is self._engine_worker:
            self._engine_worker = None
            self._pending_token = 0
        worker.deleteLater()
        self._update_buttons()

    def _finish_if_over(self):
        if not self._session.finish_if_over():
            return False
        self._after_game_end(self._board_end_reason())
        return True

    def _after_game_end(self, reason="other"):
        self._record_finished_game(reason)
        self._clock_timer.stop()
        clear_unfinished_game(self._storage_base_dir)
        self._update_clock_labels()
        self.board.clear_selection()
        self._update_buttons()
        self.game_finished.emit(self._session.result_kind)

    def _undo(self):
        session = self._session
        if self._thinking() or session.game_over or session.paused:
            return
        if not session.undo():
            return
        self._engine_error = None
        self._sync_views()
        self._sync_clock_timer()
        self._update_clock_labels()
        self._update_buttons()
        self._persist_unfinished()
        if session.board.turn != session.human_color:
            self._start_engine()

    def _end_game(self, finish, reason):
        if self._session.game_over:
            return
        self._cancel_engine()
        finish()
        self._after_game_end(reason)

    def _resign(self):
        self._end_game(self._session.resign, "resign")

    def _draw(self):
        self._end_game(self._session.draw, "agreement")

    def _import_to_analysis(self):
        if self._session.moves:
            self.analysis_requested.emit(self._pgn())

    def _update_buttons(self):
        session = self._session
        thinking = self._thinking()
        self._btn_undo.setEnabled(
            self._started
            and session.can_undo()
            and not thinking
            and not session.game_over
            and not session.paused
        )
        can_end = self._started and bool(session.moves) and not session.game_over
        self._btn_draw.setEnabled(can_end)
        self._btn_resign.setEnabled(can_end)
        can_control = bool(session.moves) or session.clock_enabled or session.paused
        self._btn_pause.setEnabled(
            self._started and not session.game_over and not thinking and can_control
        )
        over = session.game_over
        self._action_row.setVisible(not over)
        self._result_area.setVisible(over)
        if over:
            self._result_text.setText(t(self._result_full_key(session.result_kind), self._language))
            self._result_icon_label.setPixmap(self._result_icon(session.result_kind, size=28))
        self._btn_import.setEnabled(bool(session.moves))
        self._update_pause_button()
        self._update_status()

    def set_theme(self, theme):
        self._theme = theme
        self.board.set_theme(theme)
        self.board.set_frame_color(token_color(theme, "bw_board_frame"))
        self._move_list.set_theme(theme)
        self._apply_icons()

    def set_piece_set(self, name):
        self._piece_set = name
        self.board.set_piece_set(name)
        self._refresh_setup_icons()
        self._update_chess960_card()

    def set_board_theme(self, name):
        self._board_theme = name
        self.board.set_board_theme(name)

    def reset(self):
        self._session.human_color = WHITE
        self._level_rating = PLAY_RATING_DEFAULT
        self._time_id = DEFAULT_PLAY_TIME
        self._start_mode = "standard"
        self._variant = "standard"
        self._opening_index = -1
        self._endgame_index = -1
        self._side_buttons[WHITE].setChecked(True)
        self._side_buttons[BLACK].setChecked(False)
        self._level_slider.blockSignals(True)
        self._level_slider.setValue(PLAY_RATING_DEFAULT)
        self._level_slider.blockSignals(False)
        self._update_level_display()
        self._time_combo.blockSignals(True)
        time_index = self._time_combo.findData(DEFAULT_PLAY_TIME)
        self._time_combo.setCurrentIndex(max(0, time_index))
        self._time_combo.blockSignals(False)
        self._endgame_combo.blockSignals(True)
        if self._endgame_combo.count():
            self._endgame_combo.setCurrentIndex(0)
        self._endgame_combo.blockSignals(False)
        self._sync_start_mode()
        self._prepare_game()

    def _cancel_engine(self):
        self._pending_token = 0
        if self._engine_worker is not None:
            self._engine_worker.cancel()

    def _stop_engine_worker(self):
        worker, self._engine_worker = self._engine_worker, None
        self._pending_token = 0
        if worker is not None:
            worker.stop()
            worker.wait(5000)

    def shutdown(self):
        self._stop_engine_worker()

    def showEvent(self, event):
        super().showEvent(event)
        self._sync_clock_timer()
        self._update_status()

    def hideEvent(self, event):
        if self.has_unfinished_game():
            self.suspend_active_game()
        else:
            self._clock_timer.stop()
        super().hideEvent(event)

    def retranslate(self, language):
        self._language = language
        self.board.retranslate(language)

        self._side_buttons[WHITE].setAccessibleName(t("play_side_white", language))
        self._side_buttons[BLACK].setAccessibleName(t("play_side_black", language))
        side_index = 0 if self._session.human_color == WHITE else 1
        for index, color in enumerate(SIDE_ORDER):
            self._side_buttons[color].setChecked(index == side_index)

        self._level_slider.blockSignals(True)
        self._level_slider.setValue(self._level_rating)
        self._level_slider.blockSignals(False)

        self._time_combo.blockSignals(True)
        self._time_combo.clear()
        for control in PLAY_TIME_CONTROLS:
            self._time_combo.addItem(self._time_text(control), control["id"])
        time_index = self._time_combo.findData(self._time_id)
        self._time_combo.setCurrentIndex(max(0, time_index))
        self._time_combo.blockSignals(False)
        self._refresh_time_icons()
        self._time_combo.setAccessibleName(t("play_time_label", language))

        self._endgame_combo.blockSignals(True)
        self._endgame_combo.clear()
        for endgame in self._endgames:
            self._endgame_combo.addItem(t("play_endgame_" + endgame["id"], language), endgame["id"])
        endgame_index = self._endgame_index
        if endgame_index < 0 and self._endgame_combo.count():
            endgame_index = 0
        self._endgame_combo.setCurrentIndex(
            max(0, min(endgame_index, self._endgame_combo.count() - 1))
        )
        if self._start_mode == "endgame":
            self._endgame_index = endgame_index
        self._endgame_combo.blockSignals(False)

        for mode, key in (
            ("standard", "play_start_standard"),
            ("opening", "play_start_opening"),
            ("endgame", "play_start_endgame"),
        ):
            self._mode_buttons[mode].setText(t(key, language))

        for variant, button in self._variant_buttons.items():
            label = t("play_variant_" + variant, language)
            button.setText(label)
            button.setAccessibleName(label)

        self._level_label.setText(t("play_level_label", language))
        self._start_label.setAccessibleName(t("play_start_position_label", language))
        self._chess960_label.setAccessibleName(t("play_960_label", language))
        self._btn_choose_opening.setText(t("play_choose_opening", language))
        self._btn_load_960.setText(t("variant_load_setup", language))
        self._btn_start.setText(t("play_start", language))
        self._set_icon_button_label(self._btn_leave, t("play_leave_game", language))
        self._btn_rematch.setText(t("play_new_game", language))
        self._set_icon_button_label(self._btn_undo, t("play_undo", language))
        self._btn_draw.setText("½")
        self._btn_draw.setAccessibleName(t("play_draw", language))
        self._set_icon_button_label(self._btn_resign, t("play_resign", language))
        self._btn_import.setText(t("play_import", language))
        self._opponent_name.setText(t("play_opponent_name", language))
        self._clock.setAccessibleName(
            t("play_clock_white", language) + " / " + t("play_clock_black", language)
        )

        self._sync_start_mode()
        self._sync_variant_ui()
        self._update_pause_button()
        self._update_level_display()
        self._update_clock_labels()
        self._update_identity()
        self._update_buttons()
