import os

from checkpause.data.jsonio import read_json, write_json_atomic
from checkpause.data.paths import DATA_DIR

_FILE_NAME = "unfinished_puzzle.json"
_VERSION = 1


def _path(base_dir=None):
    base = DATA_DIR if base_dir is None else base_dir
    return os.path.join(base, _FILE_NAME)


def load_unfinished_puzzle(base_dir=None):
    raw = read_json(_path(base_dir), {})
    if not isinstance(raw, dict) or raw.get("version") != _VERSION:
        return None
    state = raw.get("state")
    if not isinstance(state, dict) or not isinstance(state.get("puzzle"), dict):
        return None
    progress = state.get("progress")
    if isinstance(progress, bool) or not isinstance(progress, int) or progress < 0:
        return None
    return state


def save_unfinished_puzzle(state, base_dir=None):
    if not isinstance(state, dict) or not isinstance(state.get("puzzle"), dict):
        return False
    path = _path(base_dir)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        write_json_atomic(path, {"version": _VERSION, "state": state})
    except OSError:
        # A failed local save must not interrupt puzzle solving.
        return False
    return True


def clear_unfinished_puzzle(base_dir=None):
    path = _path(base_dir)
    try:
        if os.path.isfile(path):
            os.remove(path)
    except OSError:
        return False
    return True
