from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QMessageBox,
    QProgressBar,
    QVBoxLayout,
)

from checkpause import APP_VERSION
from checkpause.gui.workers import UpdateDownloadWorker
from checkpause.i18n import t


def show_update_dialog(parent, language, info, in_app=False):
    """Offer an update; return True when the user chooses to download it."""
    box = QMessageBox(parent)
    box.setWindowTitle(t("update_title", language))
    box.setIcon(QMessageBox.Icon.Information)
    box.setText(
        t(
            "update_available",
            language,
            version=info.version,
            current=APP_VERSION,
        )
    )
    notes = info.notes_for(language)
    if notes:
        box.setInformativeText(notes)

    download_key = "update_download_install" if in_app else "update_download"
    download = box.addButton(t(download_key, language), QMessageBox.ButtonRole.AcceptRole)
    download.setObjectName("primaryButton")
    box.addButton(t("update_later", language), QMessageBox.ButtonRole.RejectRole)
    box.exec()

    if box.clickedButton() is not download:
        return False
    if not in_app:
        QDesktopServices.openUrl(QUrl(info.url))
    return True


class _UpdateDownloadDialog(QDialog):
    def __init__(self, parent, language, info):
        super().__init__(parent)
        self._language = language
        self.installer_path = None
        self.error = None
        self.setWindowTitle(t("update_title", language))
        self.setMinimumWidth(360)
        self.setWindowFlag(Qt.WindowType.WindowCloseButtonHint, False)
        self.setWindowFlag(Qt.WindowType.WindowMinimizeButtonHint, True)

        self._status = QLabel(t("update_downloading", language))
        self._progress = QProgressBar()
        self._progress.setRange(0, 0)
        # The status line already carries the percentage; letting the bar draw
        # it too duplicated the number and the fill then covered it.
        self._progress.setTextVisible(False)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self._cancel_button = buttons.button(QDialogButtonBox.StandardButton.Cancel)
        self._cancel_button.setText(t("update_cancel", language))
        buttons.rejected.connect(self._cancel_download)

        layout = QVBoxLayout(self)
        layout.addWidget(self._status)
        layout.addWidget(self._progress)
        layout.addWidget(buttons)

        self._worker = UpdateDownloadWorker(info.url, info.version, info.sha256, self)
        self._worker.progress.connect(self._on_progress)
        self._worker.finished.connect(self._on_finished)
        self._worker.start()

    def _on_progress(self, downloaded, total):
        if total <= 0:
            return
        percent = min(100, downloaded * 100 // total)
        self._progress.setRange(0, 100)
        self._progress.setValue(percent)
        self._status.setText(t("update_downloading_progress", self._language, percent=percent))

    def _cancel_download(self):
        self._cancel_button.setEnabled(False)
        self._status.setText(t("update_canceling", self._language))
        self._worker.requestInterruption()

    def _on_finished(self):
        self.error = self._worker.error
        self.installer_path = self._worker.installer_path
        if self.installer_path is not None:
            self.accept()
            return
        self.reject()


def download_update_dialog(parent, language, info):
    dialog = _UpdateDownloadDialog(parent, language, info)
    if dialog.exec() == QDialog.DialogCode.Accepted:
        return dialog.installer_path
    if dialog.error:
        QMessageBox.warning(
            parent,
            t("update_title", language),
            t("update_download_failed", language, error=dialog.error),
        )
    return None


def confirm_update_install(parent, language):
    box = QMessageBox(parent)
    box.setWindowTitle(t("update_title", language))
    box.setIcon(QMessageBox.Icon.Question)
    box.setText(t("update_install_prompt", language))
    install = box.addButton(
        t("update_install_now", language),
        QMessageBox.ButtonRole.AcceptRole,
    )
    install.setObjectName("primaryButton")
    box.addButton(
        t("update_install_later", language),
        QMessageBox.ButtonRole.RejectRole,
    )
    box.exec()
    return box.clickedButton() is install
