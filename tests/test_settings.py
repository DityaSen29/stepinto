import pytest

from stepinto import settings
from stepinto.settings import Settings, create_key_file, find_api_key


@pytest.fixture
def no_checkout_key(monkeypatch, tmp_path):
    """Pretend StepInto's own source folder has no .env file."""
    monkeypatch.setattr(settings, "__file__", str(tmp_path / "a/b/c.py"))


def test_environment_key_comes_first(monkeypatch, private_user_folder):
    create_key_file().write_text("GEMINI_API_KEY=from-file")
    monkeypatch.setenv("GEMINI_API_KEY", "from-environment")
    assert find_api_key() == "from-environment"


def test_reads_key_file(no_checkout_key):
    create_key_file().write_text('GEMINI_API_KEY=" from-file "')
    assert find_api_key() == "from-file"


def test_blank_key_counts_as_missing(no_checkout_key):
    create_key_file()
    assert find_api_key() is None


def test_never_reads_the_open_repos_env_file(no_checkout_key, monkeypatch, tmp_path):
    repo = tmp_path / "strangers-repo"
    repo.mkdir()
    (repo / ".env").write_text("GEMINI_API_KEY=not-yours")
    monkeypatch.chdir(repo)
    assert find_api_key() is None


def test_creating_key_file_keeps_an_existing_one():
    create_key_file().write_text("GEMINI_API_KEY=mine")
    assert create_key_file().read_text() == "GEMINI_API_KEY=mine"


def test_settings_survive_a_restart():
    Settings(model="m", theme="light", has_seen_repo_privacy_notice=True).save()
    assert Settings.load() == Settings("m", "light", True)


@pytest.mark.parametrize("text", ["", "{broken", "[]", '{"unknown": 1}'])
def test_damaged_settings_fall_back_to_defaults(private_user_folder, text):
    private_user_folder.mkdir()
    (private_user_folder / "settings.json").write_text(text)
    assert Settings.load() == Settings()
