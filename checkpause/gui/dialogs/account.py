from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QIcon, QPainter, QPen
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from checkpause.assets import STOCKFISH_AVATAR
from checkpause.data.profile import get_avatar, get_unlocked_avatars
from checkpause.data.settings import DEFAULT_SERVER_URL
from checkpause.gui.account_form import AccountAuthForm
from checkpause.gui.icons import apply_action_icon, avatar_image
from checkpause.gui.theme import LIGHT, token_color
from checkpause.gui.workers import AccountWorker
from checkpause.i18n import t

# How often to ask whether a payment has landed, and when to stop asking.
# Three seconds feels immediate without hammering the server; ten minutes is
# longer than the cashier holds an order anyway.
POLL_INTERVAL_MS = 3000
POLL_LIMIT = 200


class _Spinner(QWidget):
    """A small rotating arc used for local busy feedback."""

    def __init__(self, size=16, parent=None):
        super().__init__(parent)
        self._angle = 0
        self._color = QColor("#000000")
        self.setFixedSize(size, size)
        self._timer = QTimer(self)
        self._timer.setInterval(60)
        self._timer.timeout.connect(self._tick)

    def set_color(self, color):
        self._color = QColor(color)
        self.update()

    def start(self):
        self._timer.start()

    def stop(self):
        self._timer.stop()

    def _tick(self):
        self._angle = (self._angle + 30) % 360
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = self.rect().adjusted(2, 2, -2, -2)
        track = QColor(self._color)
        track.setAlpha(45)
        painter.setPen(QPen(track, 2))
        painter.drawEllipse(rect)
        arc = QPen(self._color, 2)
        arc.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(arc)
        painter.drawArc(rect, self._angle * 16, 270 * 16)


class _AvatarPickerDialog(QDialog):
    """A small popup with the avatars this local profile owns."""

    def __init__(self, parent, language, avatar_name, unlocked_avatars):
        super().__init__(parent)
        self._language = language
        self._avatar_name = avatar_name
        self._unlocked_avatars = tuple(unlocked_avatars)
        self._avatar_buttons = {}
        self.setObjectName("avatarPickerDialog")
        self.setWindowTitle(t("cloud_account_avatar_title", language))
        self._build()
        self.adjustSize()

    def _build(self):
        grid = QGridLayout(self)
        grid.setContentsMargins(20, 18, 20, 18)
        grid.setSpacing(12)
        self._avatar_group = QButtonGroup(self)
        self._avatar_group.setExclusive(True)
        columns = max(1, min(4, len(self._unlocked_avatars)))
        for index, name in enumerate(self._unlocked_avatars):
            button = QPushButton()
            button.setObjectName("avatarChoice")
            button.setCheckable(True)
            button.setFixedSize(64, 64)
            button.setIcon(QIcon(avatar_image(name, 48)))
            button.setIconSize(QSize(48, 48))
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setAccessibleName(t("avatar_name_" + name, self._language))
            button.setChecked(name == self._avatar_name)
            self._avatar_group.addButton(button, index)
            self._avatar_buttons[name] = button
            grid.addWidget(button, index // columns, index % columns)
        self._avatar_group.idClicked.connect(self._on_avatar_clicked)

    def _on_avatar_clicked(self, index):
        if not 0 <= index < len(self._unlocked_avatars):
            return
        self._avatar_name = self._unlocked_avatars[index]
        self.accept()

    def avatar_name(self):
        return self._avatar_name


class _AvatarUnlockedDialog(QDialog):
    """Announce the first win against Stockfish and offer the fish avatar."""

    def __init__(self, parent, language, avatar_name=STOCKFISH_AVATAR):
        super().__init__(parent)
        self._language = language
        self._avatar_name = avatar_name
        self._equip = False
        self.setObjectName("avatarUnlockedDialog")
        self.setWindowTitle(t("avatar_unlocked_title", language))
        self.setFixedWidth(320)
        self._build()
        self.adjustSize()

    def _build(self):
        avatar = QLabel()
        avatar.setObjectName("unlockAvatar")
        avatar.setFixedSize(96, 96)
        avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        avatar.setPixmap(avatar_image(self._avatar_name, 72))

        title = QLabel(t("avatar_unlocked_title", self._language))
        title.setObjectName("unlockTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        body = QLabel(t("avatar_unlocked_body", self._language))
        body.setObjectName("unlockBody")
        body.setWordWrap(True)
        body.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._later_button = QPushButton(t("avatar_unlocked_later", self._language))
        self._later_button.clicked.connect(self.reject)
        self._equip_button = QPushButton(t("avatar_unlocked_equip", self._language))
        self._equip_button.setObjectName("primaryButton")
        self._equip_button.clicked.connect(self._equip_and_accept)
        buttons = QHBoxLayout()
        buttons.setContentsMargins(0, 0, 0, 0)
        buttons.setSpacing(8)
        buttons.addWidget(self._later_button, 1)
        buttons.addWidget(self._equip_button, 1)

        card = QFrame()
        card.setObjectName("unlockCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(24, 24, 24, 20)
        card_layout.setSpacing(8)
        card_layout.addWidget(avatar, 0, Qt.AlignmentFlag.AlignHCenter)
        card_layout.addWidget(title)
        card_layout.addWidget(body)
        card_layout.addSpacing(8)
        card_layout.addLayout(buttons)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.addWidget(card)

    def _equip_and_accept(self):
        self._equip = True
        self.accept()

    def equip_requested(self):
        return self._equip


def avatar_unlocked_dialog(parent, language, avatar_name=STOCKFISH_AVATAR):
    dialog = _AvatarUnlockedDialog(parent, language, avatar_name)
    dialog.exec()
    return dialog.equip_requested()


class _CloudAccountDialog(QDialog):
    """Sign in, register, or just look at the balance."""

    def __init__(self, parent, language, config=None, profile=None, on_avatar=None):
        super().__init__(parent)
        config = config or {}
        self._language = language
        self._theme = getattr(parent, "_theme", LIGHT)
        self._server_url = (config.get("server_url") or "").strip() or DEFAULT_SERVER_URL
        self._account = dict(config.get("account") or {})
        self._profile = profile
        self._on_avatar = on_avatar
        self._avatar_name = get_avatar(profile)
        self._unlocked_avatars = get_unlocked_avatars(profile)
        self._worker_parent = parent if parent is not None else self
        self._changed = {"value": False, "action": ""}
        self._worker = None
        self._poll = {"timer": None, "worker": None, "order_id": "", "tries": 0}
        self._busy_action = None
        self._topup_open = False
        self._topup_anim = None
        self.setObjectName("accountDialog")
        self.setWindowTitle(t("cloud_account_title", language))
        self.setFixedWidth(380)
        self._build()
        self._connect()
        self._apply_icons()
        self._refresh()
        if self._signed_in():
            self._run("me", token=self._account.get("token", ""))

    def result_account(self):
        if not self._changed["value"]:
            return None
        return dict(self._account, action=self._changed["action"])

    def _build(self):
        self._build_auth()
        self._build_session()
        self._build_layout()

    def _build_auth(self):
        self._auth_form = AccountAuthForm(
            self,
            self._language,
            server_url=self._server_url,
            username=self._account.get("username", ""),
            show_server_settings=True,
            status_object_names=("accountStatusLine", "accountStatusLine"),
            show_errors_in_status=False,
            worker_parent=self._worker_parent,
        )
        self._status = self._auth_form.status_label
        self._username_field = self._auth_form.username_field
        self._password_field = self._auth_form.password_field
        self._server_field = self._auth_form.server_field
        self._advanced_toggle = self._auth_form.advanced_toggle
        self._server_box = self._auth_form.server_box
        self._sign_in_button = self._auth_form.sign_in_button
        self._register_button = self._auth_form.register_button
        self._sign_in_button.setObjectName("primaryButton")

        form = QFormLayout()
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(8)
        form.addRow(t("cloud_account_username", self._language), self._username_field)
        form.addRow(t("cloud_account_password", self._language), self._password_field)
        form.addRow("", self._auth_form.show_password)

        sign_buttons = QHBoxLayout()
        sign_buttons.setSpacing(8)
        sign_buttons.addWidget(self._sign_in_button, 1)
        sign_buttons.addWidget(self._register_button, 1)

        self._auth_box = QWidget()
        self._auth_box.setObjectName("accountAuth")
        auth_layout = QVBoxLayout(self._auth_box)
        auth_layout.setContentsMargins(0, 0, 0, 0)
        auth_layout.setSpacing(8)
        auth_layout.addLayout(form)
        auth_layout.addWidget(self._advanced_toggle)
        auth_layout.addWidget(self._server_box)
        auth_layout.addLayout(sign_buttons)

    def _avatar_button(self):
        button = QPushButton()
        button.setObjectName("accountAvatar")
        button.setFixedSize(52, 52)
        button.setIconSize(QSize(48, 48))
        button.setAccessibleName(t("cloud_account_avatar_title", self._language))
        button.clicked.connect(self._choose_avatar)
        return button

    def _build_local_identity(self):
        self._local_avatar = self._avatar_button()
        self._local_name_label = QLabel()
        self._local_name_label.setObjectName("accountName")

        self._local_card = QFrame()
        self._local_card.setObjectName("accountCard")
        layout = QHBoxLayout(self._local_card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(12)
        layout.addWidget(self._local_avatar)
        layout.addWidget(self._local_name_label, 1)

    def _build_session(self):
        self._build_identity()
        self._build_local_identity()
        self._build_topup()
        account_card = QFrame()
        account_card.setObjectName("accountCard")
        card_layout = QVBoxLayout(account_card)
        card_layout.setContentsMargins(16, 14, 16, 14)
        card_layout.setSpacing(10)
        card_layout.addWidget(self._identity_box)
        card_layout.addWidget(self._topup_box)

        account_actions = QHBoxLayout()
        account_actions.setContentsMargins(0, 0, 0, 0)
        account_actions.setSpacing(8)
        account_actions.addWidget(self._sign_out_button)
        account_actions.addStretch(1)
        account_actions.addWidget(self._delete_button)

        self._account_box = QWidget()
        self._account_box.setObjectName("accountSession")
        account_layout = QVBoxLayout(self._account_box)
        account_layout.setContentsMargins(0, 0, 0, 0)
        account_layout.setSpacing(10)
        account_layout.addWidget(account_card)
        account_layout.addLayout(account_actions)

    def _build_identity(self):
        self._subtitle = QLabel(t("cloud_account_subtitle", self._language))
        self._subtitle.setObjectName("accountSubtitle")
        self._subtitle.setWordWrap(True)

        self._rename_button = QPushButton()
        self._rename_button.setObjectName("iconButton")
        self._rename_button.setFixedSize(24, 24)
        self._rename_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._rename_button.setAccessibleName(t("cloud_account_rename", self._language))
        self._refresh_button = QPushButton()
        self._refresh_button.setObjectName("iconButton")
        self._refresh_button.setFixedSize(24, 24)
        self._refresh_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._refresh_button.setAccessibleName(t("cloud_account_refresh", self._language))
        self._topup_toggle = QPushButton(t("cloud_topup_title", self._language))
        self._topup_toggle.setObjectName("accountPill")
        self._topup_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self._sign_out_button = QPushButton(t("cloud_account_sign_out", self._language))
        self._sign_out_button.setObjectName("linkButton")
        self._delete_button = QPushButton(t("cloud_account_delete", self._language))
        self._delete_button.setObjectName("dangerButton")

        self._avatar = self._avatar_button()

        self._name_label = QLabel()
        self._name_label.setObjectName("accountName")

        name_row = QHBoxLayout()
        name_row.setContentsMargins(0, 0, 0, 0)
        name_row.setSpacing(6)
        name_row.addWidget(self._name_label)
        name_row.addWidget(self._rename_button)
        name_row.addStretch(1)

        header_row = QHBoxLayout()
        header_row.setContentsMargins(0, 0, 0, 0)
        header_row.setSpacing(12)
        header_row.addWidget(self._avatar)
        header_row.addLayout(name_row, 1)

        self._balance_value = QLabel()
        self._balance_value.setObjectName("accountBalanceValue")
        self._balance_unit = QLabel(t("cloud_account_balance_unit", self._language))
        self._balance_unit.setObjectName("accountBalanceUnit")

        self._refresh_spinner = _Spinner(16)
        refresh_spinner_page = QWidget()
        spinner_layout = QHBoxLayout(refresh_spinner_page)
        spinner_layout.setContentsMargins(0, 0, 0, 0)
        spinner_layout.addWidget(self._refresh_spinner, 0, Qt.AlignmentFlag.AlignCenter)
        self._refresh_switch = QStackedWidget()
        self._refresh_switch.setFixedSize(24, 24)
        self._refresh_switch.addWidget(self._refresh_button)
        self._refresh_switch.addWidget(refresh_spinner_page)

        balance_row = QHBoxLayout()
        balance_row.setContentsMargins(0, 0, 0, 0)
        balance_row.setSpacing(6)
        balance_row.addWidget(self._balance_value, 0, Qt.AlignmentFlag.AlignBottom)
        balance_row.addWidget(self._balance_unit, 0, Qt.AlignmentFlag.AlignBottom)
        balance_row.addStretch(1)
        balance_row.addWidget(self._refresh_switch)
        balance_row.addWidget(self._topup_toggle)

        self._identity_box = QWidget()
        box_layout = QVBoxLayout(self._identity_box)
        box_layout.setContentsMargins(0, 0, 0, 0)
        box_layout.setSpacing(10)
        box_layout.addLayout(header_row)
        box_layout.addWidget(self._divider())
        box_layout.addLayout(balance_row)

    def _build_topup(self):
        # Buying credits. The server owns the prices; this only picks one of the
        # packs it offers and then hands the browser over to the payment page.
        self._pack_combo = QComboBox()
        self._buy_button = QPushButton(t("cloud_topup_buy", self._language))
        self._buy_button.setObjectName("primaryButton")
        self._buy_button.setMinimumHeight(30)
        self._buy_spinner = _Spinner(16)
        buy_spinner_page = QWidget()
        spinner_layout = QHBoxLayout(buy_spinner_page)
        spinner_layout.setContentsMargins(0, 0, 0, 0)
        spinner_layout.addWidget(self._buy_spinner, 0, Qt.AlignmentFlag.AlignCenter)
        self._buy_switch = QStackedWidget()
        self._buy_switch.setFixedHeight(34)
        self._buy_switch.addWidget(self._buy_button)
        self._buy_switch.addWidget(buy_spinner_page)
        self._topup_status = QLabel()
        self._topup_status.setWordWrap(True)
        self._topup_status.setVisible(False)
        topup_hint = QLabel(t("cloud_topup_hint", self._language))
        topup_hint.setObjectName("accountHint")
        topup_hint.setWordWrap(True)

        self._topup_box = QFrame()
        self._topup_box.setObjectName("accountTopupPanel")
        box_layout = QVBoxLayout(self._topup_box)
        box_layout.setContentsMargins(12, 10, 12, 10)
        box_layout.setSpacing(8)
        box_layout.addWidget(self._pack_combo)
        box_layout.addWidget(self._buy_switch)
        box_layout.addWidget(self._topup_status)
        box_layout.addWidget(topup_hint)
        self._topup_box.setVisible(False)

    def _build_layout(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)
        layout.addWidget(self._local_card)
        layout.addWidget(self._subtitle)
        layout.addWidget(self._status)
        layout.addWidget(self._auth_box)
        layout.addWidget(self._account_box)
        self._everything = (self._local_card, self._auth_box, self._account_box)

    @staticmethod
    def _divider():
        line = QFrame()
        line.setObjectName("accountDivider")
        line.setFixedHeight(1)
        return line

    def _apply_icons(self):
        apply_action_icon(self._rename_button, self._theme, "edit", 14)
        apply_action_icon(self._refresh_button, self._theme, "reset", 14)
        color = token_color(self._theme, "accent")
        self._refresh_spinner.set_color(color)
        self._buy_spinner.set_color(color)

    def _connect(self):
        self._auth_form.completed.connect(self._on_auth_done)
        self._auth_form.failed.connect(self._on_failed)
        self._auth_form.validation_failed.connect(self._on_auth_validation_failed)
        self._auth_form.busy_changed.connect(self._on_auth_busy)
        self._rename_button.clicked.connect(self._rename)
        self._refresh_button.clicked.connect(self._refresh_account)
        self._topup_toggle.clicked.connect(self._toggle_topup)
        self._sign_out_button.clicked.connect(self._sign_out)
        self._delete_button.clicked.connect(self._delete_account)
        self._buy_button.clicked.connect(self._buy)

    def _signed_in(self):
        return bool(self._account.get("token"))

    def _show_status(self):
        if not self._signed_in():
            self._subtitle.setVisible(True)
            self._account_box.setVisible(False)
            self._topup_box.setVisible(False)
            self._topup_open = False
            self._topup_toggle.setText(t("cloud_topup_title", self._language))
            return
        self._subtitle.setVisible(False)
        self._account_box.setVisible(True)
        self._status.setVisible(False)
        username = self._account.get("username", "")
        self._name_label.setText(username)
        balance = self._account.get("balance")
        self._balance_value.setText("—" if balance is None else str(balance))

    def _apply_avatar(self):
        icon = QIcon(avatar_image(self._avatar_name, 48))
        self._avatar.setIcon(icon)
        self._local_avatar.setIcon(icon)

    def _choose_avatar(self):
        if self._profile is None or len(self._unlocked_avatars) <= 1:
            return
        picker = _AvatarPickerDialog(
            self, self._language, self._avatar_name, self._unlocked_avatars
        )
        if picker.exec() != QDialog.DialogCode.Accepted:
            return
        name = picker.avatar_name()
        if not name or name == self._avatar_name:
            return
        self._avatar_name = name
        self._apply_avatar()
        if self._on_avatar is not None:
            self._on_avatar(name)

    def _refresh(self):
        logged_in = self._signed_in()
        has_profile = self._profile is not None
        self._auth_box.setVisible(not logged_in)
        self._local_card.setVisible(has_profile and not logged_in)
        self._local_name_label.setText((self._profile or {}).get("username", ""))
        self._avatar.setEnabled(has_profile)
        can_choose = has_profile and len(self._unlocked_avatars) > 1
        for button in (self._avatar, self._local_avatar):
            button.setProperty("clickable", can_choose)
            button.setCursor(
                Qt.CursorShape.PointingHandCursor if can_choose else Qt.CursorShape.ArrowCursor
            )
            button.style().unpolish(button)
            button.style().polish(button)
        self._apply_avatar()
        if not logged_in:
            self._username_field.setFocus()
        self._show_status()
        self.adjustSize()

    def _set_busy(self, value):
        self._set_enabled(not value)
        refresh_busy = value and self._busy_action in ("me", "packs")
        buy_busy = value and self._busy_action == "open_order"
        if refresh_busy:
            self._refresh_spinner.start()
            self._refresh_switch.setCurrentIndex(1)
        else:
            self._refresh_spinner.stop()
            self._refresh_switch.setCurrentIndex(0)
        if buy_busy:
            self._buy_spinner.start()
            self._buy_switch.setCurrentIndex(1)
        else:
            self._buy_spinner.stop()
            self._buy_switch.setCurrentIndex(0)
        if not value:
            self._busy_action = None
            self._refresh()

    def _set_enabled(self, enabled):
        for widget in self._everything:
            widget.setEnabled(enabled)

    def _finish(self):
        self._worker = None
        self._set_busy(False)

    def _on_done(self, action, result):
        if action == "packs":
            self._on_packs(result)
        elif action == "open_order":
            self._on_open_order(result)
        else:
            self._apply_account_result(action, result)
            self._after_action(action)

    def _on_packs(self, result):
        self._pack_combo.clear()
        for pack in result.get("packs") or []:
            price = pack.get("price_cents", 0) / 100
            self._pack_combo.addItem(
                t(
                    "cloud_topup_pack",
                    self._language,
                    price=f"{price:.2f}",
                    credits=pack.get("credits", 0),
                ),
                pack.get("product_id"),
            )
        self._finish()

    def _on_open_order(self, result):
        order = result.get("order") or {}
        if order.get("pay_url"):
            self._topup_status.setText(t("cloud_topup_waiting", self._language))
            self._topup_status.setVisible(True)
            # The hosted checkout belongs in a browser, so the desktop app
            # opens a page rather than trying to become a web application.
            QDesktopServices.openUrl(QUrl(order["pay_url"]))
            self._start_polling(order.get("order_id", ""))
        self._finish()

    def _apply_account_result(self, action, result):
        self._changed["value"] = True
        self._changed["action"] = action
        self._account.update(
            {
                "id": (result.get("account") or {}).get("id"),
                "username": (result.get("account") or {}).get("username", ""),
                "token": result.get("token", ""),
                "balance": (result.get("account") or {}).get("balance"),
                "rename_fee": (result.get("account") or {}).get("rename_fee"),
            }
        )
        self._finish()

    def _after_action(self, action):
        if action in ("sign_in", "register"):
            QMessageBox.information(
                self,
                t("cloud_account_title", self._language),
                t(
                    "cloud_account_welcome",
                    self._language,
                    username=self._account["username"],
                ),
            )
        elif action == "rename":
            QMessageBox.information(
                self,
                t("cloud_rename_title", self._language),
                t("cloud_rename_done", self._language, username=self._account["username"]),
            )
        elif action == "sign_out":
            # A logout ends the dialog rather than leaving the user on a
            # just-emptied form; the window then returns to the sign-in screen.
            self.accept()
        elif action == "delete_account":
            QMessageBox.information(
                self,
                t("cloud_delete_title", self._language),
                t("cloud_delete_done", self._language),
            )
            self.accept()
        elif action == "me" and self._pack_combo.count() == 0 and self._signed_in():
            # The prices are the server's to decide; ask once per dialog.
            self._run("packs")

    def _on_failed(self, message, action=None):
        self._finish()
        if action in ("me", "packs"):
            return
        QMessageBox.warning(self, t("cloud_account_title", self._language), message)

    def _on_auth_busy(self, value):
        self._set_enabled(not value)

    def _on_auth_done(self, result):
        self._on_done(self._auth_form.action, result)

    def _on_auth_validation_failed(self, message):
        QMessageBox.warning(self, t("cloud_account_title", self._language), message)

    def _run(self, action, **values):
        if self._worker is not None:
            return
        self._busy_action = action
        self._set_busy(True)
        # Parented to the window rather than the dialog: closing the dialog
        # must never destroy a thread that is still running.
        worker = AccountWorker(
            action,
            self._server_field.text().strip(),
            self._language,
            parent=self._worker_parent,
            **values,
        )
        worker.done.connect(lambda result: self._on_done(action, result))
        worker.failed.connect(lambda message: self._on_failed(message, action))
        worker.finished.connect(worker.deleteLater)
        self._worker = worker
        worker.start()

    def _refresh_account(self):
        self._run("me", token=self._account.get("token", ""))

    def _toggle_topup(self):
        opening = not self._topup_open
        self._topup_open = opening
        self._topup_toggle.setText(
            t(
                "cloud_topup_hide" if opening else "cloud_topup_title",
                self._language,
            )
        )
        if self._topup_anim is not None:
            self._topup_anim.stop()
        if opening:
            self._topup_box.setVisible(True)
            self._topup_box.setMaximumHeight(16777215)
            target = self._topup_box.sizeHint().height()
            self._topup_box.setMaximumHeight(0)
            start_value, end_value = 0, target
            finished = self._finish_topup_open
        else:
            start_value, end_value = self._topup_box.height(), 0
            finished = self._finish_topup_close
        self._topup_anim = QPropertyAnimation(self._topup_box, b"maximumHeight", self)
        self._topup_anim.setDuration(160)
        self._topup_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._topup_anim.setStartValue(start_value)
        self._topup_anim.setEndValue(end_value)
        self._topup_anim.valueChanged.connect(lambda _value: self.adjustSize())
        self._topup_anim.finished.connect(finished)
        self._topup_anim.start()

    def _finish_topup_open(self):
        self._topup_box.setMaximumHeight(16777215)
        self.adjustSize()

    def _finish_topup_close(self):
        self._topup_box.setVisible(False)
        self._topup_box.setMaximumHeight(16777215)
        self.adjustSize()

    def _sign_out(self):
        self._run("sign_out", token=self._account.get("token", ""))

    def _delete_account(self):
        if not self._signed_in():
            return
        answer = QMessageBox.question(
            self,
            t("cloud_delete_title", self._language),
            t("cloud_delete_confirm", self._language),
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self._run("delete_account", token=self._account.get("token", ""))

    def _rename(self):
        if not self._signed_in():
            return
        new_name, ok = QInputDialog.getText(
            self,
            t("cloud_rename_title", self._language),
            t("cloud_rename_prompt", self._language),
        )
        if not ok:
            return
        new_name = new_name.strip()
        if not new_name:
            return
        fee = self._account.get("rename_fee") or 0
        balance = self._account.get("balance")
        if balance is not None and balance < fee:
            QMessageBox.warning(
                self,
                t("cloud_rename_title", self._language),
                t("cloud_rename_no_credit", self._language, fee=fee),
            )
            return
        answer = QMessageBox.question(
            self,
            t("cloud_rename_title", self._language),
            t(
                "cloud_rename_fee",
                self._language,
                fee=fee,
                balance=balance if balance is not None else "?",
            ),
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self._run("rename", token=self._account.get("token", ""), username=new_name)

    def _buy(self):
        if self._pack_combo.count() == 0:
            return
        self._run(
            "open_order",
            token=self._account.get("token", ""),
            product_id=self._pack_combo.currentData(),
        )

    # Waiting for a payment. Polling is what makes the purchase arrive at all:
    # the server hears from Creem, and nothing pushes the news to a desktop
    # client.
    def _forget_poll_worker(self):
        self._poll["worker"] = None

    def _stop_polling(self):
        if self._poll["timer"] is not None:
            self._poll["timer"].stop()
        self._poll["order_id"] = ""
        self._poll["tries"] = 0

    def _on_poll_done(self, result):
        self._poll["worker"] = None
        order = result.get("order") or {}
        if order.get("status") != "paid":
            return
        self._stop_polling()
        self._changed["value"] = True
        self._changed["action"] = "order_status"
        self._account["balance"] = order.get("balance")
        self._topup_status.setText(
            t("cloud_topup_done", self._language, balance=order.get("balance"))
        )
        self._topup_status.setVisible(True)
        self._show_status()

    def _poll_once(self):
        if not self._poll["order_id"] or self._poll["worker"] is not None:
            return
        self._poll["tries"] += 1
        if self._poll["tries"] > POLL_LIMIT:
            self._stop_polling()
            self._topup_status.setText(t("cloud_topup_gave_up", self._language))
            self._topup_status.setVisible(True)
            return
        worker = AccountWorker(
            "order_status",
            self._server_field.text().strip(),
            self._language,
            token=self._account.get("token", ""),
            order_id=self._poll["order_id"],
            parent=self._worker_parent,
        )
        worker.done.connect(self._on_poll_done)
        worker.failed.connect(lambda _message: None)
        worker.finished.connect(self._forget_poll_worker)
        worker.finished.connect(worker.deleteLater)
        self._poll["worker"] = worker
        worker.start()

    def _start_polling(self, order_id):
        self._stop_polling()
        self._poll["order_id"] = order_id
        if self._poll["timer"] is None:
            self._poll["timer"] = QTimer(self)
            self._poll["timer"].setInterval(POLL_INTERVAL_MS)
            self._poll["timer"].timeout.connect(self._poll_once)
        self._poll["timer"].start()


def cloud_account_dialog(parent, language, config=None, profile=None, on_avatar=None):
    """Sign in, register, or just look at the balance.

    Returns the account to store when something changed, otherwise None. Only
    the token is ever handed back: the password is used for the one request
    that needs it and is then dropped. With a local profile the dialog also
    shows its unlocked avatars and reports a pick through ``on_avatar``.
    """
    dialog = _CloudAccountDialog(parent, language, config, profile=profile, on_avatar=on_avatar)
    dialog.exec()
    return dialog.result_account()
