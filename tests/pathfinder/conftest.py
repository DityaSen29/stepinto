from collections.abc import Callable
from pathlib import Path

import pytest

from stepinto.pathfinder import Call, PathFinder

WriteRepo = Callable[[dict[str, str]], Path]


@pytest.fixture
def calls_from(write_repo: WriteRepo) -> Callable[..., list[Call]]:
    """Return the calls made by the function named `start`."""

    def find(code: str, **other_files: str) -> list[Call]:
        files = {f"app/{name}.py": text for name, text in other_files.items()}
        root = write_repo({"app/__init__.py": "", "app/main.py": code, **files})
        finder = PathFinder(root)
        [start] = [f for f in finder.functions() if f.name.endswith("start")]
        return finder.calls_from(start)

    return find
