import os
import uuid
from datetime import datetime

from checkpause.data.jsonio import read_json, write_json_atomic
from checkpause.data.paths import DATA_DIR

_FILE_NAME = "play_records.json"
_VERSION = 1
RECORD_LIMIT = 50

RESULT_WIN = "win"
RESULT_LOSS = "loss"
RESULT_DRAW = "draw"
RESULTS = (RESULT_WIN, RESULT_LOSS, RESULT_DRAW)
RESULT_TOTALS_KEYS = (RESULT_WIN, RESULT_LOSS, RESULT_DRAW)
REASONS = (
    "checkmate",
    "resign",
    "timeout",
    "agreement",
    "stalemate",
    "insufficient",
    "repetition",
    "fifty_moves",
    "other",
)
MODES = ("standard", "opening", "endgame")
VARIANTS = ("standard", "chess960")
SIDES = ("white", "black")

_RESULT_OUTCOMES = {
    "win": RESULT_WIN,
    "timeout_win": RESULT_WIN,
    "lose": RESULT_LOSS,
    "timeout_lose": RESULT_LOSS,
    "resign": RESULT_LOSS,
    "draw": RESULT_DRAW,
}


def outcome_for_result_kind(result_kind):
    return _RESULT_OUTCOMES.get(result_kind)


def _path(base_dir=None):
    base = DATA_DIR if base_dir is None else base_dir
    return os.path.join(base, _FILE_NAME)


def _non_negative_int(value, default=0):
    if isinstance(value, bool):
        return default
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    return number if number >= 0 else default


def _normalize_totals(value):
    if not isinstance(value, dict):
        return None
    return {key: _non_negative_int(value.get(key, 0)) for key in RESULT_TOTALS_KEYS}


def _normalize_time_control(value):
    if not isinstance(value, dict):
        return {"base": None, "increment": 0}
    base = value.get("base")
    if base is not None:
        try:
            base = float(base)
        except (TypeError, ValueError):
            base = None
    try:
        increment = float(value.get("increment", 0))
    except (TypeError, ValueError):
        increment = 0.0
    return {
        "base": base if base is not None and base >= 0 else None,
        "increment": max(0.0, increment),
    }


def _normalize_record(raw):
    if not isinstance(raw, dict):
        return None
    result = raw.get("result")
    if result not in RESULTS:
        return None
    reason = raw.get("reason")
    if reason not in REASONS:
        reason = "other"
    side = raw.get("human_color")
    if side not in SIDES:
        side = "white"
    variant = raw.get("variant")
    if variant not in VARIANTS:
        variant = "standard"
    mode = raw.get("mode")
    if mode not in MODES:
        mode = "standard"
    return {
        "id": str(raw.get("id") or ""),
        "date": str(raw.get("date") or ""),
        "result": result,
        "reason": reason,
        "human_color": side,
        "variant": variant,
        "mode": mode,
        "level": _non_negative_int(raw.get("level", 0)),
        "move_count": _non_negative_int(raw.get("move_count", 0)),
        "time_control": _normalize_time_control(raw.get("time_control")),
        "pgn": str(raw.get("pgn") or ""),
    }


def _empty():
    return {"totals": {key: 0 for key in RESULT_TOTALS_KEYS}, "games": []}


def load_game_records(base_dir=None):
    raw = read_json(_path(base_dir), {})
    if not isinstance(raw, dict):
        return _empty()
    games = []
    stored_games = raw.get("games")
    if isinstance(stored_games, list):
        for entry in stored_games:
            record = _normalize_record(entry)
            if record is not None:
                games.append(record)
            if len(games) >= RECORD_LIMIT:
                break
    totals = _normalize_totals(raw.get("totals"))
    if totals is None:
        totals = {key: 0 for key in RESULT_TOTALS_KEYS}
        for record in games:
            totals[record["result"]] += 1
    return {"totals": totals, "games": games}


def append_game_record(
    *,
    result_kind,
    reason,
    human_color,
    variant="standard",
    mode="standard",
    level=0,
    move_count=0,
    pgn="",
    time_control=None,
    base_dir=None,
    now=None,
):
    outcome = outcome_for_result_kind(result_kind)
    if outcome is None:
        return None
    stamp = now or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    record = _normalize_record(
        {
            "id": uuid.uuid4().hex[:12],
            "date": stamp,
            "result": outcome,
            "reason": reason,
            "human_color": human_color,
            "variant": variant,
            "mode": mode,
            "level": level,
            "move_count": move_count,
            "time_control": time_control,
            "pgn": pgn,
        }
    )
    if record is None:
        return None

    data = load_game_records(base_dir)
    totals = dict(data["totals"])
    totals[outcome] += 1
    games = [record] + data["games"]
    games = games[:RECORD_LIMIT]
    path = _path(base_dir)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        write_json_atomic(
            path,
            {"version": _VERSION, "totals": totals, "games": games},
        )
    except OSError:
        return None
    return record
