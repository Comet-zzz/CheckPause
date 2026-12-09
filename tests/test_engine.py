import unittest

from checkpause.core.chess_board import Board
from checkpause.core.engine import (
    StockfishAnalyzer,
    compact_analysis,
    eval_ratio,
    format_eval,
    player_side,
    read_lines,
    read_score,
)
from checkpause.core.pieces import STARTING_FEN, Move
from checkpause.resources import get_opening_book_path


class CompactAnalysisTests(unittest.TestCase):
    def test_book_best_and_plain_moves(self):
        results = [
            {"move": "e4", "book": True},
            {"move": "Nf3", "engine_score": 20, "best_move": "d4"},
            {"move": "Bb5", "engine_score": 15, "best_move": "Bb5"},
        ]
        self.assertEqual(
            compact_analysis(results),
            "e4(book); Nf3(score:20, best:d4); Bb5(score:15)",
        )

    def test_empty_results(self):
        self.assertEqual(compact_analysis([]), "")


class ReadScoreTests(unittest.TestCase):
    def test_centipawns_are_read_in_whites_favour(self):
        self.assertEqual(read_score({"cp": 50, "mate": None}), (50, None))

    def test_mate_is_reported_separately(self):
        self.assertEqual(read_score({"cp": None, "mate": -3}), (None, -3))

    def test_missing_score_is_neutral(self):
        self.assertEqual(read_score({}), (None, None))
        self.assertEqual(read_score(None), (None, None))


class ReadLinesTests(unittest.TestCase):
    def test_lines_are_ranked_best_first(self):
        infos = {
            2: {"cp": 120, "mate": None, "pv": [Move.from_uci("d2d4")]},
            1: {"cp": 50, "mate": None, "pv": [Move.from_uci("e2e4")]},
        }
        self.assertEqual(
            read_lines(infos),
            [
                {"uci": "e2e4", "margin": 50, "mate": None},
                {"uci": "d2d4", "margin": 120, "mate": None},
            ],
        )

    def test_lines_without_a_continuation_are_skipped(self):
        infos = {1: {"cp": 0, "mate": None, "pv": []}}
        self.assertEqual(read_lines(infos), [])

    def test_mate_lines_report_the_mate_count(self):
        infos = {
            1: {"cp": None, "mate": 3, "pv": [Move.from_uci("e2e4")]},
        }
        self.assertEqual(read_lines(infos), [{"uci": "e2e4", "margin": None, "mate": 3}])


class EvalRatioTests(unittest.TestCase):
    def test_dead_level_is_half(self):
        self.assertAlmostEqual(eval_ratio(0), 0.5)
        self.assertAlmostEqual(eval_ratio(None), 0.5)

    def test_white_advantage_tilts_the_bar(self):
        self.assertGreater(eval_ratio(200), 0.5)
        self.assertLess(eval_ratio(-200), 0.5)

    def test_mate_pins_the_bar(self):
        self.assertEqual(eval_ratio(None, mate=3), 1.0)
        self.assertEqual(eval_ratio(None, mate=-2), 0.0)


class FormatEvalTests(unittest.TestCase):
    def test_centipawns_are_signed_decimal(self):
        self.assertEqual(format_eval(124), "+1.24")
        self.assertEqual(format_eval(-30), "-0.30")

    def test_mate_is_rendered_as_distance(self):
        self.assertEqual(format_eval(None, mate=3), "+M3")
        self.assertEqual(format_eval(None, mate=-2), "-M2")

    def test_missing_score_shows_zero(self):
        self.assertEqual(format_eval(None), "0.00")


class PlayerSideTests(unittest.TestCase):
    @staticmethod
    def _pgn(white, black):
        return f'[White "{white}"]\n[Black "{black}"]\n\n1. e4 e5 2. Nf3 Nc6\n'

    def test_matches_the_white_player(self):
        pgn = self._pgn("Comet-ZZZ", "Checkacabra")
        self.assertEqual(player_side(pgn, "CometZZZ"), "white")

    def test_matches_the_black_player_ignoring_case_and_spacing(self):
        pgn = self._pgn("Comet-ZZZ", "Checkacabra")
        self.assertEqual(player_side(pgn, " checkacabra "), "black")

    def test_non_ascii_names_match_too(self):
        pgn = self._pgn("Magnus", "李昌镐")
        self.assertEqual(player_side(pgn, "李昌镐"), "black")

    def test_an_unrelated_name_is_no_side(self):
        pgn = self._pgn("Magnus", "Hikaru")
        self.assertEqual(player_side(pgn, "CometZZZ"), "")

    def test_missing_headers_leave_the_side_unknown(self):
        self.assertEqual(player_side("1. e4 e5 2. Nf3", "CometZZZ"), "")

    def test_a_missing_username_leaves_the_side_unknown(self):
        self.assertEqual(player_side(self._pgn("A", "B"), ""), "")

    def test_a_broken_pgn_does_not_raise(self):
        self.assertEqual(player_side("[[[ not a game", "CometZZZ"), "")
        self.assertEqual(player_side(None, "CometZZZ"), "")


class AnalyzerInputTests(unittest.TestCase):
    def test_a_collection_is_rejected_before_the_engine_starts(self):
        results, error, accuracy = StockfishAnalyzer().analyze("1. e4 *\n\n1. d4 *")

        self.assertIsNone(results)
        self.assertTrue(error)
        self.assertIsNone(accuracy)


class OpeningBookTests(unittest.TestCase):
    def setUp(self):
        try:
            from _checkpause_native import OpeningBook
        except ImportError:
            self.skipTest("Rust extension is not installed")
        path = get_opening_book_path()
        if not path:
            self.skipTest("opening book is not available")
        self.book = OpeningBook(path)

    def test_starting_moves_are_recognized(self):
        self.assertTrue(self.book.is_book_move(STARTING_FEN, "e2e4", 1, False))
        self.assertTrue(self.book.is_book_move(STARTING_FEN, "d2d4", 1, False))
        self.assertFalse(self.book.is_book_move(STARTING_FEN, "a2a3", 1, False))

    def test_chess960_never_uses_the_standard_book(self):
        self.assertFalse(self.book.is_book_move(STARTING_FEN, "e2e4", 1, True))

    def test_castling_is_stored_as_king_to_target(self):
        board = Board()
        for uci in (
            "e2e4",
            "e7e5",
            "g1f3",
            "b8c6",
            "f1c4",
            "f8c5",
            "c2c3",
            "g8f6",
            "d2d3",
            "d7d6",
        ):
            board.push(Move.from_uci(uci))
        self.assertTrue(self.book.is_book_move(board.fen(), "e1g1", 1, False))

    def test_analyzer_reads_the_bundled_book(self):
        analyzer = StockfishAnalyzer(book_path=get_opening_book_path())
        book = analyzer._open_book()
        self.assertIsNotNone(book)
        board = Board()
        self.assertTrue(analyzer._is_book_move(book, board, Move.from_uci("e2e4")))
        self.assertFalse(analyzer._is_book_move(book, board, Move.from_uci("a2a3")))
        analyzer.close()


if __name__ == "__main__":
    unittest.main()
