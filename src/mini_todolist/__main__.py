"""Allow running the CLI with `python -m mini_todolist` (e.g. `uv run -m mini_todolist`)."""

import sys

from mini_todolist.cli import main

if __name__ == "__main__":
    sys.exit(main())
