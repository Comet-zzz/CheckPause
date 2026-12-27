import os
import tempfile
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication

    from checkpause.data.chat_history import append_chat_exchange, load_chat_history
    from checkpause.gui.dialogs import chat_history as chat_history_module
    from checkpause.gui.dialogs.chat_history import ChatHistoryDialog
    from checkpause.i18n import t

    _APP = QApplication.instance() or QApplication([])
except Exception:
    _APP = None


@unittest.skipUnless(_APP is not None, "Qt is not available")
class ChatHistoryDialogTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = self._tmp.name

    def _dialog(self, initial_id=None):
        dialog = ChatHistoryDialog(None, "zh-CN", initial_id=initial_id, base_dir=self.dir)
        self.addCleanup(dialog.deleteLater)
        return dialog

    def test_empty_history_shows_message_and_disables_actions(self):
        dialog = self._dialog()
        self.assertEqual(dialog._list.count(), 0)
        self.assertEqual(dialog._browser.toPlainText(), t("home_ai_empty", "zh-CN"))
        self.assertFalse(dialog._delete_button.isEnabled())
        self.assertFalse(dialog._clear_button.isEnabled())
        self.assertFalse(dialog.changed)

    def test_lists_conversations_and_shows_initial_transcript(self):
        first = append_chat_exchange(None, "第一问", "第一答", base_dir=self.dir, now="t1")
        second = append_chat_exchange(None, "第二问", "第二答", base_dir=self.dir, now="t2")
        dialog = self._dialog(initial_id=first)
        self.assertEqual(dialog._list.count(), 2)
        self.assertEqual(dialog._list.currentRow(), 1)
        transcript = dialog._browser.toPlainText()
        self.assertIn("第一问", transcript)
        self.assertIn("第一答", transcript)
        self.assertIn(t("chat_history_you", "zh-CN"), transcript)
        self.assertIn(t("chat_history_assistant", "zh-CN"), transcript)
        self.assertEqual(dialog._list.item(0).data(256), second)

        dialog._list.setCurrentRow(0)
        self.assertIn("第二问", dialog._browser.toPlainText())

    def test_delete_selected_requires_confirmation_and_persists(self):
        keep = append_chat_exchange(None, "保留的问题", "保留的回答", base_dir=self.dir, now="t1")
        remove = append_chat_exchange(None, "删除的问题", "删除的回答", base_dir=self.dir, now="t2")
        dialog = self._dialog(initial_id=remove)
        self.assertEqual(dialog._list.currentRow(), 0)

        with mock.patch.object(chat_history_module, "confirm_dialog", return_value=False):
            dialog._delete_button.click()
        self.assertEqual(len(load_chat_history(self.dir)), 2)
        self.assertFalse(dialog.changed)

        with mock.patch.object(chat_history_module, "confirm_dialog", return_value=True) as confirm:
            dialog._delete_button.click()
        confirm.assert_called_once_with(
            dialog,
            "zh-CN",
            "chat_history_delete_title",
            "chat_history_delete_confirm",
        )
        self.assertTrue(dialog.changed)
        remaining = load_chat_history(self.dir)
        self.assertEqual([c["id"] for c in remaining], [keep])
        self.assertEqual(dialog._list.count(), 1)
        self.assertIn("保留的问题", dialog._browser.toPlainText())

    def test_clear_all_requires_confirmation_and_empties_store(self):
        append_chat_exchange(None, "Q1", "A1", base_dir=self.dir, now="t1")
        append_chat_exchange(None, "Q2", "A2", base_dir=self.dir, now="t2")
        dialog = self._dialog()
        with mock.patch.object(chat_history_module, "confirm_dialog", return_value=False):
            dialog._clear_button.click()
        self.assertEqual(len(load_chat_history(self.dir)), 2)
        self.assertFalse(dialog.changed)

        with mock.patch.object(chat_history_module, "confirm_dialog", return_value=True) as confirm:
            dialog._clear_button.click()
        confirm.assert_called_once_with(
            dialog,
            "zh-CN",
            "chat_history_clear_title",
            "chat_history_clear_confirm",
        )
        self.assertTrue(dialog.changed)
        self.assertEqual(load_chat_history(self.dir), [])
        self.assertEqual(dialog._list.count(), 0)
        self.assertEqual(dialog._browser.toPlainText(), t("home_ai_empty", "zh-CN"))
        self.assertFalse(dialog._clear_button.isEnabled())


if __name__ == "__main__":
    unittest.main()
