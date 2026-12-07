from PySide6.QtWidgets import QMessageBox

from checkpause.i18n import t


def confirm_dialog(parent, language, title_key, text_key):
    """A yes/no warning whose wording comes from two i18n keys."""
    box = QMessageBox(parent)
    box.setWindowTitle(t(title_key, language))
    box.setText(t(text_key, language))
    box.setIcon(QMessageBox.Icon.Warning)
    yes_button = box.addButton(t("btn_yes", language), QMessageBox.ButtonRole.AcceptRole)
    yes_button.setObjectName("dangerButton")
    box.addButton(t("btn_no", language), QMessageBox.ButtonRole.RejectRole)
    box.exec()
    return box.clickedButton() is yes_button


def confirm_close_dialog(parent, language="zh-CN"):
    box = QMessageBox(parent)
    box.setWindowTitle(t("confirm_close_title", language))
    box.setText(t("confirm_close_text", language))
    box.setIcon(QMessageBox.Icon.Question)
    yes_button = box.addButton(t("btn_yes", language), QMessageBox.ButtonRole.AcceptRole)
    yes_button.setObjectName("primaryButton")
    box.addButton(t("btn_no", language), QMessageBox.ButtonRole.RejectRole)
    box.exec()
    return box.clickedButton() is yes_button
