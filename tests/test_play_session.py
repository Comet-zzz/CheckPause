import unittest

import chess

from checkpause.core.play_session import PlaySession


def uci(name):
    return chess.Move.from_uci(name)


class PlaySessionTests(unittest.TestCase):
    def test_new_game_defaults(self):
        session = PlaySession()
        self.assertEqual(session.human_color, chess.WHITE)
        self.assertEqual(session.moves, [])
        self.assertEqual(session.start_fen, None)
        self.assertFalse(session.game_over)
        self.assertIsNone(session.result_kind)
        self.assertIsNone(session.clock_remaining)

    def test_new_game_from_opening(self):
        session = PlaySession()
        session.new_game(opening_moves=[uci("e2e4"), uci("e7e5")])
        self.assertEqual(len(session.moves), 2)
        self.assertEqual(session.opening_ply, 2)
        self.assertEqual(
            session.board.fen().split()[0],
            "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR",
        )

    def test_new_game_from_fen(self):
        fen = "4k3/8/8/8/8/8/8/3QK3 w - - 0 1"
        session = PlaySession()
        session.new_game(start_fen=fen)
        self.assertEqual(session.start_fen, fen)
        self.assertEqual(session.board.fen(), fen)
        self.assertFalse(session.chess960)

    def test_new_game_from_chess960_position(self):
        fen = chess.Board.from_chess960_pos(123).fen()
        session = PlaySession()
        session.new_game(start_fen=fen, chess960=True)
        self.assertTrue(session.chess960)
        self.assertTrue(session.board.chess960)
        self.assertEqual(session.board.fen(), fen)

    def test_chess960_standard_layout_keeps_the_variant_flag(self):
        fen = chess.Board.from_chess960_pos(518).fen()
        self.assertEqual(fen, chess.STARTING_FEN)
        session = PlaySession()
        session.new_game(start_fen=fen, chess960=True)
        self.assertTrue(session.board.chess960)

    def test_push_and_undo_human_white(self):
        session = PlaySession(human_color=chess.WHITE)
        session.push(uci("e2e4"))
        session.push(uci("e7e5"))
        self.assertTrue(session.can_undo())
        self.assertTrue(session.undo())
        self.assertEqual(session.moves, [])
        self.assertFalse(session.can_undo())

    def test_undo_stops_at_opening(self):
        session = PlaySession()
        session.new_game(opening_moves=[uci("e2e4"), uci("e7e5")])
        session.push(uci("g1f3"))
        self.assertTrue(session.undo())
        self.assertEqual(len(session.moves), session.opening_ply)
        self.assertFalse(session.undo())

    def test_finish_if_over(self):
        session = PlaySession(human_color=chess.WHITE)
        session.new_game()
        self.assertFalse(session.finish_if_over())

        session.new_game(start_fen="7k/6Q1/6K1/8/8/8/8/8 b - - 0 1")
        self.assertTrue(session.finish_if_over())
        self.assertTrue(session.game_over)
        self.assertEqual(session.result_kind, "win")

    def test_resign_and_timeout(self):
        session = PlaySession(human_color=chess.WHITE)
        session.resign()
        self.assertTrue(session.game_over)
        self.assertEqual(session.result_kind, "resign")

        session = PlaySession(human_color=chess.WHITE)
        session.timeout(chess.WHITE)
        self.assertEqual(session.result_kind, "timeout_lose")
        session = PlaySession(human_color=chess.WHITE)
        session.timeout(chess.BLACK)
        self.assertEqual(session.result_kind, "timeout_win")

    def test_clock_lifecycle(self):
        session = PlaySession()
        session.new_game(time_control={"base": 5.0, "increment": 3.0}, now=0.0)
        self.assertEqual(session.clock_remaining, {chess.WHITE: 5.0, chess.BLACK: 5.0})
        self.assertFalse(session.clock_should_run())
        session.push(uci("e2e4"))
        self.assertTrue(session.clock_should_run())
        session.start_clock(10.0)
        self.assertIsNone(session.tick(11.0))
        self.assertAlmostEqual(session.clock_remaining[chess.BLACK], 4.0)
        self.assertEqual(session.board.turn, chess.BLACK)

    def test_clock_flag_and_increment(self):
        session = PlaySession()
        session.new_game(time_control={"base": 1.0, "increment": 2.0}, now=0.0)
        session.push(uci("e2e4"))
        session.start_clock(0.0)
        self.assertEqual(session.tick(2.0), chess.BLACK)
        self.assertEqual(session.clock_remaining[chess.BLACK], 0.0)

        session = PlaySession()
        session.new_game(time_control={"base": 5.0, "increment": 2.0}, now=0.0)
        session.push(uci("e2e4"))
        self.assertEqual(session.clock_remaining[chess.WHITE], 7.0)

    def test_pause_blocks_clock(self):
        session = PlaySession()
        session.new_game(time_control={"base": 5.0}, now=0.0)
        session.push(uci("e2e4"))
        self.assertTrue(session.clock_should_run())
        self.assertTrue(session.toggle_pause())
        self.assertFalse(session.clock_should_run())
        self.assertFalse(session.toggle_pause())
        self.assertTrue(session.clock_should_run())

    def test_clock_disabled(self):
        session = PlaySession()
        session.new_game(time_control={"base": None, "increment": 0}, now=0.0)
        session.push(uci("e2e4"))
        self.assertFalse(session.clock_enabled)
        self.assertFalse(session.clock_should_run())
        self.assertIsNone(session.tick(1.0))

    def test_timed_clock_starts_only_when_asked_before_a_move(self):
        session = PlaySession()
        session.new_game(time_control={"base": 5.0, "increment": 0}, now=0.0)
        self.assertFalse(session.clock_should_run())
        session.start_clock_early()
        self.assertTrue(session.clock_should_run())
        session.new_game(time_control={"base": 5.0, "increment": 0}, now=0.0)
        self.assertFalse(session.clock_should_run())

    def test_draw_ends_the_game_as_draw(self):
        session = PlaySession()
        session.new_game()
        session.draw()
        self.assertTrue(session.game_over)
        self.assertEqual(session.result_kind, "draw")

        session.new_game()
        self.assertFalse(session.game_over)
        self.assertIsNone(session.result_kind)

    def test_format_clock(self):
        self.assertEqual(PlaySession.format_clock(5.25), "5.2")
        self.assertEqual(PlaySession.format_clock(65), "1:05")
        self.assertEqual(PlaySession.format_clock(-1), "0.0")

    def test_export_restore_round_trip_preserves_board_clock_and_setup(self):
        session = PlaySession(human_color=chess.BLACK)
        session.new_game(time_control={"base": 300.0, "increment": 5.0}, now=0.0)
        session.push(uci("e2e4"))
        session.push(uci("e7e5"))
        session.opening_ply = 0
        session.start_clock(10.0)
        self.assertIsNone(session.tick(12.0))
        snapshot = session.export_state()
        self.assertTrue(snapshot["paused"])
        self.assertEqual(snapshot["moves"], ["e2e4", "e7e5"])
        self.assertEqual(snapshot["human_color"], "black")

        restored = PlaySession()
        self.assertTrue(restored.restore_state(snapshot))
        self.assertTrue(restored.paused)
        self.assertEqual(restored.human_color, chess.BLACK)
        self.assertEqual(restored.board.fen(), session.board.fen())
        self.assertEqual([move.uci() for move in restored.moves], ["e2e4", "e7e5"])
        self.assertEqual(restored.time_control, {"base": 300.0, "increment": 5.0})
        self.assertEqual(restored.clock_remaining, session.clock_remaining)
        self.assertEqual(restored.clock_started, session.clock_started)
        self.assertFalse(restored.clock_should_run())
        restored.paused = False
        self.assertTrue(restored.clock_should_run())

    def test_export_restore_preserves_early_started_clock_with_no_moves(self):
        session = PlaySession()
        session.new_game(time_control={"base": 30.0, "increment": 0.0}, now=0.0)
        session.start_clock_early()
        self.assertTrue(session.clock_started)
        restored = PlaySession()
        self.assertTrue(restored.restore_state(session.export_state()))
        self.assertTrue(restored.clock_started)
        self.assertEqual(restored.moves, [])

    def test_export_refuses_a_finished_game(self):
        session = PlaySession()
        session.new_game()
        session.resign()
        self.assertIsNone(session.export_state())

    def test_restore_rejects_bad_or_illegal_snapshots(self):
        self.assertFalse(PlaySession().restore_state(None))
        self.assertFalse(PlaySession().restore_state({}))
        session = PlaySession()
        session.new_game(time_control={"base": 5.0, "increment": 0}, now=0.0)
        session.push(uci("e2e4"))
        snapshot = session.export_state()

        bad_move = dict(snapshot, moves=["e2e5"])
        self.assertFalse(PlaySession().restore_state(bad_move))
        bad_clock = dict(
            snapshot,
            clock_remaining={"white": -1.0, "black": 5.0},
        )
        self.assertFalse(PlaySession().restore_state(bad_clock))
        bad_opening = dict(snapshot, opening_ply=2)
        self.assertFalse(PlaySession().restore_state(bad_opening))
        missing_time_control = dict(snapshot)
        missing_time_control.pop("time_control")
        self.assertFalse(PlaySession().restore_state(missing_time_control))

    def test_restore_supports_endgame_fen_and_chess960(self):
        endgame = PlaySession()
        endgame.new_game(
            start_fen="4k3/8/8/8/8/8/8/3QK3 w - - 0 1",
            time_control={"base": None, "increment": 0},
            now=0.0,
        )
        endgame.push(uci("d1d8"))
        snapshot = endgame.export_state()
        restored = PlaySession()
        self.assertTrue(restored.restore_state(snapshot))
        self.assertEqual(restored.start_fen, endgame.start_fen)
        self.assertEqual(restored.board.fen(), endgame.board.fen())
        self.assertIsNone(restored.clock_remaining)

        fen = chess.Board.from_chess960_pos(518).fen()
        variant = PlaySession()
        variant.new_game(
            start_fen=fen, chess960=True, time_control={"base": None, "increment": 0}, now=0.0
        )
        state = variant.export_state()
        self.assertTrue(state["chess960"])
        variant_restored = PlaySession()
        self.assertTrue(variant_restored.restore_state(state))
        self.assertTrue(variant_restored.chess960)
        self.assertTrue(variant_restored.board.chess960)
        self.assertEqual(variant_restored.board.fen(), fen)

    def test_restore_rejects_position_that_is_already_over(self):
        session = PlaySession()
        session.new_game(
            start_fen="7k/6Q1/6K1/8/8/8/8/8 b - - 0 1",
            time_control={"base": None, "increment": 0},
            now=0.0,
        )
        snapshot = session.export_state()
        snapshot["start_fen"] = "7k/6Q1/6K1/8/8/8/8/8 b - - 0 1"
        snapshot["moves"] = []
        self.assertFalse(PlaySession().restore_state(snapshot))


if __name__ == "__main__":
    unittest.main()
