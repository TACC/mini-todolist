from pathlib import Path

import pytest


@pytest.fixture
def csv_path(tmp_path: Path) -> Path:
    return tmp_path / "todos.csv"
