"""A small UCI engine client.

This replaces ``chess.engine`` for the two things the app does: analyse a
position for the review bar and pick a move for Play. Stockfish is the only
engine it talks to; the interaction is the plain text UCI protocol.
"""

import contextlib
import os
import subprocess
import threading
from dataclasses import dataclass

from checkpause.core.pieces import Move


class EngineError(RuntimeError):
    """The engine process failed or returned something unusable."""


@dataclass
class Limit:
    """A search limit; Stockfish stops at whichever constraint comes first."""

    depth: int | None = None
    nodes: int | None = None
    time: float | None = None


@dataclass
class PlayResult:
    move: Move | None


@dataclass
class Option:
    name: str
    type: str = ""
    default: str | None = None
    min: int | None = None
    max: int | None = None


def _popen_args():
    if os.name == "nt":
        return {"creationflags": subprocess.CREATE_NO_WINDOW}
    return {}


def _score_white(cp, mate, white_to_move):
    """Convert a side-to-move score into White's point of view."""
    if cp is not None and not white_to_move:
        cp = -cp
    if mate is not None and not white_to_move:
        mate = -mate
    return cp, mate


class UciEngine:
    """One Stockfish process driven over UCI."""

    def __init__(self, path):
        self._process = subprocess.Popen(
            [path],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            **_popen_args(),
        )
        self.options = {}
        self._game = None
        self._lock = threading.Lock()
        self._handshake()

    # -- process I/O ----------------------------------------------------
    def _send(self, command):
        if self._process.stdin is None:
            raise EngineError("engine stdin is closed")
        try:
            self._process.stdin.write(command + "\n")
            self._process.stdin.flush()
        except (BrokenPipeError, OSError) as exc:
            raise EngineError(str(exc)) from exc

    def _readline(self):
        if self._process.stdout is None:
            raise EngineError("engine stdout is closed")
        line = self._process.stdout.readline()
        if not line:
            raise EngineError("engine process ended unexpectedly")
        return line.strip()

    def _handshake(self):
        self._send("uci")
        while True:
            line = self._readline()
            if line == "uciok":
                break
            if line.startswith("option "):
                option = self._parse_option(line)
                if option is not None:
                    self.options[option.name] = option
        self._send("isready")
        while True:
            if self._readline() == "readyok":
                break

    @staticmethod
    def _parse_option(line):
        tokens = line.split(" ", 2)
        if len(tokens) < 3 or tokens[1] != "name":
            return None
        rest = tokens[2]
        if " type " not in rest:
            return None
        name, rest = rest.split(" type ", 1)
        parts = rest.split()
        option = Option(name=name.strip(), type=parts[0] if parts else "")
        index = 1
        while index < len(parts):
            key = parts[index]
            if key == "default" and index + 1 < len(parts):
                option.default = parts[index + 1]
                index += 2
            elif key in ("min", "max") and index + 1 < len(parts):
                try:
                    value = int(parts[index + 1])
                except ValueError:
                    value = None
                if key == "min":
                    option.min = value
                else:
                    option.max = value
                index += 2
            else:
                break
        return option

    # -- commands -------------------------------------------------------
    def setoption(self, name, value):
        self._send(f"setoption name {name} value {value}")

    def new_game(self):
        self._send("ucinewgame")
        self._send("isready")
        while self._readline() != "readyok":
            pass

    def _position(self, fen, chess960):
        if chess960:
            self._send(f"position fen {fen} variant chess960")
        else:
            self._send(f"position fen {fen}")

    def _set_multipv(self, multipv):
        if "MultiPV" in self.options:
            self.setoption("MultiPV", max(1, int(multipv)))

    def _go(self, limit):
        parts = ["go"]
        if limit.depth:
            parts.append(f"depth {int(limit.depth)}")
        if limit.nodes:
            parts.append(f"nodes {int(limit.nodes)}")
        if limit.time:
            parts.append(f"movetime {int(limit.time * 1000)}")
        self._send(" ".join(parts))

    @staticmethod
    def _parse_info(line, white_to_move):
        if not line.startswith("info ") or " pv " not in line:
            return None
        tokens = line.split()
        data = {"multipv": 1}
        pv = []
        index = 1
        while index < len(tokens):
            token = tokens[index]
            if token == "depth" and index + 1 < len(tokens):
                data["depth"] = int(tokens[index + 1])
                index += 2
            elif token == "multipv" and index + 1 < len(tokens):
                data["multipv"] = int(tokens[index + 1])
                index += 2
            elif token == "score" and index + 2 < len(tokens):
                kind, raw = tokens[index + 1], tokens[index + 2]
                index += 3
                if index < len(tokens) and tokens[index] in ("lowerbound", "upperbound"):
                    index += 1
                try:
                    value = int(raw)
                except ValueError:
                    continue
                if kind == "cp":
                    cp, mate = _score_white(value, None, white_to_move)
                    data["cp"] = cp
                    data["mate"] = None
                elif kind == "mate":
                    cp, mate = _score_white(None, value, white_to_move)
                    data["cp"] = None
                    data["mate"] = mate
            elif token == "pv":
                for uci in tokens[index + 1 :]:
                    try:
                        pv.append(Move.from_uci(uci))
                    except ValueError:
                        break
                index = len(tokens)
            else:
                index += 1
        if not pv or ("cp" not in data and "mate" not in data):
            return None
        data["pv"] = pv
        return data

    @staticmethod
    def _white_to_move(fen):
        fields = fen.split()
        return len(fields) < 2 or fields[1] != "b"

    def _search(self, fen, limit, multipv, chess960):
        self._set_multipv(multipv)
        self._position(fen, chess960)
        self._go(limit)
        white_to_move = self._white_to_move(fen)
        infos = {}
        while True:
            line = self._readline()
            if line.startswith("bestmove"):
                tokens = line.split()
                best = tokens[1] if len(tokens) > 1 else None
                if best in (None, "(none)", "0000"):
                    move = None
                else:
                    try:
                        move = Move.from_uci(best)
                    except ValueError:
                        move = None
                return infos, move
            info = self._parse_info(line, white_to_move)
            if info is not None:
                infos[info["multipv"]] = info

    # -- public API -----------------------------------------------------
    def analyse(self, fen, limit, multipv=1, chess960=False):
        with self._lock:
            infos, _ = self._search(fen, limit, multipv, chess960)
        return [infos[index] for index in sorted(infos)]

    def analysis(self, fen, limit, multipv=1, chess960=False):
        """Yield every complete info line while the search deepens."""
        self._set_multipv(multipv)
        self._position(fen, chess960)
        self._go(limit)
        white_to_move = self._white_to_move(fen)
        completed = False
        try:
            while True:
                line = self._readline()
                if line.startswith("bestmove"):
                    completed = True
                    return
                info = self._parse_info(line, white_to_move)
                if info is not None:
                    yield info
        finally:
            if not completed:
                self._send("stop")
                while True:
                    try:
                        line = self._readline()
                    except EngineError:
                        break
                    if line.startswith("bestmove"):
                        break

    def play(self, fen, limit, *, game=None, options=None, chess960=False):
        with self._lock:
            if game is not None and game != self._game:
                self.new_game()
                self._game = game
            for name, value in (options or {}).items():
                self.setoption(name, value)
            self._set_multipv(1)
            _, best = self._search(fen, limit, 1, chess960)
        return PlayResult(best)

    def quit(self):
        with self._lock:
            if self._process.poll() is None:
                with contextlib.suppress(EngineError):
                    self._send("quit")
                try:
                    self._process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    self._process.kill()
                for stream in (self._process.stdin, self._process.stdout):
                    if stream is not None:
                        with contextlib.suppress(Exception):
                            stream.close()
            self._process = _ClosedProcess()


class _ClosedProcess:
    """Stand-in after quit so repeated calls do not touch a dead pipe."""

    stdin = None
    stdout = None

    @staticmethod
    def poll():
        return 0
