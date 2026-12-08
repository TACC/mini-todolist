import subprocess
import sys
from pathlib import Path

import pytest

from mini_todolist import Todo, load_todos, main, save_todos


@pytest.fixture
def csv_path(tmp_path: Path) -> Path:
    return tmp_path / "todos.csv"


def run(csv_path: Path, *args: str) -> int:
    return main(["--path", str(csv_path), *args])


# --- add ---------------------------------------------------------------


def test_add_creates_todo_with_defaults(csv_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(csv_path, "add", "Write slides") == 0
    assert capsys.readouterr().out == "Added #1: Write slides (low)\n"
    assert load_todos(csv_path) == [Todo(1, "Write slides", "low", "open")]


def test_add_with_priority_and_incrementing_ids(csv_path: Path) -> None:
    run(csv_path, "add", "first", "-p", "high")
    run(csv_path, "add", "second", "--priority", "medium")
    assert load_todos(csv_path) == [
        Todo(1, "first", "high", "open"),
        Todo(2, "second", "medium", "open"),
    ]


def test_add_rejects_invalid_priority(csv_path: Path) -> None:
    with pytest.raises(SystemExit) as exc:
        run(csv_path, "add", "x", "-p", "urgent")
    assert exc.value.code == 2


def test_add_preserves_commas_and_quotes_in_description(csv_path: Path) -> None:
    run(csv_path, "add", 'buy milk, "eggs", bread')
    assert load_todos(csv_path)[0].description == 'buy milk, "eggs", bread'


def test_add_creates_parent_directories(tmp_path: Path) -> None:
    path = tmp_path / "nested" / "dir" / "todos.csv"
    assert run(path, "add", "x") == 0
    assert path.exists()


# --- list --------------------------------------------------------------


def test_list_sorted_by_priority_then_id(csv_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run(csv_path, "add", "low one")
    run(csv_path, "add", "high one", "-p", "high")
    run(csv_path, "add", "medium one", "-p", "medium")
    run(csv_path, "add", "high two", "-p", "high")
    capsys.readouterr()

    assert run(csv_path, "list") == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].split() == ["ID", "Status", "Priority", "Description"]
    assert set(lines[1]) <= {"-", " "}
    descriptions = [line.split(maxsplit=3)[3] for line in lines[2:]]
    assert descriptions == ["high one", "high two", "medium one", "low one"]


def test_list_empty_file_reports_no_todos(csv_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    save_todos(csv_path, [])
    assert run(csv_path, "list") == 0
    assert capsys.readouterr().out == "No todos.\n"


# --- priority ----------------------------------------------------------


def test_priority_changes_priority(csv_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run(csv_path, "add", "x")
    capsys.readouterr()
    assert run(csv_path, "priority", "1", "high") == 0
    assert capsys.readouterr().out == "Set #1 priority to high\n"
    assert load_todos(csv_path)[0].priority == "high"


def test_priority_unknown_id_errors(csv_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run(csv_path, "add", "x")
    capsys.readouterr()
    assert run(csv_path, "priority", "99", "high") == 1
    assert capsys.readouterr().err == "error: No todo with id 99\n"


# --- done / reopen -----------------------------------------------------


def test_done_marks_todo_done(csv_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run(csv_path, "add", "x")
    run(csv_path, "add", "y")
    capsys.readouterr()
    assert run(csv_path, "done", "1") == 0
    assert capsys.readouterr().out == "Marked #1 as done\n"
    statuses = {t.id: t.status for t in load_todos(csv_path)}
    assert statuses == {1: "done", 2: "open"}


def test_done_unknown_id_errors(csv_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(csv_path, "done", "1") == 1
    assert "No todo with id 1" in capsys.readouterr().err


def test_reopen_marks_todo_open(csv_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run(csv_path, "add", "x")
    run(csv_path, "done", "1")
    capsys.readouterr()
    assert run(csv_path, "reopen", "1") == 0
    assert capsys.readouterr().out == "Reopened #1\n"
    assert load_todos(csv_path)[0].status == "open"


def test_reopen_unknown_id_errors(csv_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(csv_path, "reopen", "5") == 1
    assert "No todo with id 5" in capsys.readouterr().err


# --- missing CSV -------------------------------------------------------


def test_load_missing_file_returns_empty(csv_path: Path) -> None:
    assert not csv_path.exists()
    assert load_todos(csv_path) == []


def test_list_missing_file_does_not_create_it(csv_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(csv_path, "list") == 0
    assert capsys.readouterr().out == "No todos.\n"
    assert not csv_path.exists()


def test_add_creates_missing_file_with_header(csv_path: Path) -> None:
    run(csv_path, "add", "x")
    assert csv_path.read_text().splitlines()[0] == "id,description,priority,status"


# --- malformed CSV -----------------------------------------------------


def test_empty_file_is_treated_as_no_todos(csv_path: Path) -> None:
    csv_path.write_text("")
    assert load_todos(csv_path) == []


def test_header_only_file_is_treated_as_no_todos(csv_path: Path) -> None:
    csv_path.write_text("id,description,priority,status\n")
    assert load_todos(csv_path) == []


def test_missing_column_raises_key_error(csv_path: Path) -> None:
    csv_path.write_text("id,description\n1,hello\n")
    with pytest.raises(KeyError):
        load_todos(csv_path)


def test_non_integer_id_raises_value_error(csv_path: Path) -> None:
    csv_path.write_text("id,description,priority,status\nabc,hello,low,open\n")
    with pytest.raises(ValueError):
        load_todos(csv_path)


def test_short_row_loads_with_none_fields(csv_path: Path) -> None:
    # csv.DictReader fills missing trailing fields with None; load_todos doesn't validate them.
    csv_path.write_text("id,description,priority,status\n1,hello\n")
    todos = load_todos(csv_path)
    assert todos[0].priority is None


def test_unknown_priority_in_file_breaks_list(csv_path: Path) -> None:
    csv_path.write_text("id,description,priority,status\n1,hello,urgent,open\n")
    with pytest.raises(KeyError):
        run(csv_path, "list")


# --- CLI integration ---------------------------------------------------


def test_cli_end_to_end(csv_path: Path) -> None:
    def cli(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-c", "import sys; from mini_todolist import main; sys.exit(main())", "--path", str(csv_path), *args],
            capture_output=True,
            text=True,
        )

    assert cli("add", "ship it", "-p", "high").returncode == 0
    assert cli("done", "1").returncode == 0
    listing = cli("list")
    assert listing.returncode == 0
    assert "ship it" in listing.stdout and "done" in listing.stdout
    bad = cli("done", "42")
    assert bad.returncode == 1
    assert "No todo with id 42" in bad.stderr
