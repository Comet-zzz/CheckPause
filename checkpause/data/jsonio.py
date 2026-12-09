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


def _ensure_parent(path):
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)


def append_jsonl(path, entry):
    """Append one compact JSON line, creating the parent directory if needed."""
    _ensure_parent(path)
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False, separators=(",", ":")))
        handle.write("\n")


def write_jsonl_atomic(path, entries):
    """Rewrite a JSONL file atomically, keeping the platform line ending."""
    _ensure_parent(path)
    temp_path = path + ".tmp"
    try:
        with open(temp_path, "w", encoding="utf-8") as handle:
            for entry in entries:
                handle.write(json.dumps(entry, ensure_ascii=False, separators=(",", ":")))
                handle.write("\n")
        os.replace(temp_path, path)
    except OSError:
        with contextlib.suppress(OSError):
            os.unlink(temp_path)
        raise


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
