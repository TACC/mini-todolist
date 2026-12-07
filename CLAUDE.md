# Project Guidelines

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

## Code & CLI Conventions

- **Type Annotations:** Required on all function signatures. Use modern built-in generics (`list[...]`, `dict[...]`, `X | None`) rather than legacy `typing` imports.
- **Standard Library First:** Prefer `pathlib.Path` over `os.path`, and `subprocess.run(..., check=True)` over `os.system`. Use third-party packages only when necessary.
- **Testing:**
  - Place all tests in `tests/`.
  - Write unit tests for core logic and integration tests for CLI flags/outputs (using `subprocess` or framework test runners).
  - Always run `uv run pytest` and verify all tests pass before considering a task complete.
