import random
import subprocess
import sys

from PySide6.QtCore import QLocale, QSize, Qt, QTimer
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from checkpause import APP_VERSION
from checkpause.assets import (
    DEFAULT_BOARD_THEME,
    DEFAULT_PIECE_SET,
    DEFAULT_SOUND_SET,
    SOUND_CHOICES,
    SOUND_OFF,
    STOCKFISH_AVATAR,
)
from checkpause.config import (
    DEFAULT_ANALYSIS_DEPTH,
    DEFAULT_EVAL_DEPTH,
    DEFAULT_HINT_ENABLED,
    IMAGE_RECOGNITION_ENABLED,
    SYSTEM_PROMPT,
    USER_PROMPT_TEMPLATE,
)
from checkpause.core import collect
from checkpause.core.chess_board import chess960_index_for_fen, chess960_start_fen
from checkpause.core.engine import compact_analysis, player_side
from checkpause.core.pgn import (
    parse_pgn_game,
    parse_single_game,
    pgn_game_text,
    scan_pgn_games,
)
from checkpause.core.review import classify
from checkpause.data.chat_history import append_chat_exchange, load_chat_history
from checkpause.data.game_records import load_game_records
from checkpause.data.profile import (
    delete_history_records,
    get_unlocked_avatars,
    load_profile,
    open_profile,
    set_avatar,
    set_board_theme,
    set_eval_depth,
    set_hint_enabled,
    set_language,
    set_piece_set,
    set_sound_set,
    set_theme,
    set_username,
    unlock_avatar,
    update_profile,
)
from checkpause.data.settings import (
    MODE_CLOUD,
    MODE_LOCAL,
    clear_account,
    get_account,
    get_api_config,
    save_account,
    save_api_config,
    save_balance,
    set_ai_mode,
)
from checkpause.data.unfinished_game import load_unfinished_game
from checkpause.gui.backdrop import apply_system_backdrop
from checkpause.gui.dialogs import (
    avatar_unlocked_dialog,
    chat_history_dialog,
    choose_pgn_game_dialog,
    cloud_account_dialog,
    confirm_close_dialog,
    confirm_dialog,
    confirm_update_install,
    download_update_dialog,
    pgn_paste_dialog,
    settings_dialog,
    show_update_dialog,
)
from checkpause.gui.icons import app_icon, apply_action_icon
from checkpause.gui.layouts import BoardWorkspace
from checkpause.gui.pages.analysis_page import AnalysisPage
from checkpause.gui.pages.chat_page import ChatPage
from checkpause.gui.pages.home_page import HomePage
from checkpause.gui.pages.learn_page import LearnPage
from checkpause.gui.pages.play_page import PlayPage
from checkpause.gui.pages.puzzle import PuzzlePage
from checkpause.gui.pages.stats_page import StatsPage
from checkpause.gui.pages.welcome_page import WelcomePage
from checkpause.gui.theme import LIGHT, apply_theme, token_color
from checkpause.gui.widgets.analysis_controls import (
    AnalysisHud,
    DepthStepper,
    PositionSpinBox,
)
from checkpause.gui.widgets.board import BoardWidget
from checkpause.gui.widgets.eval_bar import EvalBar
from checkpause.gui.widgets.module_rail import ModuleRail
from checkpause.gui.widgets.variant_picker import VariantPicker
from checkpause.gui.workers import (
    AccountWorker,
    AnalysisWorker,
    ChatWorker,
    LiveAnalysisWorker,
    RecognizeWorker,
    UpdateCheckWorker,
)
from checkpause.i18n import t

MODULES = (
    {"id": "home", "label_key": "nav_home", "icon": "rail_home"},
    {"id": "play", "label_key": "nav_play", "icon": "rail_play"},
    {"id": "puzzle", "label_key": "nav_puzzle", "icon": "rail_puzzle"},
    {"id": "learn", "label_key": "nav_learn", "icon": "rail_learn"},
    {"id": "analysis", "label_key": "nav_analysis", "icon": "rail_analysis"},
)

# At this width the board workspace (board + navigation + margins) is 624
# logical pixels tall, so the default window fits it without a page-background
# band below. Taller windows still show page background; a square board cannot
# fill a page that is taller than its pane is wide.
WINDOW_WIDTH = 1080
WINDOW_HEIGHT = 624
MIN_WINDOW_WIDTH = 920
MIN_WINDOW_HEIGHT = 600


def _system_language():
    """First-run language: Simplified Chinese on Chinese systems, else English."""
    if QLocale.system().name().startswith("zh"):
        return "zh-CN"
    return "en-US"


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        app = QApplication.instance()
        if app is not None:
            app.setWindowIcon(app_icon())
        self.profile = load_profile()
        self._language = (self.profile or {}).get("language") or _system_language()
        self._theme = (self.profile or {}).get("theme", LIGHT)
        self._piece_set = (self.profile or {}).get("piece_set", DEFAULT_PIECE_SET)
        self._board_theme = (self.profile or {}).get("board_theme", DEFAULT_BOARD_THEME)
        self._sound_set = (self.profile or {}).get("sound_set", DEFAULT_SOUND_SET)
        self._hint_enabled = (self.profile or {}).get("hint_enabled", DEFAULT_HINT_ENABLED)
        self._eval_depth = (self.profile or {}).get("eval_depth", DEFAULT_EVAL_DEPTH)
        self._analysis_depth = (self.profile or {}).get("analysis_depth", DEFAULT_ANALYSIS_DEPTH)
        self._eval_worker = None
        self._eval_token = 0
        self._eval_failed = False
        self._messages = []
        self._chat_session_id = None
        self._pending_chat_question = ""
        self._results = []
        self._current_pgn = ""
        self._current_game = None
        self._current_analysis = ""
        self._analysis_mainline_uci = ()
        self._tree_review_visible = True
        self._user_side = ""
        self._current_chess960_index = None
        api_config = get_api_config()
        self._ai_mode = api_config["mode"]
        self._server_url = api_config["server_url"]
        self._account = api_config["account"]
        # Samples an earlier run could not upload are retried in the background;
        # a launch must not depend on a network round trip for that.
        collect.flush_sample_outbox_async(self._server_url)
        self._analysis_worker = None
        self._analysis_pgn = ""
        self._chat_worker = None
        self._account_worker = None
        self._image_worker = None
        self._update_worker = None
        self._update_manual = False
        self._skipped_update = ""
        self._installing_update = False
        self._module = "home"

        self._stack = QStackedWidget()

        self._welcome = WelcomePage()
        self._welcome.started.connect(self._on_welcome_started)

        self._main_view = self._build_main_view()
        self._restore_unfinished_game()
        self._restore_unfinished_puzzle()

        self._stack.addWidget(self._welcome)
        self._stack.addWidget(self._main_view)

        self._rail = self._build_rail()

        shell = QWidget()
        shell_layout = QHBoxLayout(shell)
        shell_layout.setContentsMargins(0, 0, 0, 0)
        shell_layout.setSpacing(0)
        shell_layout.addWidget(self._rail)
        shell_layout.addWidget(self._stack, 1)
        self.setCentralWidget(shell)

        # A cloud profile with no account was logged out, so open on the
        # sign-in screen rather than the main view.
        if not self.profile or self._is_signed_out_cloud():
            self._show_welcome()
        else:
            self._enter_main()

        self._apply_theme()
        self._apply_board_preferences()
        self.resize(WINDOW_WIDTH, WINDOW_HEIGHT)
        self.setMinimumSize(MIN_WINDOW_WIDTH, MIN_WINDOW_HEIGHT)

        # Delayed so the window is on screen before any prompt can appear.
        self._update_timer = QTimer(self)
        self._update_timer.setSingleShot(True)
        self._update_timer.timeout.connect(self._check_for_update)
        self._update_timer.start(2500)

    def _check_for_update(self, manual=False):
        self._update_timer.stop()
        if manual:
            # A manual check ignores the "Later" choice made earlier this run.
            self._skipped_update = ""
            self._update_manual = True
        if self._update_worker is not None and self._update_worker.isRunning():
            return
        if not manual:
            self._update_manual = False
        # A manual check trusts the primary mirror and returns at once; the
        # launch-time background check stays thorough and compares every
        # mirror, which is what catches a stale primary copy.
        worker = UpdateCheckWorker(self, quick=manual)
        worker.checked.connect(self._on_update_checked)
        worker.failed.connect(self._on_update_failed)
        self._update_worker = worker
        worker.start()

    def _on_update_checked(self, info):
        manual = self._update_manual
        self._update_manual = False
        if info is None:
            if manual:
                QMessageBox.information(
                    self,
                    t("action_check_update", self._language),
                    t("update_none", self._language),
                )
            return
        # "Later" only lasts until the app closes; the next launch asks again.
        if info.version == self._skipped_update:
            return
        in_app_update = sys.platform == "win32" and getattr(sys, "frozen", False)
        if not show_update_dialog(self, self._language, info, in_app=in_app_update):
            self._skipped_update = info.version
            return
        if not in_app_update:
            return
        installer_path = download_update_dialog(self, self._language, info)
        if installer_path is None:
            return
        if not confirm_update_install(self, self._language):
            return
        self._start_update_installer(installer_path)

    def _start_update_installer(self, installer_path):
        try:
            subprocess.Popen([installer_path], close_fds=True)
        except OSError as exc:
            QMessageBox.warning(
                self,
                t("update_title", self._language),
                t("update_install_failed", self._language, error=str(exc)),
            )
            return
        self._installing_update = True
        self.close()

    def _on_update_failed(self):
        if not self._update_manual:
            return
        self._update_manual = False
        QMessageBox.warning(
            self,
            t("action_check_update", self._language),
            t("update_failed", self._language),
        )

    def _build_main_view(self):
        self._analysis_view = self._build_analysis_view()

        self.home_page = HomePage()
        self.home_page.account_requested.connect(self._open_cloud_account)
        self.home_page.settings_requested.connect(self._open_settings)
        self.home_page.update_requested.connect(self._on_home_update_requested)
        self.home_page.game_continue_requested.connect(self._on_home_continue_game)
        self.home_page.game_discard_requested.connect(self._on_home_discard_game)
        self.home_page.game_replay_requested.connect(self._on_play_import)
        self.home_page.chat_history_requested.connect(self._open_chat_history)
        self.home_page.puzzle_continue_requested.connect(self._on_home_continue_puzzle)
        self.home_page.puzzle_discard_requested.connect(self._on_home_discard_puzzle)
        self.play_page = PlayPage()
        self.play_page.analysis_requested.connect(self._on_play_import)
        self.play_page.game_finished.connect(self._on_play_finished)
        self.play_page.leave_requested.connect(self._on_play_leave_requested)

        self.puzzle_page = PuzzlePage()
        self.puzzle_page.sign_in_requested.connect(self._open_cloud_account)
        self.puzzle_page.analysis_requested.connect(self._on_puzzle_import)
        self.learn_page = LearnPage()

        main_stack = QStackedWidget()
        main_stack.addWidget(self.home_page)
        main_stack.addWidget(self._analysis_view)
        main_stack.addWidget(self.play_page)
        main_stack.addWidget(self.puzzle_page)
        main_stack.addWidget(self.learn_page)
        self._main_stack = main_stack
        return main_stack

    def _build_analysis_view(self):
        self.board = BoardWidget()
        self.board.setObjectName("analysisBoard")
        self.board.set_flush_frame(token_color(self._theme, "bw_board_frame"), 0)
        self._analysis_nav = self.board.detach_navigation()
        self.board.set_edit_available(True)
        self.board.set_interactive(True, None)
        self.board.set_undo_visible(True)
        self.board.set_eval_available(True)
        self.board.set_variations_enabled(True)
        self.board.move_requested.connect(self._on_analysis_move_requested)
        self.board.line_changed.connect(self._on_line_changed)
        self.board.position_applied.connect(self._on_position_applied)
        self.board.position_changed.connect(self._on_position_changed)
        self.board.hint_toggled.connect(self._on_hint_toggled)
        self.board.eval_depth_changed.connect(self._on_eval_depth_changed)

        self.analysis_page = AnalysisPage()
        self.chat_page = ChatPage()
        self.stats_page = StatsPage()
        self.analysis_page.analyze_requested.connect(self._on_analyze_requested)
        self.analysis_page.stop_requested.connect(self._stop_analysis)
        self.analysis_page.open_file_requested.connect(self._open_pgn_file)
        self.analysis_page.paste_requested.connect(self._paste_pgn)
        self.analysis_page.image_requested.connect(self._recognize_image)
        self.analysis_page.clear_requested.connect(self._clear_analysis_board)
        self.analysis_page.node_selected.connect(self._on_tree_node_selected)
        self.board.index_changed.connect(self._on_board_index_changed)
        self.chat_page.send_requested.connect(self._send_chat)
        self.stats_page.history_delete_requested.connect(self._delete_history_records)
        self.stats_page.analyze_requested.connect(self._open_analysis_tab)
        self.stats_page.back_requested.connect(self._show_analysis)
        self.analysis_page.stats_requested.connect(lambda: self._open_utility(self.stats_page))
        self.analysis_page.chat_requested.connect(lambda: self._open_utility(self.chat_page))

        self._back_button = QPushButton()
        self._back_button.setObjectName("iconButton")
        self._back_button.setFixedSize(28, 28)
        self._back_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._back_button.clicked.connect(self._show_analysis)

        self._sheet_header = QWidget()
        header_row = QHBoxLayout(self._sheet_header)
        header_row.setContentsMargins(0, 0, 0, 0)
        header_row.setSpacing(0)
        header_row.addWidget(self._back_button)
        header_row.addStretch(1)
        self._sheet_header.setVisible(False)

        self._panel_stack = QStackedWidget()
        self._panel_stack.addWidget(self.analysis_page)
        self._panel_stack.addWidget(self.chat_page)
        self._panel_stack.addWidget(self.stats_page)

        self._eval_bar = EvalBar()
        self._eval_bar.set_colors(*self.board.eval_colors())
        self.board.eval_ratio_changed.connect(self._eval_bar.set_ratio)

        self.variant_picker = VariantPicker()
        self.variant_picker.set_dark_surface(False)
        self.variant_picker.setIconSize(QSize(15, 15))
        self.variant_picker.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        self.variant_picker.retranslate(self._language)
        self.variant_picker.set_theme(self._theme)
        self.variant_picker.set_variant("standard")
        self.variant_picker.variant_selected.connect(self._on_variant_selected)

        self._setup_spin = PositionSpinBox()
        self._setup_spin.setFixedWidth(60)
        self._setup_spin.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        self._setup_spin.valueChanged.connect(self._on_setup_number_changed)

        self._rule_divider = QFrame()
        self._rule_divider.setObjectName("analysisRuleDivider")
        self._rule_divider.setFixedSize(1, 20)

        self._rule_tile = QFrame()
        self._rule_tile.setObjectName("analysisRuleTile")
        self._rule_tile.setFixedHeight(36)
        rule_layout = QHBoxLayout(self._rule_tile)
        rule_layout.setContentsMargins(0, 0, 0, 0)
        rule_layout.setSpacing(0)
        rule_layout.addWidget(self.variant_picker)
        rule_layout.addWidget(self._rule_divider, 0, Qt.AlignmentFlag.AlignVCenter)
        rule_layout.addWidget(self._setup_spin)

        controls = self.board.eval_controls()
        controls.setObjectName("evalControls")
        controls_layout = controls.layout()
        if controls_layout is not None:
            controls_layout.setContentsMargins(0, 0, 0, 0)
            controls_layout.setSpacing(10)
        self.board._eval_depth_label.setVisible(False)
        self._depth_stepper = DepthStepper(self.board._eval_depth_combo)

        hud = AnalysisHud()
        hud_layout = QVBoxLayout(hud)
        hud_layout.setContentsMargins(14, 13, 14, 12)
        hud_layout.setSpacing(13)
        meta = QHBoxLayout()
        meta.setContentsMargins(0, 0, 0, 0)
        meta.setSpacing(8)
        meta.addWidget(self._rule_tile)
        meta.addStretch(1)
        meta.addWidget(self._depth_stepper)
        hud_layout.addLayout(meta)
        hud_layout.addWidget(controls)
        self._setup_spin.setVisible(False)
        self._rule_divider.setVisible(False)

        nav_host = QWidget()
        nav_host.setObjectName("analysisNavHost")
        nav_layout = QHBoxLayout(nav_host)
        nav_layout.setContentsMargins(0, 0, 0, 0)
        nav_layout.setSpacing(5)
        for key in ("first", "prev", "next", "last", "undo", "edit", "flip"):
            button = self._analysis_nav[key]
            button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            nav_layout.addWidget(button, 1)

        body_host = QWidget()
        body_host.setObjectName("analysisBody")
        body_host.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        body_layout = QVBoxLayout(body_host)
        body_layout.setContentsMargins(14, 12, 14, 12)
        body_layout.setSpacing(10)
        self._analysis_body_layout = body_layout
        body_layout.addWidget(self._sheet_header)
        body_layout.addWidget(self._panel_stack, 1)
        body_layout.addWidget(nav_host)

        column = QWidget()
        column.setObjectName("analysisColumn")
        column.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        column_layout = QVBoxLayout(column)
        column_layout.setContentsMargins(0, 0, 0, 0)
        column_layout.setSpacing(0)
        column_layout.addWidget(hud)
        column_layout.addWidget(body_host, 1)

        panel = QWidget()
        panel.setObjectName("analysisPanel")
        panel_layout = QHBoxLayout(panel)
        panel_layout.setContentsMargins(0, 0, 0, 0)
        panel_layout.setSpacing(0)
        panel_layout.addWidget(self._eval_bar)
        panel_layout.addWidget(column, 1)

        workspace = BoardWorkspace(self.board, panel, fill_height=True)
        return workspace

    def _build_rail(self):
        rail = ModuleRail()
        for module in MODULES:
            rail.add_module(module["id"], module["label_key"], module["icon"])
        rail.module_selected.connect(self._on_module_selected)
        rail.retranslate(self._language)
        return rail

    def _on_module_selected(self, module_id):
        if module_id not in ("home", "analysis", "play", "puzzle", "learn"):
            return
        self._module = module_id
        if self._stack.currentWidget() is not self._main_view:
            self._enter_main()
        else:
            self._show_module()

    def _show_module(self):
        if self._module == "home":
            self._main_stack.setCurrentWidget(self.home_page)
            self._refresh_home()
        elif self._module == "play":
            self._main_stack.setCurrentWidget(self.play_page)
        elif self._module == "puzzle":
            self._main_stack.setCurrentWidget(self.puzzle_page)
        elif self._module == "learn":
            self._main_stack.setCurrentWidget(self.learn_page)
        else:
            self._main_stack.setCurrentWidget(self._analysis_view)
        self._rail.set_active(self._module)

    def _open_settings(self):
        """One window for every preference; changes apply as they are made."""
        settings_dialog(
            self,
            self._language,
            {
                "theme": self._theme,
                "language": self._language,
                "piece_set": self._piece_set,
                "board_theme": self._board_theme,
                "sound_set": self._sound_set,
            },
            {
                "theme": self._change_theme,
                "language": self._set_language,
                "piece_set": self._change_piece_set,
                "board_theme": self._change_board_theme,
                "sound_set": self._change_sound_set,
                "save_byok": self._save_byok,
                "check_update": lambda: self._check_for_update(manual=True),
            },
        )

    def _set_chrome_visible(self, visible):
        self._rail.setVisible(visible)

    def _enter_main(self):
        self._language = (self.profile or {}).get("language", "zh-CN")
        self._set_chrome_visible(True)
        self._stack.setCurrentWidget(self._main_view)
        self._show_module()
        self._retranslate()
        self._sync_local_username()
        self._refresh_stats()
        self._ensure_eval_worker()

    def _is_signed_out_cloud(self):
        """True when cloud was chosen but no account is signed in any more."""
        return self._ai_mode == MODE_CLOUD and not self._account.get("token")

    def _show_welcome(self):
        self.setWindowTitle(t("app_title", self._language))
        self._set_chrome_visible(False)
        self._welcome.prepare(self._language)
        self._stack.setCurrentWidget(self._welcome)
        self._rail.set_active(None)

    def _on_welcome_started(self, result):
        self._chat_session_id = None
        self._pending_chat_question = ""
        self._module = "home"
        username = result.get("username") or "player"
        language = result.get("language", "zh-CN")
        mode = result.get("mode", MODE_LOCAL)
        self.profile = open_profile(username, language, use_username=(mode == MODE_CLOUD))
        self._language = language
        self._theme = self.profile.get("theme", LIGHT)
        self._piece_set = self.profile.get("piece_set", DEFAULT_PIECE_SET)
        self._board_theme = self.profile.get("board_theme", DEFAULT_BOARD_THEME)
        self._sound_set = self.profile.get("sound_set", DEFAULT_SOUND_SET)
        self._hint_enabled = self.profile.get("hint_enabled", DEFAULT_HINT_ENABLED)
        self._eval_depth = self.profile.get("eval_depth", DEFAULT_EVAL_DEPTH)
        self._analysis_depth = self.profile.get("analysis_depth", DEFAULT_ANALYSIS_DEPTH)
        # The cloud account is the identity; offline just leaves it unset.
        set_ai_mode(mode)
        self._ai_mode = mode
        account = result.get("account")
        if account and account.get("token"):
            save_account(
                account.get("username", ""),
                account["token"],
                account.get("balance"),
                account.get("id"),
            )
        self._account = get_account()
        self._restore_unfinished_puzzle()
        self._apply_theme()
        self._apply_board_preferences()
        self._enter_main()

    def _retranslate(self):
        self.setWindowTitle(t("app_title", self._language))

        back_label = t("utility_back", self._language)
        self._back_button.setAccessibleName(back_label)

        self.variant_picker.retranslate(self._language)
        self._depth_stepper.retranslate(self._language)
        self._setup_spin.setAccessibleName(t("play_variant_chess960", self._language))
        self._sync_variant_bar(
            "chess960" if self.board.chess960 else "standard",
            self._current_chess960_index,
        )

        self._welcome.retranslate(self._language)
        self._rail.retranslate(self._language)
        self.board.retranslate(self._language)
        self.analysis_page.retranslate(self._language)
        self.play_page.retranslate(self._language)
        self.puzzle_page.retranslate(self._language)
        self.learn_page.retranslate(self._language)
        self.home_page.retranslate(self._language)
        self.chat_page.retranslate(self._language)
        self.stats_page.retranslate(self._language)
        self._refresh_stats()

    def _refresh_stats(self):
        board = getattr(self, "board", None)
        variant = "chess960" if board is not None and board.chess960 else "standard"
        self.stats_page.refresh(getattr(self, "profile", None), variant)
        self._refresh_home()

    def _refresh_home(self):
        self.home_page.refresh(
            getattr(self, "profile", None),
            getattr(self, "_account", {}),
            saved_game=self.play_page.unfinished_snapshot(),
            game_records=load_game_records(),
            chat_history=load_chat_history(),
            saved_puzzle=self.puzzle_page.pending_unfinished_puzzle_snapshot(),
        )

    def _restore_unfinished_game(self):
        snapshot = load_unfinished_game()
        if snapshot is None or self.play_page.has_unfinished_game():
            return False
        return self.play_page.restore_unfinished_game(snapshot)

    def _restore_unfinished_puzzle(self):
        if self.puzzle_page.has_unfinished_puzzle():
            return True
        return self.puzzle_page.resume_unfinished_puzzle()

    def _sync_local_username(self):
        """When signed in, the cloud name is the local display name."""
        if not self.profile:
            return
        username = self._account.get("username", "")
        if self._account.get("token") and username and self.profile.get("username") != username:
            self.profile = set_username(self.profile, username)

    def _show_analysis(self):
        self._analysis_body_layout.setContentsMargins(14, 12, 14, 12)
        self._panel_stack.setCurrentWidget(self.analysis_page)
        self._sheet_header.setVisible(False)

    def _open_utility(self, page):
        if page is self.stats_page:
            self._refresh_stats()
            self._analysis_body_layout.setContentsMargins(8, 8, 8, 0)
            self._panel_stack.setCurrentWidget(page)
            self._sheet_header.setVisible(False)
            return
        self._analysis_body_layout.setContentsMargins(14, 12, 14, 12)
        self._panel_stack.setCurrentWidget(page)
        self._sheet_header.setVisible(True)

    def _open_analysis_tab(self):
        self._show_analysis()

    def _on_home_continue_game(self):
        if not self.play_page.has_unfinished_game() and not self._restore_unfinished_game():
            self._refresh_home()
            return
        self._module = "play"
        self._show_module()
        self.play_page.resume_game()

    def _on_home_discard_game(self):
        if not self.play_page.has_unfinished_game():
            self._refresh_home()
            return
        if not confirm_dialog(
            self,
            self._language,
            "play_leave_game",
            "play_leave_confirm",
        ):
            return
        self.play_page.discard_unfinished_game()
        self._refresh_home()

    def _on_home_continue_puzzle(self):
        if not self.puzzle_page.resume_unfinished_puzzle():
            self._refresh_home()
            return
        self._module = "puzzle"
        self._show_module()

    def _on_home_discard_puzzle(self):
        if self.puzzle_page.pending_unfinished_puzzle_snapshot() is None:
            self._refresh_home()
            return
        if not confirm_dialog(
            self,
            self._language,
            "home_puzzle_discard_title",
            "home_puzzle_discard_confirm",
        ):
            return
        self.puzzle_page.discard_unfinished_puzzle()
        self._refresh_home()

    def _on_play_leave_requested(self):
        self._module = "home"
        self._show_module()

    def _open_chat_history(self, initial_id=""):
        if chat_history_dialog(self, self._language, initial_id=initial_id or None):
            self._refresh_home()

    def _on_home_update_requested(self):
        self._check_for_update(manual=True)

    def _on_analyze_requested(self):
        if not self._current_pgn.strip():
            self.analysis_page.set_status(t("empty_pgn_error", self._language), error=True)
            return
        self._start_analysis(self._current_pgn)

    def _on_variant_selected(self, variant):
        if variant == "chess960":
            self._enter_chess960()
        else:
            self._enter_standard()

    def _enter_standard(self):
        self._load_variant_board("standard")

    def _enter_chess960(self, index=None):
        if index is None:
            index = random.randrange(960)
        self._load_variant_board("chess960", index)

    def _load_chess960_setup(self):
        self._enter_chess960(int(self._setup_spin.value()))

    def _on_setup_number_changed(self, value):
        if self.board.chess960:
            self._enter_chess960(int(value))

    def _load_variant_board(self, variant, index=None):
        """Start a fresh board for the chosen rules, discarding the old game."""
        if self._analysis_worker is not None and self._analysis_worker.isRunning():
            self._stop_analysis()
            self.analysis_page.set_busy(False)
            self.board.set_interactive(True, None)
            self.board.set_edit_enabled(True)
        self._invalidate_analysis(clear_chat=True)
        is_960 = variant == "chess960"
        self._current_chess960_index = index if is_960 else None
        self.board.set_chess960(is_960)
        self.board.set_start_fen(chess960_start_fen(index) if is_960 else None)
        self._current_pgn = ""
        self._current_game = None
        self._user_side = ""
        self.analysis_page.show_empty()
        self.analysis_page.set_status("")
        self.analysis_page.set_can_analyze(False)
        self._sync_variant_bar(variant, self._current_chess960_index)
        self._request_live_eval(self.board.current_fen())

    def _sync_variant_bar(self, variant, index=None):
        self.variant_picker.set_variant(variant)
        MainWindow._fit_variant_picker(self)
        is_960 = variant == "chess960"
        self._rule_divider.setVisible(is_960)
        self._setup_spin.setVisible(is_960)
        if is_960 and index is not None:
            self._setup_spin.blockSignals(True)
            self._setup_spin.setValue(int(index))
            self._setup_spin.blockSignals(False)
        if hasattr(self, "stats_page"):
            self._refresh_stats()

    def _fit_variant_picker(self):
        self.variant_picker.ensurePolished()
        metrics = self.variant_picker.fontMetrics()
        text_width = metrics.horizontalAdvance(self.variant_picker.text())
        icon_width = self.variant_picker.iconSize().width()
        width = 8 + icon_width + 4 + text_width + 18 + 2
        self.variant_picker.setFixedWidth(max(84, width))

    def _start_analysis(self, pgn):
        if self._analysis_worker and self._analysis_worker.isRunning():
            return
        if self.board.is_editing():
            self.analysis_page.set_status(t("edit_finish_first", self._language), error=True)
            return
        game = self._current_game
        if game is None or pgn != self._current_pgn:
            game = parse_single_game(pgn)
        if game is None:
            self.analysis_page.set_status(t("pgn_invalid", self._language), error=True)
            return
        ok, err = self.board.load_game(game)
        if not ok:
            self.analysis_page.set_status(t("parse_failed", self._language, error=err), error=True)
            return

        self._invalidate_analysis(clear_chat=True)
        self._current_pgn = pgn
        self._current_game = game
        self._user_side = player_side(pgn, (self.profile or {}).get("username", ""), game=game)
        self.board.set_interactive(False)
        self.board.set_edit_enabled(False)
        self._show_board_tree()
        self.analysis_page.set_busy(True)
        self._show_analysis()

        self._analysis_worker = AnalysisWorker(
            pgn,
            self._language,
            self,
            depth=self._analysis_depth,
            game=game,
        )
        self._analysis_pgn = pgn
        self._analysis_worker.progress.connect(self.analysis_page.set_progress)
        self._analysis_worker.move_done.connect(self._on_move_done)
        self._analysis_worker.done.connect(self._on_analysis_done)
        self._analysis_worker.failed.connect(self._on_analysis_failed)
        self._analysis_worker.finished.connect(self._on_analysis_finished)
        self._analysis_worker.start()

    def _stop_analysis(self):
        if self._analysis_worker and self._analysis_worker.isRunning():
            self._analysis_worker.requestInterruption()
            self.analysis_page.set_status(t("analysis_stopped", self._language))

    def _on_move_done(self, index, total, san, fen):
        if self._current_pgn != self._analysis_pgn:
            return
        percent = int(index / total * 100)
        self.analysis_page.set_progress(percent)
        # The engine walks the game move by move; that is not the user
        # playing, so it must not rattle off a sound for every ply.
        self.board.goto(index, sound=False)

    def _on_analysis_move_requested(self, from_square, to_square):
        if self._analysis_worker is not None:
            return
        self.board.play_move(from_square, to_square)

    def _on_line_changed(self, replaced):
        if self._results:
            # Exploring after a review must keep the analysed mainline. The
            # move list shows the branch; the labels return on the mainline.
            self._show_board_tree()
            self._sync_tree_review()
            return
        self._invalidate_analysis(clear_chat=True)
        self._refresh_analysis_line("")

    def _show_board_tree(self):
        root = self.board.variation_root()
        if root is None:
            self.analysis_page.show_empty()
            return
        self.analysis_page.show_tree(root, self.board.current_node())

    def _on_board_index_changed(self, index):
        node = self.board.current_node()
        if node is not None:
            self.analysis_page.set_current_node(node)
        else:
            self.analysis_page.set_current_ply(index)
        self._sync_tree_review()

    def _on_tree_node_selected(self, node):
        if node is None:
            return
        if self.board.goto_node(node):
            self.analysis_page.set_current_node(node)

    def _tree_on_mainline(self):
        mainline = self._analysis_mainline_uci
        if not mainline:
            return True
        if not self.board.contains_line(mainline):
            return False
        path = self.board.current_line_uci()
        count = min(len(path), len(mainline))
        return path[:count] == mainline[:count]

    def _sync_tree_review(self):
        if not self._results:
            return
        on_mainline = self._tree_on_mainline()
        if on_mainline == self._tree_review_visible:
            return
        self._tree_review_visible = on_mainline
        self.analysis_page.set_review_visible(on_mainline)
        self.board.set_results(self._results if on_mainline else [])

    def _on_position_applied(self, fen):
        self._invalidate_analysis(clear_chat=True)
        self._refresh_analysis_line("", show_moves=False)

    def _clear_analysis_board(self):
        self.board.clear()
        self._current_pgn = ""
        self._user_side = ""
        self._current_chess960_index = None
        self._invalidate_analysis(clear_chat=True)
        self.analysis_page.show_empty()
        self.analysis_page.set_status("")
        self.analysis_page.set_can_analyze(False)
        self._sync_variant_bar("standard")

    def _invalidate_analysis(self, clear_chat=True):
        self._clear_analysis_results()
        self._current_analysis = ""
        self._current_game = None
        if clear_chat:
            self._messages = []
            self._chat_session_id = None
            self._pending_chat_question = ""
            self.chat_page.clear_history()

    def _clear_analysis_results(self):
        self._results = []
        self._analysis_mainline_uci = ()
        self._tree_review_visible = True
        self.board.set_results([])
        self.analysis_page.set_accuracy(None)
        self.analysis_page.set_review([])
        self.analysis_page.set_progress(0)

    def _refresh_analysis_line(self, status=None, show_moves=True):
        self._current_game = self.board.line_game()
        self._current_pgn = str(self._current_game)
        try:
            has_moves = any(self._current_game.mainline_moves())
        except (ValueError, OSError):
            has_moves = False
        self.analysis_page.set_can_analyze(has_moves)
        if show_moves:
            if self.board.variation_root() is not None:
                self._show_board_tree()
            else:
                self.analysis_page.show_game(self._current_game)
        else:
            self.analysis_page.show_empty()
        if status is not None:
            self.analysis_page.set_status(status)

    def _on_analysis_done(self, results, accuracy):
        if self._current_pgn != self._analysis_pgn:
            return
        annotated, _ = classify(results, self._current_pgn, game=self._current_game)
        self._results = annotated
        self._analysis_mainline_uci = tuple(
            move.uci() for move in self._current_game.mainline_moves()
        )
        self._tree_review_visible = True
        self.board.set_results(annotated)
        self.analysis_page.set_progress(100)
        self.analysis_page.set_accuracy(accuracy)
        self.analysis_page.set_review(annotated)
        self._show_analysis()

        if self.profile:
            variant = "chess960" if self.board.chess960 else "standard"
            self.profile = update_profile(self.profile, accuracy, self._current_pgn, variant)
            self._refresh_stats()

        self._current_analysis = compact_analysis(annotated)
        side_label = {"white": "White", "black": "Black"}.get(self._user_side, "unknown")
        self._messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": USER_PROMPT_TEMPLATE.format(
                    棋谱=self._current_pgn, 数据=self._current_analysis, 执色=side_label
                ),
            },
        ]
        self._chat_session_id = None
        self._pending_chat_question = ""
        self.chat_page.clear_history()

    def _on_analysis_failed(self, error):
        if self._current_pgn != self._analysis_pgn:
            return
        self.analysis_page.set_status(t("analysis_failed", self._language, error=error), error=True)

    def _on_analysis_finished(self):
        self.analysis_page.set_busy(False)
        self.board.set_interactive(True, None)
        self.board.set_edit_enabled(True)
        worker = self._analysis_worker
        self._analysis_worker = None
        if worker is not None:
            worker.deleteLater()
        # Live evaluation was paused while the full analysis ran; catch up on
        # whatever position the board ended on.
        self._request_live_eval(self.board.current_fen())

    def _open_pgn_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            t("action_open_pgn", self._language),
            "",
            "PGN (*.pgn);;All files (*.*)",
        )
        if not path:
            return
        try:
            with open(path, encoding="utf-8", errors="replace") as handle:
                content = handle.read()
        except OSError as exc:
            self.analysis_page.set_status(str(exc), error=True)
            return
        self._load_pgn_text(content)

    def _load_pgn_text(self, text):
        try:
            games = scan_pgn_games(text)
        except (ValueError, OSError):
            games = []
        if not games:
            self.analysis_page.set_status(t("pgn_invalid", self._language), error=True)
            return False
        index = 0
        if len(games) > 1:
            index = choose_pgn_game_dialog(self, self._language, games)
            if index is None:
                return False
        game_text = pgn_game_text(text, games[index])
        game = parse_pgn_game(game_text)
        if game is None:
            self.analysis_page.set_status(t("pgn_invalid", self._language), error=True)
            return False
        return self._apply_loaded_game(game_text, game)

    def _apply_loaded_game(self, game_text, game):
        ok, err = self.board.load_game(game)
        if not ok:
            self.analysis_page.set_status(t("parse_failed", self._language, error=err), error=True)
            return False
        self._invalidate_analysis(clear_chat=True)
        self._current_pgn = game_text
        self._current_game = game
        self._user_side = player_side(
            game_text, (self.profile or {}).get("username", ""), game=game
        )
        if self.board.chess960:
            self._current_chess960_index = chess960_index_for_fen(game.board().fen())
            self._sync_variant_bar("chess960", self._current_chess960_index)
        else:
            self._current_chess960_index = None
            self._sync_variant_bar("standard")
        self.analysis_page.set_can_analyze(True)
        self._show_board_tree()
        self.analysis_page.set_status("")
        self._show_analysis()
        return True

    def _paste_pgn(self):
        selection = pgn_paste_dialog(self, self._language)
        if selection:
            self._apply_loaded_game(*selection)

    def _recognize_image(self):
        if not IMAGE_RECOGNITION_ENABLED:
            return
        if self._image_worker is not None and self._image_worker.isRunning():
            return
        if self.board.is_editing():
            self.analysis_page.set_status(t("edit_finish_first", self._language), error=True)
            return
        path, _ = QFileDialog.getOpenFileName(
            self,
            t("action_open_image", self._language),
            "",
            t("image_filter", self._language),
        )
        if not path:
            return
        self.analysis_page.set_status(t("image_reading", self._language))
        self._image_worker = RecognizeWorker(path, self)
        self._image_worker.done.connect(self._on_image_recognized)
        self._image_worker.failed.connect(self._on_image_failed)
        self._image_worker.finished.connect(self._on_image_finished)
        self._image_worker.start()

    def _on_image_recognized(self, result):
        self.board.set_start_fen(result["fen"])
        self._invalidate_analysis(clear_chat=True)
        self._refresh_analysis_line(show_moves=False)
        self._show_analysis()
        self.analysis_page.set_status(self._image_status(result))
        self._request_live_eval(self.board.current_fen())

    def _image_status(self, result):
        issues = list(dict.fromkeys(result.get("issues") or []))
        if not issues:
            return t("image_done", self._language)
        names = ", ".join(t("image_issue_" + code, self._language) for code in issues)
        return t("image_done_issues", self._language, issues=names)

    def _on_image_failed(self, code):
        self.analysis_page.set_status(t(code, self._language), error=True)

    def _on_image_finished(self):
        worker = self._image_worker
        self._image_worker = None
        if worker is not None:
            worker.deleteLater()

    def _on_play_import(self, pgn):
        if not self._load_pgn_text(pgn):
            return
        self._module = "analysis"
        self._show_module()
        self._show_analysis()

    def _on_puzzle_import(self, pgn):
        self._on_play_import(pgn)
        if self.board.index == 0 and self.board.line_pgn():
            self.board.goto(len(self.board._moves))

    def _send_chat(self, text):
        if not self._messages:
            self.chat_page.append_notice(t("chat_no_analysis", self._language))
            return
        if self._chat_worker and self._chat_worker.isRunning():
            return
        # Cloud replies come out of a balance, so there has to be an account
        # before anything is sent.
        if (
            self._ai_mode == MODE_CLOUD
            and not self._account.get("token")
            and not self._ask_to_sign_in()
        ):
            return
        if not text.strip():
            return

        username = self.profile["username"] if self.profile else "You"
        self.chat_page.append_user(username, text)
        self._messages.append({"role": "user", "content": text})
        self._pending_chat_question = text
        self.chat_page.begin_assistant()
        self.chat_page.set_busy(True)

        # Cloud mode sends raw material only: the server owns the prompt.
        cloud_request = None
        if self._ai_mode == MODE_CLOUD:
            cloud_request = {
                "server_url": self._server_url,
                "token": self._account.get("token", ""),
                "pgn": self._current_pgn,
                "analysis": self._current_analysis,
                "history": self._messages[2:],
                "side": self._user_side,
            }

        self._chat_worker = ChatWorker(
            self._messages, self._language, self, cloud_request=cloud_request
        )
        self._chat_worker.chunk.connect(self.chat_page.append_chunk)
        self._chat_worker.done.connect(self._on_chat_done)
        self._chat_worker.failed.connect(self._on_chat_failed)
        self._chat_worker.finished.connect(self._on_chat_finished)
        self._chat_worker.start()

    def _on_chat_done(self, full_reply):
        question = self._pending_chat_question
        self._pending_chat_question = ""
        if self._ai_mode == MODE_LOCAL:
            # A local reply never reaches the server, so a de-identified copy is
            # offered for training unless the user has turned that off. The first
            # two entries are the system prompt and the game material, which the
            # sample carries separately, so only the conversation is passed on.
            collect.maybe_send_local_sample(
                self._server_url,
                self._current_pgn,
                self._current_analysis,
                self._messages[2:],
                full_reply,
                self._language,
                APP_VERSION,
                side=self._user_side,
            )
        self._messages.append({"role": "assistant", "content": full_reply})
        if question:
            session_id = append_chat_exchange(self._chat_session_id, question, full_reply)
            if session_id:
                self._chat_session_id = session_id
                self._refresh_home()

    def _on_chat_failed(self, error):
        self._pending_chat_question = ""
        self.chat_page.show_error(error)

    def _on_chat_finished(self):
        self._pending_chat_question = ""
        self.chat_page.set_busy(False)
        worker = self._chat_worker
        self._chat_worker = None
        if worker is not None:
            worker.deleteLater()
        if self._ai_mode == MODE_CLOUD:
            self._refresh_balance()

    def _ask_to_sign_in(self):
        """Offer the account dialog; True once an account is available."""
        answer = QMessageBox.question(
            self,
            t("cloud_account_title", self._language),
            t("cloud_account_needs_signin", self._language),
        )
        if answer != QMessageBox.StandardButton.Yes:
            return False
        self._open_cloud_account()
        return bool(self._account.get("token"))

    def _refresh_balance(self):
        """Ask the server what is left; the reply just came out of it."""
        if self._account_worker is not None or not self._account.get("token"):
            return
        worker = AccountWorker(
            "me",
            self._server_url,
            self._language,
            token=self._account.get("token", ""),
            parent=self,
        )
        worker.done.connect(self._on_balance)
        worker.failed.connect(lambda _message: None)
        worker.finished.connect(self._on_balance_finished)
        self._account_worker = worker
        worker.start()

    def _on_balance(self, result):
        balance = (result.get("account") or {}).get("balance")
        if balance is None:
            return
        self._account["balance"] = balance
        save_balance(balance)
        self._refresh_home()

    def _on_balance_finished(self):
        worker = self._account_worker
        self._account_worker = None
        if worker is not None:
            worker.deleteLater()

    def _change_avatar(self, name):
        if self.profile:
            self.profile = set_avatar(self.profile, name)
            self._refresh_stats()

    def _on_play_finished(self, result):
        if result not in ("win", "timeout_win") or not self.profile:
            return
        if STOCKFISH_AVATAR in get_unlocked_avatars(self.profile):
            return
        self.profile = unlock_avatar(self.profile, STOCKFISH_AVATAR)
        if avatar_unlocked_dialog(self, self._language):
            self._change_avatar(STOCKFISH_AVATAR)

    def _open_cloud_account(self):
        result = cloud_account_dialog(
            self,
            self._language,
            get_api_config(),
            profile=self.profile,
            on_avatar=self._change_avatar,
        )
        if not result:
            return
        if result.get("token"):
            save_account(
                result.get("username", ""),
                result["token"],
                result.get("balance"),
                result.get("id"),
            )
        else:
            clear_account()
        self._account = get_account()
        action = result.get("action", "")
        if action in ("sign_out", "delete_account"):
            # Logging out is a full logout: go back to the sign-in screen the
            # app started on, instead of leaving the user in the main view with
            # no account behind it. A deleted account has nowhere else to go.
            self._show_welcome()
            return
        if action in ("sign_in", "register"):
            # Signing in is a choice to use the cloud tier; local stays one
            # menu click away in API settings.
            set_ai_mode(MODE_CLOUD)
            self._ai_mode = MODE_CLOUD
        if action in ("sign_in", "register", "rename") and self.profile:
            # The cloud name is the identity, so the local display follows it.
            self._sync_local_username()
            self._refresh_stats()
        if hasattr(self, "puzzle_page"):
            self.puzzle_page.refresh_account()
            self._restore_unfinished_puzzle()
        self._refresh_home()

    def _apply_theme(self):
        app = QApplication.instance()
        if app is not None:
            apply_theme(app, self._theme)
        self._rail.set_theme(self._theme)
        self.chat_page.set_theme(self._theme)
        self.board.set_theme(self._theme)
        self.board.set_frame_color(token_color(self._theme, "bw_board_frame"))
        self.variant_picker.set_theme(self._theme)
        if hasattr(self, "_eval_bar"):
            self._eval_bar.set_colors(*self.board.eval_colors())
        self.analysis_page.set_theme(self._theme)
        self.home_page.set_theme(self._theme)
        self.stats_page.set_theme(self._theme)
        self.play_page.set_theme(self._theme)
        self.puzzle_page.set_theme(self._theme)
        self.learn_page.set_theme(self._theme)
        self._apply_utility_icons()
        self._apply_window_backdrop()

    def _apply_window_backdrop(self):
        apply_system_backdrop(int(self.winId()), self._theme != LIGHT)

    def _apply_utility_icons(self):
        apply_action_icon(self._back_button, self._theme, "back", 16)

    def _apply_board_preferences(self):
        self.board.set_piece_set(self._piece_set)
        self.board.set_board_theme(self._board_theme)
        self.play_page.set_piece_set(self._piece_set)
        self.play_page.set_board_theme(self._board_theme)
        self.puzzle_page.set_piece_set(self._piece_set)
        self.puzzle_page.set_board_theme(self._board_theme)
        self.learn_page.set_piece_set(self._piece_set)
        self.learn_page.set_board_theme(self._board_theme)
        self.board.set_hint_enabled(self._hint_enabled)
        self.board.set_eval_depth(self._eval_depth)
        self._depth_stepper.sync()
        self._request_live_eval(self.board.current_fen())
        self._apply_sound()

    def _apply_sound(self):
        enabled = self._sound_set != SOUND_OFF
        for target in (
            self.board,
            self.play_page,
            self.puzzle_page,
            self.learn_page,
        ):
            target.set_sound_set(self._sound_set)
            target.set_sound_enabled(enabled)

    def _change_theme(self, theme):
        if theme == self._theme:
            return
        self._theme = theme
        if self.profile:
            self.profile = set_theme(self.profile, theme)
        self._apply_theme()

    def _change_piece_set(self, name):
        self._piece_set = name
        if self.profile:
            self.profile = set_piece_set(self.profile, name)
        for page in (self.board, self.play_page, self.puzzle_page, self.learn_page):
            page.set_piece_set(name)

    def _change_board_theme(self, name):
        self._board_theme = name
        if self.profile:
            self.profile = set_board_theme(self.profile, name)
        for page in (self.board, self.play_page, self.puzzle_page, self.learn_page):
            page.set_board_theme(name)

    def _change_sound_set(self, name):
        self._sound_set = name if name in SOUND_CHOICES else DEFAULT_SOUND_SET
        self._apply_sound()
        if self.profile:
            self.profile = set_sound_set(self.profile, self._sound_set)

    def _on_hint_toggled(self, enabled):
        self._hint_enabled = bool(enabled)
        retry = self._eval_failed
        self._eval_failed = False
        if self.profile:
            self.profile = set_hint_enabled(self.profile, self._hint_enabled)
        if retry:
            # The bar is evaluated whether or not hints are shown, so toggling
            # the switch must not refresh the score. Only an earlier failure
            # needs a fresh search to recover.
            self._request_live_eval(self.board.current_fen())

    def _on_eval_depth_changed(self, depth):
        self._eval_depth = int(depth)
        self._eval_failed = False
        if self.profile:
            self.profile = set_eval_depth(self.profile, self._eval_depth)
        self._request_live_eval(self.board.current_fen())

    def _on_position_changed(self, fen):
        if self._analysis_worker and self._analysis_worker.isRunning():
            # The full-game analysis runs its own engine; a second one per
            # navigated ply would only fight it for CPU.
            return
        self._request_live_eval(fen)

    def _ensure_eval_worker(self):
        if self._eval_worker is not None and self._eval_worker.isRunning():
            return self._eval_worker
        self._stop_eval_worker()
        worker = LiveAnalysisWorker(self._language, self)
        worker.evaluated.connect(self._on_live_eval)
        worker.failed.connect(self._on_live_eval_failed)
        self._eval_worker = worker
        worker.start()
        return worker

    def _request_live_eval(self, fen):
        if self._eval_failed:
            return
        worker = self._ensure_eval_worker()
        self._eval_token += 1
        # Latest wins: the worker abandons a search in flight for this one.
        worker.request(fen, self._eval_depth, self._eval_token, self.board.chess960)

    def _on_live_eval(self, result):
        if result.get("token") != self._eval_token:
            return
        self.board.apply_live_eval(result.get("lines") or [], result.get("depth"))

    def _on_live_eval_failed(self, error):
        # An unavailable engine must not break the rest of the app; stop
        # retrying every position until the feature is toggled again.
        self._eval_failed = True
        self._stop_eval_worker()

    def _stop_eval_worker(self):
        self._eval_token += 1
        worker = self._eval_worker
        self._eval_worker = None
        if worker is not None:
            worker.stop()
            worker.wait(2000)
            worker.deleteLater()

    def _save_byok(self, api_key, base_url, model):
        save_api_config(api_key, base_url, model, mode=MODE_LOCAL)
        self._ai_mode = MODE_LOCAL

    def _set_language(self, chosen):
        if not chosen or chosen == self._language:
            return
        self._language = chosen
        if self.profile:
            self.profile = set_language(self.profile, chosen)
        self._retranslate()

    def _delete_history_records(self, indices):
        if not self.profile or not indices:
            return
        if not confirm_dialog(
            self,
            self._language,
            "stat_delete_selected_title",
            "stat_delete_selected_text",
        ):
            return
        self.profile = delete_history_records(self.profile, indices)
        self._refresh_stats()

    def closeEvent(self, event):
        if not self._installing_update and not confirm_close_dialog(self, self._language):
            event.ignore()
            return
        self.play_page.suspend_active_game()
        self.puzzle_page.suspend_active_puzzle()
        self._update_timer.stop()
        if self._update_worker and self._update_worker.isRunning():
            self._update_worker.terminate()
            self._update_worker.wait(1000)
        if self._analysis_worker and self._analysis_worker.isRunning():
            self._analysis_worker.requestInterruption()
            self._analysis_worker.wait(3000)
        if self._chat_worker and self._chat_worker.isRunning():
            self._chat_worker.terminate()
            self._chat_worker.wait(1000)
        if self._image_worker and self._image_worker.isRunning():
            self._image_worker.terminate()
            self._image_worker.wait(1000)
        if self._account_worker and self._account_worker.isRunning():
            self._account_worker.terminate()
            self._account_worker.wait(500)
        self._stop_eval_worker()
        self.play_page.shutdown()
        self.puzzle_page.shutdown()
        super().closeEvent(event)
