"""A minimal todo list command-line tool backed by a CSV file.

Layout: `models` (domain, no I/O) <- `storage` (CSV persistence) <- `cli` (argparse and output).
"""

from mini_todolist.cli import main
from mini_todolist.models import Todo, TodoError
from mini_todolist.storage import load_todos, save_todos

__all__ = ["Todo", "TodoError", "load_todos", "main", "save_todos"]
