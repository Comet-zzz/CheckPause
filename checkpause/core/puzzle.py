from checkpause.core.chess_board import Board
from checkpause.core.pieces import Move


class PuzzleSession:
    """Tracks progress while solving a single puzzle.

    ``moves`` is a full UCI line. When ``opponent_first`` is true (the Lichess
    format) the first move is the opponent's setup move and the remaining line
    alternates solver / opponent, starting with the solver.
    """

    def __init__(self, fen, moves, opponent_first=False):
        self._solution = list(moves or [])
        self._played = []
        self.board = Board(fen)
        if opponent_first and self._solution:
            try:
                setup = Move.from_uci(self._solution[0])
            except ValueError as exc:
                raise ValueError("invalid setup move") from exc
            if setup not in self.board.legal_moves:
                raise ValueError("illegal setup move")
            self.board.push(setup)
            self._played.append(setup)
            self._solution = self._solution[1:]
        self.human_color = self.board.turn
        self.progress = 0
        self.solved = False

    @property
    def solution(self):
        return list(self._solution)

    @property
    def applied_moves(self):
        return list(self._played)

    @property
    def is_human_turn(self):
        return not self.solved and self.progress % 2 == 0

    @property
    def expected_move(self):
        if self.solved or self.progress >= len(self._solution):
            return None
        return self._solution[self.progress]

    @property
    def total_moves(self):
        return (len(self._solution) + 1) // 2

    @property
    def solved_moves(self):
        return (self.progress + 1) // 2

    def export_state(self):
        if self.solved:
            return None
        return {"progress": int(self.progress)}

    def restore_state(self, data):
        if not isinstance(data, dict):
            return False
        progress = data.get("progress")
        if isinstance(progress, bool) or not isinstance(progress, int):
            return False
        if not 0 <= progress <= len(self._solution):
            return False
        if self.progress != 0 or self.solved:
            return False
        while self.progress < progress:
            if self.is_human_turn:
                expected = self.expected_move
                if not expected:
                    return False
                try:
                    move = Move.from_uci(expected)
                except ValueError:
                    return False
                if self.play(move) == "wrong":
                    return False
            elif self.opponent_reply() is None:
                return False
        return not self.solved

    def play(self, move):
        if self.solved:
            return "solved"
        if not self.is_human_turn:
            return "not_your_turn"
        if self.progress >= len(self._solution):
            self.solved = True
            return "solved"
        if move not in self.board.legal_moves:
            return "wrong"
        expected = self._solution[self.progress]
        if move.uci() != expected and not self._is_alternative_mate(move):
            return "wrong"
        self._push(move)
        if self.progress >= len(self._solution):
            self.solved = True
            return "solved"
        return "correct"

    def opponent_reply(self):
        if self.solved or self.progress >= len(self._solution):
            return None
        if self.is_human_turn:
            return None
        try:
            move = Move.from_uci(self._solution[self.progress])
        except ValueError:
            return None
        if move not in self.board.legal_moves:
            return None
        self._push(move)
        if self.progress >= len(self._solution):
            self.solved = True
        return move

    def _push(self, move):
        self.board.push(move)
        self._played.append(move)
        self.progress += 1

    def _is_alternative_mate(self, move):
        if move not in self.board.legal_moves:
            return False
        probe = self.board.copy()
        probe.push(move)
        return probe.is_checkmate()


def validate_puzzle(fen, moves, opponent_first=False, max_plies=200):
    """Whether a stored puzzle line can be played to its end."""
    try:
        session = PuzzleSession(fen, moves, opponent_first)
    except (TypeError, ValueError):
        return False
    played = 0
    while not session.solved:
        played += 1
        if played > max_plies:
            return False
        if session.is_human_turn:
            uci = session.expected_move
            if not uci:
                return False
            try:
                move = Move.from_uci(uci)
            except ValueError:
                return False
            if move not in session.board.legal_moves:
                return False
            if session.play(move) == "wrong":
                return False
        elif session.opponent_reply() is None:
            return False
    return True
