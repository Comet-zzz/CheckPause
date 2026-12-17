import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import chess
import chess.pgn

try:
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtWidgets import QApplication

    from checkpause.core.pgn import parse_single_game
    from checkpause.core.pieces import WHITE
    from checkpause.gui.widgets.board import BoardWidget
    from checkpause.gui.widgets.board.canvas import _coordinate_labels
    from checkpause.gui.widgets.move_list import (
        INDENT_ROLE,
        NODE_ROLE,
        MoveListWidget,
    )

    _APP = QApplication.instance() or QApplication([])
except Exception:
    _APP = None


PGN = "1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 Nf6 5. O-O Be7 *"

CUSTOM_FEN = "8/8/8/8/8/8/4P3/4K2k w - - 0 1"


@unittest.skipUnless(_APP is not None, "Qt is not available")
class BoardWidgetTests(unittest.TestCase):
    def make_board(self, pgn=PGN):
        board = BoardWidget()
        self.assertTrue(board.load_pgn(pgn)[0])
        return board

    def wheel(self, board, delta, pixel=False):
        pixel_delta = QPoint(0, delta) if pixel else QPoint(0, 0)
        angle_delta = QPoint(0, 0) if pixel else QPoint(0, delta)
        event = QWheelEvent(
            QPointF(10.0, 10.0),
            QPointF(10.0, 10.0),
            pixel_delta,
            angle_delta,
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
            Qt.ScrollPhase.NoScrollPhase,
            False,
        )
        board._canvas.wheelEvent(event)

    def test_load_pgn_rejects_a_collection(self):
        board = BoardWidget()

        ok, error = board.load_pgn(f"{PGN}\n\n{PGN}")

        self.assertFalse(ok)
        self.assertIn("多局", error)
        self.assertEqual(board._moves, [])

    def test_load_game_reuses_a_parsed_game(self):
        board = BoardWidget()
        game = parse_single_game(PGN)

        ok, error = board.load_game(game)

        self.assertTrue(ok)
        self.assertIsNone(error)
        self.assertEqual(len(board._moves), 10)

    def test_selecting_a_chess960_king_offers_two_square_castle_targets(self):
        board = BoardWidget()
        board.set_chess960(True)
        board.set_start_fen("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1")
        board.set_paused(False)
        board.set_interactive(True, WHITE)

        self.assertTrue(board.select_square(4))

        self.assertIn(6, board._targets)
        self.assertIn(2, board._targets)

    def test_coordinates_label_ranks_left_and_files_bottom(self):
        labels = _coordinate_labels(flipped=False)

        self.assertIn(("8", 0, 0, "rank"), labels)
        self.assertIn(("1", 7, 0, "rank"), labels)
        self.assertIn(("a", 7, 0, "file"), labels)
        self.assertIn(("h", 7, 7, "file"), labels)
        self.assertEqual(len(labels), 16)

    def test_coordinates_follow_a_flipped_board(self):
        labels = _coordinate_labels(flipped=True)

        self.assertIn(("1", 0, 0, "rank"), labels)
        self.assertIn(("8", 7, 0, "rank"), labels)
        self.assertIn(("h", 7, 0, "file"), labels)
        self.assertIn(("a", 7, 7, "file"), labels)

    def test_canvas_paints_the_coordinates(self):
        board = self.make_board()
        board._canvas.resize(400, 400)

        pixmap = board._canvas.grab()

        self.assertFalse(pixmap.isNull())

    def test_wheel_browses_back_and_forth(self):
        board = self.make_board()

        self.wheel(board, -120)
        self.assertEqual(board._index, 1)
        self.wheel(board, -120)
        self.assertEqual(board._index, 2)
        self.wheel(board, 120)
        self.assertEqual(board._index, 1)

    def test_wheel_advances_through_a_variation_tree(self):
        board = BoardWidget()
        board.set_variations_enabled(True)
        self.assertTrue(board.load_game(parse_single_game(PGN))[0])

        self.wheel(board, -120)
        self.assertEqual(board.current_line_uci(), ("e2e4",))
        self.wheel(board, -120)
        self.assertEqual(board.current_line_uci(), ("e2e4", "e7e5"))
        self.wheel(board, 120)
        self.assertEqual(board.current_line_uci(), ("e2e4",))

    def test_touchpad_pixel_delta_moves_one_ply(self):
        board = self.make_board()

        self.wheel(board, -8, pixel=True)

        self.assertEqual(board._index, 1)

    def test_wheel_browses_during_a_live_game(self):
        board = self.make_board()
        board.set_interactive(True, chess.WHITE)
        board.goto(len(board._moves))

        self.wheel(board, 120)
        self.assertEqual(board._index, len(board._moves) - 1)
        self.wheel(board, -120)
        self.assertEqual(board._index, len(board._moves))

    def test_wheel_works_on_an_interactive_free_line(self):
        board = self.make_board()
        board.set_interactive(True, None)

        self.wheel(board, -120)

        self.assertEqual(board._index, 1)

    def test_wheel_reviews_a_finished_game(self):
        board = self.make_board("1. f3 e5 2. g4 Qh4# *")
        board.set_interactive(True, chess.WHITE)
        board.goto(4)

        self.wheel(board, 120)

        self.assertEqual(board._index, 3)

    def test_wheel_is_ignored_while_editing(self):
        board = self.make_board()
        board.start_edit()

        self.wheel(board, -120)

        self.assertEqual(board._index, 0)

    def test_wheel_is_ignored_when_navigation_is_hidden(self):
        board = self.make_board()
        board.set_navigation_visible(False)

        self.wheel(board, -120)

        self.assertEqual(board._index, 0)

    def test_goto_animates_single_steps_in_both_directions(self):
        board = self.make_board()
        self.assertIsNone(board._animation)

        board.goto(1)
        animation = board._animation
        self.assertEqual((animation["from"], animation["to"]), (chess.E2, chess.E4))
        self.assertFalse(animation["fade_in"])

        board.goto(2)
        animation = board._animation
        self.assertEqual((animation["from"], animation["to"]), (chess.E7, chess.E5))

        board.goto(1)
        animation = board._animation
        self.assertEqual((animation["from"], animation["to"]), (chess.E5, chess.E7))
        self.assertTrue(animation["fade_in"])

    def test_multi_step_jumps_do_not_animate(self):
        board = self.make_board()
        board.goto(4)
        self.assertIsNone(board._animation)

    def test_castling_animation_carries_the_rook(self):
        board = self.make_board()
        board.goto(8)
        board.goto(9)
        animation = board._animation
        self.assertEqual((animation["from"], animation["to"]), (chess.E1, chess.G1))
        self.assertEqual(animation["rook"], (chess.H1, chess.F1))

        board.goto(8)
        animation = board._animation
        self.assertEqual(animation["rook"], (chess.F1, chess.H1))

    def test_chess960_king_drag_plays_the_castling(self):
        board = BoardWidget()
        board.set_chess960(True)
        board.set_start_fen("rk5r/8/8/8/8/8/8/RK5R w KQkq - 0 1")
        board.set_interactive(True, WHITE)

        self.assertTrue(board.play_move(chess.B1, chess.G1))
        self.assertEqual([move.uci() for move in board._moves], ["b1h1"])

    def test_edit_places_moves_and_removes_pieces(self):
        board = BoardWidget()
        board.start_edit()
        self.assertTrue(board.is_editing())

        board.edit_place(chess.E4)
        self.assertIsNone(board.piece_at(chess.E4))

        board._on_palette(chess.Piece(chess.KNIGHT, chess.WHITE))
        board.edit_place(chess.E4)
        self.assertEqual(board.piece_at(chess.E4), chess.Piece(chess.KNIGHT, chess.WHITE))
        board.edit_move_piece(chess.E4, chess.D5)
        self.assertIsNone(board.piece_at(chess.E4))
        self.assertEqual(board.piece_at(chess.D5).piece_type, chess.KNIGHT)
        board.edit_remove(chess.D5)
        self.assertIsNone(board.piece_at(chess.D5))

        board._on_palette("erase")
        board.edit_place(chess.E1)
        self.assertIsNone(board.piece_at(chess.E1))

    def test_apply_edit_keeps_the_position_and_clears_the_line(self):
        board = self.make_board()
        board.start_edit()
        board._on_palette(chess.Piece(chess.QUEEN, chess.BLACK))
        board.edit_place(chess.E4)
        applied = []
        board.position_applied.connect(applied.append)

        fen = board.apply_edit()

        self.assertFalse(board.is_editing())
        self.assertEqual(board._start_fen, fen)
        self.assertEqual(applied, [fen])
        self.assertEqual(board._moves, [])
        self.assertEqual(board.piece_at(chess.E4).piece_type, chess.QUEEN)
        self.assertEqual(board.piece_at(chess.E4).color, chess.BLACK)

    def test_apply_edit_normalises_the_standard_position(self):
        board = BoardWidget()
        board.start_edit()
        board.apply_edit()
        self.assertIsNone(board._start_fen)

    def test_cancel_edit_restores_start_position_and_line(self):
        board = self.make_board()
        self.assertIsNone(board._start_fen)
        moves = list(board._moves)
        board.goto(3)

        board.start_edit()
        board.edit_remove(chess.E1)
        board.cancel_edit()

        self.assertFalse(board.is_editing())
        self.assertEqual(board._moves, moves)
        self.assertEqual(board._index, 3)
        self.assertEqual(board.piece_at(chess.E1), chess.Piece(chess.KING, chess.WHITE))

    def test_edit_controls_make_legal_en_passant_squares_available(self):
        board = BoardWidget()
        board.set_start_fen("rnbqkbnr/ppp1pppp/8/3pP3/8/8/PPPP1PPP/RNBQKBNR w KQkq d6 0 3")
        board.start_edit()
        self.assertEqual(board._ep_combo.count(), 2)
        self.assertEqual(board._ep_combo.itemData(1), chess.D6)

        board._edit_turn.setCurrentIndex(1)
        self.assertEqual(board._board.turn, chess.BLACK)
        self.assertEqual(board._ep_combo.count(), 1)

        board._edit_turn.setCurrentIndex(0)
        board._castling_boxes[0][0].setChecked(False)
        self.assertFalse(board._board.castling_rights & chess.BB_H1)
        self.assertTrue(board._board.castling_rights & chess.BB_A1)

    def test_play_move_appends_then_advances_without_replacement(self):
        board = BoardWidget()
        board.set_interactive(True, None)
        replaced = []
        board.line_changed.connect(replaced.append)

        self.assertTrue(board.play_move(chess.E2, chess.E4))
        self.assertEqual(board._moves, [chess.Move.from_uci("e2e4")])
        self.assertFalse(board.play_move(chess.E2, chess.E4))
        self.assertEqual(replaced, [False])

    def test_play_move_branches_and_reports_the_replacement(self):
        board = BoardWidget()
        board.set_interactive(True, None)
        board.play_move(chess.E2, chess.E4)
        board.play_move(chess.E7, chess.E5)
        board.goto(1)
        replaced = []
        board.line_changed.connect(replaced.append)

        self.assertTrue(board.play_move(chess.C7, chess.C5))

        self.assertEqual(replaced, [True])
        self.assertEqual(board._moves, [chess.Move.from_uci("e2e4"), chess.Move.from_uci("c7c5")])
        self.assertEqual(board._index, 2)

    def test_variations_keep_the_original_line(self):
        board = BoardWidget()
        board.set_variations_enabled(True)
        board.set_interactive(True, None)
        board.play_move(chess.E2, chess.E4)
        board.play_move(chess.E7, chess.E5)
        board.goto(1)

        board.play_move(chess.C7, chess.C5)

        root = board.variation_root()
        after_e4 = root.variations[0]
        self.assertEqual([child.move.uci() for child in after_e4.variations], ["e7e5", "c7c5"])
        self.assertEqual(board.current_line_uci(), ("e2e4", "c7c5"))

        board.goto_node(after_e4.variations[0])

        self.assertEqual(board.current_line_uci(), ("e2e4", "e7e5"))

    def test_variations_load_imported_branches(self):
        game = parse_single_game("1. e4 e5 (1... c5) 2. Nf3 *")
        board = BoardWidget()
        board.set_variations_enabled(True)

        self.assertTrue(board.load_game(game)[0])

        root = board.variation_root()
        self.assertEqual(root.variations[0].san(), "e4")
        self.assertEqual([child.san() for child in root.variations[0].variations], ["e5", "c5"])
        self.assertEqual(board.current_line_uci(), ())

    def test_variation_undo_deletes_the_current_leaf(self):
        board = BoardWidget()
        board.set_variations_enabled(True)
        board.set_interactive(True, None)
        board.play_move(chess.E2, chess.E4)
        board.play_move(chess.E7, chess.E5)
        board.goto(1)
        board.play_move(chess.C7, chess.C5)

        board.undo()

        self.assertEqual(board.current_line_uci(), ("e2e4",))
        self.assertEqual(
            [child.move.uci() for child in board.variation_root().variations[0].variations],
            ["e7e5"],
        )

    def test_contains_line_reflects_undo_deletions(self):
        board = BoardWidget()
        board.set_variations_enabled(True)
        board.set_interactive(True, None)
        board.play_move(chess.E2, chess.E4)
        board.play_move(chess.E7, chess.E5)
        self.assertTrue(board.contains_line(("e2e4", "e7e5")))

        board.undo()

        self.assertFalse(board.contains_line(("e2e4", "e7e5")))
        self.assertTrue(board.contains_line(("e2e4",)))

    def test_variation_undo_deletes_the_line_tip_from_the_middle(self):
        board = BoardWidget()
        board.set_variations_enabled(True)
        board.set_interactive(True, None)
        board.play_move(chess.E2, chess.E4)
        board.play_move(chess.E7, chess.E5)
        board.play_move(chess.G1, chess.F3)
        board.goto(1)

        board.undo()

        self.assertEqual(board.current_line_uci(), ("e2e4",))
        after_e4 = board.variation_root().variations[0]
        self.assertEqual([child.move.uci() for child in after_e4.variations], ["e7e5"])
        self.assertEqual(after_e4.variations[0].variations, [])

    def test_variation_undo_deletes_the_branch_tip_not_the_mainline(self):
        board = BoardWidget()
        board.set_variations_enabled(True)
        board.set_interactive(True, None)
        board.play_move(chess.E2, chess.E4)
        board.play_move(chess.E7, chess.E5)
        board.goto(1)
        board.play_move(chess.C7, chess.C5)
        board.play_move(chess.G1, chess.F3)
        board.goto(2)

        board.undo()

        self.assertEqual(board.current_line_uci(), ("e2e4", "c7c5"))
        after_e4 = board.variation_root().variations[0]
        self.assertEqual([child.move.uci() for child in after_e4.variations], ["e7e5", "c7c5"])
        self.assertEqual(after_e4.variations[1].variations, [])

    def test_undo_takes_back_the_last_move(self):
        board = self.make_board()
        board.set_interactive(True, None)
        total = len(board._moves)
        board.goto(total)
        replaced = []
        indices = []
        board.line_changed.connect(replaced.append)
        board.index_changed.connect(indices.append)

        board.undo()

        self.assertEqual(len(board._moves), total - 1)
        self.assertEqual(board._index, total - 1)
        self.assertEqual(replaced, [True])
        self.assertEqual(indices, [total - 1])
        expected = chess.Board()
        for move in board._moves:
            expected.push(move)
        self.assertEqual(board.current_fen(), expected.fen())

    def test_undo_from_mid_line_takes_back_the_last_move_only(self):
        board = self.make_board()
        board.set_interactive(True, None)
        board.goto(2)
        total = len(board._moves)

        board.undo()

        self.assertEqual(len(board._moves), total - 1)
        self.assertEqual(board._index, 2)

    def test_undo_is_enabled_whenever_the_line_has_moves(self):
        board = self.make_board()
        board.set_interactive(True, None)
        board.goto(0)
        total = len(board._moves)
        indices = []
        board.index_changed.connect(indices.append)

        self.assertTrue(board._btn_undo.isEnabled())
        board.undo()

        self.assertEqual(len(board._moves), total - 1)
        self.assertEqual(board._index, 0)
        self.assertEqual(indices, [0])

        board.clear()
        self.assertFalse(board._btn_undo.isEnabled())

    def test_undo_button_is_hidden_until_a_page_shows_it(self):
        board = BoardWidget()
        self.assertTrue(board._btn_undo.isHidden())
        board.set_undo_visible(True)
        self.assertFalse(board._btn_undo.isHidden())

    def test_position_changed_reports_new_positions(self):
        board = self.make_board()
        seen = []
        board.position_changed.connect(seen.append)
        board.goto(1)
        self.assertEqual(seen, [board._board.fen()])
        board.goto(1)
        self.assertEqual(len(seen), 1)

    def test_live_eval_stores_ranked_lines_and_shows_the_best(self):
        board = self.make_board()
        board.apply_live_eval(
            [
                {"uci": "e2e4", "margin": 420, "mate": None},
                {"uci": "d2d4", "margin": 180, "mate": None},
            ],
            depth=18,
        )
        self.assertEqual(board._live_eval["lines"][0]["uci"], "e2e4")
        self.assertEqual(board._live_eval["lines"][0]["margin"], 420)
        self.assertEqual(board._live_eval["depth"], 18)
        self.assertEqual(board._eval_value_label.text(), "+4.20")
        board.clear_live_eval()
        self.assertIsNone(board._live_eval)
        self.assertEqual(board._eval_value_label.text(), "")

    def test_eval_controls_track_the_state(self):
        board = BoardWidget()
        self.assertTrue(board._eval_controls.isHidden())
        board.set_eval_available(True)
        self.assertFalse(board._eval_controls.isHidden())

        board.set_hint_enabled(True)
        self.assertTrue(board._eval_check.isChecked())
        board.set_eval_depth(18)
        self.assertEqual(board._eval_depth_combo.currentData(), 18)

    def test_eval_controls_are_hidden_while_editing(self):
        board = BoardWidget()
        board.set_eval_available(True)
        self.assertFalse(board._eval_controls.isHidden())

        board.start_edit()
        self.assertTrue(board._eval_controls.isHidden())

        board.cancel_edit()
        self.assertFalse(board._eval_controls.isHidden())

    def test_eval_control_emits_changes(self):
        board = BoardWidget()
        board.set_eval_available(True)
        toggles = []
        depths = []
        board.hint_toggled.connect(toggles.append)
        board.eval_depth_changed.connect(depths.append)

        board._eval_check.setChecked(True)
        self.assertEqual(toggles, [True])

        index = board._eval_depth_combo.findData(20)
        board._eval_depth_combo.setCurrentIndex(index)
        self.assertEqual(depths, [20])

    def test_line_game_reuses_the_current_line(self):
        board = self.make_board()

        self.assertEqual(str(board.line_game()), board.line_pgn())

    def test_line_pgn_round_trips_a_custom_start_position(self):
        board = BoardWidget()
        board.set_start_fen(CUSTOM_FEN)
        board.set_interactive(True, None)
        self.assertTrue(board.play_move(chess.E2, chess.E4))
        self.assertTrue(board.play_move(chess.H1, chess.H2))

        line = board.line_pgn()

        self.assertIn(f'[FEN "{CUSTOM_FEN}"]', line)
        self.assertIn('[SetUp "1"]', line)

        reloaded = BoardWidget()
        self.assertTrue(reloaded.load_pgn(line)[0])
        self.assertEqual(reloaded._start_fen, CUSTOM_FEN)
        self.assertEqual(reloaded._moves, board._moves)


@unittest.skipUnless(_APP is not None, "Qt is not available")
class MoveListWidgetTests(unittest.TestCase):
    def test_white_to_move_list_is_unchanged(self):
        widget = MoveListWidget()
        self.assertTrue(widget.set_moves("1. e4 e5 *"))

        self.assertEqual(widget._table.item(0, 0).text(), "1.")
        self.assertEqual(widget._table.item(0, 1).text(), "e4")
        self.assertEqual(widget._table.item(0, 2).text(), "e5")
        self.assertIs(widget._table.item(0, 2), widget._item_for_ply(2))

    def test_black_to_move_start_shifts_the_columns(self):
        widget = MoveListWidget()
        pgn = '[SetUp "1"]\n[FEN "4k3/8/8/8/8/8/8/4K3 b - - 0 7"]\n\n' "7... Kd7 8. Kd2 *"
        self.assertTrue(widget.set_moves(pgn))

        self.assertEqual(widget._table.item(0, 0).text(), "7.")
        self.assertIsNone(widget._table.item(0, 1))
        self.assertEqual(widget._table.item(0, 2).text(), "Kd7")
        self.assertEqual(widget._table.item(1, 0).text(), "8.")
        self.assertEqual(widget._table.item(1, 1).text(), "Kd2")
        self.assertIs(widget._table.item(0, 2), widget._item_for_ply(1))
        self.assertIs(widget._table.item(1, 1), widget._item_for_ply(2))

    def test_a_collection_is_rejected(self):
        widget = MoveListWidget()

        self.assertFalse(widget.set_moves("1. e4 *\n\n1. d4 *"))
        self.assertEqual(widget._ply_count, 0)

    def test_set_game_reuses_a_parsed_game(self):
        widget = MoveListWidget()
        game = parse_single_game("1. e4 e5 *")

        self.assertTrue(widget.set_game(game))
        self.assertEqual(widget._ply_count, 2)

    def test_tree_renders_variations_indented(self):
        widget = MoveListWidget()
        game = parse_single_game("1. e4 e5 (1... c5) 2. Nf3 *")

        self.assertTrue(widget.set_tree(game, game))
        self.assertEqual(widget._table.item(0, 0).text(), "1.")
        self.assertEqual(widget._table.item(0, 1).text(), "e4")
        self.assertEqual(widget._table.item(0, 2).text(), "e5")
        self.assertEqual(widget._table.item(1, 1).text(), "(1... c5)")
        self.assertEqual(widget._table.item(1, 1).data(INDENT_ROLE), 1)
        self.assertEqual(widget._table.item(2, 1).text(), "Nf3")

    def test_tree_click_emits_the_selected_node(self):
        widget = MoveListWidget()
        game = parse_single_game("1. e4 e5 (1... c5) *")
        widget.set_tree(game, game)
        seen = []
        widget.node_selected.connect(seen.append)

        widget._on_click(1, 1)

        self.assertEqual(seen, [game.variations[0].variations[1]])

    def test_tree_highlights_the_current_node_not_its_ply(self):
        widget = MoveListWidget()
        game = parse_single_game("1. e4 e5 (1... c5) *")
        variation = game.variations[0].variations[1]

        widget.set_tree(game, variation)

        self.assertTrue(widget.is_current_cell(1, 1))
        self.assertFalse(widget.is_current_cell(0, 2))
        self.assertEqual(widget._table.item(1, 1).data(NODE_ROLE), variation)

    def test_review_labels_do_not_set_tooltips(self):
        widget = MoveListWidget()
        self.assertTrue(widget.set_moves("1. e4 e5 *"))

        widget.set_labels(["Excellent", "Best"])

        self.assertEqual(widget._table.item(0, 1).toolTip(), "")
        self.assertEqual(widget._table.item(0, 2).toolTip(), "")


if __name__ == "__main__":
    unittest.main()
