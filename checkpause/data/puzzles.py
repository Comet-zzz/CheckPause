import csv
import json
import math
import os
import re
import uuid
from datetime import UTC, datetime

import _checkpause_native

from checkpause.core.pgn import parse_pgn_game, pgn_game_text, scan_pgn_games
from checkpause.data.jsonio import (
    append_jsonl,
    read_json,
    read_jsonl,
    write_json_atomic,
    write_jsonl_atomic,
)
from checkpause.data.paths import DATA_DIR
from checkpause.resources import resource_path

_I64_MIN = -(2**63)
_I64_MAX = 2**63 - 1
_INT_STRING = re.compile(r"[+-]?[0-9](?:_?[0-9])*")


def _native():
    if _checkpause_native is None:
        raise RuntimeError("the _checkpause_native extension is required; build native/ first")
    return _checkpause_native


def _py_truthy(value):
    if value is None:
        return False
    if isinstance(value, bool):
        return value
    if isinstance(value, int | float):
        return value != 0
    if isinstance(value, str | list | dict):
        return bool(value)
    return True


def _py_str(value):
    if value is None:
        return "None"
    if isinstance(value, bool):
        return "True" if value else "False"
    if isinstance(value, str):
        return value
    if isinstance(value, int | float):
        return str(value)
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _py_int(value):
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value if _I64_MIN <= value <= _I64_MAX else None
    if isinstance(value, float):
        if not math.isfinite(value):
            return None
        truncated = int(value)
        return truncated if _I64_MIN <= truncated <= _I64_MAX else None
    if isinstance(value, str):
        text = value.strip()
        if not _INT_STRING.fullmatch(text):
            return None
        parsed = int(text)
        return parsed if _I64_MIN <= parsed <= _I64_MAX else None
    return None


def _stored_int(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if _I64_MIN <= value <= _I64_MAX else None
    if isinstance(value, str):
        return _py_int(value)
    return None


def _str_or_empty(value):
    return _py_str(value).strip() if _py_truthy(value) else ""


def _list_of_strings(value):
    return [_py_str(item) for item in value] if isinstance(value, list) else []


def _parse_timestamp(value):
    if value is None:
        return None
    text = value if isinstance(value, str) else _py_str(value)
    text = text.strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    return parsed.replace(tzinfo=UTC) if parsed.tzinfo is None else parsed


def _entry_key(entry):
    key = _str_or_empty(entry.get("key"))
    return key or _str_or_empty(entry.get("puzzle_id"))


PUZZLE_DIR = os.path.join(DATA_DIR, "puzzles")
INDEX_NAME = "index.json"
PROGRESS_NAME = "progress.json"
ATTEMPTS_NAME = "attempts.jsonl"
OUTBOX_NAME = "online_outbox.jsonl"

BUILTIN_PATH_PARTS = ("assets", "puzzles", "lichess_sample.jsonl")
BUILTIN_ID = "builtin-lichess-sample"
BUILTIN_SOURCE = "https://database.lichess.org/#puzzles"

MISTAKES_ID = "mistakes"

CSV_EXTENSIONS = {".csv"}
PGN_EXTENSIONS = {".pgn", ".txt"}


class PuzzleImportError(Exception):
    def __init__(self, code, detail=""):
        super().__init__(code)
        self.code = code
        self.detail = detail


def puzzle_dir():
    os.makedirs(PUZZLE_DIR, exist_ok=True)
    return PUZZLE_DIR


def _index_path(base_dir):
    return os.path.join(base_dir, INDEX_NAME)


def load_index(base_dir=None):
    base = base_dir or PUZZLE_DIR
    entries = read_json(_index_path(base), [])
    return entries if isinstance(entries, list) else []


def save_index(entries, base_dir=None):
    base = base_dir or puzzle_dir()
    write_json_atomic(_index_path(base), entries)


def _remove_index_entry(collection_id, base_dir):
    entries = load_index(base_dir)
    for index, meta in enumerate(entries):
        if isinstance(meta, dict) and meta.get("id") == collection_id:
            removed = entries.pop(index)
            save_index(entries, base_dir)
            return removed
    return None


def _progress_path(base_dir):
    return os.path.join(base_dir, PROGRESS_NAME)


def load_progress(base_dir=None):
    base = base_dir or PUZZLE_DIR
    progress = read_json(_progress_path(base), {})
    return progress if isinstance(progress, dict) else {}


def save_progress(progress, base_dir=None):
    base = base_dir or puzzle_dir()
    write_json_atomic(_progress_path(base), progress)


def solved_indices(collection_id, base_dir=None):
    progress = load_progress(base_dir)
    result = set()
    raw = progress.get(collection_id)
    if isinstance(raw, list):
        for value in raw:
            index = _py_int(value)
            if index is not None:
                result.add(index)
    return result


def mark_solved(collection_id, index, base_dir=None):
    if not collection_id:
        return
    base = base_dir or puzzle_dir()
    progress = load_progress(base)
    values = set()
    raw = progress.get(collection_id)
    if isinstance(raw, list):
        for value in raw:
            parsed = _py_int(value)
            if parsed is not None:
                values.add(parsed)
    values.add(int(index))
    progress[collection_id] = sorted(values)
    save_progress(progress, base)


def clear_progress(collection_id, base_dir=None):
    base = base_dir or PUZZLE_DIR
    progress = load_progress(base)
    if collection_id not in progress:
        return False
    del progress[collection_id]
    save_progress(progress, base)
    return True


def _collection_key_at(path, index):
    if index < 0:
        return None
    try:
        with open(path, "rb") as handle:
            position = 0
            for raw_line in handle:
                line = raw_line[:-1] if raw_line.endswith(b"\n") else raw_line
                line = line[:-1] if line.endswith(b"\r") else line
                if not line.strip():
                    continue
                if position == index:
                    try:
                        value = json.loads(line.decode("utf-8"))
                    except (UnicodeDecodeError, ValueError):
                        return None
                    return puzzle_key(value) if isinstance(value, dict) else None
                position += 1
    except OSError:
        return None
    return None


def solved_keys(collection, base_dir=None):
    """Solved puzzles by stable key, migrating legacy index progress once.

    Older builds stored positions in the collection. Re-importing a set or
    changing its order silently pointed those at different puzzles, so the
    first read converts them to puzzle ids (or the puzzle's own fen/moves when
    it has no id). An index that cannot be resolved is kept as-is rather than
    discarded, so a broken file never erases somebody's history.
    """
    collection_id = getattr(collection, "id", "")
    if not collection_id:
        return set()
    base = base_dir or PUZZLE_DIR
    progress = load_progress(base)
    raw = progress.get(collection_id)
    if not isinstance(raw, list):
        return set()

    keys = set()
    legacy = []
    for value in raw:
        if isinstance(value, str):
            if value:
                keys.add(value)
        else:
            index = _py_int(value)
            if index is not None:
                legacy.append(index)

    if legacy:
        collection_file = getattr(collection, "file", "") or ""
        unresolved = []
        for index in legacy:
            key = _collection_key_at(collection_file, index)
            if key:
                keys.add(key)
            else:
                unresolved.append(index)
        progress[collection_id] = sorted(keys) + unresolved
        save_progress(progress, base)
    return keys


def mark_solved_key(collection_id, key, base_dir=None):
    """Remember one solved puzzle by its stable key."""
    key = str(key or "").strip()
    if not collection_id or not key:
        return
    base = base_dir or puzzle_dir()
    progress = load_progress(base)
    values = set()
    legacy = []
    raw = progress.get(collection_id)
    if isinstance(raw, list):
        for value in raw:
            if isinstance(value, str):
                if value:
                    values.add(value)
            else:
                legacy.append(value)
    values.add(key)
    progress[collection_id] = sorted(values) + legacy
    save_progress(progress, base)


def attempts_path(base_dir=None):
    base = base_dir or PUZZLE_DIR
    return os.path.join(base, ATTEMPTS_NAME)


def load_attempts(base_dir=None, since=None):
    """Every recorded practice attempt, oldest first.

    Bad lines are skipped rather than dropping the whole history: one corrupt
    append should never erase the rest of a user's progress.
    """
    entries = [entry for entry in read_jsonl(attempts_path(base_dir)) if isinstance(entry, dict)]
    if since is None:
        return entries
    if since.tzinfo is None:
        since = since.replace(tzinfo=UTC)
    result = []
    for entry in entries:
        created = _parse_timestamp(entry.get("created_at"))
        if created is not None and created >= since:
            result.append(entry)
    return result


def record_attempt(
    puzzle,
    result,
    source_id="",
    duration_ms=0,
    hinted=False,
    rated=False,
    base_dir=None,
):
    """Append one practice attempt. A session is one row, not one wrong move."""
    if not isinstance(puzzle, dict):
        return None
    key = puzzle_key(puzzle)
    if not key:
        return None
    try:
        duration = max(0, int(duration_ms))
    except (TypeError, ValueError):
        duration = 0
    entry = {
        "key": key,
        "puzzle_id": _str_or_empty(puzzle.get("id")),
        "fen": _str_or_empty(puzzle.get("fen")),
        "moves": _list_of_strings(puzzle.get("moves")),
        "rating": _py_int(puzzle.get("rating")),
        "themes": _list_of_strings(puzzle.get("themes")),
        "opponent_first": _py_truthy(puzzle.get("opponent_first")),
        "source_id": str(source_id or ""),
        "result": "solved" if result == "solved" else "failed",
        "hinted": bool(hinted),
        "rated": bool(rated),
        "duration_ms": duration,
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    append_jsonl(attempts_path(base_dir or puzzle_dir()), entry)
    return entry


def clear_attempts(base_dir=None):
    _remove_quietly(attempts_path(base_dir))
    return True


# --- online outbox ---------------------------------------------------------
#
# An attempt is recorded locally first and then reported to the server. The
# report cannot be lost with the process: it is appended here before the first
# request and only removed once the server has accepted it (or rejected it as
# permanently unusable). Entries carry the account they belong to, so a shared
# machine cannot upload one person's attempts onto another account.


def outbox_path(base_dir=None):
    base = base_dir or PUZZLE_DIR
    return os.path.join(base, OUTBOX_NAME)


def _now_text():
    return datetime.now(UTC).isoformat(timespec="seconds")


def _outbox_entry(value, now):
    if not isinstance(value, dict):
        return None
    puzzle_id = _str_or_empty(value.get("puzzle_id"))
    result = value.get("result")
    if result not in ("solved", "failed"):
        return None
    client_attempt_id = _str_or_empty(value.get("client_attempt_id"))
    if not puzzle_id or not client_attempt_id:
        return None
    duration = _py_int(value.get("duration_ms"))
    return {
        "puzzle_id": puzzle_id,
        "result": result,
        "duration_ms": max(0, duration) if duration is not None else 0,
        "hinted": _py_truthy(value.get("hinted")),
        "rated": True if "rated" not in value else _py_truthy(value.get("rated")),
        "client_attempt_id": client_attempt_id[:64],
        "account": _str_or_empty(value.get("account")).lower(),
        "account_id": _str_or_empty(value.get("account_id")),
        "server_url": _str_or_empty(value.get("server_url")),
        "created_at": _str_or_empty(value.get("created_at")) or now,
    }


def _load_outbox_entries(path, now):
    entries = []
    seen = set()
    for value in read_jsonl(path):
        entry = _outbox_entry(value, now)
        if entry is None:
            continue
        attempt_id = entry["client_attempt_id"]
        if attempt_id in seen:
            continue
        seen.add(attempt_id)
        entries.append(entry)
    return entries


def load_outbox(base_dir=None):
    """Attempts still waiting to reach the server, oldest first."""
    return _load_outbox_entries(outbox_path(base_dir), _now_text())


def append_outbox(entry, base_dir=None):
    """Remember one attempt before trying to report it. Idempotent by id."""
    if not isinstance(entry, dict):
        return False
    path = outbox_path(base_dir or puzzle_dir())
    now = _now_text()
    payload = _outbox_entry(entry, now)
    if payload is None:
        return False
    entries = _load_outbox_entries(path, now)
    attempt_id = payload["client_attempt_id"]
    if any(item["client_attempt_id"] == attempt_id for item in entries):
        return False
    entries.append(payload)
    write_jsonl_atomic(path, entries)
    return True


def remove_outbox(client_attempt_id, base_dir=None):
    """Forget one attempt once the server has taken responsibility for it."""
    attempt_id = str(client_attempt_id or "").strip()
    if not attempt_id:
        return False
    path = outbox_path(base_dir)
    entries = _load_outbox_entries(path, _now_text())
    remaining = [item for item in entries if item["client_attempt_id"] != attempt_id]
    if len(remaining) == len(entries):
        return False
    write_jsonl_atomic(path, remaining)
    return True


def clear_outbox(base_dir=None):
    _remove_quietly(outbox_path(base_dir))
    return True


def attach_outbox_account_id(account_id, username="", base_dir=None):
    """Stamp queued attempts with the stable account id.

    Entries written before accounts carried an id only have the username, which
    a rename would invalidate. Once the id is known, stamp the matching entries
    so they still belong to the right account after a rename or on another
    device.
    """
    account_id = str(account_id or "").strip()
    if not account_id:
        return 0
    username = str(username or "").strip().lower()
    path = outbox_path(base_dir)
    entries = _load_outbox_entries(path, _now_text())
    changed = 0
    for entry in entries:
        if entry.get("account_id"):
            continue
        entry_account = entry.get("account") or ""
        if username:
            if entry_account != username:
                continue
        elif entry_account:
            continue
        entry["account_id"] = account_id
        changed += 1
    if changed:
        write_jsonl_atomic(path, entries)
    return changed


def mistake_puzzles(base_dir=None):
    """Failed puzzles whose latest attempt has not been solved since.

    A solved mistake must disappear here without affecting the puzzle itself.
    """
    latest = {}
    for order, entry in enumerate(read_jsonl(attempts_path(base_dir))):
        if not isinstance(entry, dict):
            continue
        key = _entry_key(entry)
        if key:
            latest[key] = (order, entry)

    result = []
    for _order, entry in sorted(latest.values(), key=lambda item: item[0], reverse=True):
        if entry.get("result") != "failed":
            continue
        fen = _str_or_empty(entry.get("fen"))
        moves = _list_of_strings(entry.get("moves"))
        if not fen or not moves:
            continue
        result.append(
            {
                "id": _str_or_empty(entry.get("puzzle_id")),
                "fen": fen,
                "moves": moves,
                "rating": entry.get("rating"),
                "themes": _list_of_strings(entry.get("themes")),
                "opponent_first": _py_truthy(entry.get("opponent_first")),
            }
        )
    return result


def puzzle_key(puzzle):
    if not isinstance(puzzle, dict):
        return ""
    puzzle_id = _str_or_empty(puzzle.get("id"))
    if puzzle_id:
        return puzzle_id
    fen = _str_or_empty(puzzle.get("fen"))
    moves = " ".join(_list_of_strings(puzzle.get("moves")))
    if not fen and not moves:
        return ""
    return f"{fen}|{moves}"


def list_collections(base_dir=None):
    base = base_dir or PUZZLE_DIR
    result = []
    if base_dir is None and not is_builtin_hidden(base):
        builtin = builtin_collection()
        if builtin is not None:
            result.append(builtin)
    for meta in load_index(base):
        if not isinstance(meta, dict):
            continue
        path = meta.get("file")
        if path and os.path.isfile(path):
            result.append(meta)
    return result


def is_builtin_hidden(base_dir=None):
    base = base_dir or PUZZLE_DIR
    for meta in load_index(base):
        if isinstance(meta, dict) and meta.get("id") == BUILTIN_ID and meta.get("hidden"):
            return True
    return False


def builtin_collection():
    path = resource_path(*BUILTIN_PATH_PARTS)
    if not os.path.isfile(path):
        return None
    return {
        "id": BUILTIN_ID,
        "name": "Lichess Sample",
        "file": path,
        "format": "jsonl",
        "builtin": True,
        "source": BUILTIN_SOURCE,
    }


def iter_lichess_csv(handle):
    reader = csv.DictReader(handle)
    for row in reader:
        fen = (row.get("FEN") or "").strip()
        moves = (row.get("Moves") or "").split()
        if not fen or not moves:
            continue
        yield {
            "id": (row.get("PuzzleId") or "").strip(),
            "fen": fen,
            "moves": moves,
            "rating": _stored_int(row.get("Rating")),
            "themes": (row.get("Themes") or "").split(),
            "opponent_first": True,
        }


def iter_pgn_puzzles(text):
    source = text or ""
    for scanned in scan_pgn_games(source):
        game = parse_pgn_game(pgn_game_text(source, scanned))
        if game is None:
            continue
        fen = (game.headers.get("FEN") or "").strip()
        moves = [move.uci() for move in game.mainline_moves()]
        if not fen or not moves:
            continue
        yield {
            "id": (game.headers.get("Event") or "").strip(),
            "fen": fen,
            "moves": moves,
            "rating": _stored_int(game.headers.get("Rating")),
            "themes": (game.headers.get("Themes") or "").split(),
            "opponent_first": False,
        }


def iter_puzzles(path):
    ext = os.path.splitext(path)[1].lower()
    if ext in CSV_EXTENSIONS:
        with open(path, encoding="utf-8-sig", errors="replace", newline="") as handle:
            yield from iter_lichess_csv(handle)
    elif ext in PGN_EXTENSIONS:
        with open(path, encoding="utf-8", errors="replace") as handle:
            yield from iter_pgn_puzzles(handle.read())
    else:
        raise PuzzleImportError("unsupported_format")


def _remove_quietly(path):
    try:
        if os.path.isfile(path):
            os.remove(path)
    except OSError:
        pass


def import_collection(path, name=None, progress=None, base_dir=None, should_stop=None):
    base = base_dir or puzzle_dir()
    os.makedirs(base, exist_ok=True)
    collection_id = uuid.uuid4().hex[:12]
    target = os.path.join(base, collection_id + ".jsonl")
    count = 0
    try:
        ext = os.path.splitext(path)[1].lower()
        progress_callback = progress if progress is not None else lambda _count: None
        stop_callback = should_stop if should_stop is not None else lambda: False
        native_count = None
        if ext == ".csv":
            try:
                native_count = _native().import_csv(
                    os.fsdecode(path),
                    target,
                    progress_callback,
                    stop_callback,
                )
            except UnicodeError:
                native_count = None
        elif ext in PGN_EXTENSIONS:
            try:
                native_count = _native().import_pgn(
                    os.fsdecode(path),
                    target,
                    progress_callback,
                    stop_callback,
                )
            except UnicodeError:
                native_count = None
        if native_count is not None:
            count = native_count
        else:
            _remove_quietly(target)
            count = _write_imported_puzzles(path, target, progress, should_stop)
    except RuntimeError as exc:
        if str(exc) == "cancelled":
            _remove_quietly(target)
            raise PuzzleImportError("cancelled") from exc
        _remove_quietly(target)
        raise PuzzleImportError("read_error", str(exc)) from exc
    except PuzzleImportError:
        _remove_quietly(target)
        raise
    except Exception as exc:
        _remove_quietly(target)
        raise PuzzleImportError("read_error", str(exc)) from exc
    if count == 0:
        _remove_quietly(target)
        raise PuzzleImportError("empty")
    meta = {
        "id": collection_id,
        "name": name or os.path.splitext(os.path.basename(path))[0],
        "file": target,
        "format": os.path.splitext(path)[1].lower().lstrip("."),
        "count": count,
        "source": path,
    }
    entries = load_index(base)
    entries.append(meta)
    save_index(entries, base)
    if progress is not None:
        progress(count)
    return meta


def _write_imported_puzzles(path, target, progress, should_stop):
    count = 0
    with open(target, "w", encoding="utf-8") as out:
        for puzzle in iter_puzzles(path):
            if should_stop is not None and should_stop():
                raise PuzzleImportError("cancelled")
            out.write(json.dumps(puzzle, ensure_ascii=False, separators=(",", ":")))
            out.write("\n")
            count += 1
            if progress is not None and count % 200 == 0:
                progress(count)
    return count


def delete_collection(collection_id, base_dir=None):
    base = base_dir or puzzle_dir()
    if collection_id == BUILTIN_ID:
        entries = load_index(base)
        keep = [
            meta
            for meta in entries
            if not (isinstance(meta, dict) and meta.get("id") == collection_id)
        ]
        keep.append({"id": BUILTIN_ID, "builtin": True, "hidden": True})
        save_index(keep, base)
        clear_progress(collection_id, base)
        return True
    removed = _remove_index_entry(collection_id, base)
    if removed is None:
        return False
    clear_progress(collection_id, base)
    if isinstance(removed, dict):
        _remove_quietly(removed.get("file"))
    return True


class PuzzleCollection:
    """Lazy reader over a JSONL puzzle collection."""

    def __init__(self, meta):
        self.meta = dict(meta)
        self.id = self.meta.get("id", "")
        self.name = self.meta.get("name", "")
        self.file = self.meta.get("file", "")
        self.builtin = bool(self.meta.get("builtin"))
        self._reader = None
        self._reader_failed = False

    def _native_reader(self):
        if self._reader is not None or self._reader_failed:
            return self._reader
        if not self.file:
            self._reader_failed = True
            return None
        self._reader = _native().PuzzleReader(self.file)
        return self._reader

    @property
    def count(self):
        value = self.meta.get("count")
        if value is not None:
            return int(value)
        reader = self._native_reader()
        return reader.count() if reader is not None else 0

    def get(self, index):
        reader = self._native_reader()
        if reader is None:
            return None
        line = reader.line(index)
        if line is None:
            return None
        try:
            puzzle = json.loads(line)
        except ValueError:
            return None
        return puzzle if isinstance(puzzle, dict) else None

    def iter_from(self, start=0):
        """Walk entries with one open file handle instead of one per puzzle."""
        reader = self._native_reader()
        if reader is None:
            return
        index = max(0, int(start))
        while True:
            batch = reader.read_range(index, 512)
            if not batch:
                return
            for index, line in batch:
                try:
                    puzzle = json.loads(line)
                except ValueError:
                    continue
                if isinstance(puzzle, dict):
                    yield index, puzzle
            index = batch[-1][0] + 1


class PuzzleListCollection(PuzzleCollection):
    """In-memory collection for puzzles derived from local attempts."""

    def __init__(self, meta, puzzles):
        super().__init__(meta)
        self._puzzles = [item for item in puzzles if isinstance(item, dict)]

    @property
    def count(self):
        return len(self._puzzles)

    def get(self, index):
        if 0 <= index < len(self._puzzles):
            return self._puzzles[index]
        return None

    def iter_from(self, start=0):
        for index in range(max(0, int(start)), len(self._puzzles)):
            yield index, self._puzzles[index]
