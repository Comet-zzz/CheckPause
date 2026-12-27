from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
)

from checkpause.data.chat_history import (
    clear_chat_history,
    delete_chat_conversation,
    load_chat_history,
)
from checkpause.gui.dialogs.confirm import confirm_dialog
from checkpause.i18n import t


class ChatHistoryDialog(QDialog):
    def __init__(self, parent, language, initial_id=None, base_dir=None):
        super().__init__(parent)
        self._language = language
        self._base_dir = base_dir
        self._initial_id = initial_id
        self._changed = False
        self._conversations = []
        self.setObjectName("chatHistoryDialog")
        self.setWindowTitle(t("chat_history_title", language))
        self.resize(720, 480)
        self.setMinimumSize(520, 340)
        self._build()
        self._reload(initial_id)

    @property
    def changed(self):
        return self._changed

    def _build(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 14)
        layout.setSpacing(10)

        columns = QHBoxLayout()
        columns.setSpacing(12)

        self._list = QListWidget()
        self._list.setObjectName("chatHistoryList")
        self._list.setFixedWidth(230)
        self._list.currentRowChanged.connect(self._show_current)
        columns.addWidget(self._list)

        self._browser = QTextBrowser()
        self._browser.setObjectName("chatHistoryBrowser")
        self._browser.setOpenLinks(False)
        columns.addWidget(self._browser, 1)
        layout.addLayout(columns, 1)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self._delete_button = QPushButton(t("chat_history_delete", self._language))
        self._delete_button.setObjectName("dangerButton")
        self._delete_button.clicked.connect(self._delete_selected)
        self._clear_button = QPushButton(t("chat_history_clear", self._language))
        self._clear_button.setObjectName("dangerButton")
        self._clear_button.clicked.connect(self._clear_all)
        self._close_button = QPushButton(t("chat_history_close", self._language))
        self._close_button.setObjectName("primaryButton")
        self._close_button.clicked.connect(self.accept)
        buttons.addWidget(self._delete_button)
        buttons.addWidget(self._clear_button)
        buttons.addStretch(1)
        buttons.addWidget(self._close_button)
        layout.addLayout(buttons)

    def _format_time(self, value):
        text = str(value or "")
        return text[:16] if len(text) >= 16 else text

    def _item_text(self, conversation):
        question = ""
        for message in conversation["messages"]:
            if message["role"] == "user":
                question = " ".join(message["content"].split())
                break
        if len(question) > 32:
            question = question[:32] + "…"
        stamp = self._format_time(conversation["updated_at"])
        return f"{stamp}\n{question}" if stamp else question

    def _reload(self, select_id=None):
        self._conversations = load_chat_history(self._base_dir)
        self._list.blockSignals(True)
        self._list.clear()
        for conversation in self._conversations:
            item = QListWidgetItem(self._item_text(conversation))
            item.setData(Qt.ItemDataRole.UserRole, conversation["id"])
            self._list.addItem(item)
        self._list.blockSignals(False)
        if not self._conversations:
            self._browser.setPlainText(t("home_ai_empty", self._language))
            self._update_buttons()
            return
        row = 0
        if select_id:
            for index, conversation in enumerate(self._conversations):
                if conversation["id"] == select_id:
                    row = index
                    break
        self._list.setCurrentRow(row)
        self._show_current(row)

    def _conversation_markdown(self, conversation):
        blocks = []
        for message in conversation["messages"]:
            speaker = t(
                "chat_history_you" if message["role"] == "user" else "chat_history_assistant",
                self._language,
            )
            if message["role"] == "user":
                content = message["content"].replace("\\", "\\\\").replace("*", "\\*")
                content = content.replace("_", "\\_").replace("`", "\\`")
            else:
                content = message["content"]
            blocks.append(f"**{speaker}**\n\n{content}")
        return "\n\n---\n\n".join(blocks)

    def _show_current(self, row=None):
        if row is None:
            row = self._list.currentRow()
        conversation = None
        if 0 <= row < len(self._conversations):
            conversation = self._conversations[row]
        if conversation is None:
            self._browser.clear()
        else:
            self._browser.setMarkdown(self._conversation_markdown(conversation))
        self._update_buttons()

    def _update_buttons(self):
        has_conversations = bool(self._conversations)
        has_selected = has_conversations and self._list.currentRow() >= 0
        self._delete_button.setEnabled(has_selected)
        self._clear_button.setEnabled(has_conversations)

    def _delete_selected(self):
        row = self._list.currentRow()
        if not 0 <= row < len(self._conversations):
            return
        conversation = self._conversations[row]
        if not confirm_dialog(
            self,
            self._language,
            "chat_history_delete_title",
            "chat_history_delete_confirm",
        ):
            return
        if not delete_chat_conversation(conversation["id"], self._base_dir):
            return
        self._changed = True
        self._reload()

    def _clear_all(self):
        if not self._conversations:
            return
        if not confirm_dialog(
            self,
            self._language,
            "chat_history_clear_title",
            "chat_history_clear_confirm",
        ):
            return
        if not clear_chat_history(self._base_dir):
            return
        self._changed = True
        self._reload()


def chat_history_dialog(parent, language, initial_id=None):
    dialog = ChatHistoryDialog(parent, language, initial_id=initial_id)
    dialog.exec()
    return dialog.changed
