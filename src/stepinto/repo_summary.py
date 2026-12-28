"""Describe the open folder in a few words."""

import os
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from itertools import islice
from pathlib import Path

LANGUAGES = {
    ".c": "C",
    ".cpp": "C++",
    ".cs": "C#",
    ".go": "Go",
    ".java": "Java",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".kt": "Kotlin",
    ".php": "PHP",
    ".py": "Python",
    ".rb": "Ruby",
    ".rs": "Rust",
    ".swift": "Swift",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
}
SKIPPED_FOLDERS = frozenset({"__pycache__", "node_modules", "venv"})

# Keeps startup fast when someone opens a huge folder, such as their home folder.
MAX_FILES = 5_000


@dataclass(frozen=True)
class RepoSummary:
    name: str
    language: str | None
    file_count: int

    def __str__(self) -> str:
        if self.file_count >= MAX_FILES:
            count = f"{MAX_FILES:,}+ files"
        else:
            count = f"{self.file_count:,} file{'' if self.file_count == 1 else 's'}"
        return " · ".join(part for part in (self.name, self.language, count) if part)


def summarize(folder: Path) -> RepoSummary:
    folder = folder.resolve()
    names = list(islice(_file_names(folder), MAX_FILES))
    languages = Counter(
        LANGUAGES[suffix]
        for name in names
        if (suffix := Path(name).suffix.lower()) in LANGUAGES
    )
    [(language, _)] = languages.most_common(1) or [(None, 0)]
    return RepoSummary(folder.name or str(folder), language, len(names))


def _file_names(folder: Path) -> Iterator[str]:
    for _, subfolders, names in os.walk(folder):
        subfolders[:] = [
            name
            for name in subfolders
            if not name.startswith(".") and name not in SKIPPED_FOLDERS
        ]
        yield from names
