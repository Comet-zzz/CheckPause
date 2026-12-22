from PySide6.QtWidgets import QMessageBox

from checkpause.i18n import t


def _confirm_box(
    parent,
    language,
    *,
    title_key,
    text_key,
    icon,
    yes_text_key="btn_yes",
    no_text_key="btn_no",
    yes_object_name="primaryButton",
):
    box = QMessageBox(parent)
    box.setWindowTitle(t(title_key, language))
    box.setText(t(text_key, language))
    box.setIcon(icon)
    yes_button = box.addButton(t(yes_text_key, language), QMessageBox.ButtonRole.AcceptRole)
    yes_button.setObjectName(yes_object_name)
    box.addButton(t(no_text_key, language), QMessageBox.ButtonRole.RejectRole)
    box.exec()
    return box.clickedButton() is yes_button


def confirm_dialog(parent, language, title_key, text_key):
    """A yes/no warning whose wording comes from two i18n keys."""
    return _confirm_box(
        parent,
        language,
        title_key=title_key,
        text_key=text_key,
        icon=QMessageBox.Icon.Warning,
        yes_object_name="dangerButton",
    )


def confirm_close_dialog(parent, language="zh-CN"):
    return _confirm_box(
        parent,
        language,
        title_key="confirm_close_title",
        text_key="confirm_close_text",
        icon=QMessageBox.Icon.Question,
    )
