import contextlib
import os
from datetime import datetime

from checkpause import BASE_DIR
from checkpause.assets import (
    AVATARS,
    DEFAULT_AVATAR,
    DEFAULT_BOARD_THEME,
    DEFAULT_PIECE_SET,
    DEFAULT_SOUND_SET,
    SOUND_CHOICES,
    SOUND_OFF,
)
from checkpause.config import (
    ANALYSIS_DEPTH_OPTIONS,
    DEFAULT_ANALYSIS_DEPTH,
    DEFAULT_EVAL_DEPTH,
    DEFAULT_HINT_ENABLED,
    EVAL_DEPTH_OPTIONS,
)
from checkpause.data.jsonio import read_json, write_json_atomic
from checkpause.data.paths import PROFILE_FILE, ensure_data_dir

LEGACY_PROFILE_FILE = os.path.join(BASE_DIR, "profile.json")


def _normalize(profile):
    profile.setdefault("language", "zh-CN")
    profile.setdefault("theme", "light")
    profile.setdefault("piece_set", DEFAULT_PIECE_SET)
    profile.setdefault("board_theme", DEFAULT_BOARD_THEME)
    if "sound_set" not in profile:
        # Migrate the on/off boolean used before sound sets existed.
        profile["sound_set"] = SOUND_OFF if profile.get("sound") is False else DEFAULT_SOUND_SET
    profile.pop("sound", None)
    if profile["sound_set"] not in SOUND_CHOICES:
        profile["sound_set"] = DEFAULT_SOUND_SET
    profile.pop("eval_enabled", None)
    profile.setdefault("hint_enabled", DEFAULT_HINT_ENABLED)
    if profile.get("eval_depth") not in EVAL_DEPTH_OPTIONS:
        profile["eval_depth"] = DEFAULT_EVAL_DEPTH
    if profile.get("analysis_depth") not in ANALYSIS_DEPTH_OPTIONS:
        profile["analysis_depth"] = DEFAULT_ANALYSIS_DEPTH
    unlocked = profile.get("unlocked_avatars")
    if not isinstance(unlocked, list):
        unlocked = []
    profile["unlocked_avatars"] = [
        name for name in AVATARS if name == DEFAULT_AVATAR or name in unlocked
    ]
    if profile.get("avatar") not in profile["unlocked_avatars"]:
        profile["avatar"] = DEFAULT_AVATAR
    return profile


def load_profile():
    if os.path.exists(PROFILE_FILE):
        profile = read_json(PROFILE_FILE, None)
        return _normalize(profile) if profile is not None else None

    if os.path.exists(LEGACY_PROFILE_FILE):
        profile = read_json(LEGACY_PROFILE_FILE, None)
        if profile is None:
            return None
        profile = _normalize(profile)
        save_profile(profile)
        with contextlib.suppress(OSError):
            os.remove(LEGACY_PROFILE_FILE)
        return profile

    return None


def save_profile(profile):
    ensure_data_dir()
    write_json_atomic(PROFILE_FILE, profile)


def create_profile(username, language="zh-CN"):
    profile = {
        "username": username,
        "language": language,
        "theme": "light",
        "piece_set": DEFAULT_PIECE_SET,
        "board_theme": DEFAULT_BOARD_THEME,
        "sound_set": DEFAULT_SOUND_SET,
        "hint_enabled": DEFAULT_HINT_ENABLED,
        "eval_depth": DEFAULT_EVAL_DEPTH,
        "analysis_depth": DEFAULT_ANALYSIS_DEPTH,
        "avatar": DEFAULT_AVATAR,
        "unlocked_avatars": [DEFAULT_AVATAR],
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "total_games": 0,
        "history": [],
        "latest_accuracy": None,
    }
    save_profile(profile)
    return profile


def open_profile(username, language="zh-CN", use_username=False):
    """Load the profile for the welcome screen without losing local history.

    Only a first launch creates a new profile. Returning to the welcome screen
    (for example after signing out) reuses the existing file; the local history
    survives, and the display name only follows the cloud account when asked.
    """
    profile = load_profile()
    if profile is None:
        return create_profile(username, language)
    profile = set_language(profile, language)
    if use_username:
        profile = set_username(profile, username)
    return profile


def set_username(profile, username):
    """Rename the local display name, e.g. after a cloud rename."""
    username = (username or "").strip()
    if username:
        profile["username"] = username
        save_profile(profile)
    return profile


def get_unlocked_avatars(profile):
    unlocked = (profile or {}).get("unlocked_avatars") or ()
    return tuple(name for name in AVATARS if name == DEFAULT_AVATAR or name in unlocked)


def get_avatar(profile):
    name = (profile or {}).get("avatar")
    if name in get_unlocked_avatars(profile):
        return name
    return DEFAULT_AVATAR


def set_avatar(profile, name):
    if name in get_unlocked_avatars(profile):
        profile["avatar"] = name
        save_profile(profile)
    return profile


def unlock_avatar(profile, name):
    if name not in AVATARS or profile is None:
        return profile
    unlocked = get_unlocked_avatars(profile)
    if name in unlocked:
        return profile
    profile["unlocked_avatars"] = [
        candidate for candidate in AVATARS if candidate in unlocked or candidate == name
    ]
    save_profile(profile)
    return profile


def set_language(profile, language):
    profile["language"] = language
    save_profile(profile)
    return profile


def set_theme(profile, theme):
    profile["theme"] = theme
    save_profile(profile)
    return profile


def set_piece_set(profile, piece_set):
    profile["piece_set"] = piece_set
    save_profile(profile)
    return profile


def set_board_theme(profile, board_theme):
    profile["board_theme"] = board_theme
    save_profile(profile)
    return profile


def set_sound_set(profile, name):
    profile["sound_set"] = name if name in SOUND_CHOICES else DEFAULT_SOUND_SET
    save_profile(profile)
    return profile


def set_hint_enabled(profile, enabled):
    profile["hint_enabled"] = bool(enabled)
    save_profile(profile)
    return profile


def set_eval_depth(profile, depth):
    profile["eval_depth"] = depth if depth in EVAL_DEPTH_OPTIONS else DEFAULT_EVAL_DEPTH
    save_profile(profile)
    return profile


def set_analysis_depth(profile, depth):
    profile["analysis_depth"] = depth if depth in ANALYSIS_DEPTH_OPTIONS else DEFAULT_ANALYSIS_DEPTH
    save_profile(profile)
    return profile


VARIANT_STANDARD = "standard"
VARIANT_CHESS960 = "chess960"


def normalize_variant(variant):
    return VARIANT_CHESS960 if str(variant or "").lower() == "chess960" else VARIANT_STANDARD


def record_variant(record):
    return normalize_variant((record or {}).get("variant"))


def history_for_variant(profile, variant):
    wanted = normalize_variant(variant)
    return [
        record for record in (profile or {}).get("history", []) if record_variant(record) == wanted
    ]


def update_profile(profile, accuracy, pgn, variant=VARIANT_STANDARD):
    profile["total_games"] += 1
    profile["history"].append(
        {
            "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "accuracy": accuracy,
            "pgn": pgn[:200] + "..." if len(pgn) > 200 else pgn,
            "variant": normalize_variant(variant),
        }
    )
    if len(profile["history"]) > 20:
        profile["history"] = profile["history"][-20:]
    profile["latest_accuracy"] = accuracy
    save_profile(profile)
    return profile


def delete_history_records(profile, indices):
    """Forget several recorded games, keeping the rest of the history."""
    history = profile.get("history", [])
    valid = sorted({index for index in indices if 0 <= index < len(history)}, reverse=True)
    if not valid:
        return profile
    for index in valid:
        del history[index]
    profile["total_games"] = max(0, profile.get("total_games", 0) - len(valid))
    profile["latest_accuracy"] = history[-1]["accuracy"] if history else None
    save_profile(profile)
    return profile


def delete_history_record(profile, index):
    """Forget a single recorded game, keeping the rest of the history."""
    return delete_history_records(profile, [index])


def clear_history(profile):
    """Forget the recorded games but keep the profile itself.

    The account name, appearance and settings stay; only the accuracy history
    and the counters derived from it go.
    """
    profile["history"] = []
    profile["total_games"] = 0
    profile["latest_accuracy"] = None
    save_profile(profile)
    return profile


def get_avg_accuracy(profile, variant=None):
    records = profile["history"] if variant is None else history_for_variant(profile, variant)
    if not records:
        return None
    total = sum(h["accuracy"] for h in records)
    return total / len(records)
