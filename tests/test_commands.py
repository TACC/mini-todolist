import stat
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from mini_todolist import Todo, TodoError, load_todos, main, save_todos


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


def test_missing_column_raises_todo_error(csv_path: Path) -> None:
    csv_path.write_text("id,description\n1,hello\n")
    with pytest.raises(TodoError, match="missing column"):
        load_todos(csv_path)


def test_non_integer_id_raises_todo_error(csv_path: Path) -> None:
    csv_path.write_text("id,description,priority,status\nabc,hello,low,open\n")
    with pytest.raises(TodoError, match="invalid id 'abc'"):
        load_todos(csv_path)


def test_short_row_raises_todo_error(csv_path: Path) -> None:
    csv_path.write_text("id,description,priority,status\n1,hello\n")
    with pytest.raises(TodoError, match="too few fields"):
        load_todos(csv_path)


def test_long_row_raises_todo_error(csv_path: Path) -> None:
    csv_path.write_text("id,description,priority,status\n1,hello,low,open,extra\n")
    with pytest.raises(TodoError, match="too many fields"):
        load_todos(csv_path)


def test_unknown_priority_in_file_errors_cleanly(csv_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    csv_path.write_text("id,description,priority,status\n1,hello,urgent,open\n")
    assert run(csv_path, "list") == 1
    err = capsys.readouterr().err
    assert err.startswith("error: ") and "unknown priority 'urgent'" in err and "line 2" in err


def test_unknown_status_in_file_errors_cleanly(csv_path: Path) -> None:
    csv_path.write_text("id,description,priority,status\n1,hello,low,blocked\n")
    assert run(csv_path, "list") == 1


def test_duplicate_ids_in_file_error(csv_path: Path) -> None:
    csv_path.write_text("id,description,priority,status\n1,a,low,open\n1,b,low,open\n")
    with pytest.raises(TodoError, match="duplicate id 1"):
        load_todos(csv_path)


def test_bad_row_blocks_add_without_modifying_file(csv_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    content = "id,description,priority,status\nx,a,low,open\n"
    csv_path.write_text(content)
    assert run(csv_path, "add", "new") == 1
    assert csv_path.read_text() == content


def test_path_is_directory_errors_cleanly(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--path", str(tmp_path), "list"]) == 1
    assert capsys.readouterr().err.startswith("error: ")


def test_invalid_utf8_errors_cleanly(csv_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    csv_path.write_bytes(b"id,description,priority,status\n1,caf\xe9,low,open\n")
    assert run(csv_path, "list") == 1
    assert "not valid UTF-8" in capsys.readouterr().err


def test_utf8_bom_is_accepted(csv_path: Path) -> None:
    csv_path.write_bytes(b"\xef\xbb\xbfid,description,priority,status\n1,hello,low,open\n")
    assert load_todos(csv_path) == [Todo(1, "hello", "low", "open")]


# --- robustness fixes --------------------------------------------------


def test_extra_columns_survive_rewrite(csv_path: Path) -> None:
    csv_path.write_text("id,description,priority,status,notes\n1,a,low,open,keep me\n")
    assert run(csv_path, "done", "1") == 0
    assert csv_path.read_text().splitlines() == ["id,description,priority,status,notes", "1,a,low,done,keep me"]


def test_add_to_file_with_extra_column(csv_path: Path) -> None:
    csv_path.write_text("id,description,priority,status,notes\n1,a,low,open,keep me\n")
    run(csv_path, "add", "b")
    assert csv_path.read_text().splitlines() == ["id,description,priority,status,notes", "1,a,low,open,keep me", "2,b,low,open,"]


def test_add_rejects_empty_description(csv_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(csv_path, "add", "   ") == 1
    assert "description cannot be empty" in capsys.readouterr().err
    assert not csv_path.exists()


def test_add_strips_description(csv_path: Path) -> None:
    run(csv_path, "add", "  padded  ")
    assert load_todos(csv_path)[0].description == "padded"


def test_add_rejects_control_characters(csv_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(csv_path, "add", "a\nb") == 1
    assert run(csv_path, "add", "a\x1b[31mb") == 1
    assert "control characters" in capsys.readouterr().err
    assert not csv_path.exists()


def test_list_escapes_control_characters_from_file(csv_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    save_todos(csv_path, [Todo(1, "x\x1b[31mRED\nmore", "low", "open")])
    assert run(csv_path, "list") == 0
    out = capsys.readouterr().out
    assert "\x1b" not in out
    assert "x\\x1b[31mRED\\x0amore" in out
    assert len(out.splitlines()) == 3  # header, separator, one row


def test_path_tilde_is_expanded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    assert main(["--path=~/todos.csv", "add", "x"]) == 0
    assert (tmp_path / "todos.csv").exists()
    assert not (Path.cwd() / "~").exists()


def test_save_is_atomic_on_write_failure(csv_path: Path) -> None:
    save_todos(csv_path, [Todo(1, "original", "low", "open")])
    before = csv_path.read_text()
    with pytest.raises(AttributeError):
        save_todos(csv_path, [Todo(2, "boom", "low", "open"), None])  # type: ignore[list-item]
    assert csv_path.read_text() == before
    assert [p.name for p in csv_path.parent.iterdir()] == [csv_path.name]  # no stray temp file


def test_save_non_ascii_round_trips(csv_path: Path) -> None:
    save_todos(csv_path, [Todo(1, "café ☕", "low", "open")])
    assert load_todos(csv_path)[0].description == "café ☕"


def test_new_file_is_private(csv_path: Path) -> None:
    run(csv_path, "add", "x")
    assert stat.S_IMODE(csv_path.stat().st_mode) == 0o600


def test_existing_file_permissions_preserved(csv_path: Path) -> None:
    save_todos(csv_path, [Todo(1, "x", "low", "open")])
    csv_path.chmod(0o644)
    run(csv_path, "done", "1")
    assert stat.S_IMODE(csv_path.stat().st_mode) == 0o644


def test_concurrent_adds_get_unique_ids(csv_path: Path) -> None:
    csv_path.parent.mkdir(exist_ok=True)
    with ThreadPoolExecutor(max_workers=8) as pool:
        codes = list(pool.map(lambda i: run(csv_path, "add", f"t{i}"), range(24)))
    assert codes == [0] * 24
    ids = sorted(t.id for t in load_todos(csv_path))
    assert ids == list(range(1, 25))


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
