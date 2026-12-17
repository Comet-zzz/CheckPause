import os
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtCore import QObject, Qt, Signal
    from PySide6.QtWidgets import QApplication, QDialog, QLineEdit, QWidget

    from checkpause.gui import account_form
    from checkpause.gui.account_form import AccountAuthForm
    from checkpause.gui.dialogs import account as account_dialog
    from checkpause.gui.pages.welcome_page import WelcomePage
    from checkpause.i18n import t

    _APP = QApplication.instance() or QApplication([])
except Exception:
    _APP = None


if _APP is not None:

    class FakeAccountWorker(QObject):
        done = Signal(dict)
        failed = Signal(str)
        finished = Signal()

        def __init__(self, action, server_url, language, username, password, parent=None):
            super().__init__(parent)
            self.action = action
            self.server_url = server_url
            self.language = language
            self.username = username
            self.password = password
            self.started = False

        def start(self):
            self.started = True


@unittest.skipUnless(_APP is not None, "Qt is not available")
class AccountAuthFormTests(unittest.TestCase):
    def setUp(self):
        self.parent = QWidget()
        self.form = AccountAuthForm(self.parent, "zh-CN")

    def tearDown(self):
        self.parent.close()

    def test_empty_username_shows_validation_message_without_starting_worker(self):
        self.form.password_field.setText("password")
        with mock.patch.object(account_form, "AccountWorker") as worker:
            self.form.sign_in_button.click()

        worker.assert_not_called()
        self.assertEqual(self.form.status_label.text(), t("cloud_account_username_empty"))
        self.assertFalse(self.form.status_label.isHidden())

    def test_empty_password_shows_validation_message_without_starting_worker(self):
        self.form.username_field.setText("player")
        with mock.patch.object(account_form, "AccountWorker") as worker:
            self.form.register_button.click()

        worker.assert_not_called()
        self.assertEqual(self.form.status_label.text(), t("cloud_account_password_empty"))
        self.assertFalse(self.form.status_label.isHidden())

    def test_success_emits_action_and_result(self):
        worker = FakeAccountWorker("register", "https://example.com", "zh-CN", "player", "pass")
        completed = []
        self.form.completed.connect(completed.append)
        self.form.username_field.setText("player")
        self.form.password_field.setText("pass")

        with mock.patch.object(account_form, "AccountWorker", return_value=worker):
            self.form.register_button.click()

        result = {"token": "token-value"}
        worker.done.emit(result)
        self.assertEqual(completed, [result])
        self.assertEqual(self.form.action, "register")
        self.assertTrue(worker.started)

        worker.finished.emit()
        self.assertFalse(self.form.is_busy)

    def test_failed_worker_error_remains_visible_after_it_finishes(self):
        worker = FakeAccountWorker("sign_in", "https://example.com", "zh-CN", "player", "pass")
        with mock.patch.object(account_form, "AccountWorker", return_value=worker):
            self.form.username_field.setText("player")
            self.form.password_field.setText("pass")
            self.form.sign_in_button.click()

        worker.failed.emit("Connection failed")
        worker.finished.emit()

        self.assertEqual(self.form.status_label.text(), "Connection failed")
        self.assertFalse(self.form.status_label.isHidden())

    def test_busy_state_disables_fields_and_prevents_another_worker(self):
        worker = FakeAccountWorker("sign_in", "https://example.com", "zh-CN", "player", "pass")
        busy_changes = []
        self.form.busy_changed.connect(busy_changes.append)
        with mock.patch.object(account_form, "AccountWorker", return_value=worker) as factory:
            self.form.username_field.setText("player")
            self.form.password_field.setText("pass")
            self.form.sign_in_button.click()
            self.form.submit("register")

            self.assertTrue(self.form.is_busy)
            self.assertFalse(self.form.username_field.isEnabled())
            self.assertFalse(self.form.password_field.isEnabled())
            self.assertFalse(self.form.register_button.isEnabled())
            factory.assert_called_once()

            worker.finished.emit()

        self.assertFalse(self.form.is_busy)
        self.assertTrue(self.form.username_field.isEnabled())
        self.assertEqual(busy_changes, [True, False])

    def test_password_visibility_and_optional_server_controls(self):
        self.form.show_password.click()
        self.assertEqual(
            self.form.password_field.echoMode(),
            QLineEdit.EchoMode.Normal,
        )
        self.assertIsNone(self.form.server_field)

        server_form = AccountAuthForm(
            self.parent,
            "zh-CN",
            server_url="https://example.com",
            show_server_settings=True,
        )
        self.assertEqual(server_form.server_field.text(), "https://example.com")
        self.assertTrue(server_form.server_box.isHidden())
        server_form.advanced_toggle.click()
        self.assertFalse(server_form.server_box.isHidden())

    def test_welcome_page_uses_the_shared_form_completion(self):
        page = WelcomePage()
        self.addCleanup(page.close)
        started = []
        page.started.connect(started.append)

        page._auth_form.completed.emit(
            {"account": {"username": "player"}, "token": "account-token"}
        )

        self.assertEqual(len(started), 1)
        self.assertEqual(started[0]["username"], "player")
        self.assertEqual(started[0]["account"]["token"], "account-token")

    def test_signed_in_refresh_uses_an_inline_spinner(self):
        config = {"account": {"token": "token", "username": "CometZZZ", "balance": 1183}}
        with mock.patch.object(
            account_dialog._CloudAccountDialog,
            "_run",
            lambda *args, **kwargs: None,
        ):
            dialog = account_dialog._CloudAccountDialog(None, "zh-CN", config)
        self.addCleanup(dialog.close)

        dialog._busy_action = "me"
        dialog._set_busy(True)

        self.assertEqual(dialog._refresh_switch.currentIndex(), 1)
        self.assertNotEqual(dialog._status.text(), t("cloud_account_working", "zh-CN"))

        dialog._set_busy(False)

        self.assertEqual(dialog._refresh_switch.currentIndex(), 0)

    def test_avatar_picker_lists_only_unlocked_avatars_and_reports_choice(self):
        picker = account_dialog._AvatarPickerDialog(None, "zh-CN", "pawn", ("pawn", "fish"))
        self.addCleanup(picker.close)

        self.assertEqual(list(picker._avatar_buttons), ["pawn", "fish"])
        self.assertTrue(picker._avatar_buttons["pawn"].isChecked())
        self.assertFalse(picker._avatar_buttons["fish"].isChecked())

        picker._avatar_buttons["fish"].click()
        self.assertTrue(picker._avatar_buttons["fish"].isChecked())
        self.assertEqual(picker.avatar_name(), "fish")
        self.assertEqual(picker.result(), QDialog.DialogCode.Accepted)

    def test_avatar_picker_hides_locked_avatars(self):
        picker = account_dialog._AvatarPickerDialog(None, "zh-CN", "pawn", ("pawn",))
        self.addCleanup(picker.close)
        self.assertEqual(list(picker._avatar_buttons), ["pawn"])

    def test_clicking_the_account_avatar_opens_the_picker_and_applies_the_choice(self):
        profile = {
            "username": "CometZZZ",
            "avatar": "pawn",
            "unlocked_avatars": ["pawn", "fish"],
        }
        chosen = []
        config = {"account": {"token": "token", "username": "CometZZZ", "balance": 12}}
        with mock.patch.object(
            account_dialog._CloudAccountDialog, "_run", lambda *args, **kwargs: None
        ):
            dialog = account_dialog._CloudAccountDialog(
                None, "zh-CN", config, profile=profile, on_avatar=chosen.append
            )
        self.addCleanup(dialog.close)
        self.assertTrue(dialog._avatar.property("clickable"))
        self.assertEqual(dialog._avatar.toolTip(), "")

        with mock.patch.object(account_dialog, "_AvatarPickerDialog") as picker_cls:
            picker = picker_cls.return_value
            picker.exec.return_value = QDialog.DialogCode.Accepted
            picker.avatar_name.return_value = "fish"
            dialog._avatar.click()

        picker_cls.assert_called_once_with(dialog, "zh-CN", "pawn", ("pawn", "fish"))
        self.assertEqual(chosen, ["fish"])
        self.assertEqual(dialog._avatar_name, "fish")

    def test_signed_out_dialog_shows_a_clickable_local_avatar(self):
        profile = {
            "username": "LocalPlayer",
            "avatar": "pawn",
            "unlocked_avatars": ["pawn", "fish"],
        }
        chosen = []
        dialog = account_dialog._CloudAccountDialog(
            None, "zh-CN", profile=profile, on_avatar=chosen.append
        )
        self.addCleanup(dialog.close)

        self.assertFalse(dialog._local_card.isHidden())
        self.assertEqual(dialog._local_name_label.text(), "LocalPlayer")
        self.assertFalse(dialog._local_avatar.icon().isNull())
        self.assertTrue(dialog._local_avatar.property("clickable"))
        with mock.patch.object(account_dialog, "_AvatarPickerDialog") as picker_cls:
            picker = picker_cls.return_value
            picker.exec.return_value = QDialog.DialogCode.Accepted
            picker.avatar_name.return_value = "fish"
            dialog._local_avatar.click()

        self.assertEqual(chosen, ["fish"])
        self.assertEqual(dialog._avatar_name, "fish")

    def test_avatar_click_does_nothing_before_another_avatar_is_unlocked(self):
        profile = {"username": "LocalPlayer", "avatar": "pawn", "unlocked_avatars": ["pawn"]}
        chosen = []
        dialog = account_dialog._CloudAccountDialog(
            None, "zh-CN", profile=profile, on_avatar=chosen.append
        )
        self.addCleanup(dialog.close)

        self.assertFalse(dialog._local_avatar.property("clickable"))
        self.assertEqual(dialog._local_avatar.cursor().shape(), Qt.CursorShape.ArrowCursor)
        self.assertEqual(dialog._local_avatar.toolTip(), "")
        with mock.patch.object(account_dialog, "_AvatarPickerDialog") as picker_cls:
            dialog._local_avatar.click()
        picker_cls.assert_not_called()
        self.assertEqual(chosen, [])

    def test_local_identity_is_hidden_without_a_local_profile(self):
        dialog = account_dialog._CloudAccountDialog(None, "zh-CN")
        self.addCleanup(dialog.close)
        self.assertTrue(dialog._local_card.isHidden())
        self.assertFalse(dialog._avatar.isEnabled())

    def test_avatar_unlocked_dialog_offers_to_equip_or_skip(self):
        equipped = account_dialog._AvatarUnlockedDialog(None, "zh-CN")
        self.addCleanup(equipped.close)
        self.assertFalse(equipped.equip_requested())
        equipped._equip_button.click()
        self.assertTrue(equipped.equip_requested())
        self.assertEqual(equipped.result(), QDialog.DialogCode.Accepted)

        skipped = account_dialog._AvatarUnlockedDialog(None, "zh-CN")
        self.addCleanup(skipped.close)
        skipped._later_button.click()
        self.assertFalse(skipped.equip_requested())
        self.assertEqual(skipped.result(), QDialog.DialogCode.Rejected)

    def test_avatar_buttons_keep_their_square_size_under_the_theme(self):
        from checkpause.gui.theme import LIGHT_STYLESHEET

        profile = {
            "username": "CometZZZ",
            "avatar": "pawn",
            "unlocked_avatars": ["pawn", "fish"],
        }
        config = {"account": {"token": "token", "username": "CometZZZ", "balance": 12}}
        with mock.patch.object(
            account_dialog._CloudAccountDialog, "_run", lambda *args, **kwargs: None
        ):
            dialog = account_dialog._CloudAccountDialog(None, "zh-CN", config, profile=profile)
        dialog.setStyleSheet(LIGHT_STYLESHEET)
        dialog.show()
        _APP.processEvents()
        self.addCleanup(dialog.close)
        self.assertEqual((dialog._avatar.width(), dialog._avatar.height()), (52, 52))

        picker = account_dialog._AvatarPickerDialog(None, "zh-CN", "pawn", ("pawn", "fish"))
        picker.setStyleSheet(LIGHT_STYLESHEET)
        picker.show()
        _APP.processEvents()
        self.addCleanup(picker.close)
        for button in picker._avatar_buttons.values():
            self.assertEqual((button.width(), button.height()), (64, 64))

    def test_cloud_account_dialog_uses_shared_server_form(self):
        opened = []

        def reject_dialog(dialog):
            opened.append(dialog)
            return QDialog.DialogCode.Rejected

        with mock.patch.object(QDialog, "exec", reject_dialog):
            self.assertIsNone(account_dialog.cloud_account_dialog(None, "zh-CN"))

        dialog = opened[0]
        self.addCleanup(dialog.close)
        form = dialog.findChild(AccountAuthForm)
        self.assertIsNotNone(form)
        self.assertIsNotNone(form.server_field)
        self.assertTrue(form.server_box.isHidden())

        form.advanced_toggle.click()
        self.assertFalse(form.server_box.isHidden())


if __name__ == "__main__":
    unittest.main()
