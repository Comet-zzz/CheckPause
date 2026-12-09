import os
import unittest
from types import SimpleNamespace
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication, QTabWidget

    from checkpause.gui.main_window import MainWindow
    from checkpause.gui.pages.analysis_page import AnalysisPage
    from checkpause.gui.widgets.board import BoardWidget

    _APP = QApplication.instance() or QApplication([])
except Exception:
    _APP = None

GAME_ONE = '[Event "One"]\n[White "Alice"]\n[Black "Bob"]\n\n1. e4 e5 2. Nf3 *'
GAME_TWO = '[Event "Two"]\n[White "Carol"]\n[Black "Dave"]\n\n1. d4 d5 *'


@unittest.skipUnless(_APP is not None, "Qt is not available")
class PgnImportTests(unittest.TestCase):
    def setUp(self):
        window = SimpleNamespace(
            _language="zh-CN",
            _results=[],
            _current_pgn="",
            _current_game=None,
            _current_analysis="",
            _analysis_mainline_uci=(),
            _tree_review_visible=True,
            _messages=[],
            _user_side="",
            _current_chess960_index=None,
            _sync_variant_bar=lambda variant, index=None: None,
            profile=None,
            analysis_page=AnalysisPage(),
            board=BoardWidget(),
            tabs=QTabWidget(),
            chat_page=mock.Mock(),
        )
        window.tabs.addTab(window.analysis_page, "")
        window._clear_analysis_results = MainWindow._clear_analysis_results.__get__(window)
        window._invalidate_analysis = MainWindow._invalidate_analysis.__get__(window)
        window._show_board_tree = MainWindow._show_board_tree.__get__(window)
        window._apply_loaded_game = MainWindow._apply_loaded_game.__get__(window)
        self.window = window
        self.load = MainWindow._load_pgn_text.__get__(window)

    def test_a_single_game_loads_without_a_choice(self):
        with mock.patch("checkpause.gui.main_window.choose_pgn_game_dialog") as choose:
            loaded = self.load(GAME_ONE)

        self.assertTrue(loaded)
        choose.assert_not_called()
        self.assertIn("1. e4 e5", self.window._current_pgn)
        self.assertIsNotNone(self.window._current_game)
        self.assertEqual(self.window._current_analysis, "")
        self.assertEqual(self.window._messages, [])
        self.window.chat_page.clear_history.assert_called_once()

    def test_a_multi_game_document_loads_the_chosen_game(self):
        text = f"{GAME_ONE}\n\n{GAME_TWO}\n"
        with mock.patch("checkpause.gui.main_window.choose_pgn_game_dialog", return_value=1):
            loaded = self.load(text)

        self.assertTrue(loaded)
        self.assertIn("1. d4 d5", self.window._current_pgn)
        self.assertNotIn("Alice", self.window._current_pgn)
        self.assertEqual(len(self.window.board._moves), 2)

    def test_cancelling_the_choice_keeps_the_current_game(self):
        with mock.patch("checkpause.gui.main_window.choose_pgn_game_dialog", return_value=None):
            loaded = self.load(f"{GAME_ONE}\n\n{GAME_TWO}\n")

        self.assertFalse(loaded)

    def test_a_chess960_game_loads_its_setup_number(self):
        from checkpause.core.chess_board import Board, chess960_start_fen
        from checkpause.core.pgn import game_from_moves

        fen = chess960_start_fen(142)
        move = next(iter(Board(fen, chess960=True).legal_moves))
        text = str(game_from_moves(fen, [move], chess960=True))
        seen = []
        self.window._sync_variant_bar = lambda variant, index=None: seen.append((variant, index))

        loaded = self.load(text)

        self.assertTrue(loaded)
        self.assertEqual(seen, [("chess960", 142)])
        self.assertEqual(self.window._current_chess960_index, 142)

    def test_invalidating_analysis_clears_the_old_context(self):
        self.window._current_game = object()
        self.window._current_analysis = "old"
        self.window._messages = [{"role": "user", "content": "old"}]
        self.window.board.set_results([{"move": "e2e4"}])

        self.window._invalidate_analysis()

        self.assertIsNone(self.window._current_game)
        self.assertEqual(self.window._current_analysis, "")
        self.assertEqual(self.window._messages, [])
        self.assertEqual(self.window.board._best_moves, {})
        self.window.chat_page.clear_history.assert_called_once()

    def test_invalid_text_reports_an_error(self):
        loaded = self.load("garbage")

        self.assertFalse(loaded)
        self.assertFalse(self.window.analysis_page._status_label.isHidden())


if __name__ == "__main__":
    unittest.main()
