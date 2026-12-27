import os
import unittest
from types import SimpleNamespace
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QWidget

    from checkpause import APP_VERSION
    from checkpause.gui import main_window as main_window_module
    from checkpause.gui.main_window import MODULES, MainWindow
    from checkpause.gui.pages.home_page import HomePage
    from checkpause.gui.widgets.module_rail import ModuleRail
    from checkpause.i18n import t

    _APP = QApplication.instance() or QApplication([])
except Exception:
    _APP = None


def _profile():
    return {"username": "Alice"}


def _empty_records():
    return {"totals": {"win": 0, "loss": 0, "draw": 0}, "games": []}


def _saved_game():
    return {
        "setup": {
            "level": 1500,
            "time_id": "3+2",
            "start_mode": "opening",
            "variant": "standard",
            "chess960_index": 0,
            "opening_index": 0,
            "endgame_index": -1,
        },
        "session": {
            "human_color": "black",
            "start_fen": None,
            "chess960": False,
            "moves": ["e2e4", "e7e5"],
            "opening_ply": 0,
            "time_control": {"base": 180, "increment": 2},
            "clock_remaining": {"white": 180, "black": 180},
            "clock_started": True,
            "paused": True,
        },
    }


def _record(result="win", reason="checkmate", **overrides):
    record = {
        "id": "r1",
        "date": "2026-12-26 14:30:00",
        "result": result,
        "reason": reason,
        "human_color": "white",
        "variant": "standard",
        "mode": "standard",
        "level": 1500,
        "move_count": 32,
        "time_control": {"base": 180, "increment": 2},
        "pgn": "1. e4 e5 2. Qh5 Nc6 3. Bc4 Nf6 4. Qxf7#",
    }
    record.update(overrides)
    return record


def _saved_puzzle():
    return {
        "puzzle": {"id": "p1", "fen": "8/8/8/8/8/8/8/K7 w - - 0 1", "moves": ["a1a2"]},
        "progress": 1,
        "online_rated": True,
        "practice_mode": False,
        "review_puzzles": [],
        "review_index": -1,
        "retry_mode": False,
        "train_origin": "hub",
        "client_attempt_id": "abc",
        "hinted": False,
        "elapsed_ms": 1200,
        "online_rating": 1500,
        "online_rd": 80,
        "account": "alice",
        "account_id": 7,
        "challenge": None,
    }


def _conversation(session_id="s1", question="为什么这里要走 Bg5？", at="2026-12-26 14:40:00"):
    return {
        "id": session_id,
        "created_at": at,
        "updated_at": at,
        "messages": [
            {"role": "user", "content": question, "at": at},
            {"role": "assistant", "content": "因为要钉住骑士。", "at": at},
        ],
    }


@unittest.skipUnless(_APP is not None, "Qt is not available")
class HomePageTests(unittest.TestCase):
    def _page(self):
        page = HomePage()
        self.addCleanup(page.deleteLater)
        return page

    def test_home_page_is_a_styled_surface(self):
        page = self._page()
        self.assertEqual(page.objectName(), "homePage")
        self.assertTrue(page.testAttribute(Qt.WidgetAttribute.WA_StyledBackground))

    def test_empty_states_are_compact_and_hide_actions(self):
        page = self._page()
        page.refresh(
            _profile(), {}, saved_game=None, game_records=_empty_records(), chat_history=[]
        )
        self.assertTrue(page._resume_card.isHidden())
        self.assertTrue(page._puzzle_resume_card.isHidden())
        self.assertFalse(page._records_empty.isHidden())
        self.assertTrue(page._records_summary.isHidden())
        self.assertTrue(page._ai_empty.isHidden() is False)
        self.assertTrue(page._ai_view_all.isHidden())
        for row in page._record_rows:
            self.assertTrue(row.isHidden())
        for row in page._chat_rows:
            self.assertTrue(row.isHidden())

    def test_saved_game_resume_card_shows_summary_and_emits(self):
        page = self._page()
        page.refresh(_profile(), {}, saved_game=_saved_game(), game_records=_empty_records())
        self.assertFalse(page._resume_card.isHidden())
        meta = page._resume_meta.text()
        self.assertIn(t("play_side_black", "zh-CN"), meta)
        self.assertIn(t("play_start_opening", "zh-CN"), meta)
        self.assertIn("ELO 1500", meta)
        self.assertIn("2 步", meta)

        seen = []
        page.game_continue_requested.connect(lambda: seen.append("continue"))
        page.game_discard_requested.connect(lambda: seen.append("discard"))
        page._resume_button.click()
        page._discard_button.click()
        self.assertEqual(seen, ["continue", "discard"])

    def test_saved_puzzle_resume_card_shows_summary_and_emits(self):
        page = self._page()
        page.refresh(_profile(), {}, saved_puzzle=_saved_puzzle())
        self.assertFalse(page._puzzle_resume_card.isHidden())
        meta = page._puzzle_resume_meta.text()
        self.assertIn("天梯模式", meta)
        self.assertIn("评分 1500", meta)
        self.assertIn("已走 1 步", meta)

        seen = []
        page.puzzle_continue_requested.connect(lambda: seen.append("continue"))
        page.puzzle_discard_requested.connect(lambda: seen.append("discard"))
        page._puzzle_continue_button.click()
        page._puzzle_discard_button.click()
        self.assertEqual(seen, ["continue", "discard"])

        challenge = dict(_saved_puzzle(), challenge={"mode": "storm", "remaining": 100})
        page.refresh(_profile(), {}, saved_puzzle=challenge)
        self.assertIn("竞速 3 分钟", page._puzzle_resume_meta.text())

        practice = dict(_saved_puzzle(), online_rated=False, online_rating=None)
        page.refresh(_profile(), {}, saved_puzzle=practice)
        self.assertIn("在线练习", page._puzzle_resume_meta.text())
        self.assertNotIn("评分", page._puzzle_resume_meta.text())

    def test_game_records_show_totals_details_and_replay(self):
        page = self._page()
        records = {
            "totals": {"win": 2, "loss": 1, "draw": 1},
            "games": [
                _record("win", "checkmate", id="r1", pgn="PGN_ONE"),
                _record(
                    "loss",
                    "resign",
                    id="r2",
                    date="2026-12-25 20:10:00",
                    human_color="black",
                    variant="chess960",
                    mode="standard",
                    level=1800,
                    move_count=20,
                    pgn="PGN_TWO",
                ),
                _record("draw", "agreement", id="r3", pgn="PGN_THREE"),
                _record("win", "timeout", id="r4", pgn=""),
                _record("loss", "resign", id="r5", pgn="PGN_FIVE"),
            ],
        }
        page.refresh(_profile(), {}, game_records=records)
        self.assertEqual(page._records_summary.text(), "2 胜 · 1 负 · 1 和")
        self.assertTrue(page._records_empty.isHidden())
        self.assertFalse(page._records_summary.isHidden())
        self.assertEqual(
            [label.text() for label in page._record_badges],
            ["胜", "负", "和", "胜"],
        )
        self.assertEqual(
            [label.text() for label in page._record_reasons],
            ["将杀", "认输", "求和", "超时"],
        )
        self.assertEqual(
            [label.text() for label in page._record_dates],
            ["12/26 14:30", "12/25 20:10", "12/26 14:30", "12/26 14:30"],
        )
        self.assertIn("执白", page._record_metas[0].text())
        self.assertIn("标准", page._record_metas[0].text())
        self.assertIn("Chess960", page._record_metas[1].text())
        self.assertIn("执黑", page._record_metas[1].text())
        self.assertIn("1800", page._record_metas[1].text())
        self.assertIn("20 步", page._record_metas[1].text())
        self.assertFalse(page._replay_buttons[0].isHidden())
        self.assertTrue(page._replay_buttons[3].isHidden())
        for index in (0, 1, 2):
            self.assertFalse(page._record_rows[index].isHidden())
        for rule in page._record_rules:
            self.assertFalse(rule.isHidden())

        seen = []
        page.game_replay_requested.connect(seen.append)
        page._replay_buttons[0].click()
        page._replay_buttons[1].click()
        self.assertEqual(seen, ["PGN_ONE", "PGN_TWO"])

    def test_ai_history_shows_recent_conversations_and_views(self):
        page = self._page()
        history = [
            _conversation("s1", "第一问", "2026-12-26 14:40:00"),
            _conversation("s2", "第二问", "2026-12-25 09:05:00"),
            _conversation("s3", "第三问", "2026-12-24 18:00:00"),
            _conversation("s4", "第四问", "2026-12-23 08:00:00"),
        ]
        page.refresh(_profile(), {}, chat_history=history)
        self.assertTrue(page._ai_empty.isHidden())
        self.assertFalse(page._ai_view_all.isHidden())
        for index in range(3):
            self.assertFalse(page._chat_rows[index].isHidden())
        self.assertEqual(
            [label.text() for label in page._chat_dates],
            ["12/26 14:40", "12/25 09:05", "12/24 18:00"],
        )
        self.assertEqual(page._chat_questions[0].text(), "第一问")
        self.assertEqual(page._chat_questions[1].text(), "第二问")

        seen = []
        page.chat_history_requested.connect(seen.append)
        page._chat_view_buttons[0].click()
        page._chat_view_buttons[1].click()
        page._ai_view_all.click()
        self.assertEqual(seen, ["s1", "s2", ""])

    def test_signed_in_account_shows_cloud_name_and_balance(self):
        page = self._page()
        page.refresh(
            _profile(),
            {"token": "secret", "username": "CloudAlice", "balance": 1234},
        )
        self.assertEqual(page._account_name.text(), "CloudAlice")
        self.assertEqual(page._account_meta.text(), "1234 CP积分")
        self.assertEqual(page._account_button.text(), "管理账号")

    def test_signed_out_account_uses_local_name(self):
        page = self._page()
        page.refresh(_profile(), {})
        self.assertEqual(page._account_name.text(), "Alice")
        self.assertEqual(page._account_meta.text(), "尚未登录")
        self.assertEqual(page._account_button.text(), "登录")
        self.assertFalse(page._account_meta.isHidden())

    def test_retranslate_switches_home_copy(self):
        page = self._page()
        records = {
            "totals": {"win": 2, "loss": 1, "draw": 1},
            "games": [_record()],
        }
        page.retranslate("en-US")
        page.refresh(
            _profile(),
            {"token": "secret", "username": "CloudAlice", "balance": 12},
            saved_game=_saved_game(),
            game_records=records,
            chat_history=[_conversation()],
            saved_puzzle=_saved_puzzle(),
        )
        self.assertEqual(page._records_title.text(), "Game record")
        self.assertEqual(page._puzzle_resume_title.text(), "Puzzle in progress")
        self.assertEqual(page._puzzle_continue_button.text(), "Continue puzzle")
        self.assertEqual(page._puzzle_discard_button.text(), "Discard puzzle")
        self.assertIn("Ladder mode", page._puzzle_resume_meta.text())
        self.assertIn("Rating 1500", page._puzzle_resume_meta.text())
        self.assertIn("1 moves", page._puzzle_resume_meta.text())
        self.assertEqual(page._records_summary.text(), "2W · 1L · 1D")
        self.assertEqual(page._record_badges[0].text(), "Win")
        self.assertEqual(page._record_reasons[0].text(), "Checkmate")
        self.assertEqual(page._replay_buttons[0].text(), "Review")
        self.assertEqual(page._resume_title.text(), "Game in progress")
        self.assertEqual(page._resume_button.text(), "Continue game")
        self.assertEqual(page._discard_button.text(), "Discard game")
        self.assertEqual(page._ai_title.text(), "AI explanations")
        self.assertEqual(page._ai_view_all.text(), "All history")
        self.assertEqual(page._chat_view_buttons[0].text(), "View")
        self.assertEqual(page._settings_button.text(), "Settings")
        self.assertEqual(page._update_button.text(), "Check for updates")
        self.assertEqual(page._version_label.text(), f"Version: {APP_VERSION}")
        self.assertEqual(page._account_meta.text(), "12 CP credits")
        self.assertEqual(page._account_button.text(), "Manage account")

    def test_home_buttons_emit_their_signals(self):
        page = self._page()
        page.refresh(_profile(), {}, saved_game=_saved_game())
        seen = []
        page.account_requested.connect(lambda: seen.append("account"))
        page.settings_requested.connect(lambda: seen.append("settings"))
        page.update_requested.connect(lambda: seen.append("update"))
        page._account_button.click()
        page._settings_button.click()
        page._update_button.click()
        self.assertEqual(seen, ["account", "settings", "update"])

    def test_english_home_controls_exist_and_scroll_area_accepts_min_width(self):
        page = self._page()
        page.retranslate("en-US")
        page.refresh(_profile(), {}, saved_game=_saved_game(), game_records=_empty_records())
        page.resize(744, 600)
        page.show()
        _APP.processEvents()
        self.assertLessEqual(page.minimumSizeHint().width(), page.width())
        self.assertEqual(page._update_button.text(), "Check for updates")
        self.assertEqual(page._settings_button.text(), "Settings")
        page.hide()

    def test_home_module_sits_above_play_on_the_rail(self):
        self.assertEqual(MODULES[0]["id"], "home")
        self.assertEqual(MODULES[0]["label_key"], "nav_home")
        self.assertEqual(MODULES[0]["icon"], "rail_home")
        self.assertEqual(MODULES[1]["id"], "play")

    def test_home_label_is_translated_in_both_locales(self):
        self.assertEqual(t("nav_home", "zh-CN"), "主页")
        self.assertEqual(t("nav_home", "en-US"), "Home")

    def test_rail_footer_was_moved_to_home(self):
        rail = ModuleRail()
        self.addCleanup(rail.deleteLater)
        self.assertIsNone(rail.findChild(QWidget, "railFooter"))
        self.assertFalse(hasattr(rail, "account_clicked"))
        self.assertFalse(hasattr(rail, "settings_clicked"))


@unittest.skipUnless(_APP is not None, "Qt is not available")
class HomeActionsTests(unittest.TestCase):
    def test_selecting_home_shows_and_refreshes_the_home_page(self):
        stack = mock.Mock()
        rail = mock.Mock()
        home = object()
        window = SimpleNamespace(
            _module="home",
            home_page=home,
            _main_stack=stack,
            _rail=rail,
            _refresh_home=mock.Mock(),
        )
        MainWindow._show_module(window)
        stack.setCurrentWidget.assert_called_once_with(home)
        rail.set_active.assert_called_once_with("home")
        window._refresh_home.assert_called_once_with()

    def test_home_continue_game_switches_to_play_and_resumes(self):
        play_page = SimpleNamespace(
            has_unfinished_game=mock.Mock(return_value=True),
            resume_game=mock.Mock(),
        )
        window = SimpleNamespace(
            _module="home",
            play_page=play_page,
            _restore_unfinished_game=mock.Mock(),
            _show_module=mock.Mock(),
            _refresh_home=mock.Mock(),
        )
        MainWindow._on_home_continue_game(window)
        self.assertEqual(window._module, "play")
        window._show_module.assert_called_once_with()
        play_page.resume_game.assert_called_once_with()

    def test_home_continue_without_game_only_refreshes(self):
        play_page = SimpleNamespace(
            has_unfinished_game=mock.Mock(return_value=False),
            resume_game=mock.Mock(),
        )
        window = SimpleNamespace(
            _module="home",
            play_page=play_page,
            _restore_unfinished_game=mock.Mock(return_value=False),
            _show_module=mock.Mock(),
            _refresh_home=mock.Mock(),
        )
        MainWindow._on_home_continue_game(window)
        self.assertEqual(window._module, "home")
        window._show_module.assert_not_called()
        window._refresh_home.assert_called_once_with()

    def test_home_discard_requires_confirmation(self):
        play_page = SimpleNamespace(
            has_unfinished_game=mock.Mock(return_value=True),
            discard_unfinished_game=mock.Mock(),
        )
        window = SimpleNamespace(
            _language="zh-CN",
            play_page=play_page,
            _refresh_home=mock.Mock(),
        )
        with mock.patch.object(main_window_module, "confirm_dialog", return_value=False) as confirm:
            MainWindow._on_home_discard_game(window)
        confirm.assert_called_once_with(window, "zh-CN", "play_leave_game", "play_leave_confirm")
        play_page.discard_unfinished_game.assert_not_called()

        with mock.patch.object(main_window_module, "confirm_dialog", return_value=True):
            MainWindow._on_home_discard_game(window)
        play_page.discard_unfinished_game.assert_called_once_with()
        window._refresh_home.assert_called_once_with()

    def test_play_leave_request_goes_home(self):
        window = SimpleNamespace(_module="play", _show_module=mock.Mock())
        MainWindow._on_play_leave_requested(window)
        self.assertEqual(window._module, "home")
        window._show_module.assert_called_once_with()

    def test_home_history_link_opens_chat_history_dialog(self):
        window = SimpleNamespace(
            _language="zh-CN",
            _refresh_home=mock.Mock(),
        )
        with mock.patch.object(
            main_window_module, "chat_history_dialog", return_value=True
        ) as dialog:
            MainWindow._open_chat_history(window, "s1")
        dialog.assert_called_once_with(window, "zh-CN", initial_id="s1")
        window._refresh_home.assert_called_once_with()

        window._refresh_home.reset_mock()
        with mock.patch.object(main_window_module, "chat_history_dialog", return_value=False):
            MainWindow._open_chat_history(window)
        window._refresh_home.assert_not_called()

    def test_home_update_request_runs_manual_check(self):
        window = SimpleNamespace(_check_for_update=mock.Mock())
        MainWindow._on_home_update_requested(window)
        window._check_for_update.assert_called_once_with(manual=True)

    def test_refresh_home_passes_local_data(self):
        home_page = mock.Mock()
        profile = _profile()
        account = {"token": "secret"}
        saved = _saved_game()
        records = _empty_records()
        history = [_conversation()]
        saved_puzzle = {"puzzle": {"id": "p1"}, "progress": 2}
        play_page = SimpleNamespace(unfinished_snapshot=mock.Mock(return_value=saved))
        puzzle_page = SimpleNamespace(
            pending_unfinished_puzzle_snapshot=mock.Mock(return_value=saved_puzzle)
        )
        window = SimpleNamespace(
            home_page=home_page,
            play_page=play_page,
            puzzle_page=puzzle_page,
            profile=profile,
            _account=account,
        )
        with (
            mock.patch.object(
                main_window_module, "load_game_records", return_value=records
            ) as load_records,
            mock.patch.object(
                main_window_module, "load_chat_history", return_value=history
            ) as load_history,
        ):
            MainWindow._refresh_home(window)
        load_records.assert_called_once_with()
        load_history.assert_called_once_with()
        home_page.refresh.assert_called_once_with(
            profile,
            account,
            saved_game=saved,
            game_records=records,
            chat_history=history,
            saved_puzzle=saved_puzzle,
        )
        puzzle_page.pending_unfinished_puzzle_snapshot.assert_called_once_with()

    def test_home_continue_puzzle_switches_to_puzzle(self):
        puzzle_page = SimpleNamespace(resume_unfinished_puzzle=mock.Mock(return_value=True))
        window = SimpleNamespace(
            _module="home",
            puzzle_page=puzzle_page,
            _show_module=mock.Mock(),
            _refresh_home=mock.Mock(),
        )
        MainWindow._on_home_continue_puzzle(window)
        self.assertEqual(window._module, "puzzle")
        window._show_module.assert_called_once_with()
        window._refresh_home.assert_not_called()

    def test_home_continue_puzzle_without_snapshot_refreshes(self):
        puzzle_page = SimpleNamespace(resume_unfinished_puzzle=mock.Mock(return_value=False))
        window = SimpleNamespace(
            _module="home",
            puzzle_page=puzzle_page,
            _show_module=mock.Mock(),
            _refresh_home=mock.Mock(),
        )
        MainWindow._on_home_continue_puzzle(window)
        self.assertEqual(window._module, "home")
        window._show_module.assert_not_called()
        window._refresh_home.assert_called_once_with()

    def test_home_discard_puzzle_requires_confirmation(self):
        puzzle_page = SimpleNamespace(
            pending_unfinished_puzzle_snapshot=mock.Mock(return_value=_saved_puzzle()),
            discard_unfinished_puzzle=mock.Mock(),
        )
        window = SimpleNamespace(
            _language="zh-CN",
            puzzle_page=puzzle_page,
            _refresh_home=mock.Mock(),
        )
        with mock.patch.object(main_window_module, "confirm_dialog", return_value=False) as confirm:
            MainWindow._on_home_discard_puzzle(window)
        confirm.assert_called_once_with(
            window,
            "zh-CN",
            "home_puzzle_discard_title",
            "home_puzzle_discard_confirm",
        )
        puzzle_page.discard_unfinished_puzzle.assert_not_called()

        with mock.patch.object(main_window_module, "confirm_dialog", return_value=True):
            MainWindow._on_home_discard_puzzle(window)
        puzzle_page.discard_unfinished_puzzle.assert_called_once_with()
        window._refresh_home.assert_called_once_with()

    def test_chat_reply_is_archived_with_question_and_answer_only(self):
        window = SimpleNamespace(
            _pending_chat_question="为什么这里要走 Bg5？",
            _chat_session_id=None,
            _ai_mode="cloud",
            _messages=[{"role": "system", "content": "prompt"}],
            _refresh_home=mock.Mock(),
        )
        with mock.patch.object(
            main_window_module, "append_chat_exchange", return_value="s1"
        ) as save:
            MainWindow._on_chat_done(window, "因为要钉住骑士。")
        save.assert_called_once_with(None, "为什么这里要走 Bg5？", "因为要钉住骑士。")
        self.assertEqual(window._chat_session_id, "s1")
        self.assertEqual(window._pending_chat_question, "")
        self.assertEqual(window._messages[-1]["content"], "因为要钉住骑士。")
        window._refresh_home.assert_called_once_with()

    def test_failed_chat_does_not_save_and_clears_pending_question(self):
        window = SimpleNamespace(
            _pending_chat_question="问题",
            chat_page=mock.Mock(),
        )
        MainWindow._on_chat_failed(window, "timeout")
        self.assertEqual(window._pending_chat_question, "")
        window.chat_page.show_error.assert_called_once_with("timeout")
        self.assertFalse(hasattr(window, "append_chat_exchange"))

    def test_invalidating_analysis_clears_chat_session_and_ui(self):
        window = SimpleNamespace(
            _clear_analysis_results=mock.Mock(),
            _current_analysis="old",
            _current_game=object(),
            _messages=[{"role": "user", "content": "old"}],
            _chat_session_id="old-session",
            _pending_chat_question="old-question",
            chat_page=mock.Mock(),
        )
        MainWindow._invalidate_analysis(window)
        self.assertEqual(window._messages, [])
        self.assertIsNone(window._chat_session_id)
        self.assertEqual(window._pending_chat_question, "")
        self.assertEqual(window._current_analysis, "")
        self.assertIsNone(window._current_game)
        window.chat_page.clear_history.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
