import random
import unittest

import chess

from checkpause.core.chess_board import Board as RulesBoard
from checkpause.core.chess_board import Outcome, chess960_index_for_fen, chess960_start_fen

FENS = [
    chess.STARTING_FEN,
    "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
    "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
    "rnbqkbnr/ppp1p1pp/8/3pPp2/8/8/PPPP1PPP/RNBQKBNR w KQkq f6 0 3",
    "4k3/8/8/8/8/8/8/4KB2 w - - 0 1",
    "7k/5Q2/6K1/8/8/8/8/8 b - - 0 1",
    "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4",
]


def _uci(move):
    return move.uci()


class NativeBoardTests(unittest.TestCase):
    def test_matches_python_chess_at_the_root(self):
        for fen in FENS:
            with self.subTest(fen=fen):
                expected = chess.Board(fen)
                board = RulesBoard(fen)
                self.assertEqual(board.fen(), expected.fen())
                self.assertEqual(board.board_fen(), expected.board_fen())
                self.assertEqual(board.turn, expected.turn)
                self.assertEqual(board.ep_square, expected.ep_square)
                self.assertEqual(board.halfmove_clock, expected.halfmove_clock)
                self.assertEqual(board.fullmove_number, expected.fullmove_number)
                self.assertEqual(
                    sorted(_uci(move) for move in board.legal_moves),
                    sorted(expected.uci(move) for move in expected.legal_moves),
                )
                for square in chess.SQUARES:
                    self.assertEqual(board.piece_at(square), expected.piece_at(square), square)
                self.assertEqual(board.is_check(), expected.is_check())
                self.assertEqual(board.is_checkmate(), expected.is_checkmate())
                self.assertEqual(board.is_stalemate(), expected.is_stalemate())
                self.assertEqual(board.is_game_over(), expected.is_game_over())

    def test_push_pop_san_and_outcome_match_python_chess(self):
        rng = random.Random(20261208)
        for _ in range(8):
            expected = chess.Board()
            board = RulesBoard()
            for _ply in range(50):
                self.assertEqual(board.fen(), expected.fen())
                self.assertEqual(board.is_game_over(), expected.is_game_over())
                if expected.is_game_over():
                    self.assertEqual(board.outcome().winner, expected.outcome().winner)
                    break
                moves = sorted(board.legal_moves, key=_uci)
                move = rng.choice(moves)
                expected_move = chess.Move.from_uci(move.uci())
                self.assertEqual(board.san(move), expected.san(expected_move))
                board.push(move)
                expected.push(expected_move)
                self.assertEqual(board.fen(), expected.fen())
            if board.is_game_over():
                self.assertIsInstance(board.outcome(), Outcome)
                self.assertEqual(board.outcome().winner, expected.outcome().winner)

    def test_copy_keeps_repetition_state_and_is_independent(self):
        board = RulesBoard()
        expected = chess.Board()
        cycle = ["g1f3", "g8f6", "f3g1", "f6g8"]
        for _ in range(2):
            for uci in cycle:
                board.push(chess.Move.from_uci(uci))
                expected.push(chess.Move.from_uci(uci))
        self.assertTrue(board.is_repetition(3))

        clone = board.copy()
        expected_clone = expected.copy()
        self.assertEqual(clone.fen(), expected_clone.fen())
        self.assertTrue(clone.is_repetition(3))
        for _ in range(2):
            for uci in cycle:
                clone.push(chess.Move.from_uci(uci))
                expected_clone.push(chess.Move.from_uci(uci))
        self.assertTrue(clone.is_fivefold_repetition())
        self.assertTrue(expected_clone.is_fivefold_repetition())
        self.assertFalse(board.is_fivefold_repetition())
        self.assertNotEqual(board.fen(), clone.fen())

    def test_castling_helpers_match_python_chess(self):
        for fen, chess960 in (
            ("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", False),
            ("rk5r/8/8/8/8/8/8/RK5R w KQkq - 0 1", True),
        ):
            with self.subTest(fen=fen):
                expected = chess.Board(fen, chess960=chess960)
                board = RulesBoard(fen, chess960=chess960)
                for move in board.legal_moves:
                    expected_move = chess.Move.from_uci(move.uci())
                    self.assertEqual(board.is_castling(move), expected.is_castling(expected_move))
                    self.assertEqual(
                        board.is_kingside_castling(move),
                        expected.is_kingside_castling(expected_move),
                    )
                    self.assertEqual(
                        board.is_queenside_castling(move),
                        expected.is_queenside_castling(expected_move),
                    )

    def test_chess960_start_fens_match_python_chess(self):
        for index in range(960):
            with self.subTest(index=index):
                self.assertEqual(
                    chess960_start_fen(index),
                    chess.Board.from_chess960_pos(index).fen(),
                )

    def test_chess960_start_positions_map_back_to_their_setup_number(self):
        for index in range(960):
            with self.subTest(index=index):
                self.assertEqual(chess960_index_for_fen(chess960_start_fen(index)), index)

    def test_chess960_castling_move_maps_a_two_square_drag(self):
        board = RulesBoard("rk5r/8/8/8/8/8/8/RK5R w KQkq - 0 1", chess960=True)
        self.assertEqual(board.castling_move(1, 6).uci(), "b1h1")
        self.assertEqual(board.castling_move(1, 2).uci(), "b1a1")
        self.assertIsNone(board.castling_move(1, 5))
        self.assertIsNone(RulesBoard().castling_move(4, 6))

    def test_non_start_positions_have_no_chess960_setup_number(self):
        after_e4 = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1"
        self.assertIsNone(chess960_index_for_fen(after_e4))
        self.assertIsNone(chess960_index_for_fen("not a fen"))

    def test_chess960_castling_round_trip(self):
        fen = "rk5r/8/8/8/8/8/8/RK5R w KQkq - 0 1"
        expected = chess.Board(fen, chess960=True)
        expected_fen = expected.fen()
        board = RulesBoard(fen, chess960=True)
        move = chess.Move.from_uci("b1h1")
        self.assertIn(move, board.legal_moves)
        board.push(move)
        expected.push(move)
        self.assertEqual(board.fen(), expected.fen())
        self.assertEqual(board.pop(), move)
        self.assertEqual(board.fen(), expected_fen)


if __name__ == "__main__":
    unittest.main()
