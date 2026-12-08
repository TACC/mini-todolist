# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

# Project Guidelines

## Architecture

`mini-todolist` is a todo CLI whose entire implementation lives in one module, `src/mini_todolist/__init__.py`, with no runtime dependencies (stdlib only).

- **Flow:** `main(argv)` → `build_parser()` (argparse; global `--path` plus subcommands, each wired to a handler via `set_defaults(func=...)`) → `cmd_*` handler → `load_todos(path)` → mutate → `save_todos(path, todos)`.
- **Storage:** a CSV (default `~/.mini-todolist.csv`, columns in `FIELDS`). Every command reads and rewrites the whole file. A missing file means "no todos".
- **Errors:** raise `TodoError` for user-facing failures; `main` prints `error: ...` to stderr and returns 1. `main` returns an exit code rather than calling `sys.exit`, so tests can call `main([...])` directly.
- **Malformed CSV is not validated:** bad ids, missing columns, or unknown priorities surface as raw `ValueError`/`KeyError`. `tests/test_commands.py` pins this current behavior, so update those tests if validation is added.
- **Adding a command:** write a `cmd_*` handler, register a subparser in `build_parser()`, and add tests in `tests/`.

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
  - Place all tests in `tests/`.
  - Write unit tests for core logic and integration tests for CLI flags/outputs (using `subprocess` or framework test runners).
  - Always run `uv run pytest` and verify all tests pass before considering a task complete.
