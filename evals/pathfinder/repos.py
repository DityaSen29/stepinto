"""Download the exact versions of the repos used in the path finder checks."""

import json
import subprocess
from pathlib import Path

HERE = Path(__file__).parent
REPOS_FOLDER = HERE.parent / "repos"


def load_answers() -> dict:
    text = (HERE / "answers.json").read_text(encoding="utf-8")
    return json.loads(text)["repos"]


def fetch(name: str, url: str, commit: str) -> Path:
    """Download one commit, unless it's already here."""
    folder = REPOS_FOLDER / name
    if not folder.exists():
        folder.mkdir(parents=True)
        _git(folder, "init", "--quiet")
        _git(folder, "remote", "add", "origin", url)
    _git(folder, "fetch", "--quiet", "--depth", "1", "origin", commit)
    _git(folder, "checkout", "--quiet", commit)
    return folder


def _git(folder: Path, *arguments: str) -> None:
    subprocess.run(["git", "-C", str(folder), *arguments], check=True)
