import contextlib
import json
import os
from datetime import UTC, datetime


def _backup_corrupt(path):
    """Keep a broken JSON file instead of letting the next save erase it."""
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S")
    with contextlib.suppress(OSError):
        os.replace(path, f"{path}.corrupt-{stamp}")


def read_json(path, default):
    if not os.path.isfile(path):
        return default
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except ValueError:
        _backup_corrupt(path)
        return default
    except OSError:
        return default


def read_jsonl(path):
    if not os.path.isfile(path):
        return []
    entries = []
    with open(path, "rb") as handle:
        for line in handle:
            if not line.strip():
                continue
            try:
                entries.append(json.loads(line.decode("utf-8")))
            except (UnicodeDecodeError, ValueError):
                continue
    return entries


def write_json_atomic(path, data):
    text = json.dumps(data, ensure_ascii=False, indent=2)
    temp_path = path + ".tmp"
    try:
        with open(temp_path, "w", encoding="utf-8", newline="") as handle:
            handle.write(text)
        os.replace(temp_path, path)
    except OSError:
        with contextlib.suppress(OSError):
            os.unlink(temp_path)
        raise
