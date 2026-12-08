# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

# Project Guidelines

## Architecture

`mini-todolist` is a todo CLI with no runtime dependencies (stdlib only), split into three modules under `src/mini_todolist/`. Dependencies point one way: `cli` → `storage` → `models`.

- **`models.py`** (pure domain, no I/O): `Todo` dataclass, `TodoError`, constants (`PRIORITIES`, `PRIORITY_RANK`, `STATUSES`, `CONTROL_CHARS`), and pure helpers `validate_description`, `next_id`, `sort_todos`, `find_todo`. Never import `storage` or `cli` here.
- **`storage.py`** (CSV persistence): `DEFAULT_PATH`, `FIELDS`, `load_todos`, `save_todos` (atomic temp-file replace), and `locked` (sidecar `.lock` file). Imports `models` only.
- **`cli.py`** (presentation): `cmd_*` handlers, `format_table`, `build_parser`, `main`. Handlers contain no validation or CSV logic; they call `models` and `storage`.
- **`__init__.py`** re-exports `main`, `Todo`, `TodoError`, `load_todos`, `save_todos`. The console script points at `mini_todolist.cli:main`.

- **Flow:** `main(argv)` → `build_parser()` (argparse; global `--path` plus subcommands, each wired to a handler via `set_defaults(func=...)`) → `cmd_*` handler → `load_todos(path)` → mutate → `save_todos(path, todos)` (read-modify-write wrapped in `locked(path)`).
- **Storage:** a CSV (default `~/.mini-todolist.csv`, columns in `FIELDS`; unknown extra columns are preserved on rewrite). Every command reads and rewrites the whole file. A missing file means "no todos".
- **Errors:** raise `TodoError` for user-facing failures; `main` prints `error: ...` to stderr and returns 1 (`OSError` is handled the same way). `main` returns an exit code rather than calling `sys.exit`, so tests can call `main([...])` directly.
- **Malformed CSV:** `load_todos` validates the file (missing columns, bad/duplicate ids, unknown priority/status, wrong field count, invalid UTF-8) and raises `TodoError` with the file path and line number. Tests for this live in `tests/test_storage.py`.
- **Where changes go:** new field, constant, or validation rule → `models.py`; CSV format or file handling → `storage.py`; new command, flag, or output format → `cli.py`.
- **Adding a command:** put any pure logic in `models.py`, write a `cmd_*` handler in `cli.py`, register a subparser in `build_parser()`, and add tests (unit tests in `tests/test_models.py`, CLI tests in `tests/test_cli.py`).

## Tech Stack & Tooling

- **Python:** 3.14+
- **Package & Environment Management:** `uv` only. Never use `pip`, `poetry`, or raw `python` commands.
- **Testing:** `pytest`
- **Project Layout:** `src/` layout with package entry points defined under `[project.scripts]` in `pyproject.toml`.

## Common Commands

- Add runtime dependency: `uv add <package>`
- Add dev dependency: `uv add --dev <package>`
- Run CLI locally: `uv run <cli-command-name>`
- Run test suite: `uv run pytest`
- Run single test: `uv run pytest tests/test_file.py -k "test_name"`
- Lint: `uv run ruff check`
- Format: `uv run ruff format` (line length is 300, so it collapses wrapped lines; run it before committing to avoid stray reformat diffs)
- Install/sync environment: `uv sync`

pytest is configured to run verbose with coverage (`--cov=mini_todolist`) automatically. Tests should pass `--path <tmp_path>/...` so they never touch the real `~/.mini-todolist.csv`.

## Code & CLI Conventions

- **Type Annotations:** Required on all function signatures. Use modern built-in generics (`list[...]`, `dict[...]`, `X | None`) rather than legacy `typing` imports.
- **Standard Library First:** Prefer `pathlib.Path` over `os.path`, and `subprocess.run(..., check=True)` over `os.system`. Use third-party packages only when necessary.
- **Testing:**
  - Place all tests in `tests/`, one file per module: `test_models.py`, `test_storage.py`, `test_cli.py`. Shared fixtures (e.g. `csv_path`) go in `tests/conftest.py`. Import from the specific module (`mini_todolist.models`, etc.) rather than the package root.
  - Write unit tests for core logic and integration tests for CLI flags/outputs (using `subprocess` or framework test runners).
  - Always run `uv run pytest` and verify all tests pass before considering a task complete.
