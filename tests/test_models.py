import pytest

from mini_todolist.models import PRIORITIES, PRIORITY_RANK, Todo, TodoError, find_todo, next_id, sort_todos, validate_description


def test_priority_rank_follows_priorities_order() -> None:
    assert PRIORITIES == ("high", "medium", "low")
    assert PRIORITY_RANK == {"high": 0, "medium": 1, "low": 2}


def test_todo_defaults() -> None:
    todo = Todo(1, "x", "low")
    assert todo.status == "open"
    assert todo.extra == {}


def test_todo_extra_is_not_shared_between_instances() -> None:
    a, b = Todo(1, "a", "low"), Todo(2, "b", "low")
    a.extra["k"] = "v"
    assert b.extra == {}


# --- validate_description ----------------------------------------------


def test_validate_description_strips_whitespace() -> None:
    assert validate_description("  padded  ") == "padded"


def test_validate_description_keeps_commas_and_quotes() -> None:
    assert validate_description('a, "b"') == 'a, "b"'


@pytest.mark.parametrize("raw", ["", "   ", "\t "])
def test_validate_description_rejects_empty(raw: str) -> None:
    with pytest.raises(TodoError, match="cannot be empty"):
        validate_description(raw)


@pytest.mark.parametrize("raw", ["a\nb", "a\x1b[31mb", "a\x00b", "a\x7fb"])
def test_validate_description_rejects_control_characters(raw: str) -> None:
    with pytest.raises(TodoError, match="control characters"):
        validate_description(raw)


# --- next_id -----------------------------------------------------------


def test_next_id_for_no_todos_is_one() -> None:
    assert next_id([]) == 1


def test_next_id_is_one_past_max_even_with_gaps() -> None:
    todos = [Todo(1, "a", "low"), Todo(7, "b", "low"), Todo(3, "c", "low")]
    assert next_id(todos) == 8


# --- sort_todos --------------------------------------------------------


def test_sort_todos_by_priority_then_id() -> None:
    todos = [
        Todo(1, "low one", "low"),
        Todo(2, "high one", "high"),
        Todo(3, "medium one", "medium"),
        Todo(4, "high two", "high"),
    ]
    assert [t.id for t in sort_todos(todos)] == [2, 4, 3, 1]


def test_sort_todos_does_not_mutate_input() -> None:
    todos = [Todo(1, "a", "low"), Todo(2, "b", "high")]
    sort_todos(todos)
    assert [t.id for t in todos] == [1, 2]


# --- find_todo ---------------------------------------------------------


def test_find_todo_returns_match() -> None:
    todos = [Todo(1, "a", "low"), Todo(2, "b", "low")]
    assert find_todo(todos, 2) is todos[1]


def test_find_todo_missing_raises() -> None:
    with pytest.raises(TodoError, match="No todo with id 9"):
        find_todo([Todo(1, "a", "low")], 9)
