from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from checkpause.data.settings import DEFAULT_SERVER_URL
from checkpause.gui.account_form import AccountAuthForm
from checkpause.gui.workers import AccountWorker
from checkpause.i18n import t

# How often to ask whether a payment has landed, and when to stop asking.
# Three seconds feels immediate without hammering the server; ten minutes is
# longer than the cashier holds an order anyway.
POLL_INTERVAL_MS = 3000
POLL_LIMIT = 200


class _CloudAccountDialog(QDialog):
    """Sign in, register, or just look at the balance."""

    def __init__(self, parent, language, config=None):
        super().__init__(parent)
        config = config or {}
        self._language = language
        self._server_url = (config.get("server_url") or "").strip() or DEFAULT_SERVER_URL
        self._account = dict(config.get("account") or {})
        self._worker_parent = parent if parent is not None else self
        self._changed = {"value": False, "action": ""}
        self._worker = None
        self._poll = {"timer": None, "worker": None, "order_id": "", "tries": 0}
        self.setObjectName("accountDialog")
        self.setWindowTitle(t("cloud_account_title", language))
        self.setFixedWidth(380)
        self._build()
        self._connect()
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

    def _build_session(self):
        self._build_identity()
        self._build_topup()
        account_card = QFrame()
        account_card.setObjectName("accountCard")
        card_layout = QVBoxLayout(account_card)
        card_layout.setContentsMargins(18, 16, 18, 16)
        card_layout.setSpacing(12)
        card_layout.addWidget(self._identity_box)
        card_layout.addWidget(self._divider())
        card_layout.addWidget(self._topup_box)

        # One row, equal width: the three account actions are equally easy to reach.
        account_row = QHBoxLayout()
        account_row.setSpacing(8)
        account_row.addWidget(self._rename_button, 1)
        account_row.addWidget(self._sign_out_button, 1)
        account_row.addWidget(self._delete_button, 1)

        self._account_box = QWidget()
        self._account_box.setObjectName("accountSession")
        account_layout = QVBoxLayout(self._account_box)
        account_layout.setContentsMargins(0, 0, 0, 0)
        account_layout.setSpacing(12)
        account_layout.addWidget(account_card)
        account_layout.addLayout(account_row)

    def _build_identity(self):
        self._subtitle = QLabel(t("cloud_account_subtitle", self._language))
        self._subtitle.setObjectName("accountSubtitle")
        self._subtitle.setWordWrap(True)

        self._rename_button = QPushButton(t("cloud_account_rename", self._language))
        self._refresh_button = QPushButton(t("cloud_account_refresh", self._language))
        self._refresh_button.setObjectName("accountPill")
        self._sign_out_button = QPushButton(t("cloud_account_sign_out", self._language))
        self._delete_button = QPushButton(t("cloud_account_delete", self._language))
        self._delete_button.setObjectName("dangerButton")

        self._avatar = QLabel()
        self._avatar.setObjectName("accountAvatar")
        self._avatar.setFixedSize(40, 40)
        self._avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._name_label = QLabel()
        self._name_label.setObjectName("accountName")
        signed_in_label = QLabel(t("cloud_account_status_signed_in", self._language))
        signed_in_label.setObjectName("accountMuted")

        heading = QVBoxLayout()
        heading.setContentsMargins(0, 0, 0, 0)
        heading.setSpacing(1)
        heading.addWidget(self._name_label)
        heading.addWidget(signed_in_label)

        header_row = QHBoxLayout()
        header_row.setContentsMargins(0, 0, 0, 0)
        header_row.setSpacing(12)
        header_row.addWidget(self._avatar)
        header_row.addLayout(heading, 1)

        self._balance_value = QLabel()
        self._balance_value.setObjectName("accountBalanceValue")
        balance_unit = QLabel(t("cloud_account_balance_unit", self._language))
        balance_unit.setObjectName("accountBalanceUnit")

        balance_row = QHBoxLayout()
        balance_row.setContentsMargins(0, 0, 0, 0)
        balance_row.setSpacing(6)
        balance_row.addWidget(self._balance_value, 0, Qt.AlignmentFlag.AlignBottom)
        balance_row.addWidget(balance_unit, 0, Qt.AlignmentFlag.AlignBottom)
        balance_row.addStretch(1)
        balance_row.addWidget(self._refresh_button)

        self._identity_box = QWidget()
        box_layout = QVBoxLayout(self._identity_box)
        box_layout.setContentsMargins(0, 0, 0, 0)
        box_layout.setSpacing(12)
        box_layout.addLayout(header_row)
        box_layout.addWidget(self._divider())
        box_layout.addLayout(balance_row)

    def _build_topup(self):
        # Buying credits. The server owns the prices; this only picks one of the
        # packs it offers and then hands the browser over to the payment page.
        self._pack_combo = QComboBox()
        self._buy_button = QPushButton(t("cloud_topup_buy", self._language))
        self._buy_button.setObjectName("primaryButton")
        topup_title = QLabel(t("cloud_topup_title", self._language))
        topup_title.setObjectName("accountSectionTitle")
        self._topup_status = QLabel()
        self._topup_status.setWordWrap(True)
        self._topup_status.setVisible(False)
        topup_hint = QLabel(t("cloud_topup_hint", self._language))
        topup_hint.setObjectName("accountHint")
        topup_hint.setWordWrap(True)

        self._topup_box = QWidget()
        box_layout = QVBoxLayout(self._topup_box)
        box_layout.setContentsMargins(0, 0, 0, 0)
        box_layout.setSpacing(12)
        box_layout.addWidget(topup_title)
        box_layout.addWidget(self._pack_combo)
        box_layout.addWidget(self._buy_button)
        box_layout.addWidget(self._topup_status)
        box_layout.addWidget(topup_hint)

    def _build_layout(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)
        layout.addWidget(self._subtitle)
        layout.addWidget(self._status)
        layout.addWidget(self._auth_box)
        layout.addWidget(self._account_box)
        self._everything = (self._auth_box, self._account_box)

    @staticmethod
    def _divider():
        line = QFrame()
        line.setObjectName("accountDivider")
        line.setFixedHeight(1)
        return line

    def _connect(self):
        self._auth_form.completed.connect(self._on_auth_done)
        self._auth_form.failed.connect(self._on_failed)
        self._auth_form.validation_failed.connect(self._on_auth_validation_failed)
        self._auth_form.busy_changed.connect(self._on_auth_busy)
        self._rename_button.clicked.connect(self._rename)
        self._refresh_button.clicked.connect(self._refresh_account)
        self._sign_out_button.clicked.connect(self._sign_out)
        self._delete_button.clicked.connect(self._delete_account)
        self._buy_button.clicked.connect(self._buy)

    def _signed_in(self):
        return bool(self._account.get("token"))

    def _show_status(self):
        if not self._signed_in():
            self._subtitle.setVisible(True)
            self._account_box.setVisible(False)
            return
        self._subtitle.setVisible(False)
        self._account_box.setVisible(True)
        username = self._account.get("username", "")
        self._avatar.setText((username[:1] or "?").upper())
        self._name_label.setText(username)
        balance = self._account.get("balance")
        self._balance_value.setText("—" if balance is None else str(balance))
        fee = self._account.get("rename_fee")
        self._rename_button.setToolTip(
            t("cloud_rename_cost", self._language, fee=fee) if fee is not None else ""
        )

    def _refresh(self):
        logged_in = self._signed_in()
        self._auth_box.setVisible(not logged_in)
        if not logged_in:
            self._username_field.setFocus()
        self._show_status()
        self.adjustSize()

    def _set_busy(self, value):
        self._set_enabled(not value)
        if value:
            self._status.setText(t("cloud_account_working", self._language))
            self._status.setVisible(True)
        else:
            self._status.setVisible(False)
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

    def _on_failed(self, message):
        self._finish()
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
        worker.failed.connect(self._on_failed)
        worker.finished.connect(worker.deleteLater)
        self._worker = worker
        worker.start()

    def _refresh_account(self):
        self._run("me", token=self._account.get("token", ""))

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


def cloud_account_dialog(parent, language, config=None):
    """Sign in, register, or just look at the balance.

    Returns the account to store when something changed, otherwise None. Only
    the token is ever handed back: the password is used for the one request
    that needs it and is then dropped.
    """
    dialog = _CloudAccountDialog(parent, language, config)
    dialog.exec()
    return dialog.result_account()
