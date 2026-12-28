"""Read the opened folder's files, and nothing else.

Every file StepInto shows or sends to the model goes through this module.
"""

import os
from collections.abc import Iterator
from fnmatch import fnmatch
from itertools import islice
from pathlib import Path

from stepinto.tool import ToolError

SKIPPED_FOLDERS = frozenset({"__pycache__", "node_modules", "site-packages", "venv"})
READABLE_HIDDEN_FOLDERS = frozenset({".github"})

SECRET_FILES = (
    ".env",
    ".env.*",
    "*.env",
    ".envrc",
    ".git-credentials",
    ".netrc",
    "_netrc",
    ".npmrc",
    ".pypirc",
    ".htpasswd",
    "*.jks",
    "*.kdbx",
    "*.key",
    "*.keystore",
    "*.p12",
    "*.pem",
    "*.pfx",
    "*.ppk",
    "*.tfstate",
    "id_dsa*",
    "id_ecdsa*",
    "id_ed25519*",
    "id_rsa*",
    "client_secret*.json",
    "credentials.json",
    "secrets.json",
    "secrets.toml",
    "secrets.yaml",
    "secrets.yml",
    "service-account*.json",
)
# These show which settings exist, without real values.
SAFE_EXAMPLES = frozenset({".env.example", ".env.sample", ".env.template"})

# Keeps things fast when someone opens a huge folder, such as their home folder.
MAX_FILES = 5_000
MAX_FILE_BYTES = 1_000_000


class RepoFiles:
    """The files in one folder that are safe and useful to read."""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()

    def paths(self) -> list[str]:
        """List readable files, relative to the repo and with forward slashes."""
        return list(islice(self._walk(), MAX_FILES))

    def read_lines(self, path: str) -> list[str]:
        """Return a file's lines, or raise ToolError if it can't be read."""
        file = self._locate(path)
        try:
            if file.stat().st_size > MAX_FILE_BYTES:
                raise ToolError(f"{path} is too large to read.")
            content = file.read_bytes()
        except OSError as error:
            raise ToolError(f"{path} couldn't be opened.") from error
        if b"\0" in content:
            raise ToolError(f"{path} isn't a text file.")
        text = content.decode("utf-8-sig", errors="replace")
        # Split like an editor does. str.splitlines() also splits on rarer
        # characters, which would make our line numbers wrong.
        lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        return lines[:-1] if lines[-1] == "" else lines

    def _walk(self) -> Iterator[str]:
        for folder, subfolders, names in os.walk(self.root):
            subfolders[:] = sorted(
                name
                for name in subfolders
                if _is_open(name) and not _is_link(Path(folder, name))
            )
            for name in sorted(names):
                path = Path(folder, name)
                if self._is_readable(path.resolve()):
                    yield path.relative_to(self.root).as_posix()

    def _locate(self, path: str) -> Path:
        """Turn a path from the model into a real file inside the repo."""
        check_stays_inside(path)
        try:
            # Links and Windows' alternative spellings of a name, such as
            # ".env.", become the real path here. Check only that one.
            file = (self.root / path).resolve()
            is_file = file.is_file()
        except (OSError, ValueError) as error:
            raise ToolError(f"{path} isn't a valid path.") from error
        if not self._is_readable(file):
            raise ToolError(f"{path} is private or generated, so it can't be read.")
        if not is_file:
            raise ToolError(f"There is no file called {path}.")
        return file

    def _is_readable(self, resolved: Path) -> bool:
        if not resolved.is_relative_to(self.root):
            return False
        *folders, name = resolved.relative_to(self.root).parts or ("",)
        return all(map(_is_open, folders)) and not _is_secret(name)


def check_stays_inside(path: str) -> None:
    """Reject a path that is written as if it leaves the repo.

    This looks only at the text. On Windows, just touching a network path such as
    //server/share would contact that server.
    """
    parts = path.replace("\\", "/").split("/")
    if path.startswith(("/", "\\")) or ":" in path or ".." in parts:
        raise ToolError(f"{path} must be a path inside the repo, such as src/a.py.")


def _is_link(folder: Path) -> bool:
    """Spot folders that lead elsewhere, including Windows junctions.

    One that led back into the repo would list the same files again and again.
    """
    return folder.resolve() != folder


def _is_open(folder_name: str) -> bool:
    if folder_name.startswith("."):
        return folder_name in READABLE_HIDDEN_FOLDERS
    return folder_name not in SKIPPED_FOLDERS


def _is_secret(file_name: str) -> bool:
    name = file_name.lower()
    if name in SAFE_EXAMPLES:
        return False
    return any(fnmatch(name, pattern) for pattern in SECRET_FILES)
