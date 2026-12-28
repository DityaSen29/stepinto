import pytest

from stepinto import settings


@pytest.fixture(autouse=True)
def private_user_folder(tmp_path_factory, monkeypatch):
    """Keep tests away from the real key and settings."""
    folder = tmp_path_factory.mktemp("home") / ".stepinto"
    monkeypatch.setattr(settings, "user_folder", lambda: folder)
    monkeypatch.delenv(settings.KEY_NAME, raising=False)
    return folder
