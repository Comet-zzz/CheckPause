from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from checkpause.data.settings import DEFAULT_SERVER_URL, MODE_CLOUD, MODE_LOCAL
from checkpause.gui.account_form import AccountAuthForm
from checkpause.gui.icons import app_logo
from checkpause.i18n import t

CARD_WIDTH = 400


class WelcomePage(QWidget):
    """First launch: sign in to the cloud account, or step in offline.

    The cloud account is the only identity the app has, so this is where it is
    created or restored. A user with no network can continue as a local profile
    named ``player`` and sign in later from the settings - the account is the
    same either way, only what is available changes.

    The page does no persistence itself: it reports what was chosen and the
    window writes the profile and the account.
    """

    started = Signal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("welcomePage")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._language = "zh-CN"
        self._auth_form = AccountAuthForm(
            self,
            self._language,
            server_url=DEFAULT_SERVER_URL,
            field_label_object_name="welcomeFieldLabel",
            status_object_names=("welcomeSubtitle", "welcomeStatus"),
            status_alignment=Qt.AlignmentFlag.AlignCenter,
        )
        self._auth_form.completed.connect(self._on_done)
        self._auth_form.busy_changed.connect(self._set_auth_busy)

        self._logo = QLabel()
        self._logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo = app_logo(64)
        if logo is not None:
            self._logo.setPixmap(logo)

        self._title = QLabel()
        self._title.setObjectName("welcomeTitle")
        self._title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._subtitle = QLabel()
        self._subtitle.setObjectName("welcomeSubtitle")
        self._subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._username_label = self._auth_form.username_label
        self._password_label = self._auth_form.password_label
        self._language_label = QLabel()
        self._language_label.setObjectName("welcomeFieldLabel")

        self._username = self._auth_form.username_field
        self._password = self._auth_form.password_field
        self._show_password = self._auth_form.show_password

        self._language_combo = QComboBox()
        self._language_combo.addItem(t("lang_zh", self._language), "zh-CN")
        self._language_combo.addItem(t("lang_en", self._language), "en-US")
        self._language_combo.currentIndexChanged.connect(
            lambda _index: self.retranslate(self._language_combo.currentData())
        )

        self._status = self._auth_form.status_label

        self._register = self._auth_form.register_button
        self._register.setObjectName("welcomePrimary")
        self._register.setDefault(True)
        self._sign_in = self._auth_form.sign_in_button
        self._sign_in.setObjectName("welcomeSecondary")
        self._offline = QPushButton()
        self._offline.setObjectName("welcomeSecondary")
        self._offline.clicked.connect(self._go_offline)

        card = QFrame()
        card.setObjectName("welcomeCard")
        card.setFixedWidth(CARD_WIDTH)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(34, 32, 34, 30)
        card_layout.setSpacing(6)
        card_layout.addWidget(self._logo)
        card_layout.addSpacing(4)
        card_layout.addWidget(self._title)
        card_layout.addWidget(self._subtitle)
        card_layout.addSpacing(18)
        card_layout.addWidget(self._username_label)
        card_layout.addWidget(self._username)
        card_layout.addSpacing(6)
        card_layout.addWidget(self._password_label)
        card_layout.addWidget(self._password)
        card_layout.addWidget(self._show_password)
        card_layout.addSpacing(6)
        card_layout.addWidget(self._language_label)
        card_layout.addWidget(self._language_combo)
        card_layout.addSpacing(4)
        card_layout.addWidget(self._status)
        card_layout.addSpacing(10)

        self._register.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        card_layout.addWidget(self._register)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        for button in (self._sign_in, self._offline):
            button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            buttons.addWidget(button)
        card_layout.addLayout(buttons)

        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(card)
        row.addStretch(1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.addStretch(1)
        layout.addLayout(row)
        layout.addStretch(1)

        self.retranslate(self._language)

    def prepare(self, language="zh-CN"):
        self._language = language
        self.retranslate(language)
        self._auth_form.reset()
        self._language_combo.setCurrentIndex(1 if language == "en-US" else 0)

    def _on_done(self, result):
        account = result.get("account") or {}
        self.started.emit(
            {
                "language": self._language_combo.currentData(),
                "username": account.get("username", ""),
                "mode": MODE_CLOUD,
                "account": {
                    "username": account.get("username", ""),
                    "token": result.get("token", ""),
                    "balance": account.get("balance"),
                },
            }
        )

    def _go_offline(self):
        if self._auth_form.is_busy:
            return
        self.started.emit(
            {
                "language": self._language_combo.currentData(),
                "username": "player",
                "mode": MODE_LOCAL,
                "account": None,
            }
        )

    def _set_auth_busy(self, value):
        self._offline.setEnabled(not value)
        self._language_combo.setEnabled(not value)

    def retranslate(self, language):
        self._language = language
        self._title.setText(t("welcome_title", language))
        self._subtitle.setText(t("welcome_intro", language))
        self._auth_form.retranslate(language)
        self._language_label.setText(t("label_language", language))
        self._offline.setText(t("welcome_offline", language))
        self._language_combo.setItemText(0, t("lang_zh", language))
        self._language_combo.setItemText(1, t("lang_en", language))
