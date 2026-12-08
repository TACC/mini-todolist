"""Domain model: the Todo record, its constants, and pure logic (no I/O)."""

import re
from dataclasses import dataclass, field

PRIORITIES = ("high", "medium", "low")
PRIORITY_RANK = {name: rank for rank, name in enumerate(PRIORITIES)}
STATUSES = ("open", "done")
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


def validate_description(raw: str) -> str:
    """Return `raw` stripped, or raise TodoError if it is empty or has control characters."""
    description = raw.strip()
    if not description:
        raise TodoError("description cannot be empty")
    if CONTROL_CHARS.search(description):
        raise TodoError("description cannot contain control characters (such as newlines)")
    return description


def next_id(todos: list[Todo]) -> int:
    """Return an unused id: one more than the current maximum (1 for no todos)."""
    return max((t.id for t in todos), default=0) + 1


def sort_todos(todos: list[Todo]) -> list[Todo]:
    """Return todos ordered by descending priority, then by id."""
    return sorted(todos, key=lambda t: (PRIORITY_RANK[t.priority], t.id))


def find_todo(todos: list[Todo], todo_id: int) -> Todo:
    """Return the todo with `todo_id`, or raise TodoError."""
    for todo in todos:
        if todo.id == todo_id:
            return todo
    raise TodoError(f"No todo with id {todo_id}")
