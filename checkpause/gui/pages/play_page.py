import random
import time

import chess
import chess.pgn
from PySide6.QtCore import QSize, Qt, QTimer, Signal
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
    play_rating_tier,
)
from checkpause.core.endgames import load_endgames
from checkpause.core.openings import load_openings, opening_display_name, opening_san
from checkpause.core.play_session import PlaySession
from checkpause.gui.icons import action_icon
from checkpause.gui.layouts import BoardWorkspace
from checkpause.gui.opening_picker import choose_opening_dialog
from checkpause.gui.theme import LIGHT, danger_color
from checkpause.gui.widgets.board import BoardWidget
from checkpause.gui.widgets.move_list import MoveListWidget
from checkpause.gui.workers import PlayEngineWorker
from checkpause.i18n import t

CLOCK_TICK_MS = 100

START_MODES = ("standard", "opening", "endgame")
VARIANTS = ("standard", "chess960")
CHESS960_COUNT = 960
SIDE_ORDER = (chess.WHITE, chess.BLACK)


def _shorten(text, limit=48):
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


class PlayPage(QWidget):
    analysis_requested = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._language = "zh-CN"
        self._theme = LIGHT
        self._level_rating = PLAY_RATING_DEFAULT
        self._time_id = DEFAULT_PLAY_TIME
        self._start_mode = "standard"
        self._variant = "standard"
        self._setup_open = True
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
        self._clock_active = "unset"
        self._started = False

        self._clock_timer = QTimer(self)
        self._clock_timer.setInterval(CLOCK_TICK_MS)
        self._clock_timer.timeout.connect(self._on_clock_tick)

        self.board = BoardWidget()
        self.board.move_requested.connect(self._on_move_requested)
        self._move_list = MoveListWidget()
        self._move_list.ply_selected.connect(self.board.goto)
        self.board.index_changed.connect(self._move_list.set_current_ply)

        workspace = BoardWorkspace(self.board, self._build_panel())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(workspace)

        self._apply_icons()
        self.retranslate(self._language)
        self._prepare_game()

    def _apply_icons(self):
        for button, name, on_accent in (
            (self._btn_start, "play", True),
            (self._btn_undo, "undo", False),
            (self._btn_rematch, "reset", False),
            (self._btn_import, "import", False),
            (self._btn_leave, "exit", False),
        ):
            button.setIcon(action_icon(self._theme, name, on_accent=on_accent))
            button.setIconSize(QSize(16, 16))
        self._btn_resign.setIcon(action_icon(self._theme, "flag", color=danger_color(self._theme)))
        self._btn_resign.setIconSize(QSize(16, 16))
        self._btn_choose_opening.setIcon(action_icon(self._theme, "list"))
        self._btn_choose_opening.setIconSize(QSize(14, 14))
        self._btn_shuffle_960.setIcon(action_icon(self._theme, "reset"))
        self._btn_shuffle_960.setIconSize(QSize(14, 14))
        self._update_pause_button()

    def _build_panel(self):
        panel = QWidget()
        layout = QVBoxLayout(panel)

        self._clock_white = QLabel()
        self._clock_black = QLabel()
        for clock in (self._clock_white, self._clock_black):
            clock_font = clock.font()
            clock_font.setPointSize(clock_font.pointSize() + 2)
            clock_font.setBold(True)
            clock.setFont(clock_font)
            clock.setProperty("clockActive", False)
        clock_row = QHBoxLayout()
        clock_row.addWidget(self._clock_white)
        clock_row.addStretch(1)
        clock_row.addWidget(self._clock_black)
        self._clock_row = QWidget()
        self._clock_row.setLayout(clock_row)

        self._status_label = QLabel()
        self._status_label.setWordWrap(True)

        self._summary_label = QLabel()
        self._summary_label.setWordWrap(True)
        self._btn_leave = QPushButton()
        self._btn_leave.clicked.connect(self._leave_game)
        summary_row = QHBoxLayout()
        summary_row.setContentsMargins(0, 0, 0, 0)
        summary_row.addWidget(self._summary_label, 1)
        self._summary_row = QWidget()
        self._summary_row.setLayout(summary_row)

        self._setup_section = self._build_setup_section()

        self._btn_pause = QPushButton()
        self._btn_pause.clicked.connect(self._on_pause_clicked)
        self._btn_undo = QPushButton()
        self._btn_undo.clicked.connect(self._undo)
        self._btn_resign = QPushButton()
        self._btn_resign.setObjectName("dangerButton")
        self._btn_resign.clicked.connect(self._resign)
        self._btn_rematch = QPushButton()
        self._btn_rematch.clicked.connect(self._rematch)
        self._btn_import = QPushButton()
        self._btn_import.clicked.connect(self._import_to_analysis)

        primary_actions = QHBoxLayout()
        primary_actions.addWidget(self._btn_pause)
        primary_actions.addWidget(self._btn_undo)
        primary_actions.addWidget(self._btn_resign)
        secondary_actions = QHBoxLayout()
        secondary_actions.addWidget(self._btn_rematch)
        secondary_actions.addWidget(self._btn_import)
        secondary_actions.addWidget(self._btn_leave)
        actions = QVBoxLayout()
        actions.setContentsMargins(0, 0, 0, 0)
        actions.addLayout(primary_actions)
        actions.addLayout(secondary_actions)
        self._action_row = QWidget()
        self._action_row.setLayout(actions)

        layout.addWidget(self._clock_row)
        layout.addWidget(self._status_label)
        layout.addWidget(self._summary_row)
        layout.addWidget(self._setup_section)
        layout.addWidget(self._action_row)
        layout.addWidget(self._move_list, 1)
        self.panel = panel
        return panel

    def _build_setup_section(self):
        card = QWidget()
        card.setObjectName("panelCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)
        self._setup_layout = layout

        self._setup_title = QLabel()
        self._setup_title.setObjectName("setupTitle")
        layout.addWidget(self._setup_title)

        self._variant_headers = {}
        for variant in VARIANTS:
            button, title, summary = self._build_variant_header(variant)
            self._variant_headers[variant] = (button, title, summary)
            layout.addWidget(button)

        self._setup_body = self._build_setup_body()
        layout.addWidget(self._setup_body)
        return card

    def _build_variant_header(self, variant):
        button = QPushButton()
        button.setObjectName("modeHeader")
        button.setCheckable(True)
        button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        button.setMinimumHeight(48)
        button.clicked.connect(lambda _checked=False, name=variant: self._on_variant_clicked(name))
        row = QVBoxLayout(button)
        row.setContentsMargins(12, 6, 12, 6)
        row.setSpacing(1)
        title = QLabel()
        title.setObjectName("modeHeaderTitle")
        title.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        summary = QLabel()
        summary.setObjectName("modeHeaderSummary")
        summary.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        summary.setWordWrap(True)
        row.addWidget(title)
        row.addWidget(summary)
        return button, title, summary

    def _build_setup_body(self):
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 2, 0, 0)
        layout.setSpacing(12)

        self._side_label = QLabel()
        self._side_label.setObjectName("fieldLabel")
        self._time_label = QLabel()
        self._time_label.setObjectName("fieldLabel")
        self._side_buttons = {}
        self._side_group = QButtonGroup(self)
        self._side_group.setExclusive(True)
        side_segments = self._build_side_segments()

        self._time_combo = QComboBox()
        self._time_combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._time_combo.currentIndexChanged.connect(self._on_time_changed)

        fields = QGridLayout()
        fields.setHorizontalSpacing(12)
        fields.setVerticalSpacing(6)
        fields.addWidget(self._side_label, 0, 0)
        fields.addWidget(self._time_label, 0, 1)
        fields.addWidget(side_segments, 1, 0)
        fields.addWidget(self._time_combo, 1, 1)
        fields.setColumnStretch(0, 1)
        fields.setColumnStretch(1, 1)
        layout.addLayout(fields)

        self._level_label = QLabel()
        self._level_label.setObjectName("fieldLabel")
        self._level_value = QLabel()
        self._level_value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self._level_value.setMinimumWidth(44)
        level_row = QHBoxLayout()
        level_row.addWidget(self._level_label)
        level_row.addStretch(1)
        level_row.addWidget(self._level_value)
        layout.addLayout(level_row)

        self._level_slider = QSlider(Qt.Orientation.Horizontal)
        self._level_slider.setRange(PLAY_RATING_MIN, PLAY_RATING_MAX)
        self._level_slider.setSingleStep(PLAY_RATING_STEP)
        self._level_slider.setPageStep(PLAY_RATING_STEP * 2)
        self._level_slider.setValue(self._level_rating)
        self._level_slider.valueChanged.connect(self._on_level_changed)
        layout.addWidget(self._level_slider)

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
        layout.addWidget(self._chess960_label)

        card = QWidget()
        card.setObjectName("positionCard")
        row = QHBoxLayout(card)
        row.setContentsMargins(12, 10, 12, 10)
        row.setSpacing(10)

        text = QVBoxLayout()
        text.setSpacing(2)
        self._chess960_name = QLabel()
        self._chess960_name.setObjectName("positionName")
        self._chess960_name.setWordWrap(True)
        self._chess960_meta = QLabel()
        self._chess960_meta.setObjectName("positionMeta")
        self._chess960_meta.setWordWrap(True)
        text.addWidget(self._chess960_name)
        text.addWidget(self._chess960_meta)

        self._btn_shuffle_960 = QPushButton()
        self._btn_shuffle_960.clicked.connect(self._shuffle_960)
        row.addLayout(text, 1)
        row.addWidget(self._btn_shuffle_960, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(card)
        return block

    def _build_side_segments(self):
        container = QWidget()
        container.setObjectName("segmentedControl")
        row = QHBoxLayout(container)
        row.setContentsMargins(3, 3, 3, 3)
        row.setSpacing(3)
        for button_id, color in enumerate(SIDE_ORDER):
            button = QPushButton()
            button.setCheckable(True)
            button.setObjectName("segmentButton")
            button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            self._side_group.addButton(button, button_id)
            self._side_buttons[color] = button
            row.addWidget(button)
        self._side_group.idClicked.connect(self._on_side_id_clicked)
        return container

    def _build_mode_segments(self):
        container = QWidget()
        container.setObjectName("segmentedControl")
        row = QHBoxLayout(container)
        row.setContentsMargins(3, 3, 3, 3)
        row.setSpacing(3)
        for button_id, mode in enumerate(START_MODES):
            button = QPushButton()
            button.setCheckable(True)
            button.setObjectName("segmentButton")
            button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            self._mode_group.addButton(button, button_id)
            self._mode_buttons[mode] = button
            row.addWidget(button)
        self._mode_group.idClicked.connect(self._on_mode_id_clicked)
        return container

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
        if self._variant == "chess960":
            start_board = chess.Board.from_chess960_pos(self._chess960_index)
            start_fen = start_board.fen()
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
        self._update_mode_summaries()

    def _start_game(self):
        if self._started:
            return
        self._started = True
        self.board.set_interactive(True, self._session.human_color)
        self._update_panel_state()
        self._sync_clock_timer()
        if self._session.board.turn != self._session.human_color:
            self._start_engine()

    def _leave_game(self):
        session = self._session
        if self._started and not session.game_over and session.can_undo():
            answer = QMessageBox.question(
                self,
                t("app_title", self._language),
                t("play_leave_confirm", self._language),
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        self._prepare_game()

    def _rematch(self):
        if not self._session.game_over:
            return
        if self._variant == "chess960":
            self._shuffle_960()
        else:
            self._prepare_game()
        self._start_game()

    def _update_panel_state(self):
        self._setup_section.setVisible(not self._started)
        self._summary_row.setVisible(self._started)
        self._action_row.setVisible(self._started)
        self._update_summary()
        self._update_clock_labels()
        self._update_buttons()

    def _update_summary(self):
        tier = t("play_level_" + play_rating_tier(self._level_rating), self._language)
        side_key = (
            "play_side_white" if self._session.human_color == chess.WHITE else "play_side_black"
        )
        parts = [
            t(side_key, self._language),
            t("play_time_" + self._time_control()["id"], self._language),
            tier,
        ]
        endgame = self._selected_endgame() if self._start_mode == "endgame" else None
        opening = self._selected_opening() if self._start_mode == "opening" else None
        if self._session.chess960:
            parts.append(t("play_960_summary", self._language, index=self._chess960_index))
        elif endgame is not None:
            parts.append(t("play_endgame_" + endgame["id"], self._language))
        elif opening is not None:
            parts.append(opening_display_name(opening, self._language))
        self._summary_label.setText(" · ".join(parts))

    def _thinking(self):
        return self._pending_token != 0

    def _update_status(self):
        session = self._session
        thinking = self._thinking()
        if session.result_kind is not None:
            text = t("play_result_" + session.result_kind, self._language)
        elif self._engine_error is not None:
            text = t("play_engine_error", self._language, error=self._engine_error)
        elif not self._started:
            text = ""
        elif session.paused:
            text = t("play_status_paused", self._language)
        elif thinking:
            text = t("play_status_engine_thinking", self._language)
        else:
            text = t("play_status_your_turn", self._language)
        self._status_label.setText(text)
        self._status_label.setVisible(bool(text))
        self._set_property(self._status_label, "emphasis", bool(session.result_kind))

    def _set_property(self, widget, name, value):
        widget.setProperty(name, value)
        widget.style().unpolish(widget)
        widget.style().polish(widget)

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
        return str(chess.pgn.Game.from_board(self._session.board))

    def _time_control(self):
        for control in PLAY_TIME_CONTROLS:
            if control["id"] == self._time_id:
                return control
        return PLAY_TIME_CONTROLS[0]

    def _selected_opening(self):
        if 0 <= self._opening_index < len(self._openings):
            return self._openings[self._opening_index]
        return None

    def _selected_endgame(self):
        if 0 <= self._endgame_index < len(self._endgames):
            return self._endgames[self._endgame_index]
        return None

    def _on_variant_clicked(self, variant):
        if variant not in VARIANTS:
            return
        if variant == self._variant:
            self._setup_open = not self._setup_open
            self._sync_variant_ui()
            return
        self._variant = variant
        self._setup_open = True
        self._sync_variant_ui()
        self._prepare_game()

    def _sync_variant_ui(self):
        reveal = self._setup_open
        for variant, (button, _title, _summary) in self._variant_headers.items():
            button.setChecked(variant == self._variant and reveal)
        self._standard_block.setVisible(self._variant == "standard")
        self._chess960_block.setVisible(self._variant == "chess960")
        self._setup_body.setVisible(reveal)
        if reveal:
            self._setup_layout.removeWidget(self._setup_body)
            self._setup_layout.insertWidget(
                2 if self._variant == "standard" else 3, self._setup_body
            )
        self._update_chess960_card()
        self._update_mode_summaries()

    def _update_mode_summaries(self):
        side_key = (
            "play_side_white" if self._session.human_color == chess.WHITE else "play_side_black"
        )
        tier = t("play_level_" + play_rating_tier(self._level_rating), self._language)
        base = [
            t(side_key, self._language),
            t("play_time_" + self._time_control()["id"], self._language),
            tier,
        ]
        for variant, (_button, _title, summary) in self._variant_headers.items():
            parts = list(base)
            if variant == "chess960":
                parts.append(t("play_960_summary", self._language, index=self._chess960_index))
            else:
                endgame = self._selected_endgame() if self._start_mode == "endgame" else None
                opening = self._selected_opening() if self._start_mode == "opening" else None
                if endgame is not None:
                    parts.append(t("play_endgame_" + endgame["id"], self._language))
                elif opening is not None:
                    parts.append(opening_display_name(opening, self._language))
                else:
                    parts.append(t("play_start_standard", self._language))
            summary.setText(" · ".join(parts))

    def _update_chess960_card(self):
        board = chess.Board.from_chess960_pos(self._chess960_index)
        back_rank = []
        for file in range(8):
            piece = board.piece_at(chess.square(file, 0))
            back_rank.append(piece.symbol().upper() if piece is not None else "?")
        self._chess960_name.setText(t("play_960_name", self._language, index=self._chess960_index))
        self._chess960_meta.setText(t("play_960_meta", self._language, layout=" ".join(back_rank)))

    def _shuffle_960(self):
        previous = self._chess960_index
        index = random.randrange(CHESS960_COUNT)
        if index == previous:
            index = (index + 1) % CHESS960_COUNT
        self._chess960_index = index
        self._update_chess960_card()
        self._update_mode_summaries()
        if self._variant == "chess960":
            self._prepare_game()

    def _chess960_castling_move(self, from_square, to_square):
        board = self._session.board
        piece = board.piece_at(from_square)
        if piece is None or piece.piece_type != chess.KING:
            return None
        rank = chess.square_rank(from_square)
        if to_square not in (chess.square(6, rank), chess.square(2, rank)):
            return None
        for move in board.legal_moves:
            if move.from_square != from_square or not board.is_castling(move):
                continue
            if board.is_kingside_castling(move) and to_square == chess.square(6, rank):
                return move
            if board.is_queenside_castling(move) and to_square == chess.square(2, rank):
                return move
        return None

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
            self._clock_timer.stop()
            self.board.clear_selection()
            self._update_buttons()
        self._update_clock_labels()

    def _update_clock_labels(self):
        session = self._session
        visible = self._started and session.clock_enabled
        self._clock_row.setVisible(visible)
        if not visible:
            return
        active = (
            None if session.game_over or session.paused or not session.moves else session.board.turn
        )
        active_changed = active != self._clock_active
        self._clock_active = active
        for color, label in (
            (chess.WHITE, self._clock_white),
            (chess.BLACK, self._clock_black),
        ):
            key = "play_clock_white" if color == chess.WHITE else "play_clock_black"
            label.setText(
                f"{t(key, self._language)} "
                f"{PlaySession.format_clock(session.clock_remaining[color])}"
            )
            if active_changed:
                self._set_property(label, "clockActive", color == active)

    def _toggle_pause(self):
        self._session.toggle_pause()
        if self._session.paused:
            self._clock_timer.stop()
        else:
            self._sync_clock_timer()
        self.board.set_paused(self._session.paused)
        self._update_pause_button()
        self._update_clock_labels()
        self._update_buttons()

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

    def _clock_waiting_to_start(self):
        session = self._session
        return session.clock_enabled and not session.moves and not session.clock_started

    def _update_pause_button(self):
        if self._clock_waiting_to_start():
            key = "play_start"
            icon = "play"
        else:
            key = "play_resume" if self._session.paused else "play_pause"
            icon = "resume" if self._session.paused else "pause"
        label = t(key, self._language)
        self._btn_pause.setText(label)
        self._btn_pause.setAccessibleName(label)
        self._btn_pause.setIcon(action_icon(self._theme, icon))
        self._btn_pause.setIconSize(QSize(16, 16))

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
        self._update_mode_summaries()

    def _on_move_requested(self, from_square, to_square):
        session = self._session
        if not self._started or session.paused or session.game_over or self._thinking():
            return
        if session.board.turn != session.human_color:
            return

        move = chess.Move(from_square, to_square)
        piece = session.board.piece_at(from_square)
        if (
            piece is not None
            and piece.piece_type == chess.PAWN
            and chess.square_rank(to_square) in (0, 7)
        ):
            promotion = self.board.promotion_choice(to_square, piece.color)
            if promotion is None:
                self.board.clear_selection()
                return
            move = chess.Move(from_square, to_square, promotion=promotion)

        if move not in session.board.legal_moves and session.chess960:
            castling = self._chess960_castling_move(from_square, to_square)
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
        self._sync_views(animate=True)
        if self._finish_if_over():
            return
        if self._session.board.turn != self._session.human_color:
            self._start_engine()
        else:
            self._update_buttons()

    def _start_engine(self):
        self._engine_error = None
        worker = self._engine_worker
        if worker is None or not worker.isRunning():
            worker = PlayEngineWorker(self._language, self)
            worker.move_ready.connect(self._on_engine_move)
            worker.failed.connect(self._on_engine_failed)
            worker.finished.connect(self._on_engine_finished)
            self._engine_worker = worker
            worker.start()
        self._pending_token = worker.request(
            self._session.board.fen(),
            self._level_rating,
            self._game_id,
            self._session.chess960,
        )
        self._update_buttons()

    def _on_engine_move(self, token, uci):
        if token != self._pending_token:
            return
        self._pending_token = 0
        if self._session.game_over:
            self._update_buttons()
            return
        try:
            move = chess.Move.from_uci(uci)
        except ValueError:
            self._update_buttons()
            return
        if move not in self._session.board.legal_moves:
            self._update_buttons()
            return
        self._session.push(move)
        self._sync_clock_timer()
        self._sync_views(animate=True)
        if self._finish_if_over():
            return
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
        self._clock_timer.stop()
        self._update_clock_labels()
        self.board.clear_selection()
        self._update_buttons()
        return True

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
        if session.board.turn != session.human_color:
            self._start_engine()

    def _resign(self):
        if self._session.game_over:
            return
        self._cancel_engine()
        self._session.resign()
        self._clock_timer.stop()
        self._update_clock_labels()
        self.board.clear_selection()
        self._update_buttons()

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
        self._btn_resign.setEnabled(self._started and bool(session.moves) and not session.game_over)
        can_control = bool(session.moves) or session.clock_enabled or session.paused
        self._btn_pause.setEnabled(
            self._started and not session.game_over and not thinking and can_control
        )
        self._btn_rematch.setVisible(session.game_over)
        self._btn_import.setEnabled(self._started and bool(session.moves))
        self._update_pause_button()
        self._update_status()

    def set_theme(self, theme):
        self._theme = theme
        self.board.set_theme(theme)
        self._move_list.set_theme(theme)
        self._apply_icons()

    def set_piece_set(self, name):
        self._piece_set = name
        self.board.set_piece_set(name)

    def set_board_theme(self, name):
        self._board_theme = name
        self.board.set_board_theme(name)

    def set_sound_enabled(self, enabled):
        self.board.set_sound_enabled(enabled)

    def set_sound_set(self, name):
        self.board.set_sound_set(name)

    def reset(self):
        self._session.human_color = chess.WHITE
        self._level_rating = PLAY_RATING_DEFAULT
        self._time_id = DEFAULT_PLAY_TIME
        self._start_mode = "standard"
        self._variant = "standard"
        self._setup_open = True
        self._opening_index = -1
        self._endgame_index = -1
        self._side_buttons[chess.WHITE].setChecked(True)
        self._side_buttons[chess.BLACK].setChecked(False)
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

    def hideEvent(self, event):
        self._clock_timer.stop()
        super().hideEvent(event)

    def retranslate(self, language):
        self._language = language
        self.board.retranslate(language)

        self._side_buttons[chess.WHITE].setText(t("play_side_white", language))
        self._side_buttons[chess.BLACK].setText(t("play_side_black", language))
        side_index = 0 if self._session.human_color == chess.WHITE else 1
        for index, color in enumerate(SIDE_ORDER):
            self._side_buttons[color].setChecked(index == side_index)

        self._level_slider.blockSignals(True)
        self._level_slider.setValue(self._level_rating)
        self._level_slider.blockSignals(False)

        self._time_combo.blockSignals(True)
        self._time_combo.clear()
        for control in PLAY_TIME_CONTROLS:
            self._time_combo.addItem(t("play_time_" + control["id"], language), control["id"])
        time_index = self._time_combo.findData(self._time_id)
        self._time_combo.setCurrentIndex(max(0, time_index))
        self._time_combo.blockSignals(False)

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

        for variant, (button, title, _summary) in self._variant_headers.items():
            label = t("play_variant_" + variant, language)
            title.setText(label)
            button.setAccessibleName(label)

        self._side_label.setText(t("play_side_label", language))
        self._level_label.setText(t("play_level_label", language))
        self._time_label.setText(t("play_time_label", language))
        self._start_label.setText(t("play_start_position_label", language))
        self._chess960_label.setText(t("play_960_label", language))
        self._setup_title.setText(t("play_setup_title", language))
        self._btn_choose_opening.setText(t("play_choose_opening", language))
        self._btn_shuffle_960.setText(t("play_960_shuffle", language))
        self._btn_start.setText(t("play_start", language))
        self._btn_leave.setText(t("play_leave_game", language))
        self._btn_rematch.setText(t("play_new_game", language))
        self._btn_undo.setText(t("play_undo", language))
        self._btn_resign.setText(t("play_resign", language))
        self._btn_import.setText(t("play_import", language))

        self._sync_start_mode()
        self._sync_variant_ui()
        self._update_pause_button()
        self._update_level_display()
        self._update_clock_labels()
        self._update_summary()
        self._update_buttons()
