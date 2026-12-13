from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from checkpause.gui.icons import action_icon
from checkpause.gui.layouts import HOME_MAX_WIDTH
from checkpause.gui.pages.puzzle.shared import (
    _CollectionCard,
    _ModeCard,
    _NoticeMixin,
)
from checkpause.gui.theme import LIGHT
from checkpause.i18n import t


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
        scroll = QScrollArea()
        scroll.setObjectName("puzzleScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        host = QWidget()
        host_layout = QVBoxLayout(host)
        host_layout.setContentsMargins(0, 0, 0, 0)
        inner = QWidget()
        inner.setObjectName("puzzleHub")
        inner.setMaximumWidth(HOME_MAX_WIDTH)
        self._inner = inner
        layout = QVBoxLayout(inner)
        layout.setContentsMargins(32, 28, 32, 32)
        layout.setSpacing(18)
        layout.addWidget(self._build_notice())
        layout.addWidget(self._build_hero())
        layout.addWidget(self._build_settings())
        layout.addLayout(self._build_modes())
        layout.addWidget(self._build_library())
        layout.addStretch(1)
        host_layout.addWidget(inner, 0, Qt.AlignmentFlag.AlignHCenter)
        host_layout.addStretch(1)
        scroll.setWidget(host)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

    def _build_notice(self):
        self._notice = QLabel()
        self._notice.setObjectName("puzzleNotice")
        self._notice.setWordWrap(True)
        self._notice.setVisible(False)
        return self._notice

    def _build_hero(self):
        self._btn_settings = QPushButton()
        self._btn_settings.setObjectName("puzzleIconButton")
        self._btn_settings.setCheckable(True)
        self._btn_settings.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_settings.setFixedSize(30, 30)
        self._btn_settings.setIconSize(QSize(18, 18))
        self._btn_settings.toggled.connect(self._toggle_settings)

        hero = QFrame()
        hero.setObjectName("puzzleHero")
        hero_layout = QGridLayout(hero)
        hero_layout.setContentsMargins(24, 20, 24, 20)
        hero_layout.setHorizontalSpacing(24)
        hero_layout.setVerticalSpacing(12)
        self._hero_icon = QLabel()
        self._hero_icon.setFixedSize(20, 20)
        self._hero_title = QLabel()
        self._hero_title.setObjectName("puzzleHeroTitle")
        title_row = QHBoxLayout()
        title_row.setSpacing(8)
        title_row.addWidget(self._hero_icon)
        title_row.addWidget(self._hero_title)
        title_row.addStretch(1)
        hero_layout.addLayout(title_row, 0, 0)
        hero_layout.addWidget(self._build_rating_box(), 1, 0, Qt.AlignmentFlag.AlignLeft)
        self._hero_sub = QLabel()
        self._hero_sub.setObjectName("puzzleHeroSub")
        self._hero_sub.setWordWrap(True)
        hero_layout.addWidget(self._hero_sub, 1, 0, Qt.AlignmentFlag.AlignLeft)
        hero_layout.addLayout(
            self._build_hero_actions(),
            1,
            1,
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom,
        )
        hero_layout.addWidget(
            self._btn_settings,
            0,
            1,
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight,
        )
        hero_layout.setColumnStretch(0, 1)
        return hero

    def _build_rating_box(self):
        self._rating_box = QWidget()
        rating_layout = QHBoxLayout(self._rating_box)
        rating_layout.setContentsMargins(0, 0, 0, 0)
        rating_layout.setSpacing(8)
        self._rating_caption = QLabel()
        self._rating_caption.setObjectName("puzzleHeroRatingCaption")
        self._rating_value = QLabel("—")
        self._rating_value.setObjectName("puzzleHeroRating")
        rating_layout.addWidget(self._rating_caption, 0, Qt.AlignmentFlag.AlignBottom)
        rating_layout.addWidget(self._rating_value, 0, Qt.AlignmentFlag.AlignBottom)
        rating_layout.addStretch(1)
        return self._rating_box

    def _build_hero_actions(self):
        self._btn_train = QPushButton()
        self._btn_train.setObjectName("puzzlePrimaryButton")
        self._btn_train.setMinimumWidth(132)
        self._btn_train.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_train.clicked.connect(self.train_requested.emit)
        self._btn_practice = QPushButton()
        self._btn_practice.setObjectName("puzzleGhostButton")
        self._btn_practice.setMinimumWidth(132)
        self._btn_practice.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_practice.clicked.connect(self.practice_requested.emit)
        self._btn_signin = QPushButton()
        self._btn_signin.setObjectName("puzzleSecondaryButton")
        self._btn_signin.setMinimumWidth(132)
        self._btn_signin.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_signin.clicked.connect(self.sign_in_requested.emit)
        actions = QHBoxLayout()
        actions.setSpacing(8)
        actions.addWidget(self._btn_train)
        actions.addWidget(self._btn_practice)
        actions.addWidget(self._btn_signin)
        return actions

    def _build_settings(self):
        self._settings = QFrame()
        self._settings.setObjectName("puzzleSettings")
        settings = QGridLayout(self._settings)
        settings.setContentsMargins(14, 10, 14, 10)
        settings.setHorizontalSpacing(10)
        settings.setVerticalSpacing(8)
        self._difficulty_label = QLabel()
        self._difficulty = QComboBox()
        self._difficulty.setObjectName("puzzleRange")
        self._difficulty.currentIndexChanged.connect(
            lambda _index: self.difficulty_changed.emit(self._difficulty.currentData() or "normal")
        )
        self._theme_label = QLabel()
        self._theme_filter = QComboBox()
        self._theme_filter.setObjectName("puzzleRange")
        self._theme_filter.currentIndexChanged.connect(
            lambda _index: self.theme_filter_changed.emit(self._theme_filter.currentData() or "")
        )
        self._auto_next = QCheckBox()
        self._auto_next.toggled.connect(self.auto_next_changed.emit)
        settings.addWidget(self._difficulty_label, 0, 0)
        settings.addWidget(self._difficulty, 0, 1)
        settings.addWidget(self._theme_label, 0, 2)
        settings.addWidget(self._theme_filter, 0, 3)
        settings.addWidget(self._auto_next, 1, 0, 1, 4)
        settings.setColumnStretch(1, 1)
        settings.setColumnStretch(3, 1)
        self._settings.setVisible(False)
        return self._settings

    def _build_modes(self):
        modes = QHBoxLayout()
        modes.setSpacing(12)
        self._records_card = _ModeCard(
            "puzzle_home_records",
            "puzzle_records_text",
            "puzzle_mode_view",
            "list",
        )
        self._records_card.clicked.connect(self.profile_requested.emit)
        self._daily_card = _ModeCard(
            "puzzle_home_daily",
            "puzzle_daily_text",
            "puzzle_mode_start",
            "play",
        )
        self._daily_card.clicked.connect(self.daily_requested.emit)
        self._challenge_card = _ModeCard(
            "puzzle_home_challenge",
            "puzzle_challenge_text",
            "puzzle_mode_start",
            "learn_swords",
        )
        self._challenge = QComboBox()
        self._challenge.setObjectName("puzzleRange")
        self._challenge_card.add_control(self._challenge)
        self._challenge_card.clicked.connect(
            lambda: self.challenge_requested.emit(self._challenge.currentData() or "storm")
        )
        modes.addWidget(self._records_card, 1)
        modes.addWidget(self._daily_card, 1)
        modes.addWidget(self._challenge_card, 1)
        return modes

    def _build_library(self):
        self._library_box = QFrame()
        self._library_box.setObjectName("puzzleLibraryBox")
        library_layout = QVBoxLayout(self._library_box)
        library_layout.setContentsMargins(16, 14, 16, 16)
        library_layout.setSpacing(10)
        collections_header = QHBoxLayout()
        collections_header.setSpacing(8)
        self._collections_icon = QLabel()
        self._collections_icon.setFixedSize(18, 18)
        self._collections_label = QLabel()
        self._collections_label.setObjectName("puzzleModeTitle")
        self._btn_library = QPushButton()
        self._btn_library.setObjectName("puzzleGhostButton")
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
        self._empty_card = QWidget()
        self._empty_card.setObjectName("puzzleLibraryEmpty")
        empty_layout = QVBoxLayout(self._empty_card)
        empty_layout.setContentsMargins(16, 18, 16, 18)
        empty_layout.setSpacing(10)
        self._empty_label = QLabel()
        self._empty_label.setObjectName("puzzleLibraryEmptyText")
        self._empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._import_button = QPushButton()
        self._import_button.setObjectName("puzzleSecondaryButton")
        self._import_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._import_button.clicked.connect(self.import_requested.emit)
        empty_layout.addWidget(self._empty_label, 0, Qt.AlignmentFlag.AlignHCenter)
        empty_layout.addWidget(self._import_button, 0, Qt.AlignmentFlag.AlignHCenter)
        self._empty_card.setVisible(False)
        library_layout.addWidget(self._empty_card)
        return self._library_box

    def resizeEvent(self, event):
        super().resizeEvent(event)
        width = max(0, min(1180, self.width() - 64))
        if self._inner.width() != width:
            self._inner.setFixedWidth(width)

    def _toggle_settings(self, visible):
        self._settings.setVisible(bool(visible))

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
        self._btn_settings.setIcon(action_icon(theme, "settings", size=18))
        self._hero_icon.setPixmap(action_icon(theme, "puzzle", size=20).pixmap(20, 20))
        self._collections_icon.setPixmap(action_icon(theme, "book", size=18).pixmap(18, 18))
        for card in (self._records_card, self._daily_card, self._challenge_card):
            card.apply_icons(theme)

    def retranslate(self, language):
        self._language = language
        self._rating_caption.setText(t("puzzle_hub_rating", language))
        self._btn_signin.setText(t("puzzle_home_sign_in", language))
        self._btn_library.setText(t("puzzle_home_library", language))
        self._btn_settings.setToolTip(t("puzzle_home_settings", language))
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
        self._empty_label.setText(t("puzzle_home_no_collections", language))
        self._import_button.setText(t("puzzle_import", language))
        self.set_online(self._online, self._rating)
        for card in self._cards:
            card.retranslate(language)
        self.apply_icons(self._theme)
