import os

from checkpause.data.jsonio import read_json, write_json_atomic
from checkpause.data.paths import DATA_DIR

_FILE_NAME = "unfinished_game.json"
_VERSION = 1


def _path(base_dir=None):
    base = DATA_DIR if base_dir is None else base_dir
    return os.path.join(base, _FILE_NAME)


def load_unfinished_game(base_dir=None):
    raw = read_json(_path(base_dir), {})
    if not isinstance(raw, dict) or raw.get("version") != _VERSION:
        return None
    game = raw.get("game")
    if not isinstance(game, dict):
        return None
    if not isinstance(game.get("setup"), dict) or not isinstance(game.get("session"), dict):
        return None
    return game


def save_unfinished_game(game, base_dir=None):
    if not isinstance(game, dict):
        return False
    path = _path(base_dir)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        write_json_atomic(path, {"version": _VERSION, "game": game})
    except OSError:
        # A failed local save must not interrupt the game in progress.
        return False
    return True


def clear_unfinished_game(base_dir=None):
    path = _path(base_dir)
    try:
        if os.path.isfile(path):
            os.remove(path)
    except OSError:
        return False
    return True
