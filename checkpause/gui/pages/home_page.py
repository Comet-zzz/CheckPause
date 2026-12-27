from datetime import datetime

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from checkpause import APP_VERSION
from checkpause.data.profile import get_avatar
from checkpause.gui.icons import action_icon, avatar_image
from checkpause.gui.theme import LIGHT
from checkpause.i18n import t

_GAME_RECORD_ROWS = 4
_AI_HISTORY_ROWS = 3
_NO_VALUE = "—"
_RESULT_LABEL_KEYS = {
    "win": "home_result_win",
    "loss": "home_result_loss",
    "draw": "home_result_draw",
}
_REASON_KEYS = {
    "checkmate": "play_reason_checkmate",
    "resign": "play_reason_resign",
    "timeout": "play_reason_timeout",
    "agreement": "play_reason_agreement",
    "stalemate": "play_reason_stalemate",
    "insufficient": "play_reason_insufficient",
    "repetition": "play_reason_repetition",
    "fifty_moves": "play_reason_fifty_moves",
    "other": "play_reason_other",
}


def _format_date(value):
    text = str(value or "")
    for fmt, length in (("%Y-%m-%d %H:%M:%S", 19), ("%Y-%m-%d", 10)):
        try:
            return datetime.strptime(text[:length], fmt).strftime("%m/%d %H:%M")
        except ValueError:
            continue
    return text[:16] or _NO_VALUE


def _safe_int(value, default=0):
    if isinstance(value, bool):
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _game_meta(language, human_color, variant, mode, level, move_count):
    parts = []
    if human_color == "white":
        parts.append(t("play_side_white", language))
    elif human_color == "black":
        parts.append(t("play_side_black", language))
    if variant == "chess960":
        parts.append(t("play_variant_chess960", language))
    elif mode == "opening":
        parts.append(t("play_start_opening", language))
    elif mode == "endgame":
        parts.append(t("play_start_endgame", language))
    else:
        parts.append(t("home_mode_standard", language))
    if level is not None:
        parts.append(f"{t('play_level_label', language)} {_safe_int(level)}")
    if move_count is not None:
        parts.append(t("home_moves", language, count=_safe_int(move_count)))
    return " · ".join(parts)


class _ElidedLabel(QLabel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._full_text = ""

    def set_full_text(self, text):
        self._full_text = text
        self._apply_elide()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._apply_elide()

    def _apply_elide(self):
        text = self._full_text
        width = self.width()
        if width > 0 and text:
            text = self.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, width)
        super().setText(text)


class HomePage(QWidget):
    account_requested = Signal()
    settings_requested = Signal()
    update_requested = Signal()
    game_continue_requested = Signal()
    game_discard_requested = Signal()
    game_replay_requested = Signal(str)
    chat_history_requested = Signal(str)
    puzzle_continue_requested = Signal()
    puzzle_discard_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("homePage")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._language = "zh-CN"
        self._theme = LIGHT
        self._profile = None
        self._account = {}
        self._saved_game = None
        self._saved_puzzle = None
        self._game_records = {"totals": {}, "games": []}
        self._chat_history = []
        self._build()
        self.retranslate(self._language)

    def _build(self):
        content = QWidget()
        content.setObjectName("homeContent")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(26, 22, 26, 22)
        layout.setSpacing(16)

        top = QHBoxLayout()
        top.setSpacing(16)
        top.addWidget(self._build_account_card(), 1)
        top.addWidget(self._build_settings_card())
        layout.addLayout(top)

        layout.addWidget(self._build_resume_card())
        layout.addWidget(self._build_puzzle_resume_card())
        layout.addWidget(self._build_records_card())
        layout.addWidget(self._build_ai_card())
        layout.addStretch(1)

        scroll = QScrollArea()
        scroll.setObjectName("homeScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(content)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(scroll)

    def _build_account_card(self):
        card = QFrame()
        card.setObjectName("homeAccountCard")
        card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        card.setMinimumHeight(128)
        row = QHBoxLayout(card)
        row.setContentsMargins(20, 18, 20, 18)
        row.setSpacing(16)

        self._avatar = QLabel()
        self._avatar.setObjectName("homeAccountAvatar")
        self._avatar.setFixedSize(56, 56)
        self._avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        row.addWidget(self._avatar, 0, Qt.AlignmentFlag.AlignVCenter)

        identity = QWidget()
        identity_layout = QVBoxLayout(identity)
        identity_layout.setContentsMargins(0, 0, 0, 0)
        identity_layout.setSpacing(4)
        identity_layout.addStretch(1)

        self._account_name = _ElidedLabel()
        self._account_name.setObjectName("homeAccountName")
        self._account_name.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        identity_layout.addWidget(self._account_name)

        self._account_meta = QLabel()
        self._account_meta.setObjectName("homeAccountMeta")
        identity_layout.addWidget(self._account_meta)
        identity_layout.addStretch(1)
        row.addWidget(identity, 1)

        self._account_button = QPushButton()
        self._account_button.setObjectName("homeAccountButton")
        self._account_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._account_button.clicked.connect(lambda _checked=False: self.account_requested.emit())
        row.addWidget(self._account_button, 0, Qt.AlignmentFlag.AlignVCenter)
        return card

    def _build_settings_card(self):
        card = QFrame()
        card.setObjectName("homeSettingsCard")
        card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        card.setFixedWidth(320)
        card.setMinimumHeight(128)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        self._settings_icon = QLabel()
        self._settings_icon.setObjectName("homeSettingsIcon")
        self._settings_icon.setFixedSize(36, 36)
        self._settings_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._settings_icon.setPixmap(
            action_icon(LIGHT, "settings", size=18, on_accent=True).pixmap(18, 18)
        )
        self._version_label = QLabel()
        self._version_label.setObjectName("homeVersion")
        header = QHBoxLayout()
        header.setSpacing(10)
        header.addWidget(self._settings_icon)
        header.addWidget(self._version_label)
        header.addStretch(1)
        layout.addLayout(header)
        layout.addStretch(1)

        self._settings_button = QPushButton()
        self._settings_button.setObjectName("homePrimaryButton")
        self._settings_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._settings_button.clicked.connect(lambda _checked=False: self.settings_requested.emit())

        self._update_button = QPushButton()
        self._update_button.setObjectName("homeSecondaryButton")
        self._update_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._update_button.clicked.connect(lambda _checked=False: self.update_requested.emit())

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        buttons.addWidget(self._settings_button, 1)
        buttons.addWidget(self._update_button, 1)
        layout.addLayout(buttons)
        return card

    def _build_resume_card(self):
        card = QFrame()
        card.setObjectName("homeRecentCard")
        card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 15, 20, 15)
        layout.setSpacing(8)

        self._resume_title = QLabel()
        self._resume_title.setObjectName("homeRecentTitle")
        self._resume_meta = QLabel()
        self._resume_meta.setObjectName("homeRecentDate")
        self._resume_meta.setWordWrap(True)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        self._resume_button = QPushButton()
        self._resume_button.setObjectName("homePrimaryButton")
        self._resume_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._resume_button.clicked.connect(
            lambda _checked=False: self.game_continue_requested.emit()
        )
        self._discard_button = QPushButton()
        self._discard_button.setObjectName("homeSecondaryButton")
        self._discard_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._discard_button.clicked.connect(
            lambda _checked=False: self.game_discard_requested.emit()
        )
        actions.addWidget(self._resume_button)
        actions.addWidget(self._discard_button)
        actions.addStretch(1)

        layout.addWidget(self._resume_title)
        layout.addWidget(self._resume_meta)
        layout.addLayout(actions)
        card.setVisible(False)
        self._resume_card = card
        return card

    def _build_puzzle_resume_card(self):
        card = QFrame()
        card.setObjectName("homeRecentCard")
        card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 15, 20, 15)
        layout.setSpacing(8)

        self._puzzle_resume_title = QLabel()
        self._puzzle_resume_title.setObjectName("homeRecentTitle")
        self._puzzle_resume_meta = QLabel()
        self._puzzle_resume_meta.setObjectName("homeRecentDate")
        self._puzzle_resume_meta.setWordWrap(True)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        self._puzzle_continue_button = QPushButton()
        self._puzzle_continue_button.setObjectName("homePrimaryButton")
        self._puzzle_continue_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._puzzle_continue_button.clicked.connect(
            lambda _checked=False: self.puzzle_continue_requested.emit()
        )
        self._puzzle_discard_button = QPushButton()
        self._puzzle_discard_button.setObjectName("homeSecondaryButton")
        self._puzzle_discard_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._puzzle_discard_button.clicked.connect(
            lambda _checked=False: self.puzzle_discard_requested.emit()
        )
        actions.addWidget(self._puzzle_continue_button)
        actions.addWidget(self._puzzle_discard_button)
        actions.addStretch(1)

        layout.addWidget(self._puzzle_resume_title)
        layout.addWidget(self._puzzle_resume_meta)
        layout.addLayout(actions)
        card.setVisible(False)
        self._puzzle_resume_card = card
        return card

    def _build_records_card(self):
        card = QFrame()
        card.setObjectName("homeRecentCard")
        card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 15, 20, 12)
        layout.setSpacing(0)

        self._records_title = QLabel()
        self._records_title.setObjectName("homeRecentTitle")
        self._records_summary = QLabel()
        self._records_summary.setObjectName("homeRecentDate")
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 6)
        header.setSpacing(8)
        header.addWidget(self._records_title)
        header.addStretch(1)
        header.addWidget(self._records_summary, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(header)

        self._records_empty = QLabel()
        self._records_empty.setObjectName("homeRecentEmpty")
        self._records_empty.setContentsMargins(0, 14, 0, 12)
        layout.addWidget(self._records_empty)

        self._record_rows = []
        self._record_dates = []
        self._record_badges = []
        self._record_reasons = []
        self._record_metas = []
        self._replay_buttons = []
        self._replay_pgns = []
        self._record_rules = []
        for index in range(_GAME_RECORD_ROWS):
            row = QWidget()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 8, 0, 8)
            row_layout.setSpacing(8)

            date_label = QLabel()
            date_label.setObjectName("homeRecentDate")
            badge = QLabel()
            badge.setObjectName("homeRecentBadge")
            reason = QLabel()
            reason.setObjectName("homeRecentDate")
            meta = QLabel()
            meta.setObjectName("homeRecentDate")
            replay = QPushButton()
            replay.setObjectName("linkButton")
            replay.setCursor(Qt.CursorShape.PointingHandCursor)
            replay.clicked.connect(lambda _checked=False, idx=index: self._request_replay(idx))

            row_layout.addWidget(date_label)
            row_layout.addWidget(badge)
            row_layout.addWidget(reason)
            row_layout.addStretch(1)
            row_layout.addWidget(meta)
            row_layout.addWidget(replay)
            layout.addWidget(row)

            self._record_rows.append(row)
            self._record_dates.append(date_label)
            self._record_badges.append(badge)
            self._record_reasons.append(reason)
            self._record_metas.append(meta)
            self._replay_buttons.append(replay)
            self._replay_pgns.append("")

            if index < _GAME_RECORD_ROWS - 1:
                rule = QFrame()
                rule.setObjectName("homeRecentRule")
                rule.setFixedHeight(1)
                layout.addWidget(rule)
                self._record_rules.append(rule)
        return card

    def _build_ai_card(self):
        card = QFrame()
        card.setObjectName("homeRecentCard")
        card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 15, 20, 12)
        layout.setSpacing(0)

        self._ai_title = QLabel()
        self._ai_title.setObjectName("homeRecentTitle")
        self._ai_view_all = QPushButton()
        self._ai_view_all.setObjectName("linkButton")
        self._ai_view_all.setCursor(Qt.CursorShape.PointingHandCursor)
        self._ai_view_all.clicked.connect(
            lambda _checked=False: self.chat_history_requested.emit("")
        )
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 6)
        header.setSpacing(8)
        header.addWidget(self._ai_title)
        header.addStretch(1)
        header.addWidget(self._ai_view_all, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(header)

        self._ai_empty = QLabel()
        self._ai_empty.setObjectName("homeRecentEmpty")
        self._ai_empty.setContentsMargins(0, 14, 0, 12)
        layout.addWidget(self._ai_empty)

        self._chat_rows = []
        self._chat_dates = []
        self._chat_questions = []
        self._chat_view_buttons = []
        self._chat_ids = []
        self._chat_rules = []
        for index in range(_AI_HISTORY_ROWS):
            row = QWidget()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 8, 0, 8)
            row_layout.setSpacing(8)

            date_label = QLabel()
            date_label.setObjectName("homeRecentDate")
            question = _ElidedLabel()
            question.setObjectName("homeRecentQuestion")
            question.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            view = QPushButton()
            view.setObjectName("linkButton")
            view.setCursor(Qt.CursorShape.PointingHandCursor)
            view.clicked.connect(lambda _checked=False, idx=index: self._request_chat_view(idx))

            row_layout.addWidget(date_label)
            row_layout.addWidget(question, 1)
            row_layout.addWidget(view)
            layout.addWidget(row)

            self._chat_rows.append(row)
            self._chat_dates.append(date_label)
            self._chat_questions.append(question)
            self._chat_view_buttons.append(view)
            self._chat_ids.append("")

            if index < _AI_HISTORY_ROWS - 1:
                rule = QFrame()
                rule.setObjectName("homeRecentRule")
                rule.setFixedHeight(1)
                layout.addWidget(rule)
                self._chat_rules.append(rule)
        return card

    def _request_replay(self, index):
        if 0 <= index < len(self._replay_pgns):
            pgn = self._replay_pgns[index]
            if pgn:
                self.game_replay_requested.emit(pgn)

    def _request_chat_view(self, index):
        if 0 <= index < len(self._chat_ids):
            session_id = self._chat_ids[index]
            if session_id:
                self.chat_history_requested.emit(session_id)

    def set_theme(self, theme):
        self._theme = theme

    def retranslate(self, language):
        self._language = language
        self._resume_title.setText(t("home_resume_title", language))
        self._resume_button.setText(t("home_resume_continue", language))
        self._discard_button.setText(t("home_discard_game", language))
        self._puzzle_resume_title.setText(t("home_puzzle_resume_title", language))
        self._puzzle_continue_button.setText(t("home_puzzle_continue", language))
        self._puzzle_discard_button.setText(t("home_puzzle_discard", language))
        self._records_title.setText(t("home_records_title", language))
        self._records_empty.setText(t("home_records_empty", language))
        for button in self._replay_buttons:
            button.setText(t("home_replay", language))
        self._ai_title.setText(t("home_ai_title", language))
        self._ai_empty.setText(t("home_ai_empty", language))
        self._ai_view_all.setText(t("home_view_all", language))
        for button in self._chat_view_buttons:
            button.setText(t("home_ai_view", language))
        self._settings_button.setText(t("menu_settings", language))
        self._update_button.setText(t("action_check_update", language))
        self._version_label.setText(t("about_version", language, version=APP_VERSION))
        self._render()

    def refresh(
        self,
        profile,
        account,
        saved_game=None,
        game_records=None,
        chat_history=None,
        saved_puzzle=None,
    ):
        self._profile = profile
        self._account = account or {}
        self._saved_game = saved_game if isinstance(saved_game, dict) else None
        self._saved_puzzle = saved_puzzle if isinstance(saved_puzzle, dict) else None
        self._game_records = (
            game_records
            if isinstance(game_records, dict)
            else {
                "totals": {},
                "games": [],
            }
        )
        self._chat_history = chat_history if isinstance(chat_history, list) else []
        self._render()

    def _render(self):
        language = self._language
        profile = self._profile or {}
        account = self._account or {}
        signed_in = bool(account.get("token"))

        if signed_in:
            name = (
                account.get("username")
                or profile.get("username")
                or t("cloud_account_title", language)
            )
            balance = account.get("balance")
            balance_text = _NO_VALUE if balance is None else str(balance)
            meta = f"{balance_text} {t('cloud_account_balance_unit', language)}"
            self._account_button.setText(t("home_manage_account", language))
        else:
            name = profile.get("username") or t("cloud_account_not_signed_in", language)
            meta = t("cloud_account_not_signed_in", language) if profile else ""
            self._account_button.setText(t("cloud_account_sign_in", language))

        self._account_name.set_full_text(name)
        self._account_name.setAccessibleName(name)
        self._account_meta.setText(meta)
        self._account_meta.setVisible(bool(meta))
        self._avatar.setPixmap(avatar_image(get_avatar(profile or None), 48))

        self._render_saved_game(language)
        self._render_saved_puzzle(language)
        self._render_records(language)
        self._render_ai_history(language)

    def _render_saved_game(self, language):
        saved = self._saved_game
        setup = saved.get("setup") if isinstance(saved, dict) else None
        session = saved.get("session") if isinstance(saved, dict) else None
        if not isinstance(setup, dict) or not isinstance(session, dict):
            self._resume_card.setVisible(False)
            return
        human_color = session.get("human_color", "white")
        chess960 = bool(session.get("chess960", False))
        variant = "chess960" if chess960 else "standard"
        mode = "standard" if chess960 else setup.get("start_mode", "standard")
        moves = session.get("moves")
        move_count = len(moves) if isinstance(moves, list) else 0
        self._resume_meta.setText(
            _game_meta(
                language,
                human_color,
                variant,
                mode,
                setup.get("level"),
                move_count,
            )
        )
        self._resume_card.setVisible(True)

    def _render_saved_puzzle(self, language):
        saved = self._saved_puzzle
        puzzle = saved.get("puzzle") if isinstance(saved, dict) else None
        if not isinstance(puzzle, dict) or not puzzle.get("fen"):
            self._puzzle_resume_card.setVisible(False)
            return
        challenge = saved.get("challenge")
        mode = challenge.get("mode") if isinstance(challenge, dict) else None
        if mode in ("storm", "racer"):
            mode_text = t("puzzle_challenge_" + mode, language)
        else:
            mode_text = t(
                "puzzle_online_mode"
                if saved.get("online_rated", True)
                else "puzzle_online_practice",
                language,
            )
        parts = [mode_text]
        rating = saved.get("online_rating")
        if saved.get("online_rated", True) and rating is not None:
            parts.append(t("home_puzzle_rating", language, rating=rating))
        parts.append(t("home_puzzle_progress", language, count=_safe_int(saved.get("progress"))))
        self._puzzle_resume_meta.setText(" · ".join(parts))
        self._puzzle_resume_card.setVisible(True)

    def _render_records(self, language):
        records = self._game_records if isinstance(self._game_records, dict) else {}
        games = records.get("games") if isinstance(records.get("games"), list) else []
        totals = records.get("totals") if isinstance(records.get("totals"), dict) else {}
        summary = t(
            "home_records_summary",
            language,
            win=_safe_int(totals.get("win")),
            loss=_safe_int(totals.get("loss")),
            draw=_safe_int(totals.get("draw")),
        )
        self._records_summary.setText(summary)
        self._records_summary.setVisible(bool(games))
        self._records_empty.setVisible(not games)
        shown = 0
        for index in range(_GAME_RECORD_ROWS):
            if index >= len(games) or not isinstance(games[index], dict):
                self._record_rows[index].setVisible(False)
                self._replay_pgns[index] = ""
                continue
            game = games[index]
            shown += 1
            self._record_rows[index].setVisible(True)
            self._record_dates[index].setText(_format_date(game.get("date")))
            result = game.get("result")
            self._record_badges[index].setText(
                t(_RESULT_LABEL_KEYS.get(result, "play_result_draw"), language)
                if result in _RESULT_LABEL_KEYS
                else _NO_VALUE
            )
            reason = game.get("reason")
            self._record_reasons[index].setText(
                t(_REASON_KEYS.get(reason, "play_reason_other"), language)
            )
            self._record_metas[index].setText(
                _game_meta(
                    language,
                    game.get("human_color"),
                    game.get("variant"),
                    game.get("mode"),
                    game.get("level"),
                    game.get("move_count"),
                )
            )
            pgn = str(game.get("pgn") or "")
            self._replay_pgns[index] = pgn
            self._replay_buttons[index].setVisible(bool(pgn))
        for index, rule in enumerate(self._record_rules):
            rule.setVisible(index < shown - 1)

    def _render_ai_history(self, language):
        history = self._chat_history if isinstance(self._chat_history, list) else []
        valid = []
        for conversation in history:
            if not isinstance(conversation, dict) or not conversation.get("id"):
                continue
            messages = conversation.get("messages")
            if not isinstance(messages, list):
                continue
            valid.append(conversation)
            if len(valid) >= _AI_HISTORY_ROWS:
                break
        self._ai_empty.setVisible(not valid)
        self._ai_view_all.setVisible(bool(valid))
        for index in range(_AI_HISTORY_ROWS):
            if index >= len(valid):
                self._chat_rows[index].setVisible(False)
                self._chat_ids[index] = ""
                continue
            conversation = valid[index]
            question = ""
            for message in conversation["messages"]:
                if isinstance(message, dict) and message.get("role") == "user":
                    question = " ".join(str(message.get("content") or "").split())
                    break
            self._chat_rows[index].setVisible(True)
            self._chat_dates[index].setText(_format_date(conversation.get("updated_at")))
            self._chat_questions[index].set_full_text(question)
            self._chat_ids[index] = str(conversation.get("id") or "")
        for index, rule in enumerate(self._chat_rules):
            rule.setVisible(index < len(valid) - 1)
