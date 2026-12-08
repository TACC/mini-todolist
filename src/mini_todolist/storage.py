"""CSV persistence: loading, atomic saving, and locking of the todo file."""

import csv
import os
import shutil
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from mini_todolist.models import PRIORITIES, PRIORITY_RANK, STATUSES, Todo, TodoError

try:
    import fcntl
except ImportError:  # not available on Windows; locking is skipped there
    fcntl = None

DEFAULT_PATH = Path.home() / ".mini-todolist.csv"
FIELDS = ("id", "description", "priority", "status")


def load_todos(path: Path) -> list[Todo]:
    """Read all todos from the CSV at `path`; a missing file means no todos.

    Raises TodoError if the file is malformed (missing column, bad id, unknown
    priority or status, wrong number of fields, duplicate id, invalid UTF-8).
    """
    if not path.exists():
        return []
    todos: list[Todo] = []
    seen_ids: set[int] = set()
    try:
        with path.open(newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames is None:
                return []
            missing = [c for c in FIELDS if c not in reader.fieldnames]
            if missing:
                raise TodoError(f"{path}: missing column(s): {', '.join(missing)}")
            extra_cols = [c for c in reader.fieldnames if c not in FIELDS]
            for row in reader:
                where = f"{path}, line {reader.line_num}"
                if None in row:
                    raise TodoError(f"{where}: too many fields")
                if any(v is None for v in row.values()):
                    raise TodoError(f"{where}: too few fields")
                try:
                    todo_id = int(row["id"])
                except ValueError:
                    raise TodoError(f"{where}: invalid id {row['id']!r}") from None
                if todo_id in seen_ids:
                    raise TodoError(f"{where}: duplicate id {todo_id}")
                if row["priority"] not in PRIORITY_RANK:
                    raise TodoError(f"{where}: unknown priority {row['priority']!r} (expected one of {', '.join(PRIORITIES)})")
                if row["status"] not in STATUSES:
                    raise TodoError(f"{where}: unknown status {row['status']!r} (expected one of {', '.join(STATUSES)})")
                seen_ids.add(todo_id)
                todos.append(
                    Todo(
                        id=todo_id,
                        description=row["description"],
                        priority=row["priority"],
                        status=row["status"],
                        extra={c: row[c] for c in extra_cols},
                    )
                )
    except UnicodeDecodeError as e:
        raise TodoError(f"{path}: not valid UTF-8 ({e.reason})") from None
    return todos


def save_todos(path: Path, todos: list[Todo]) -> None:
    """Write all todos to the CSV at `path`, replacing its contents atomically.

    Data goes to a temp file in the same directory first, so a crash or write
    error never leaves a truncated CSV behind.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    extra_cols = list(dict.fromkeys(k for t in todos for k in t.extra))
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=[*FIELDS, *extra_cols])
            writer.writeheader()
            for todo in todos:
                writer.writerow({**todo.extra, "id": todo.id, "description": todo.description, "priority": todo.priority, "status": todo.status})
            f.flush()
            os.fsync(f.fileno())
        if path.exists():
            shutil.copymode(path, tmp)  # keep the existing file's permissions (new files stay 0600)
        tmp.replace(path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


@contextmanager
def locked(path: Path) -> Iterator[None]:
    """Hold an exclusive lock around a read-modify-write of `path`.

    Uses a sidecar `<name>.lock` file. Skipped where fcntl is unavailable or the
    directory doesn't exist yet (nothing to race on).
    """
    if fcntl is None or not path.parent.exists():
        yield
        return
    with path.with_name(path.name + ".lock").open("a") as lock_file:
        fcntl.flock(lock_file, fcntl.LOCK_EX)
        yield  # the lock is released when the file is closed
