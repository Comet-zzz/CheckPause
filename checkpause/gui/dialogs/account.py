from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from checkpause.data.settings import DEFAULT_SERVER_URL
from checkpause.gui.workers import AccountWorker
from checkpause.i18n import t

# How often to ask whether a payment has landed, and when to stop asking.
# Three seconds feels immediate without hammering the server; ten minutes is
# longer than the cashier holds an order anyway.
POLL_INTERVAL_MS = 3000
POLL_LIMIT = 200


def cloud_account_dialog(parent, language, config=None):  # noqa: C901
    """Sign in, register, or just look at the balance.

    Returns the account to store when something changed, otherwise None. Only
    the token is ever handed back: the password is used for the one request
    that needs it and is then dropped.
    """
    config = config or {}
    server_url = (config.get("server_url") or "").strip() or DEFAULT_SERVER_URL
    account = dict(config.get("account") or {})
    changed = {"value": False, "action": ""}
    busy = {"worker": None}

    dialog = QDialog(parent)
    dialog.setObjectName("accountDialog")
    dialog.setWindowTitle(t("cloud_account_title", language))
    dialog.setFixedWidth(380)

    def divider():
        line = QFrame()
        line.setObjectName("accountDivider")
        line.setFixedHeight(1)
        return line

    # The account owns this window: the balance is the headline and topping up
    # is one section inside the card, not the reason the window exists.
    subtitle = QLabel(t("cloud_account_subtitle", language))
    subtitle.setObjectName("accountSubtitle")
    subtitle.setWordWrap(True)

    status = QLabel()
    status.setObjectName("accountStatusLine")
    status.setWordWrap(True)
    status.setVisible(False)

    server_field = QLineEdit(server_url)
    server_field.setPlaceholderText("http://...")

    username_field = QLineEdit(account.get("username", ""))
    password_field = QLineEdit()
    password_field.setEchoMode(QLineEdit.EchoMode.Password)

    show_toggle = QCheckBox(t("cloud_account_show_password", language))
    show_toggle.toggled.connect(
        lambda checked: password_field.setEchoMode(
            QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password
        )
    )

    sign_in_button = QPushButton(t("cloud_account_sign_in", language))
    sign_in_button.setObjectName("primaryButton")
    register_button = QPushButton(t("cloud_account_register", language))
    rename_button = QPushButton(t("cloud_account_rename", language))
    refresh_button = QPushButton(t("cloud_account_refresh", language))
    refresh_button.setObjectName("accountPill")
    sign_out_button = QPushButton(t("cloud_account_sign_out", language))
    delete_button = QPushButton(t("cloud_account_delete", language))
    delete_button.setObjectName("dangerButton")

    # Buying credits. The server owns the prices; this only picks one of the
    # packs it offers and then hands the browser over to the payment page.
    pack_combo = QComboBox()
    buy_button = QPushButton(t("cloud_topup_buy", language))
    buy_button.setObjectName("primaryButton")
    topup_title = QLabel(t("cloud_topup_title", language))
    topup_title.setObjectName("accountSectionTitle")
    topup_status = QLabel()
    topup_status.setWordWrap(True)
    topup_status.setVisible(False)
    topup_hint = QLabel(t("cloud_topup_hint", language))
    topup_hint.setObjectName("accountHint")
    topup_hint.setWordWrap(True)

    avatar = QLabel()
    avatar.setObjectName("accountAvatar")
    avatar.setFixedSize(40, 40)
    avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)

    name_label = QLabel()
    name_label.setObjectName("accountName")
    signed_in_label = QLabel(t("cloud_account_status_signed_in", language))
    signed_in_label.setObjectName("accountMuted")

    heading = QVBoxLayout()
    heading.setContentsMargins(0, 0, 0, 0)
    heading.setSpacing(1)
    heading.addWidget(name_label)
    heading.addWidget(signed_in_label)

    header_row = QHBoxLayout()
    header_row.setContentsMargins(0, 0, 0, 0)
    header_row.setSpacing(12)
    header_row.addWidget(avatar)
    header_row.addLayout(heading, 1)

    balance_value = QLabel()
    balance_value.setObjectName("accountBalanceValue")
    balance_unit = QLabel(t("cloud_account_balance_unit", language))
    balance_unit.setObjectName("accountBalanceUnit")

    balance_row = QHBoxLayout()
    balance_row.setContentsMargins(0, 0, 0, 0)
    balance_row.setSpacing(6)
    balance_row.addWidget(balance_value, 0, Qt.AlignmentFlag.AlignBottom)
    balance_row.addWidget(balance_unit, 0, Qt.AlignmentFlag.AlignBottom)
    balance_row.addStretch(1)
    balance_row.addWidget(refresh_button)

    # The server address is only needed for self-hosted deployments, so it
    # stays folded away instead of dominating the sign-in form.
    server_box = QWidget()
    server_box.setObjectName("accountServer")
    server_layout = QVBoxLayout(server_box)
    server_layout.setContentsMargins(0, 0, 0, 0)
    server_layout.setSpacing(4)
    server_layout.addWidget(QLabel(t("cloud_account_server", language)))
    server_layout.addWidget(server_field)
    server_box.setVisible(False)

    advanced_toggle = QCheckBox(t("cloud_account_advanced", language))
    advanced_toggle.toggled.connect(server_box.setVisible)

    form = QFormLayout()
    form.setHorizontalSpacing(12)
    form.setVerticalSpacing(8)
    form.addRow(t("cloud_account_username", language), username_field)
    form.addRow(t("cloud_account_password", language), password_field)
    form.addRow("", show_toggle)

    sign_buttons = QHBoxLayout()
    sign_buttons.setSpacing(8)
    sign_buttons.addWidget(sign_in_button, 1)
    sign_buttons.addWidget(register_button, 1)

    auth_box = QWidget()
    auth_box.setObjectName("accountAuth")
    auth_layout = QVBoxLayout(auth_box)
    auth_layout.setContentsMargins(0, 0, 0, 0)
    auth_layout.setSpacing(8)
    auth_layout.addLayout(form)
    auth_layout.addWidget(advanced_toggle)
    auth_layout.addWidget(server_box)
    auth_layout.addLayout(sign_buttons)

    account_card = QFrame()
    account_card.setObjectName("accountCard")
    card_layout = QVBoxLayout(account_card)
    card_layout.setContentsMargins(18, 16, 18, 16)
    card_layout.setSpacing(12)
    card_layout.addLayout(header_row)
    card_layout.addWidget(divider())
    card_layout.addLayout(balance_row)
    card_layout.addWidget(divider())
    card_layout.addWidget(topup_title)
    card_layout.addWidget(pack_combo)
    card_layout.addWidget(buy_button)
    card_layout.addWidget(topup_status)
    card_layout.addWidget(topup_hint)

    # One row, equal width: the three account actions are equally easy to reach.
    account_row = QHBoxLayout()
    account_row.setSpacing(8)
    account_row.addWidget(rename_button, 1)
    account_row.addWidget(sign_out_button, 1)
    account_row.addWidget(delete_button, 1)

    account_box = QWidget()
    account_box.setObjectName("accountSession")
    account_layout = QVBoxLayout(account_box)
    account_layout.setContentsMargins(0, 0, 0, 0)
    account_layout.setSpacing(12)
    account_layout.addWidget(account_card)
    account_layout.addLayout(account_row)

    layout = QVBoxLayout(dialog)
    layout.setContentsMargins(18, 18, 18, 18)
    layout.setSpacing(12)
    layout.addWidget(subtitle)
    layout.addWidget(status)
    layout.addWidget(auth_box)
    layout.addWidget(account_box)

    everything = (auth_box, account_box)

    def signed_in():
        return bool(account.get("token"))

    def show_status():
        if not signed_in():
            subtitle.setVisible(True)
            account_box.setVisible(False)
            return
        subtitle.setVisible(False)
        account_box.setVisible(True)
        username = account.get("username", "")
        avatar.setText((username[:1] or "?").upper())
        name_label.setText(username)
        balance = account.get("balance")
        balance_value.setText("—" if balance is None else str(balance))
        fee = account.get("rename_fee")
        rename_button.setToolTip(
            t("cloud_rename_cost", language, fee=fee) if fee is not None else ""
        )

    def refresh():
        logged_in = signed_in()
        auth_box.setVisible(not logged_in)
        if not logged_in:
            username_field.setFocus()
        show_status()
        dialog.adjustSize()

    def set_busy(value):
        for widget in everything:
            widget.setEnabled(not value)
        if value:
            status.setText(t("cloud_account_working", language))
            status.setVisible(True)
        else:
            status.setVisible(False)
            refresh()

    def finish():
        busy["worker"] = None
        set_busy(False)

    def on_done(action, result):
        if action == "packs":
            pack_combo.clear()
            for pack in result.get("packs") or []:
                price = pack.get("price_cents", 0) / 100
                pack_combo.addItem(
                    t(
                        "cloud_topup_pack",
                        language,
                        price=f"{price:.2f}",
                        credits=pack.get("credits", 0),
                    ),
                    pack.get("product_id"),
                )
            finish()
            return

        if action == "open_order":
            order = result.get("order") or {}
            if order.get("pay_url"):
                topup_status.setText(t("cloud_topup_waiting", language))
                topup_status.setVisible(True)
                # The hosted checkout belongs in a browser, so the desktop app
                # opens a page rather than trying to become a web application.
                QDesktopServices.openUrl(QUrl(order["pay_url"]))
                start_polling(order.get("order_id", ""))
            finish()
            return

        changed["value"] = True
        changed["action"] = action
        account.update(
            {
                "id": (result.get("account") or {}).get("id"),
                "username": (result.get("account") or {}).get("username", ""),
                "token": result.get("token", ""),
                "balance": (result.get("account") or {}).get("balance"),
                "rename_fee": (result.get("account") or {}).get("rename_fee"),
            }
        )
        finish()
        if action in ("sign_in", "register"):
            QMessageBox.information(
                dialog,
                t("cloud_account_title", language),
                t(
                    "cloud_account_welcome",
                    language,
                    username=account["username"],
                ),
            )
        elif action == "rename":
            QMessageBox.information(
                dialog,
                t("cloud_rename_title", language),
                t("cloud_rename_done", language, username=account["username"]),
            )
        elif action == "sign_out":
            # A logout ends the dialog rather than leaving the user on a
            # just-emptied form; the window then returns to the sign-in screen.
            dialog.accept()
        elif action == "delete_account":
            QMessageBox.information(
                dialog,
                t("cloud_delete_title", language),
                t("cloud_delete_done", language),
            )
            dialog.accept()
        elif action == "me" and pack_combo.count() == 0 and signed_in():
            # The prices are the server's to decide; ask once per dialog.
            run("packs")

    def on_failed(message):
        finish()
        QMessageBox.warning(dialog, t("cloud_account_title", language), message)

    def run(action, **values):
        if busy["worker"] is not None:
            return
        set_busy(True)
        # Parented to the window rather than the dialog: closing the dialog
        # must never destroy a thread that is still running.
        worker = AccountWorker(
            action,
            server_field.text().strip(),
            language,
            parent=parent if parent is not None else dialog,
            **values,
        )
        worker.done.connect(lambda result: on_done(action, result))
        worker.failed.connect(on_failed)
        worker.finished.connect(worker.deleteLater)
        busy["worker"] = worker
        worker.start()

    def sign_in():
        if not username_field.text().strip():
            QMessageBox.warning(
                dialog,
                t("cloud_account_title", language),
                t("cloud_account_username_empty", language),
            )
            return
        if not password_field.text():
            QMessageBox.warning(
                dialog,
                t("cloud_account_title", language),
                t("cloud_account_password_empty", language),
            )
            return
        run(
            "sign_in",
            username=username_field.text().strip(),
            password=password_field.text(),
        )

    def register():
        if not username_field.text().strip():
            QMessageBox.warning(
                dialog,
                t("cloud_account_title", language),
                t("cloud_account_username_empty", language),
            )
            return
        if not password_field.text():
            QMessageBox.warning(
                dialog,
                t("cloud_account_title", language),
                t("cloud_account_password_empty", language),
            )
            return
        run(
            "register",
            username=username_field.text().strip(),
            password=password_field.text(),
        )

    def sign_out():
        run("sign_out", token=account.get("token", ""))

    def delete_account():
        if not signed_in():
            return
        answer = QMessageBox.question(
            dialog,
            t("cloud_delete_title", language),
            t("cloud_delete_confirm", language),
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        run("delete_account", token=account.get("token", ""))

    def rename():
        if not signed_in():
            return
        new_name, ok = QInputDialog.getText(
            dialog,
            t("cloud_rename_title", language),
            t("cloud_rename_prompt", language),
        )
        if not ok:
            return
        new_name = new_name.strip()
        if not new_name:
            return
        fee = account.get("rename_fee") or 0
        balance = account.get("balance")
        if balance is not None and balance < fee:
            QMessageBox.warning(
                dialog,
                t("cloud_rename_title", language),
                t("cloud_rename_no_credit", language, fee=fee),
            )
            return
        answer = QMessageBox.question(
            dialog,
            t("cloud_rename_title", language),
            t(
                "cloud_rename_fee",
                language,
                fee=fee,
                balance=balance if balance is not None else "?",
            ),
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        run("rename", token=account.get("token", ""), username=new_name)

    def buy():
        if pack_combo.count() == 0:
            return
        run(
            "open_order",
            token=account.get("token", ""),
            product_id=pack_combo.currentData(),
        )

    # Waiting for a payment. Polling is what makes the purchase arrive at all:
    # the server hears from Creem, and nothing pushes the news to a desktop
    # client.
    poll = {"timer": None, "worker": None, "order_id": "", "tries": 0}

    def forget_poll_worker():
        poll["worker"] = None

    def stop_polling():
        if poll["timer"] is not None:
            poll["timer"].stop()
        poll["order_id"] = ""
        poll["tries"] = 0

    def on_poll_done(result):
        poll["worker"] = None
        order = result.get("order") or {}
        if order.get("status") != "paid":
            return
        stop_polling()
        changed["value"] = True
        changed["action"] = "order_status"
        account["balance"] = order.get("balance")
        topup_status.setText(t("cloud_topup_done", language, balance=order.get("balance")))
        topup_status.setVisible(True)
        show_status()

    def poll_once():
        if not poll["order_id"] or poll["worker"] is not None:
            return
        poll["tries"] += 1
        if poll["tries"] > POLL_LIMIT:
            stop_polling()
            topup_status.setText(t("cloud_topup_gave_up", language))
            topup_status.setVisible(True)
            return
        worker = AccountWorker(
            "order_status",
            server_field.text().strip(),
            language,
            token=account.get("token", ""),
            order_id=poll["order_id"],
            parent=parent if parent is not None else dialog,
        )
        worker.done.connect(on_poll_done)
        worker.failed.connect(lambda _message: None)
        worker.finished.connect(forget_poll_worker)
        worker.finished.connect(worker.deleteLater)
        poll["worker"] = worker
        worker.start()

    def start_polling(order_id):
        stop_polling()
        poll["order_id"] = order_id
        if poll["timer"] is None:
            poll["timer"] = QTimer(dialog)
            poll["timer"].setInterval(POLL_INTERVAL_MS)
            poll["timer"].timeout.connect(poll_once)
        poll["timer"].start()

    sign_in_button.clicked.connect(sign_in)
    register_button.clicked.connect(register)
    rename_button.clicked.connect(rename)
    refresh_button.clicked.connect(lambda: run("me", token=account.get("token", "")))
    sign_out_button.clicked.connect(sign_out)
    delete_button.clicked.connect(delete_account)
    buy_button.clicked.connect(buy)

    refresh()
    if signed_in():
        # The cached number is only a hint; ask while the dialog is open.
        run("me", token=account.get("token", ""))

    dialog.exec()
    if not changed["value"]:
        return None
    return dict(account, action=changed["action"])
