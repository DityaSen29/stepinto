"""Find the user's API key and remember their choices."""

import json
import os
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from dotenv import dotenv_values

KEY_NAME = "GEMINI_API_KEY"
KEY_FILE_TEMPLATE = f"""\
# Paste your key after the = sign, with no spaces or quotes.
{KEY_NAME}=
"""


def user_folder() -> Path:
    """Return where StepInto keeps its files, outside any repo."""
    return Path.home() / ".stepinto"


def key_file() -> Path:
    return user_folder() / ".env"


def find_api_key() -> str | None:
    """Look for the key, but never inside the repo being explored.

    That repo may belong to a stranger, so its secret files stay unread.
    """
    source_checkout = Path(__file__).resolve().parents[2]
    candidates = [
        os.environ.get(KEY_NAME),
        dotenv_values(key_file()).get(KEY_NAME),
        dotenv_values(source_checkout / ".env").get(KEY_NAME),
    ]
    return next((key.strip() for key in candidates if key and key.strip()), None)


def create_key_file() -> Path:
    """Create a blank key file for the user to fill in, if there isn't one."""
    path = key_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(KEY_FILE_TEMPLATE, encoding="utf-8")
    return path


@dataclass
class Settings:
    """Choices that carry over to the next session."""

    model: str | None = None
    theme: str | None = None
    has_seen_repo_privacy_notice: bool = False

    @classmethod
    def load(cls) -> "Settings":
        """Read saved settings, falling back to defaults if they're damaged."""
        try:
            saved = json.loads(_settings_file().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return cls()
        if not isinstance(saved, dict):
            return cls()
        known = {field.name for field in fields(cls)}
        return cls(**{name: saved[name] for name in known & saved.keys()})

    def save(self) -> None:
        path = _settings_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")


def _settings_file() -> Path:
    return user_folder() / "settings.json"
