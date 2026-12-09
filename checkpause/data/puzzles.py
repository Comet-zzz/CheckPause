import array
import csv
import json
import os
import uuid
from datetime import UTC, datetime

from checkpause.core.pgn import parse_pgn_game, pgn_game_text, scan_pgn_games

try:
    import _checkpause_native
except ImportError:
    _checkpause_native = None

from checkpause.data.jsonio import read_json, write_json_atomic
from checkpause.data.paths import DATA_DIR
from checkpause.resources import resource_path


def _native():
    if _checkpause_native is None:
        raise RuntimeError("the _checkpause_native extension is required; build native/ first")
    return _checkpause_native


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
    data = read_json(_index_path(base), [])
    return data if isinstance(data, list) else []


def save_index(entries, base_dir=None):
    base = base_dir or puzzle_dir()
    write_json_atomic(_index_path(base), entries)


def _progress_path(base_dir):
    return os.path.join(base_dir, PROGRESS_NAME)


def load_progress(base_dir=None):
    base = base_dir or PUZZLE_DIR
    data = read_json(_progress_path(base), {})
    return data if isinstance(data, dict) else {}


def save_progress(progress, base_dir=None):
    base = base_dir or puzzle_dir()
    write_json_atomic(_progress_path(base), progress)


def solved_indices(collection_id, base_dir=None):
    raw = load_progress(base_dir).get(collection_id)
    if not isinstance(raw, list):
        return set()
    result = set()
    for value in raw:
        try:
            result.add(int(value))
        except (TypeError, ValueError):
            continue
    return result


def mark_solved(collection_id, index, base_dir=None):
    if not collection_id:
        return
    progress = load_progress(base_dir)
    raw = progress.get(collection_id)
    values = set()
    if isinstance(raw, list):
        for value in raw:
            try:
                values.add(int(value))
            except (TypeError, ValueError):
                continue
    values.add(int(index))
    progress[collection_id] = sorted(values)
    save_progress(progress, base_dir)


def clear_progress(collection_id, base_dir=None):
    progress = load_progress(base_dir)
    if collection_id in progress:
        del progress[collection_id]
        save_progress(progress, base_dir)
        return True
    return False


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
    progress = load_progress(base_dir)
    raw = progress.get(collection_id)
    if not isinstance(raw, list):
        return set()
    keys = set()
    legacy = []
    unresolved = []
    for value in raw:
        if isinstance(value, str):
            if value:
                keys.add(value)
            continue
        try:
            legacy.append(int(value))
        except (TypeError, ValueError):
            continue
    for index in legacy:
        try:
            puzzle = collection.get(index)
        except Exception:
            puzzle = None
        key = puzzle_key(puzzle)
        if key:
            keys.add(key)
        else:
            unresolved.append(index)
    if legacy:
        progress[collection_id] = sorted(keys) + sorted(unresolved)
        save_progress(progress, base_dir)
    return keys


def mark_solved_key(collection_id, key, base_dir=None):
    """Remember one solved puzzle by its stable key."""
    key = str(key or "").strip()
    if not collection_id or not key:
        return
    progress = load_progress(base_dir)
    raw = progress.get(collection_id)
    values = set()
    legacy = []
    if isinstance(raw, list):
        for value in raw:
            if isinstance(value, str):
                if value:
                    values.add(value)
            else:
                legacy.append(value)
    values.add(key)
    progress[collection_id] = sorted(values) + legacy
    save_progress(progress, base_dir)


def attempts_path(base_dir=None):
    base = base_dir or PUZZLE_DIR
    return os.path.join(base, ATTEMPTS_NAME)


def load_attempts(base_dir=None, since=None):
    """Every recorded practice attempt, oldest first.

    Bad lines are skipped rather than dropping the whole history: one corrupt
    append should never erase the rest of a user's progress.
    """
    since_text = since.isoformat() if since is not None else None
    return json.loads(_native().load_attempts(attempts_path(base_dir), since_text))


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
    try:
        duration = max(0, int(duration_ms))
    except (TypeError, ValueError):
        duration = 0
    payload = _native().record_attempt(
        attempts_path(base_dir or puzzle_dir()),
        json.dumps(puzzle, ensure_ascii=False),
        "solved" if result == "solved" else "failed",
        str(source_id or ""),
        duration,
        bool(hinted),
        bool(rated),
        datetime.now(UTC).isoformat(timespec="seconds"),
    )
    return json.loads(payload) if payload is not None else None


def clear_attempts(base_dir=None):
    return _native().clear_attempts(attempts_path(base_dir))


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


def load_outbox(base_dir=None):
    """Attempts still waiting to reach the server, oldest first."""
    return json.loads(_native().load_outbox(outbox_path(base_dir), _now_text()))


def append_outbox(entry, base_dir=None):
    """Remember one attempt before trying to report it. Idempotent by id."""
    if not isinstance(entry, dict):
        return False
    return _native().append_outbox(
        outbox_path(base_dir or puzzle_dir()),
        json.dumps(entry, ensure_ascii=False),
        _now_text(),
    )


def remove_outbox(client_attempt_id, base_dir=None):
    """Forget one attempt once the server has taken responsibility for it."""
    return _native().remove_outbox(
        outbox_path(base_dir),
        str(client_attempt_id or "").strip(),
        _now_text(),
    )


def clear_outbox(base_dir=None):
    return _native().clear_outbox(outbox_path(base_dir))


def attach_outbox_account_id(account_id, username="", base_dir=None):
    """Stamp queued attempts with the stable account id.

    Entries written before accounts carried an id only have the username, which
    a rename would invalidate. Once the id is known, stamp the matching entries
    so they still belong to the right account after a rename or on another
    device.
    """
    return _native().attach_outbox_account_id(
        outbox_path(base_dir),
        str(account_id or "").strip(),
        str(username or ""),
        _now_text(),
    )


def attempt_summary(base_dir=None, days=None, now=None):
    """Aggregate practice history for the puzzle profile.

    Counts are kept in two shapes on purpose: attempts mirror how much someone
    practised, while unique keys describe how many different puzzles they met.
    The UI shows both, because 30 tries on 3 puzzles is not 30 puzzles learned.
    """
    now = now or datetime.now(UTC)
    return json.loads(
        _native().attempt_summary(
            attempts_path(base_dir),
            now.isoformat(),
            days if days else None,
        )
    )


def mistake_puzzles(base_dir=None):
    """Failed puzzles whose latest attempt has not been solved since.

    A solved mistake must disappear here without affecting the puzzle itself.
    """
    return json.loads(_native().mistake_puzzles(attempts_path(base_dir)))


def puzzle_key(puzzle):
    if not isinstance(puzzle, dict):
        return ""
    puzzle_id = str(puzzle.get("id") or "").strip()
    if puzzle_id:
        return puzzle_id
    fen = str(puzzle.get("fen") or "").strip()
    moves = " ".join(str(move) for move in (puzzle.get("moves") or []))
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


def _to_int(value):
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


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
            "rating": _to_int(row.get("Rating")),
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
            "rating": _to_int(game.headers.get("Rating")),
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
        if ext == ".csv" and _checkpause_native is not None:
            try:
                native_count = _checkpause_native.import_csv(
                    os.fsdecode(path),
                    target,
                    progress_callback,
                    stop_callback,
                )
            except UnicodeError:
                native_count = None
        elif (
            ext in PGN_EXTENSIONS
            and _checkpause_native is not None
            and hasattr(_checkpause_native, "import_pgn")
        ):
            try:
                native_count = _checkpause_native.import_pgn(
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
    entries = load_index(base)
    keep = []
    removed = None
    for meta in entries:
        if isinstance(meta, dict) and meta.get("id") == collection_id:
            removed = meta
            continue
        keep.append(meta)
    if collection_id == BUILTIN_ID:
        keep.append({"id": BUILTIN_ID, "builtin": True, "hidden": True})
        save_index(keep, base)
        clear_progress(collection_id, base)
        return True
    if removed is None:
        return False
    save_index(keep, base)
    clear_progress(collection_id, base)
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
        self._offsets = None
        self._reader = None
        self._reader_failed = False

    def _native_reader(self):
        if self._reader is not None or self._reader_failed:
            return self._reader
        if (
            _checkpause_native is None
            or not hasattr(_checkpause_native, "PuzzleReader")
            or not self.file
        ):
            self._reader_failed = True
            return None
        try:
            self._reader = _checkpause_native.PuzzleReader(self.file)
        except (OSError, TypeError, ValueError):
            self._reader_failed = True
            return None
        return self._reader

    @property
    def count(self):
        value = self.meta.get("count")
        if value is not None:
            return int(value)
        reader = self._native_reader()
        if reader is not None:
            return reader.count()
        if self._offsets is None:
            self._build_offsets()
        return len(self._offsets)

    def _build_offsets(self):
        offsets = array.array("q")
        if not self.file or not os.path.isfile(self.file):
            self._offsets = offsets
            return
        with open(self.file, "rb") as handle:
            while True:
                position = handle.tell()
                line = handle.readline()
                if not line:
                    break
                if line.strip():
                    offsets.append(position)
        self._offsets = offsets

    def get(self, index):
        reader = self._native_reader()
        if reader is not None:
            line = reader.line(index)
            if line is None:
                return None
            try:
                puzzle = json.loads(line)
            except ValueError:
                return None
            return puzzle if isinstance(puzzle, dict) else None
        if self._offsets is None:
            self._build_offsets()
        if index < 0 or index >= len(self._offsets):
            return None
        with open(self.file, "rb") as handle:
            handle.seek(self._offsets[index])
            line = handle.readline()
        if not line:
            return None
        try:
            puzzle = json.loads(line.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return None
        return puzzle if isinstance(puzzle, dict) else None

    def iter_from(self, start=0):
        """Walk entries with one open file handle instead of one per puzzle."""
        start = max(0, int(start))
        reader = self._native_reader()
        if reader is not None:
            index = start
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
        if self._offsets is None:
            self._build_offsets()
        if not self.file:
            return
        with open(self.file, "rb") as handle:
            for index in range(start, len(self._offsets)):
                handle.seek(self._offsets[index])
                line = handle.readline()
                try:
                    puzzle = json.loads(line.decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    continue
                if isinstance(puzzle, dict):
                    yield index, puzzle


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
