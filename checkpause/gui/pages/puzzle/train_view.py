from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from checkpause.assets import DEFAULT_PIECE_SET
from checkpause.core.pieces import WHITE
from checkpause.gui.icons import action_icon, piece_pixmap
from checkpause.gui.layouts import BoardWorkspace
from checkpause.gui.pages.puzzle.shared import (
    _FloatingBackButton,
    _NoticeMixin,
)
from checkpause.gui.theme import LIGHT, token_color
from checkpause.gui.widgets.board import BoardWidget
from checkpause.gui.widgets.move_list import MoveListWidget
from checkpause.i18n import t


class _TrainView(_NoticeMixin, QWidget):
    back_requested = Signal()
    hint_requested = Signal()
    reveal_requested = Signal()
    next_requested = Signal()
    vote_requested = Signal(int)
    analysis_requested = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._language = "zh-CN"
        self._theme = LIGHT
        self._rating = None
        self._rating_delta_value = None
        self._puzzle_rating = None
        self.setObjectName("puzzleTrain")
        self._build_header()
        self._build_board()
        self._build_actions()
        self._build_vote()
        self._build_move_list()
        self._build_layout()
        self.set_line("")
        self.hide_result()

    def _build_header(self):
        self._btn_back = _FloatingBackButton(self)
        self._btn_back.clicked.connect(self.back_requested.emit)
        self._counter_label = QLabel()
        self._counter_label.setObjectName("puzzleCounterLabel")
        self._turn_text = ""
        self._turn_color = None
        self._status_state = "playing"
        self._piece_set = DEFAULT_PIECE_SET
        self._status_icon = QLabel()
        self._status_icon.setObjectName("puzzleStatusIcon")
        self._status_icon.setFixedSize(28, 28)
        self._status_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._rating_caption = QLabel()
        self._rating_caption.setObjectName("puzzleLadderCaption")
        self._rating_value = QLabel()
        self._rating_value.setObjectName("puzzleLadderValue")
        self._rating_delta = QLabel()
        self._rating_delta.setObjectName("puzzleLadderDelta")

        self._btn_analyze = QPushButton()
        self._btn_analyze.setObjectName("puzzleIconButton")
        self._btn_analyze.setFixedSize(30, 30)
        self._btn_analyze.setIconSize(QSize(18, 18))
        self._btn_analyze.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_analyze.clicked.connect(self._request_analysis)

        self._rating_chip = QWidget()
        chip_layout = QHBoxLayout(self._rating_chip)
        chip_layout.setContentsMargins(0, 0, 0, 0)
        chip_layout.setSpacing(6)
        chip_layout.addWidget(self._rating_caption)
        chip_layout.addWidget(self._rating_value)
        chip_layout.addWidget(self._rating_delta)
        self._rating_chip.setVisible(False)

        self._retry_count = QLabel()
        self._retry_count.setObjectName("puzzleRetryCount")
        self._retry_count.setVisible(False)

        self._prompt = QLabel()
        self._prompt.setObjectName("puzzleStatusSub")
        self._prompt.setWordWrap(True)
        self._notice = QLabel()
        self._notice.setObjectName("puzzleNotice")
        self._notice.setWordWrap(True)
        self._notice.setVisible(False)

    def _build_board(self):
        self.board = BoardWidget()
        self.board.set_edit_available(False)
        self.board.set_undo_visible(False)
        self.board.setMinimumWidth(360)
        self.board.set_flush_frame(token_color(self._theme, "bw_board_frame"), 0)
        self._nav_buttons = self.board.detach_navigation()
        self.board.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )

    def _build_actions(self):
        self._status_title = QLabel()
        self._status_title.setObjectName("puzzleStatusTitle")
        self._status_title.setWordWrap(True)
        self._result_detail = QLabel()
        self._result_detail.setObjectName("puzzleResultDetail")
        self._result_detail.setWordWrap(True)
        self._result_detail.setVisible(False)

        self._btn_hint = QPushButton()
        self._btn_hint.setObjectName("puzzleSecondaryButton")
        self._btn_hint.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_hint.clicked.connect(self.hint_requested.emit)
        self._btn_reveal = QPushButton()
        self._btn_reveal.setObjectName("puzzleSecondaryButton")
        self._btn_reveal.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_reveal.clicked.connect(self.reveal_requested.emit)
        self._solve_buttons = QWidget()
        solve_buttons_layout = QHBoxLayout(self._solve_buttons)
        solve_buttons_layout.setContentsMargins(0, 0, 0, 0)
        solve_buttons_layout.setSpacing(8)
        solve_buttons_layout.addWidget(self._btn_hint)
        solve_buttons_layout.addWidget(self._btn_reveal)
        solve_buttons_layout.addStretch(1)
        self._solve_actions = QWidget()
        solve_layout = QHBoxLayout(self._solve_actions)
        solve_layout.setContentsMargins(0, 0, 0, 0)
        solve_layout.setSpacing(8)
        solve_layout.addWidget(self._solve_buttons, 0)
        solve_layout.addStretch(1)
        solve_layout.addWidget(self._btn_back, 0, Qt.AlignmentFlag.AlignVCenter)

        self._btn_next = QPushButton()
        self._btn_next.setObjectName("puzzlePrimaryButton")
        self._btn_next.setFixedHeight(40)
        self._btn_next.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )
        self._btn_next.setIconSize(QSize(18, 18))
        self._btn_next.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_next.clicked.connect(self.next_requested.emit)
        self._btn_next.setVisible(False)

    def _build_vote(self):
        self._vote_enabled = False
        self._vote_choice = 0
        self._btn_vote_up = QPushButton()
        self._btn_vote_up.setObjectName("puzzleVoteButton")
        self._btn_vote_up.setCheckable(True)
        self._btn_vote_up.setFixedSize(32, 30)
        self._btn_vote_up.setIconSize(QSize(18, 18))
        self._btn_vote_up.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_vote_up.clicked.connect(lambda: self._on_vote(1))
        self._btn_vote_down = QPushButton()
        self._btn_vote_down.setObjectName("puzzleVoteButton")
        self._btn_vote_down.setCheckable(True)
        self._btn_vote_down.setFixedSize(32, 30)
        self._btn_vote_down.setIconSize(QSize(18, 18))
        self._btn_vote_down.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_vote_down.clicked.connect(lambda: self._on_vote(-1))
        self._vote_row = QWidget()
        vote_layout = QHBoxLayout(self._vote_row)
        vote_layout.setContentsMargins(0, 0, 0, 0)
        vote_layout.setSpacing(6)
        vote_layout.addWidget(self._btn_vote_up)
        vote_layout.addWidget(self._btn_vote_down)
        vote_layout.addStretch(1)
        vote_layout.addWidget(self._btn_analyze)
        self._vote_row.setVisible(False)

    def _build_move_list(self):
        self._move_list = MoveListWidget()
        self._move_list.setObjectName("puzzleMoveList")
        self._move_list.setVisible(False)
        self._move_list.ply_selected.connect(self.board.goto)
        self.board.index_changed.connect(self._move_list.set_current_ply)
        self._moves_empty = QLabel()
        self._moves_empty.setObjectName("puzzleEmptyLabel")
        self._moves_empty.setWordWrap(True)
        self._moves_empty.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self._moves_empty.setSizePolicy(
            QSizePolicy.Policy.Preferred,
            QSizePolicy.Policy.Expanding,
        )
        self._move_box = QFrame()
        self._move_box.setObjectName("puzzleMoveBox")
        self._move_box.setMinimumHeight(180)
        self._move_box.setSizePolicy(
            QSizePolicy.Policy.Preferred,
            QSizePolicy.Policy.Expanding,
        )
        move_layout = QVBoxLayout(self._move_box)
        move_layout.setContentsMargins(10, 8, 10, 4)
        move_layout.setSpacing(0)
        move_layout.addWidget(self._moves_empty, 1)
        move_layout.addWidget(self._move_list, 1)

    def _build_layout(self):
        title_row = QHBoxLayout()
        title_row.setSpacing(8)
        title_row.addWidget(self._status_title)
        title_row.addStretch(1)
        status_text = QVBoxLayout()
        status_text.setSpacing(2)
        status_text.addLayout(title_row)
        status_text.addWidget(self._prompt)
        status_header = QHBoxLayout()
        status_header.setSpacing(8)
        status_header.addWidget(self._status_icon, 0, Qt.AlignmentFlag.AlignTop)
        status_header.addLayout(status_text, 1)

        self._play_card = QFrame()
        self._play_card.setObjectName("puzzleStatusCard")
        play_layout = QVBoxLayout(self._play_card)
        play_layout.setContentsMargins(0, 0, 0, 0)
        play_layout.setSpacing(10)
        play_layout.addLayout(status_header)
        play_layout.addWidget(self._result_detail)
        play_layout.addWidget(self._notice)
        play_layout.addWidget(self._solve_actions)
        play_layout.addWidget(self._btn_next)
        play_layout.addWidget(self._vote_row)

        hud = QFrame()
        hud.setObjectName("puzzleHud")
        hud_layout = QVBoxLayout(hud)
        hud_layout.setContentsMargins(14, 12, 14, 12)
        hud_layout.setSpacing(10)
        self._hud_header = QWidget()
        header_row = QHBoxLayout(self._hud_header)
        header_row.setContentsMargins(0, 0, 0, 0)
        header_row.setSpacing(8)
        header_row.addWidget(self._rating_chip, 0, Qt.AlignmentFlag.AlignVCenter)
        header_row.addWidget(self._retry_count, 0, Qt.AlignmentFlag.AlignVCenter)
        header_row.addStretch(1)
        header_row.addWidget(self._counter_label, 0, Qt.AlignmentFlag.AlignVCenter)
        hud_layout.addWidget(self._hud_header)
        hud_layout.addWidget(self._play_card)
        self._update_hud_header()

        self._panel_nav = QFrame()
        self._panel_nav.setObjectName("puzzleNavHost")
        nav_layout = QHBoxLayout(self._panel_nav)
        nav_layout.setContentsMargins(18, 10, 18, 16)
        nav_layout.setSpacing(6)
        for key in ("first", "prev", "next", "last"):
            button = self._nav_buttons[key]
            button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            nav_layout.addWidget(button, 1)
        flip = self._nav_buttons["flip"]
        flip.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        flip.setFixedWidth(52)
        nav_layout.addWidget(flip, 0)

        panel = QFrame()
        panel.setObjectName("puzzleTrainPanel")
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(0, 0, 0, 0)
        panel_layout.setSpacing(0)
        panel_layout.addWidget(hud)
        panel_layout.addWidget(self._move_box, 1)
        panel_layout.addWidget(self._panel_nav)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        workspace = BoardWorkspace(self.board, panel, fill_height=True)
        layout.addWidget(workspace, 1)

    def _update_hud_header(self):
        has_rating = not self._rating_chip.isHidden()
        has_retry = not self._retry_count.isHidden()
        has_counter = bool(self._counter_label.text().strip())
        self._hud_header.setVisible(has_rating or has_retry or has_counter)

    def set_rating(self, rating, delta=None):
        self._rating = rating
        self._rating_delta_value = delta
        if rating is None:
            self._rating_chip.setVisible(False)
            self._rating_value.setVisible(False)
            self._rating_delta.setVisible(False)
            self._update_hud_header()
            return
        self._rating_value.setText(str(round(float(rating))))
        self._rating_value.setVisible(True)
        if delta is None:
            self._rating_delta.clear()
            self._rating_delta.setVisible(False)
        else:
            self._rating_delta.setText(f"{round(float(delta)):+d}")
            self._rating_delta.setProperty("sign", "up" if float(delta) >= 0 else "down")
            self._rating_delta.style().unpolish(self._rating_delta)
            self._rating_delta.style().polish(self._rating_delta)
            self._rating_delta.setVisible(True)
        self._rating_chip.setVisible(True)
        self._update_hud_header()

    def set_online_info(self, mode, rating):
        self._counter_label.clear()
        self.clear_retry_session()
        self.set_rating(rating)

    def set_retry_session(self, index, total):
        total = max(1, int(total))
        index = max(1, min(total, int(index)))
        self._rating_chip.setVisible(False)
        self._retry_count.setText(f"{index} / {total}")
        self._retry_count.setVisible(True)
        self._update_hud_header()

    def clear_retry_session(self):
        self._retry_count.setVisible(False)
        self._update_hud_header()

    def set_session_info(self, mode, index, total, human_color):
        self.clear_retry_session()
        self.set_rating(None)
        self._counter_label.setText(
            t(
                "puzzle_train_progress",
                self._language,
                index=index + 1,
                total=total,
            )
        )
        self._update_hud_header()
        self.set_turn(human_color)

    def _status_pixmap(self, kind):
        if kind == "turn":
            if self._turn_color is None:
                return QPixmap()
            code = "wK" if self._turn_color == WHITE else "bK"
            return piece_pixmap(self._piece_set, code, 26)
        if kind == "check":
            return action_icon(self._theme, "check", color="#2f7d4f").pixmap(QSize(22, 22), 1.0)
        if kind == "x":
            return action_icon(self._theme, "x", color="#b04a42").pixmap(QSize(22, 22), 1.0)
        return action_icon(self._theme, "flag", color="#36404a").pixmap(QSize(18, 18), 1.0)

    def _set_status(self, state, title, sub, icon_kind=None):
        self._status_state = state
        self._play_card.setProperty("state", state)
        self._play_card.style().unpolish(self._play_card)
        self._play_card.style().polish(self._play_card)
        self._status_title.setText(title or "")
        self._prompt.setText(sub or "")
        self._prompt.setVisible(bool(sub))
        if icon_kind:
            self._status_icon.setPixmap(self._status_pixmap(icon_kind))
            self._status_icon.setVisible(True)
        else:
            self._status_icon.clear()
            self._status_icon.setVisible(False)

    def set_turn(self, human_color):
        self._turn_color = human_color
        color = t(
            "puzzle_side_white" if human_color == WHITE else "puzzle_side_black",
            self._language,
        )
        self._set_status(
            "playing",
            t("puzzle_train_your_turn", self._language, color=color),
            "",
            "turn",
        )
        self._turn_text = ""
        self._result_detail.setVisible(False)
        self._notice.setVisible(False)
        self._solve_buttons.setVisible(True)
        self._btn_next.setVisible(False)
        self._vote_row.setVisible(False)
        self._vote_choice = 0
        self._sync_vote_icons()
        self.set_solving(True)

    def show_correct(self):
        self._set_status(
            "correct",
            t("puzzle_train_best_move", self._language),
            t("puzzle_train_keep_going", self._language),
            "check",
        )
        self._result_detail.setVisible(False)
        self._solve_buttons.setVisible(True)
        self._btn_next.setVisible(False)
        self._vote_row.setVisible(False)

    def show_wrong(self):
        self._set_status(
            "wrong",
            t("puzzle_train_not_best", self._language),
            t("puzzle_train_try_again", self._language),
            "x",
        )
        self._result_detail.setVisible(False)
        self._solve_buttons.setVisible(True)
        self._btn_next.setVisible(False)
        self._vote_row.setVisible(False)

    def set_prompt(self, text):
        self._turn_text = text or ""
        self._status_state = "error"
        self._status_title.clear()
        self._status_icon.clear()
        self._status_icon.setVisible(False)
        self._prompt.setText(self._turn_text)
        self._prompt.setVisible(bool(self._turn_text))
        self._solve_buttons.setVisible(False)
        self._result_detail.setVisible(False)
        self._btn_next.setVisible(False)
        self._vote_row.setVisible(False)

    def set_puzzle_info(self, rating):
        self._puzzle_rating = rating

    def set_line(self, pgn):
        if not pgn:
            self._move_list.clear()
            self._move_list.setVisible(False)
            self._moves_empty.setVisible(True)
            self._update_analyze_state()
            return
        if self._move_list.set_moves(pgn):
            self._move_list.setVisible(True)
            self._move_list.set_current_ply(self.board.index)
            self._moves_empty.setVisible(False)
        else:
            self._move_list.clear()
            self._move_list.setVisible(False)
            self._moves_empty.setVisible(True)
        self._update_analyze_state()

    def _update_analyze_state(self):
        self._btn_analyze.setEnabled(self.board.index > 0)

    def set_counter(self, text):
        self._counter_label.setText(text or "")
        self._update_hud_header()

    def set_solving(self, solving):
        self._btn_hint.setEnabled(solving)
        self._btn_reveal.setEnabled(solving)
        self._update_analyze_state()

    def show_result(self, state, title, detail):
        icon = "check" if state == "solved" else "flag"
        self._set_status(state, title, "", icon)
        self._result_detail.setText(detail if state == "challenge" else "")
        self._result_detail.setVisible(state == "challenge" and bool(detail))
        self._solve_buttons.setVisible(False)
        self._btn_next.setVisible(True)
        show_tools = state == "solved"
        self._vote_row.setVisible(show_tools)
        self._btn_vote_up.setVisible(show_tools and self._vote_enabled)
        self._btn_vote_down.setVisible(show_tools and self._vote_enabled)
        self.set_solving(False)

    def _request_analysis(self):
        if self.board.index <= 0:
            return
        self.analysis_requested.emit(self.board.line_pgn(self.board.index))

    def hide_result(self):
        self._turn_text = ""
        self._set_status("playing", "", "")
        self._result_detail.clear()
        self._result_detail.setVisible(False)
        self._notice.setVisible(False)
        self._solve_buttons.setVisible(True)
        self._btn_next.setVisible(False)
        self._vote_row.setVisible(False)
        self._vote_choice = 0
        self._sync_vote_icons()
        self.set_solving(True)
        if self._turn_color is not None:
            self.set_turn(self._turn_color)

    def set_next_enabled(self, enabled):
        self._btn_next.setEnabled(enabled)

    def set_vote_enabled(self, enabled):
        self._vote_enabled = bool(enabled)
        self._btn_vote_up.setVisible(self._vote_enabled)
        self._btn_vote_down.setVisible(self._vote_enabled)

    def _on_vote(self, value):
        if not self._vote_enabled or self._vote_choice == value:
            self._sync_vote_icons()
            return
        self._vote_choice = value
        self._sync_vote_icons()
        self.vote_requested.emit(value)

    def _sync_vote_icons(self):
        for button, value, name in (
            (self._btn_vote_up, 1, "thumb_up"),
            (self._btn_vote_down, -1, "thumb_down"),
        ):
            selected = self._vote_choice == value
            button.setChecked(selected)
            color = "#ffffff" if selected else "#dfe3e8"
            button.setIcon(action_icon(self._theme, name, color=color))
            button.setIconSize(QSize(18, 18))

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
        self._btn_analyze.setIcon(action_icon(theme, "rail_analysis", color="#dfe3e8"))
        self._btn_analyze.setIconSize(QSize(18, 18))
        self._btn_next.setIcon(action_icon(theme, "play", on_accent=True))
        self._btn_next.setIconSize(QSize(18, 18))
        kinds = {
            "playing": "turn",
            "correct": "check",
            "wrong": "x",
            "solved": "check",
            "revealed": "flag",
            "challenge": "flag",
        }
        kind = kinds.get(self._status_state)
        if kind:
            pixmap = self._status_pixmap(kind)
            self._status_icon.setPixmap(pixmap)
            self._status_icon.setVisible(not pixmap.isNull())
        self._sync_vote_icons()

    def retranslate(self, language):
        self._language = language
        self._btn_back.retranslate(language)
        self._btn_hint.setText(t("puzzle_train_hint", language))
        self._btn_reveal.setText(t("puzzle_train_reveal", language))
        self._btn_next.setText(t("puzzle_train_continue", language))
        self._moves_empty.setText(t("puzzle_train_no_moves", language))
        for button, key in (
            (self._btn_vote_up, "puzzle_vote_up"),
            (self._btn_vote_down, "puzzle_vote_down"),
        ):
            label = t(key, language)
            button.setToolTip(label)
            button.setAccessibleName(label)
        self._btn_analyze.setAccessibleName(t("puzzle_train_analyze", language))
        self._rating_caption.setText(t("puzzle_hub_rating", language))
        self.set_rating(self._rating, self._rating_delta_value)
        self.set_puzzle_info(self._puzzle_rating)
        state = self._status_state
        if state == "playing" and self._turn_color is not None:
            self.set_turn(self._turn_color)
        elif state == "correct":
            self.show_correct()
        elif state == "wrong":
            self.show_wrong()
        elif state == "solved":
            self.show_result("solved", t("puzzle_train_solved_title", language), "")
        elif state == "revealed":
            self.show_result("revealed", t("puzzle_train_revealed_title", language), "")
        self._update_analyze_state()

    def set_theme(self, theme):
        self.board.set_theme(theme)
        self.board.set_frame_color(token_color(theme, "bw_board_frame"))
        self._move_list.set_theme(theme)
        self.apply_icons(theme)

    def set_piece_set(self, name):
        self._piece_set = name
        self.board.set_piece_set(name)
        if self._status_state == "playing" and self._turn_color is not None:
            self._status_icon.setPixmap(self._status_pixmap("turn"))

    def set_board_theme(self, name):
        self.board.set_board_theme(name)
