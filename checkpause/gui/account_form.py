from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import QCheckBox, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

from checkpause.data.settings import DEFAULT_SERVER_URL
from checkpause.gui.workers import AccountWorker
from checkpause.i18n import t


class AccountAuthForm(QObject):
    completed = Signal(dict)
    failed = Signal(str)
    validation_failed = Signal(str)
    busy_changed = Signal(bool)

    def __init__(
        self,
        parent,
        language,
        server_url=DEFAULT_SERVER_URL,
        username="",
        show_server_settings=False,
        field_label_object_name=None,
        status_object_names=("accountStatusLine", "accountStatusError"),
        status_alignment=Qt.AlignmentFlag.AlignLeft,
        show_errors_in_status=True,
        worker_parent=None,
    ):
        super().__init__(parent)
        self._language = language
        self._server_url = server_url
        self._worker_parent = worker_parent or parent
        self._show_errors_in_status = show_errors_in_status
        self._status_object_names = status_object_names
        self._busy = False
        self._active_action = ""
        self._last_failed = False
        self._worker = None

        self.username_label = None
        self.password_label = None
        if field_label_object_name is not None:
            self.username_label = QLabel(parent)
            self.username_label.setObjectName(field_label_object_name)
            self.password_label = QLabel(parent)
            self.password_label.setObjectName(field_label_object_name)

        self.username_field = QLineEdit(username, parent)
        self.password_field = QLineEdit(parent)
        self.password_field.setEchoMode(QLineEdit.EchoMode.Password)
        self.show_password = QCheckBox(parent)
        self.show_password.toggled.connect(self._set_password_visibility)

        self.status_label = QLabel(parent)
        self.status_label.setWordWrap(True)
        self.status_label.setAlignment(status_alignment)
        self.status_label.setObjectName(status_object_names[0])
        self.status_label.setVisible(False)

        self.register_button = QPushButton(parent)
        self.register_button.clicked.connect(self._submit_register)
        self.sign_in_button = QPushButton(parent)
        self.sign_in_button.clicked.connect(self._submit_sign_in)

        self.server_label = None
        self.server_field = None
        self.server_box = None
        self.advanced_toggle = None
        if show_server_settings:
            self.server_label = QLabel(parent)
            self.server_field = QLineEdit(server_url, parent)
            self.server_field.setPlaceholderText("http://...")
            self.server_box = QWidget(parent)
            self.server_box.setObjectName("accountServer")
            server_layout = QVBoxLayout(self.server_box)
            server_layout.setContentsMargins(0, 0, 0, 0)
            server_layout.setSpacing(4)
            server_layout.addWidget(self.server_label)
            server_layout.addWidget(self.server_field)
            self.server_box.setVisible(False)

            self.advanced_toggle = QCheckBox(parent)
            self.advanced_toggle.toggled.connect(self.server_box.setVisible)

        self.retranslate(language)

    @property
    def is_busy(self):
        return self._busy

    @property
    def action(self):
        return self._active_action

    def retranslate(self, language):
        self._language = language
        if self.username_label is not None:
            self.username_label.setText(t("cloud_account_username", language))
            self.password_label.setText(t("cloud_account_password", language))
        self.show_password.setText(t("cloud_account_show_password", language))
        self.register_button.setText(t("cloud_account_register", language))
        self.sign_in_button.setText(t("cloud_account_sign_in", language))
        if self.server_label is not None:
            self.server_label.setText(t("cloud_account_server", language))
            self.advanced_toggle.setText(t("cloud_account_advanced", language))

    def reset(self):
        self.username_field.clear()
        self.password_field.clear()
        self.show_password.setChecked(False)
        self.clear_status()

    def set_status(self, text, error=False):
        if error and not self._show_errors_in_status:
            return
        normal_name, error_name = self._status_object_names
        self.status_label.setObjectName(error_name if error else normal_name)
        self.status_label.style().unpolish(self.status_label)
        self.status_label.style().polish(self.status_label)
        self.status_label.setText(text)
        self.status_label.setVisible(bool(text))

    def clear_status(self):
        self.set_status("")

    def _set_password_visibility(self, visible):
        mode = QLineEdit.EchoMode.Normal if visible else QLineEdit.EchoMode.Password
        self.password_field.setEchoMode(mode)

    def _submit_sign_in(self):
        self.submit("sign_in")

    def _submit_register(self):
        self.submit("register")

    def submit(self, action):
        if self._busy:
            return

        username = self.username_field.text().strip()
        password = self.password_field.text()
        if not username:
            self._report_validation_error(t("cloud_account_username_empty", self._language))
            return
        if not password:
            self._report_validation_error(t("cloud_account_password_empty", self._language))
            return

        self._active_action = action
        self._last_failed = False
        self.set_status(t("cloud_account_working", self._language))
        self._set_busy(True)
        server_url = self._server_url
        if self.server_field is not None:
            server_url = self.server_field.text().strip()
        worker = AccountWorker(
            action,
            server_url,
            self._language,
            username=username,
            password=password,
            parent=self._worker_parent,
        )
        worker.done.connect(self._on_done)
        worker.failed.connect(self._on_failed)
        worker.finished.connect(self._on_finished)
        worker.finished.connect(worker.deleteLater)
        self._worker = worker
        worker.start()

    def _report_validation_error(self, message):
        self.set_status(message, error=True)
        self.validation_failed.emit(message)

    def _on_done(self, result):
        self.completed.emit(result)

    def _on_failed(self, message):
        self._last_failed = True
        self.set_status(message, error=True)
        self.failed.emit(message)

    def _on_finished(self):
        self._worker = None
        self._set_busy(False)
        if not self._last_failed:
            self.clear_status()

    def _set_busy(self, busy):
        self._busy = busy
        for widget in (
            self.username_field,
            self.password_field,
            self.show_password,
            self.register_button,
            self.sign_in_button,
        ):
            widget.setEnabled(not busy)
        if self.server_box is not None:
            self.server_box.setEnabled(not busy)
            self.advanced_toggle.setEnabled(not busy)
        self.busy_changed.emit(busy)
