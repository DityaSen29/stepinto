from collections.abc import Callable
from pathlib import Path

import pytest

from stepinto import settings

WriteRepo = Callable[[dict[str, str]], Path]


@pytest.fixture(autouse=True)
def private_user_folder(tmp_path_factory, monkeypatch):
    """Keep tests away from the real key and settings."""
    folder = tmp_path_factory.mktemp("home") / ".stepinto"
    monkeypatch.setattr(settings, "user_folder", lambda: folder)
    monkeypatch.delenv(settings.KEY_NAME, raising=False)
    return folder


@pytest.fixture
def write_repo(tmp_path: Path) -> WriteRepo:
    """Create a small repo from a mapping of file names to code."""

    def write(files: dict[str, str]) -> Path:
        for name, code in files.items():
            path = tmp_path / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(code, encoding="utf-8")
        return tmp_path

    return write
