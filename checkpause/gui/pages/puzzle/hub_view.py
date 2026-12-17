import math
import time

from PySide6.QtCore import QEvent, QPoint, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from checkpause.assets import (
    BOARD_THEMES,
    DEFAULT_BOARD_THEME,
    DEFAULT_PIECE_SET,
    PIECE_SETS,
)
from checkpause.gui.icons import action_icon, piece_pixmap
from checkpause.gui.layouts import SIDE_PANEL_WIDTH
from checkpause.gui.pages.puzzle.shared import (
    _CollectionCard,
    _ModeCard,
    _NoticeMixin,
)
from checkpause.gui.theme import LIGHT
from checkpause.i18n import t


class _StagePattern(QWidget):
    """Fading checker patch behind the top-right corner of the rating stage."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        size = 32.0
        angle = math.radians(14.0)
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        origin_x = self.width() + 6.0
        origin_y = -24.0
        painter.translate(origin_x, origin_y)
        painter.rotate(14.0)
        for row in range(0, 9):
            for col in range(0, 15):
                center_x = -col * size - size / 2.0
                center_y = row * size + size / 2.0
                screen_x = origin_x + center_x * cos_a - center_y * sin_a
                screen_y = origin_y + center_x * sin_a + center_y * cos_a
                if not (0 <= screen_x <= self.width() and 0 <= screen_y <= self.height()):
                    continue
                nx = screen_x / max(1.0, self.width())
                ny = screen_y / max(1.0, self.height())
                fade = 1.28 - (0.62 * nx + 0.56 * ny)
                fade = max(0.0, min(1.0, fade))
                if fade <= 0:
                    continue
                noise = ((col * 73856093) ^ (row * 19349663)) & 0xFFFF
                noise = noise / 65535.0
                if noise < 0.08 + 0.55 * (1.28 - fade):
                    continue
                alpha = round(17 * fade * (0.72 + 0.28 * noise))
                if alpha <= 0:
                    continue
                if (row + col) % 2 == 0:
                    painter.fillRect(
                        -col * size - size,
                        row * size,
                        size,
                        size,
                        QColor(255, 255, 255, alpha),
                    )


class _MiniBoardArt(QWidget):
    """Small decorative board with a knight for the daily section."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._piece_set = DEFAULT_PIECE_SET
        self._board_theme = DEFAULT_BOARD_THEME
        self.setFixedSize(104, 104)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def set_piece_set(self, name):
        self._piece_set = name if name in PIECE_SETS else DEFAULT_PIECE_SET
        self.update()

    def set_board_theme(self, name):
        self._board_theme = name if name in BOARD_THEMES else DEFAULT_BOARD_THEME
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.translate(self.width() / 2.0, self.height() / 2.0)
        painter.rotate(-4.0)
        size = 88.0
        x0 = -size / 2.0
        y0 = -size / 2.0
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#101215"))
        painter.drawRoundedRect(QRectF(x0 - 5, y0 - 5, size + 10, size + 10), 7, 7)
        square = size / 4.0
        light_color, dark_color = BOARD_THEMES[self._board_theme]
        light = QColor(light_color)
        dark = QColor(dark_color)
        for row in range(4):
            for col in range(4):
                painter.setBrush(light if (row + col) % 2 == 0 else dark)
                painter.drawRect(QRectF(x0 + col * square, y0 + row * square, square, square))
        pixmap = piece_pixmap(self._piece_set, "wN", 64)
        painter.drawPixmap(
            int(-pixmap.width() / 2.0),
            int(-pixmap.height() / 2.0) - 1,
            pixmap,
        )


class _QueenArt(QWidget):
    """Large queen silhouette with a dashed halo on the rating stage."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._piece_set = DEFAULT_PIECE_SET
        self.setFixedSize(230, 240)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def set_piece_set(self, name):
        self._piece_set = name if name in PIECE_SETS else DEFAULT_PIECE_SET
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        pen = QPen(QColor(255, 255, 255, 42))
        pen.setWidthF(1.2)
        pen.setStyle(Qt.PenStyle.DashLine)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QRectF(24.0, 30.0, 182.0, 182.0))
        pixmap = piece_pixmap(self._piece_set, "wQ", 204)
        painter.translate(self.width() / 2.0, self.height() / 2.0 + 2.0)
        painter.rotate(-6.0)
        painter.drawPixmap(int(-pixmap.width() / 2.0), int(-pixmap.height() / 2.0), pixmap)


class _SettingsPopup(QFrame):
    picked = Signal(int)
    dismissed = Signal()
    ITEM_HEIGHT = 30

    def __init__(self, parent=None):
        super().__init__(
            parent,
            Qt.WindowType.Popup
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.NoDropShadowWindowHint,
        )
        self.setObjectName("puzzleSettingsPopupFrame")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.list = QListWidget()
        self.list.setObjectName("puzzleSettingsList")
        self.list.setFrameShape(QFrame.Shape.NoFrame)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setUniformItemSizes(True)
        self.list.itemClicked.connect(
            lambda item: self.picked.emit(item.data(Qt.ItemDataRole.UserRole))
        )
        self.list.installEventFilter(self)
        layout.addWidget(self.list)

    def hideEvent(self, event):
        super().hideEvent(event)
        self.dismissed.emit()

    def eventFilter(self, watched, event):
        if watched is self.list and event.type() == QEvent.Type.KeyPress:
            if event.key() == Qt.Key.Key_Escape:
                self.hide()
                return True
            if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                row = self.list.currentRow()
                if row >= 0:
                    self.picked.emit(row)
                return True
        return super().eventFilter(watched, event)


class _SettingsCombo(QComboBox):
    """Combobox whose popup list opens straight below the field."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("puzzleRange")
        self._popup = _SettingsPopup(self)
        self._popup.picked.connect(self._choose)
        self._popup.dismissed.connect(self._on_dismissed)
        self._ignore_dismiss = False
        self._dismissed_at = 0.0
        self._swallow_release = False

    def _on_dismissed(self):
        if not self._ignore_dismiss:
            self._dismissed_at = time.monotonic()

    def _choose(self, row):
        if 0 <= row < self.count():
            self.setCurrentIndex(row)
        self._ignore_dismiss = True
        try:
            self.hidePopup()
        finally:
            self._ignore_dismiss = False

    def mousePressEvent(self, event):
        if self._popup.isVisible() or time.monotonic() - self._dismissed_at < 0.2:
            self._dismissed_at = 0.0
            self._ignore_dismiss = True
            try:
                self.hidePopup()
            finally:
                self._ignore_dismiss = False
            self._swallow_release = True
            event.accept()
            return
        self._swallow_release = False
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if self._swallow_release:
            self._swallow_release = False
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def showPopup(self):
        if self.count() <= 0:
            return
        self._dismissed_at = 0.0
        popup_list = self._popup.list
        popup_list.clear()
        for row in range(self.count()):
            item = QListWidgetItem(self.itemText(row))
            item.setData(Qt.ItemDataRole.UserRole, row)
            item.setSizeHint(QSize(0, self._popup.ITEM_HEIGHT))
            popup_list.addItem(item)
        popup_list.setCurrentRow(self.currentIndex())
        height = min(300, popup_list.count() * self._popup.ITEM_HEIGHT + 10)
        self._popup.resize(self.width(), height)
        self._popup.move(self.mapToGlobal(QPoint(0, self.height())))
        self._popup.show()
        popup_list.setFocus()

    def hidePopup(self):
        self._popup.hide()

    def hideEvent(self, event):
        self._popup.hide()
        super().hideEvent(event)


class _HubView(_NoticeMixin, QWidget):
    train_requested = Signal()
    library_requested = Signal()
    import_requested = Signal()
    profile_requested = Signal()
    collection_requested = Signal(str)
    daily_requested = Signal()
    practice_requested = Signal()
    sign_in_requested = Signal()
    difficulty_changed = Signal(str)
    theme_filter_changed = Signal(str)
    auto_next_changed = Signal(bool)
    challenge_requested = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._language = "zh-CN"
        self._theme = LIGHT
        self._online = False
        self._rating = None
        self._cards = []
        self._topics = (
            ("", "puzzle_theme_all"),
            ("mate", "puzzle_theme_mate"),
            ("fork", "puzzle_theme_fork"),
            ("pin", "puzzle_theme_pin"),
            ("endgame", "puzzle_theme_endgame"),
            ("middlegame", "puzzle_theme_middlegame"),
            ("opening", "puzzle_theme_opening"),
            ("sacrifice", "puzzle_theme_sacrifice"),
            ("advantage", "puzzle_theme_advantage"),
            ("defensiveMove", "puzzle_theme_defense"),
        )
        self._build()
        self.retranslate(self._language)

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._build_notice())

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        self._settings = self._build_settings()
        body.addWidget(self._build_stage(), 1)

        sheet = QFrame()
        sheet.setObjectName("puzzleSheet")
        sheet.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        sheet.setFixedWidth(SIDE_PANEL_WIDTH)
        sheet_layout = QVBoxLayout(sheet)
        sheet_layout.setContentsMargins(0, 0, 0, 0)
        sheet_layout.setSpacing(0)
        self._build_cards()
        sheet_layout.addWidget(self._daily_card, 34)
        sheet_layout.addWidget(self._challenge_card, 24)
        sheet_layout.addWidget(self._records_card, 17)
        self._library_box = self._build_library()
        sheet_layout.addWidget(self._library_box, 25)
        body.addWidget(sheet)
        outer.addLayout(body, 1)

    def _build_notice(self):
        self._notice = QLabel()
        self._notice.setObjectName("puzzleNotice")
        self._notice.setWordWrap(True)
        self._notice.setVisible(False)
        return self._notice

    def _build_stage(self):
        stage = QFrame()
        stage.setObjectName("puzzleStage")
        stage.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._stage = stage
        stage.installEventFilter(self)
        self._stage_pattern = _StagePattern(stage)
        self._stage_pattern.lower()
        layout = QVBoxLayout(stage)
        layout.setContentsMargins(28, 24, 24, 24)
        layout.setSpacing(10)

        self._btn_settings = QPushButton()
        self._btn_settings.setObjectName("puzzleStageGear")
        self._btn_settings.setCheckable(True)
        self._btn_settings.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_settings.setFixedSize(36, 36)
        self._btn_settings.setIconSize(QSize(18, 18))
        self._btn_settings.toggled.connect(self._toggle_settings)

        self._hero_icon = QLabel()
        self._hero_icon.setFixedSize(22, 22)
        self._hero_title = QLabel()
        self._hero_title.setObjectName("puzzleHeroTitle")
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(10)
        header.addWidget(self._hero_icon)
        header.addWidget(self._hero_title)
        header.addStretch(1)
        header.addWidget(self._btn_settings)
        layout.addLayout(header)

        left = QVBoxLayout()
        left.setContentsMargins(0, 0, 0, 0)
        left.setSpacing(0)
        left.addWidget(self._build_rating_box())

        self._hero_sub = QLabel()
        self._hero_sub.setObjectName("puzzleHeroSub")
        self._hero_sub.setWordWrap(True)
        self._hero_sub.setVisible(False)
        left.addWidget(self._hero_sub)

        actions_host = QWidget()
        actions_layout = self._build_hero_actions()
        actions_layout.setContentsMargins(0, 22, 0, 0)
        actions_host.setLayout(actions_layout)
        left.addWidget(actions_host)

        main = QHBoxLayout()
        main.setContentsMargins(0, 0, 0, 0)
        main.setSpacing(18)
        main.addLayout(left, 1)
        self._queen_art = _QueenArt()
        main.addWidget(
            self._queen_art, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        layout.addStretch(1)
        layout.addLayout(main)
        layout.addStretch(1)
        self._settings.setParent(stage)
        self._place_settings()
        return stage

    def _build_rating_box(self):
        self._rating_box = QWidget()
        rating_layout = QVBoxLayout(self._rating_box)
        rating_layout.setContentsMargins(0, 0, 0, 0)
        rating_layout.setSpacing(4)
        self._rating_caption = QLabel()
        self._rating_caption.setObjectName("puzzleHeroRatingCaption")
        self._rating_value = QLabel("—")
        self._rating_value.setObjectName("puzzleHeroRating")
        rating_layout.addWidget(self._rating_caption, 0, Qt.AlignmentFlag.AlignLeft)
        rating_layout.addWidget(self._rating_value, 0, Qt.AlignmentFlag.AlignLeft)
        return self._rating_box

    def _build_hero_actions(self):
        self._btn_train = QPushButton()
        self._btn_train.setObjectName("puzzlePrimaryButton")
        self._btn_practice = QPushButton()
        self._btn_practice.setObjectName("puzzleGhostButton")
        self._btn_signin = QPushButton()
        self._btn_signin.setObjectName("puzzleSecondaryButton")
        for button, handler in (
            (self._btn_train, self.train_requested.emit),
            (self._btn_practice, self.practice_requested.emit),
            (self._btn_signin, self.sign_in_requested.emit),
        ):
            button.setFixedHeight(44)
            button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(handler)
        actions = QHBoxLayout()
        actions.setContentsMargins(0, 0, 0, 0)
        actions.setSpacing(10)
        actions.addWidget(self._btn_train, 1)
        actions.addWidget(self._btn_practice, 1)
        actions.addWidget(self._btn_signin, 1)
        return actions

    def _build_settings(self):
        self._settings = QFrame()
        self._settings.setObjectName("puzzleSettings")
        settings = QGridLayout(self._settings)
        settings.setContentsMargins(14, 10, 14, 10)
        settings.setHorizontalSpacing(10)
        settings.setVerticalSpacing(8)
        self._difficulty_label = QLabel()
        self._difficulty = _SettingsCombo()
        self._difficulty.currentIndexChanged.connect(
            lambda _index: self.difficulty_changed.emit(self._difficulty.currentData() or "normal")
        )
        self._theme_label = QLabel()
        self._theme_filter = _SettingsCombo()
        self._theme_filter.currentIndexChanged.connect(
            lambda _index: self.theme_filter_changed.emit(self._theme_filter.currentData() or "")
        )
        self._auto_next = QCheckBox()
        self._auto_next.toggled.connect(self.auto_next_changed.emit)
        settings.addWidget(self._auto_next, 0, 0, 1, 4)
        settings.addWidget(self._difficulty_label, 1, 0)
        settings.addWidget(self._difficulty, 1, 1)
        settings.addWidget(self._theme_label, 1, 2)
        settings.addWidget(self._theme_filter, 1, 3)
        settings.setColumnStretch(1, 1)
        settings.setColumnStretch(3, 1)
        self._settings.setVisible(False)
        return self._settings

    def _build_cards(self):
        self._records_card = _ModeCard(
            "puzzle_home_records",
            icon_name="list",
            layout_mode="row",
            show_button=False,
        )
        self._records_card.setObjectName("puzzleRecordsCard")
        self._records_card.clicked.connect(self.profile_requested.emit)

        self._daily_card = _ModeCard(
            "puzzle_home_daily",
            "puzzle_daily_start",
            "play",
            layout_mode="daily",
        )
        self._daily_card.setObjectName("puzzleDailyCard")
        self._daily_card.button.setProperty("primary", True)
        self._daily_art = _MiniBoardArt()
        self._daily_card.add_control(self._daily_art)
        self._daily_card.clicked.connect(self.daily_requested.emit)

        self._challenge_card = _ModeCard(
            "puzzle_home_challenge",
            "puzzle_challenge_start",
            "learn_swords",
            layout_mode="challenge",
        )
        self._challenge_card.setObjectName("puzzleChallengeCard")
        self._challenge = QComboBox()
        self._challenge.setObjectName("puzzleChallengeCombo")
        self._challenge.setFixedHeight(40)
        self._challenge_card.add_control(self._challenge)
        self._challenge_card.clicked.connect(
            lambda: self.challenge_requested.emit(self._challenge.currentData() or "storm")
        )

    def _build_library(self):
        self._library_box = QFrame()
        self._library_box.setObjectName("puzzleLibraryBox")
        self._library_box.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        library_layout = QVBoxLayout(self._library_box)
        library_layout.setContentsMargins(20, 16, 20, 18)
        library_layout.setSpacing(12)
        collections_header = QHBoxLayout()
        collections_header.setSpacing(10)
        self._collections_icon = QLabel()
        self._collections_icon.setObjectName("puzzleModeIcon")
        self._collections_icon.setFixedSize(32, 32)
        self._collections_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._collections_label = QLabel()
        self._collections_label.setObjectName("puzzleModeTitle")
        self._btn_library = QPushButton()
        self._btn_library.setObjectName("puzzleModeButton")
        self._btn_library.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_library.clicked.connect(self.library_requested.emit)
        collections_header.addWidget(self._collections_icon)
        collections_header.addWidget(self._collections_label)
        collections_header.addStretch(1)
        collections_header.addWidget(self._btn_library)
        library_layout.addLayout(collections_header)
        self._collection_grid = QGridLayout()
        self._collection_grid.setHorizontalSpacing(8)
        self._collection_grid.setVerticalSpacing(8)
        self._collection_grid.setColumnStretch(0, 1)
        self._collection_grid.setColumnStretch(1, 1)
        library_layout.addLayout(self._collection_grid)
        self._empty_card = QFrame()
        self._empty_card.setObjectName("puzzleLibraryEmpty")
        empty_layout = QVBoxLayout(self._empty_card)
        empty_layout.setContentsMargins(12, 12, 12, 12)
        empty_layout.setSpacing(10)
        self._import_button = QPushButton()
        self._import_button.setObjectName("puzzleImportButton")
        self._import_button.setFixedHeight(40)
        self._import_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._import_button.clicked.connect(self.import_requested.emit)
        empty_layout.addWidget(self._import_button, 0, Qt.AlignmentFlag.AlignHCenter)
        self._empty_card.setVisible(False)
        library_layout.addWidget(self._empty_card, 1)
        return self._library_box

    def eventFilter(self, watched, event):
        if watched is self._stage and event.type() == QEvent.Type.Resize:
            self._place_stage_pattern()
            self._place_settings()
        return super().eventFilter(watched, event)

    def _place_stage_pattern(self):
        width = max(1, self._stage.width())
        height = max(1, self._stage.height())
        pattern_width = min(360, width)
        pattern_height = min(240, height)
        self._stage_pattern.setGeometry(width - pattern_width, 0, pattern_width, pattern_height)
        self._stage_pattern.lower()

    def _place_settings(self):
        left = 28
        right = 24
        top = 24 + 36 + 10
        width = max(1, self._stage.width() - left - right)
        self._settings.setFixedWidth(width)
        layout = self._settings.layout()
        if layout is not None:
            layout.activate()
        height = self._settings.sizeHint().height()
        self._settings.setGeometry(left, top, width, height)
        if self._settings.isVisible():
            self._settings.raise_()

    def _toggle_settings(self, visible):
        visible = bool(visible)
        if visible:
            self._place_settings()
            self._settings.show()
            self._settings.raise_()
        else:
            self._settings.hide()

    def set_online(self, online, rating=None):
        self._online = bool(online)
        self._rating = rating
        self._hero_title.setText(
            t(
                "puzzle_hub_online_title" if self._online else "puzzle_hub_local_title",
                self._language,
            )
        )
        self._hero_sub.setText("" if self._online else t("puzzle_home_signin_hint", self._language))
        self._hero_sub.setVisible(not self._online)
        self._rating_box.setVisible(self._online and rating is not None)
        if rating is not None:
            self._rating_value.setText(str(round(float(rating))))
        self._btn_train.setText(
            t("puzzle_home_ladder" if self._online else "puzzle_home_train", self._language)
        )
        self._btn_signin.setVisible(not self._online)
        self._btn_practice.setVisible(self._online)
        for card in (self._records_card, self._daily_card, self._challenge_card):
            card.setVisible(self._online)

    def set_train_enabled(self, enabled):
        self._btn_train.setEnabled(bool(enabled))

    def set_piece_set(self, name):
        self._daily_art.set_piece_set(name)
        self._queen_art.set_piece_set(name)

    def set_board_theme(self, name):
        self._daily_art.set_board_theme(name)

    def set_collections(self, collections, language):
        self._language = language
        while self._collection_grid.count():
            item = self._collection_grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.deleteLater()
        self._cards = []
        visible = list(collections)
        single = len(visible) == 1
        for index, collection in enumerate(visible):
            card = _CollectionCard(collection, language)
            card.clicked_id.connect(self.collection_requested.emit)
            self._cards.append(card)
            if single:
                self._collection_grid.addWidget(card, 0, 0, 1, 2)
            else:
                self._collection_grid.addWidget(card, index // 2, index % 2)
        self._empty_card.setVisible(not visible)
        self._btn_library.setVisible(bool(visible))

    def _fill_combo(self, combo, items, fallback):
        current = combo.currentData()
        if current is None:
            current = fallback
        combo.blockSignals(True)
        combo.clear()
        for data, key in items:
            combo.addItem(t(key, self._language), data)
        index = combo.findData(current)
        combo.setCurrentIndex(index if index >= 0 else 0)
        combo.blockSignals(False)

    def apply_icons(self, theme):
        self._theme = theme
        self._btn_settings.setIcon(action_icon(theme, "settings", size=18, color="#cfd4da"))
        self._hero_icon.setPixmap(
            action_icon(theme, "puzzle", size=22, color="#f4f5f7").pixmap(22, 22)
        )
        icon = action_icon(theme, "book", size=16, color="#ffffff").pixmap(16, 16)
        self._collections_icon.setPixmap(icon)
        self._import_button.setIcon(action_icon(theme, "import", size=16, color="#12151a"))
        self._import_button.setIconSize(QSize(16, 16))
        for card in (self._records_card, self._daily_card, self._challenge_card):
            card.apply_icons(theme)

    def retranslate(self, language):
        self._language = language
        self._rating_caption.setText(t("puzzle_hub_rating", language))
        self._btn_signin.setText(t("puzzle_home_sign_in", language))
        self._btn_library.setText(t("puzzle_home_library", language))
        self._btn_settings.setAccessibleName(t("puzzle_home_settings", language))
        self._difficulty_label.setText(t("puzzle_home_difficulty", language))
        self._theme_label.setText(t("puzzle_home_theme", language))
        self._auto_next.setText(t("puzzle_home_auto_next", language))
        self._fill_combo(
            self._challenge,
            (
                ("storm", "puzzle_challenge_storm"),
                ("racer", "puzzle_challenge_racer"),
            ),
            "storm",
        )
        self._btn_practice.setText(t("puzzle_home_practice", language))
        self._fill_combo(
            self._difficulty,
            (
                ("easy", "puzzle_difficulty_easy"),
                ("normal", "puzzle_difficulty_normal"),
                ("hard", "puzzle_difficulty_hard"),
            ),
            "normal",
        )
        self._fill_combo(self._theme_filter, self._topics, "")
        self._records_card.retranslate(language)
        self._daily_card.retranslate(language)
        self._challenge_card.retranslate(language)
        self._collections_label.setText(t("puzzle_home_collections", language))
        self._import_button.setText(t("puzzle_import", language))
        self.set_online(self._online, self._rating)
        for card in self._cards:
            card.retranslate(language)
        self.apply_icons(self._theme)
