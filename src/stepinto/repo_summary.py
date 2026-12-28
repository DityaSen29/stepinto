"""Describe the open folder in a few words."""

from collections import Counter
from dataclasses import dataclass
from pathlib import PurePosixPath

from stepinto.repo.files import MAX_FILES, RepoFiles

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


def summarize(files: RepoFiles) -> RepoSummary:
    paths = files.paths()
    languages = Counter(
        LANGUAGES[suffix]
        for path in paths
        if (suffix := PurePosixPath(path).suffix.lower()) in LANGUAGES
    )
    [(language, _)] = languages.most_common(1) or [(None, 0)]
    return RepoSummary(files.root.name or str(files.root), language, len(paths))
