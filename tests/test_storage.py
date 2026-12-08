import stat
from pathlib import Path

import pytest

from mini_todolist.models import Todo, TodoError
from mini_todolist.storage import load_todos, locked, save_todos

HEADER = "id,description,priority,status\n"


# --- missing / empty files ---------------------------------------------


def test_load_missing_file_returns_empty(csv_path: Path) -> None:
    assert not csv_path.exists()
    assert load_todos(csv_path) == []


def test_empty_file_is_treated_as_no_todos(csv_path: Path) -> None:
    csv_path.write_text("")
    assert load_todos(csv_path) == []


def test_header_only_file_is_treated_as_no_todos(csv_path: Path) -> None:
    csv_path.write_text(HEADER)
    assert load_todos(csv_path) == []


# --- malformed CSV -----------------------------------------------------


def test_missing_column_raises_todo_error(csv_path: Path) -> None:
    csv_path.write_text("id,description\n1,hello\n")
    with pytest.raises(TodoError, match="missing column"):
        load_todos(csv_path)


def test_non_integer_id_raises_todo_error(csv_path: Path) -> None:
    csv_path.write_text(HEADER + "abc,hello,low,open\n")
    with pytest.raises(TodoError, match="invalid id 'abc'"):
        load_todos(csv_path)


def test_short_row_raises_todo_error(csv_path: Path) -> None:
    csv_path.write_text(HEADER + "1,hello\n")
    with pytest.raises(TodoError, match="too few fields"):
        load_todos(csv_path)


def test_long_row_raises_todo_error(csv_path: Path) -> None:
    csv_path.write_text(HEADER + "1,hello,low,open,extra\n")
    with pytest.raises(TodoError, match="too many fields"):
        load_todos(csv_path)


def test_unknown_priority_raises_with_line_number(csv_path: Path) -> None:
    csv_path.write_text(HEADER + "1,hello,urgent,open\n")
    with pytest.raises(TodoError, match=r"line 2.*unknown priority 'urgent'"):
        load_todos(csv_path)


def test_unknown_status_raises_todo_error(csv_path: Path) -> None:
    csv_path.write_text(HEADER + "1,hello,low,blocked\n")
    with pytest.raises(TodoError, match="unknown status 'blocked'"):
        load_todos(csv_path)


def test_duplicate_ids_raise_todo_error(csv_path: Path) -> None:
    csv_path.write_text(HEADER + "1,a,low,open\n1,b,low,open\n")
    with pytest.raises(TodoError, match="duplicate id 1"):
        load_todos(csv_path)


def test_invalid_utf8_raises_todo_error(csv_path: Path) -> None:
    csv_path.write_bytes(b"id,description,priority,status\n1,caf\xe9,low,open\n")
    with pytest.raises(TodoError, match="not valid UTF-8"):
        load_todos(csv_path)


def test_utf8_bom_is_accepted(csv_path: Path) -> None:
    csv_path.write_bytes(b"\xef\xbb\xbfid,description,priority,status\n1,hello,low,open\n")
    assert load_todos(csv_path) == [Todo(1, "hello", "low", "open")]


# --- round trips -------------------------------------------------------


def test_save_then_load_round_trips(csv_path: Path) -> None:
    todos = [Todo(1, 'buy milk, "eggs", bread', "high", "open"), Todo(2, "done thing", "low", "done")]
    save_todos(csv_path, todos)
    assert load_todos(csv_path) == todos


def test_save_writes_header(csv_path: Path) -> None:
    save_todos(csv_path, [])
    assert csv_path.read_text() == HEADER


def test_save_creates_parent_directories(tmp_path: Path) -> None:
    path = tmp_path / "nested" / "dir" / "todos.csv"
    save_todos(path, [])
    assert path.exists()


def test_save_non_ascii_round_trips(csv_path: Path) -> None:
    save_todos(csv_path, [Todo(1, "café ☕", "low", "open")])
    assert load_todos(csv_path)[0].description == "café ☕"


def test_extra_columns_are_loaded_and_written_back(csv_path: Path) -> None:
    csv_path.write_text("id,description,priority,status,notes\n1,a,low,open,keep me\n")
    todos = load_todos(csv_path)
    assert todos[0].extra == {"notes": "keep me"}
    save_todos(csv_path, todos)
    assert csv_path.read_text().splitlines() == ["id,description,priority,status,notes", "1,a,low,open,keep me"]


def test_new_todo_without_extra_gets_empty_cell(csv_path: Path) -> None:
    save_todos(csv_path, [Todo(1, "a", "low", "open", {"notes": "n"}), Todo(2, "b", "low", "open")])
    assert csv_path.read_text().splitlines() == ["id,description,priority,status,notes", "1,a,low,open,n", "2,b,low,open,"]


# --- atomicity and permissions -----------------------------------------


def test_save_is_atomic_on_write_failure(csv_path: Path) -> None:
    save_todos(csv_path, [Todo(1, "original", "low", "open")])
    before = csv_path.read_text()
    with pytest.raises(AttributeError):
        save_todos(csv_path, [Todo(2, "boom", "low", "open"), None])  # type: ignore[list-item]
    assert csv_path.read_text() == before
    assert [p.name for p in csv_path.parent.iterdir()] == [csv_path.name]  # no stray temp file


def test_new_file_is_private(csv_path: Path) -> None:
    save_todos(csv_path, [Todo(1, "x", "low", "open")])
    assert stat.S_IMODE(csv_path.stat().st_mode) == 0o600


def test_existing_file_permissions_preserved(csv_path: Path) -> None:
    save_todos(csv_path, [Todo(1, "x", "low", "open")])
    csv_path.chmod(0o644)
    save_todos(csv_path, [Todo(1, "x", "low", "done")])
    assert stat.S_IMODE(csv_path.stat().st_mode) == 0o644


# --- locking -----------------------------------------------------------


def test_locked_creates_sidecar_lock_file(csv_path: Path) -> None:
    with locked(csv_path):
        pass
    assert csv_path.with_name(csv_path.name + ".lock").exists()


def test_locked_skips_when_directory_missing(tmp_path: Path) -> None:
    path = tmp_path / "missing" / "todos.csv"
    with locked(path):
        pass
    assert not path.parent.exists()
