"""A minimal todo list command-line tool backed by a CSV file."""

import argparse
import csv
import os
import re
import shutil
import sys
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

try:
    import fcntl
except ImportError:  # not available on Windows; locking is skipped there
    fcntl = None

DEFAULT_PATH = Path.home() / ".mini-todolist.csv"
PRIORITIES = ("high", "medium", "low")
PRIORITY_RANK = {name: rank for rank, name in enumerate(PRIORITIES)}
STATUSES = ("open", "done")
FIELDS = ("id", "description", "priority", "status")
CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f-\x9f]")


class TodoError(Exception):
    """Raised for user-facing errors such as an unknown todo id."""


@dataclass
class Todo:
    id: int
    description: str
    priority: str
    status: str = "open"
    # Columns in the CSV that this tool doesn't know about; preserved on rewrite.
    extra: dict[str, str] = field(default_factory=dict)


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


def find_todo(todos: list[Todo], todo_id: int) -> Todo:
    """Return the todo with `todo_id`, or raise TodoError."""
    for todo in todos:
        if todo.id == todo_id:
            return todo
    raise TodoError(f"No todo with id {todo_id}")


def cmd_add(args: argparse.Namespace) -> None:
    description = args.description.strip()
    if not description:
        raise TodoError("description cannot be empty")
    if CONTROL_CHARS.search(description):
        raise TodoError("description cannot contain control characters (such as newlines)")
    args.path.parent.mkdir(parents=True, exist_ok=True)
    with locked(args.path):
        todos = load_todos(args.path)
        next_id = max((t.id for t in todos), default=0) + 1
        todo = Todo(id=next_id, description=description, priority=args.priority)
        todos.append(todo)
        save_todos(args.path, todos)
    print(f"Added #{todo.id}: {todo.description} ({todo.priority})")


def cmd_list(args: argparse.Namespace) -> None:
    todos = load_todos(args.path)
    if not todos:
        print("No todos.")
        return
    ordered = sorted(todos, key=lambda t: (PRIORITY_RANK[t.priority], t.id))
    print(format_table(ordered))


def format_table(todos: list[Todo]) -> str:
    """Render todos as an aligned text table with a header row."""
    headers = ("ID", "Status", "Priority", "Description")
    # Escape control characters so a hand-edited CSV can't inject terminal escape codes or break rows.
    rows = [(str(t.id), t.status, t.priority, CONTROL_CHARS.sub(lambda m: f"\\x{ord(m.group()):02x}", t.description)) for t in todos]
    widths = [max(len(row[i]) for row in [headers, *rows]) for i in range(len(headers))]

    def line(cells: tuple[str, ...]) -> str:
        # Right-align the ID column; left-align everything else.
        parts = [cell.rjust(w) if i == 0 else cell.ljust(w) for i, (cell, w) in enumerate(zip(cells, widths))]
        return "  ".join(parts).rstrip()

    separator = "  ".join("-" * w for w in widths)
    return "\n".join([line(headers), separator, *(line(r) for r in rows)])


def cmd_priority(args: argparse.Namespace) -> None:
    with locked(args.path):
        todos = load_todos(args.path)
        todo = find_todo(todos, args.id)
        todo.priority = args.priority
        save_todos(args.path, todos)
    print(f"Set #{todo.id} priority to {todo.priority}")


def set_status(args: argparse.Namespace, status: str) -> Todo:
    with locked(args.path):
        todos = load_todos(args.path)
        todo = find_todo(todos, args.id)
        todo.status = status
        save_todos(args.path, todos)
    return todo


def cmd_done(args: argparse.Namespace) -> None:
    todo = set_status(args, "done")
    print(f"Marked #{todo.id} as done")


def cmd_reopen(args: argparse.Namespace) -> None:
    todo = set_status(args, "open")
    print(f"Reopened #{todo.id}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mini-todolist", description="A minimal todo list.")
    parser.add_argument(
        "--path",
        type=lambda value: Path(value).expanduser(),
        default=DEFAULT_PATH,
        help=f"CSV file to store todos (default: {DEFAULT_PATH})",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_add = sub.add_parser("add", help="add a new todo")
    p_add.add_argument("description", help="what needs doing")
    p_add.add_argument("-p", "--priority", choices=PRIORITIES, default="low", help="default: low")
    p_add.set_defaults(func=cmd_add)

    p_list = sub.add_parser("list", help="list todos by descending priority")
    p_list.set_defaults(func=cmd_list)

    p_prio = sub.add_parser("priority", help="change a todo's priority")
    p_prio.add_argument("id", type=int, help="todo id")
    p_prio.add_argument("priority", choices=PRIORITIES)
    p_prio.set_defaults(func=cmd_priority)

    p_done = sub.add_parser("done", help="mark a todo as done")
    p_done.add_argument("id", type=int, help="todo id")
    p_done.set_defaults(func=cmd_done)

    p_reopen = sub.add_parser("reopen", help="mark a todo as open again")
    p_reopen.add_argument("id", type=int, help="todo id")
    p_reopen.set_defaults(func=cmd_reopen)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        args.func(args)
    except (TodoError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0
