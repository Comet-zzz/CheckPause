import random
import unittest

import chess

try:
    import _checkpause_native as native
except ImportError:  # pragma: no cover - the extension is optional
    native = None


HAS_POSITION = native is not None and hasattr(native, "Position")

POSITIONS = [
    "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
    "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
    "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
    "rnbqkbnr/ppp1p1pp/8/3pPp2/8/8/PPPP1PPP/RNBQKBNR w KQkq f6 0 3",
    "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq e6 0 2",
    "4k3/8/8/8/8/8/8/4K3 w - - 0 1",
    "4k3/8/8/8/8/8/8/4KB2 w - - 0 1",
    "4k1b1/8/8/8/8/8/8/4KB2 w - - 0 1",
    "4k3/8/8/8/8/8/8/4KN2 w - - 0 1",
    "4k2n/8/8/8/8/8/8/4KN2 w - - 0 1",
    "7k/5Q2/6K1/8/8/8/8/8 b - - 0 1",
    "6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1",
    "8/P7/8/8/8/8/8/4K2k w - - 0 1",
    "4k3/8/8/8/8/8/8/R3K3 w - - 120 61",
    "4k3/8/8/8/8/8/8/R3K3 w - - 149 100",
    "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4",
]


def legal_ucis(board):
    return sorted(board.uci(move) for move in board.legal_moves)


@unittest.skipUnless(HAS_POSITION, "Rust Position extension is not installed")
class PositionDifferentialTests(unittest.TestCase):
    def assert_state_matches(self, position, board):
        self.assertEqual(position.is_check(), board.is_check())
        self.assertEqual(position.is_checkmate(), board.is_checkmate())
        self.assertEqual(position.is_stalemate(), board.is_stalemate())
        self.assertEqual(
            position.is_insufficient_material(),
            board.is_insufficient_material(),
        )
        self.assertEqual(
            position.is_seventyfive_moves(),
            board.is_seventyfive_moves(),
        )
        self.assertEqual(
            position.is_fivefold_repetition(),
            board.is_fivefold_repetition(),
        )
        self.assertEqual(position.is_game_over(), board.is_game_over())
        expected = board.outcome()
        actual = position.outcome()
        if expected is None:
            self.assertIsNone(actual)
        else:
            self.assertIsNotNone(actual)
            self.assertEqual(actual[1], expected.winner)

    def test_known_positions_match_python_chess(self):
        for fen in POSITIONS:
            with self.subTest(fen=fen):
                board = chess.Board(fen)
                position = native.Position(fen)
                self.assertEqual(position.fen(), board.fen())
                self.assertEqual(sorted(position.legal_moves()), legal_ucis(board))
                self.assert_state_matches(position, board)

    def test_san_and_fen_match_for_every_root_move(self):
        for fen in POSITIONS:
            for uci in legal_ucis(chess.Board(fen)):
                with self.subTest(fen=fen, uci=uci):
                    board = chess.Board(fen)
                    position = native.Position(fen)
                    expected_fen = board.fen()
                    move = chess.Move.from_uci(uci)
                    self.assertEqual(position.san(uci), board.san(move))
                    self.assertEqual(position.push_uci(uci), uci)
                    board.push(move)
                    self.assertEqual(position.fen(), board.fen())
                    self.assertEqual(position.pop(), uci)
                    self.assertEqual(position.fen(), expected_fen)

    def test_random_games_track_python_chess(self):
        rng = random.Random(20261208)
        for game in range(12):
            board = chess.Board()
            position = native.Position()
            for ply in range(60):
                self.assertEqual(position.fen(), board.fen())
                self.assertEqual(
                    sorted(position.legal_moves()),
                    legal_ucis(board),
                    f"game {game} ply {ply}",
                )
                self.assert_state_matches(position, board)
                if board.is_game_over():
                    break
                uci = rng.choice(sorted(position.legal_moves()))
                move = chess.Move.from_uci(uci)
                self.assertEqual(position.san(uci), board.san(move))
                position.push_uci(uci)
                board.push(move)

    def test_repetition_tracking(self):
        position = native.Position()
        board = chess.Board()
        cycle = ["g1f3", "g8f6", "f3g1", "f6g8"]
        for _ in range(2):
            for uci in cycle:
                position.push_uci(uci)
                board.push(chess.Move.from_uci(uci))
        self.assertTrue(position.is_repetition(3))
        self.assertFalse(position.is_repetition(4))
        self.assertEqual(position.is_fivefold_repetition(), board.is_fivefold_repetition())
        for _ in range(2):
            for uci in cycle:
                position.push_uci(uci)
                board.push(chess.Move.from_uci(uci))
        self.assertTrue(position.is_fivefold_repetition())
        self.assertTrue(position.is_game_over())
        self.assertTrue(board.is_game_over())

    def test_seventyfive_move_rule(self):
        fen = "4k3/8/8/8/8/8/8/R3K3 w - - 149 100"
        position = native.Position(fen)
        board = chess.Board(fen)
        self.assertFalse(position.is_game_over())
        position.push_uci("a1a2")
        board.push(chess.Move.from_uci("a1a2"))
        self.assertEqual(position.halfmove_clock, 150)
        self.assertTrue(position.is_game_over())
        self.assertTrue(board.is_game_over())
        self.assertEqual(position.outcome()[1], board.outcome().winner)

    def test_chess960_castling_uses_king_to_rook_notation(self):
        fen = "rk5r/8/8/8/8/8/8/RK5R w KQkq - 0 1"
        board = chess.Board(fen, chess960=True)
        position = native.Position(fen, chess960=True)
        self.assertEqual(position.fen(), board.fen())
        self.assertEqual(sorted(position.legal_moves()), legal_ucis(board))
        castles = sorted(board.uci(move) for move in board.legal_moves if board.is_castling(move))
        self.assertEqual(len(castles), 2)
        for uci in castles:
            move = chess.Move.from_uci(uci)
            self.assertEqual(position.san(uci), board.san(move))
            position.push_uci(uci)
            board.push(move)
            self.assertEqual(position.fen(), board.fen())
            position.pop()
            board.pop()

    def test_chess960_positions_match_python_chess(self):
        rng = random.Random(960)
        for index in (0, 17, 518, 900, 959):
            board = chess.Board.from_chess960_pos(index)
            fen = board.fen()
            position = native.Position(fen, chess960=True)
            self.assertEqual(position.fen(), board.fen(), index)
            self.assertEqual(
                sorted(position.legal_moves()),
                legal_ucis(board),
                index,
            )
            for _ in range(20):
                if board.is_game_over():
                    break
                uci = rng.choice(sorted(position.legal_moves()))
                move = chess.Move.from_uci(uci)
                self.assertEqual(position.san(uci), board.san(move))
                position.push_uci(uci)
                board.push(move)
                self.assertEqual(position.fen(), board.fen(), (index, uci))


if __name__ == "__main__":
    unittest.main()
