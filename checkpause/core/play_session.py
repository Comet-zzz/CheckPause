"""Pure game and clock state for the Play page.

``PlaySession`` has no Qt dependencies: it owns the chess board, the move
list, the result state, and both players' remaining time. The page drives
it from the GUI (timers, labels, engine workers).
"""

import math

from checkpause.core.chess_board import Board
from checkpause.core.pieces import BLACK, WHITE, Move


def _valid_non_negative_number(value):
    return (
        not isinstance(value, bool)
        and isinstance(value, int | float)
        and math.isfinite(float(value))
        and value >= 0
    )


def _parse_snapshot_clock(data):
    time_control = data.get("time_control")
    if not isinstance(time_control, dict):
        return None
    base = time_control.get("base")
    if base is not None:
        if not _valid_non_negative_number(base):
            return None
        base = float(base)
    increment = time_control.get("increment", 0)
    if not _valid_non_negative_number(increment):
        return None
    increment = float(increment)
    clock_remaining = None
    if base is not None:
        raw_clock = data.get("clock_remaining")
        if not isinstance(raw_clock, dict):
            return None
        clock_remaining = {}
        for key, color in (("white", WHITE), ("black", BLACK)):
            value = raw_clock.get(key)
            if not _valid_non_negative_number(value):
                return None
            clock_remaining[color] = float(value)
    return {"base": base, "increment": increment}, clock_remaining


def _parse_snapshot_board(data, start_fen, chess960):
    raw_moves = data.get("moves")
    if not isinstance(raw_moves, list):
        return None
    try:
        board = Board(start_fen, chess960=chess960) if start_fen else Board(chess960=chess960)
        moves = []
        for raw_move in raw_moves:
            if not isinstance(raw_move, str):
                return None
            move = Move.from_uci(raw_move)
            if move not in board.legal_moves:
                return None
            board.push(move)
            moves.append(move)
    except (ValueError, TypeError, KeyError, IndexError):
        return None
    if board.is_game_over():
        return None
    return board, moves


class PlaySession:
    def __init__(self, human_color=WHITE):
        self.human_color = human_color
        self.board = Board()
        self.moves = []
        self.start_fen = None
        self.chess960 = False
        self.opening_ply = 0
        self.game_over = False
        self.result_kind = None
        self.paused = False
        self.time_control = {"base": None, "increment": 0}
        self.clock_remaining = None
        self.clock_last = None
        self.clock_started = False

    # -- game setup -----------------------------------------------------
    def new_game(
        self,
        *,
        human_color=None,
        start_fen=None,
        opening_moves=(),
        time_control=None,
        now=None,
        chess960=False,
    ):
        if human_color is not None:
            self.human_color = human_color
        self.moves = []
        self.chess960 = bool(chess960)
        if start_fen:
            self.board = Board(start_fen, chess960=self.chess960)
            self.start_fen = start_fen
        else:
            self.board = Board(chess960=self.chess960)
            self.start_fen = None
            for move in opening_moves:
                if move not in self.board.legal_moves:
                    break
                self.board.push(move)
                self.moves.append(move)
        self.opening_ply = len(self.moves)
        self.game_over = False
        self.result_kind = None
        self.paused = False
        if time_control is not None:
            self.time_control = dict(time_control)
        self.clock_started = False
        self.reset_clock(now)

    def set_time_control(self, time_control):
        self.time_control = dict(time_control or {})

    # -- play -----------------------------------------------------------
    def push(self, move):
        color = self.board.turn
        self.board.push(move)
        self.moves.append(move)
        self._apply_increment(color)

    def can_undo(self):
        return len(self.moves) > self.opening_ply

    def undo(self):
        if not self.can_undo():
            return False
        self.board.pop()
        self.moves.pop()
        if len(self.moves) > self.opening_ply and self.board.turn != self.human_color:
            self.board.pop()
            self.moves.pop()
        self.result_kind = None
        return True

    def resign(self):
        self.game_over = True
        self.result_kind = "resign"

    def draw(self):
        self.game_over = True
        self.result_kind = "draw"

    def finish_if_over(self):
        if not self.board.is_game_over():
            return False
        self.game_over = True
        outcome = self.board.outcome()
        if outcome is None or outcome.winner is None:
            self.result_kind = "draw"
        elif outcome.winner == self.human_color:
            self.result_kind = "win"
        else:
            self.result_kind = "lose"
        return True

    def timeout(self, color):
        self.game_over = True
        self.result_kind = "timeout_lose" if color == self.human_color else "timeout_win"

    def toggle_pause(self):
        if self.game_over:
            return self.paused
        self.paused = not self.paused
        return self.paused

    # -- snapshot -------------------------------------------------------
    def export_state(self):
        """Return JSON-friendly state for resuming an unfinished game."""
        if self.game_over:
            return None
        base = self.time_control.get("base")
        if base is not None:
            try:
                base = float(base)
            except (TypeError, ValueError):
                base = None
        try:
            increment = float(self.time_control.get("increment", 0))
        except (TypeError, ValueError):
            increment = 0.0
        if base is not None and (not math.isfinite(base) or base < 0):
            base = None
        if not math.isfinite(increment) or increment < 0:
            increment = 0.0
        clock_remaining = None
        if base is not None and self.clock_remaining is not None:
            clock_remaining = {
                "white": float(self.clock_remaining.get(WHITE, base)),
                "black": float(self.clock_remaining.get(BLACK, base)),
            }
        return {
            "human_color": "white" if self.human_color == WHITE else "black",
            "start_fen": self.start_fen,
            "chess960": bool(self.chess960),
            "moves": [move.uci() for move in self.moves],
            "opening_ply": int(self.opening_ply),
            "time_control": {"base": base, "increment": increment},
            "clock_remaining": clock_remaining,
            "clock_started": bool(self.clock_started),
            "paused": True,
        }

    def restore_state(self, data):
        """Restore a paused unfinished game from :meth:`export_state` output."""
        if not isinstance(data, dict):
            return False
        side = data.get("human_color")
        if side not in ("white", "black"):
            return False
        start_fen = data.get("start_fen")
        raw_chess960 = data.get("chess960", False)
        if (start_fen is not None and not isinstance(start_fen, str)) or not isinstance(
            raw_chess960, bool
        ):
            return False
        chess960 = raw_chess960

        parsed_board = _parse_snapshot_board(data, start_fen, chess960)
        if parsed_board is None:
            return False
        board, moves = parsed_board

        parsed_clock = _parse_snapshot_clock(data)
        if parsed_clock is None:
            return False
        time_control, clock_remaining = parsed_clock

        opening_ply = data.get("opening_ply", 0)
        if (
            isinstance(opening_ply, bool)
            or not isinstance(opening_ply, int)
            or not 0 <= opening_ply <= len(moves)
        ):
            return False
        clock_started = data.get("clock_started", False)
        if not isinstance(clock_started, bool):
            return False

        self.human_color = WHITE if side == "white" else BLACK
        self.board = board
        self.moves = moves
        self.start_fen = start_fen
        self.chess960 = chess960
        self.opening_ply = opening_ply
        self.game_over = False
        self.result_kind = None
        self.paused = True
        self.time_control = time_control
        self.clock_remaining = clock_remaining
        self.clock_last = None
        self.clock_started = clock_started and time_control["base"] is not None
        return True

    # -- clock ----------------------------------------------------------
    @property
    def clock_enabled(self):
        return self.clock_remaining is not None

    def clock_should_run(self):
        return (
            self.clock_remaining is not None
            and not self.game_over
            and not self.paused
            and (bool(self.moves) or self.clock_started)
        )

    def start_clock_early(self):
        """Begin a timed game's clock before the first move is played."""
        self.clock_started = True

    def reset_clock(self, now=None):
        base = self.time_control.get("base")
        if base is None:
            self.clock_remaining = None
            self.clock_last = None
        else:
            self.clock_remaining = {
                WHITE: float(base),
                BLACK: float(base),
            }
            self.clock_last = now

    def start_clock(self, now):
        self.clock_last = now

    def tick(self, now):
        """Advance the running clock and return the side that flagged."""
        if self.clock_remaining is None or self.game_over:
            return None
        if self.clock_last is None:
            self.clock_last = now
            return None
        elapsed = now - self.clock_last
        self.clock_last = now
        turn = self.board.turn
        self.clock_remaining[turn] = max(0.0, self.clock_remaining[turn] - elapsed)
        if self.clock_remaining[turn] <= 0:
            return turn
        return None

    def _apply_increment(self, color):
        if self.clock_remaining is None:
            return
        self.clock_remaining[color] += self.time_control.get("increment", 0)

    @staticmethod
    def format_clock(seconds):
        seconds = max(0.0, seconds)
        if seconds < 10:
            return f"{seconds:.1f}"
        minutes, secs = divmod(int(seconds), 60)
        return f"{minutes}:{secs:02d}"
