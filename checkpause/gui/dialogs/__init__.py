from .account import avatar_unlocked_dialog, cloud_account_dialog
from .chat_history import ChatHistoryDialog, chat_history_dialog
from .confirm import confirm_close_dialog, confirm_dialog
from .pgn import choose_pgn_game_dialog, pgn_paste_dialog
from .settings import settings_dialog
from .update import confirm_update_install, download_update_dialog, show_update_dialog

__all__ = [
    "avatar_unlocked_dialog",
    "ChatHistoryDialog",
    "chat_history_dialog",
    "choose_pgn_game_dialog",
    "cloud_account_dialog",
    "confirm_close_dialog",
    "confirm_dialog",
    "confirm_update_install",
    "download_update_dialog",
    "pgn_paste_dialog",
    "settings_dialog",
    "show_update_dialog",
]
