"""Check that the files and lines an answer points to really exist."""

import re
from dataclasses import dataclass

from stepinto.repo.files import RepoFiles
from stepinto.tool import ToolError

# Matches notes.py:12, src/notes.py:12-20 and src/notes.py:12, 40-45. The name must
# end in a letter-first extension, so times and addresses such as 0.0.0.0:80 don't
# count, and the character before it rules out web links. After a comma, a number
# followed by a word isn't a line, as in "see notes.py:12, 3 functions use it".
REFERENCE = re.compile(
    r"(?<![\w/\\.:-])"
    r"(?P<path>[\w.\\/-]*\.[A-Za-z]\w*)"
    r":(?P<lines>\d+(?:[-–]\d+)?(?:, ?\d+(?:[-–]\d+)?(?![\w –-]))*)"
)
REMOVED = "(reference removed)"


@dataclass(frozen=True)
class CheckedAnswer:
    """An answer in which every remaining reference is real."""

    text: str
    missing: tuple[str, ...]


class ReferenceChecker:
    def __init__(self, files: RepoFiles) -> None:
        self._files = files

    def check(self, answer: str) -> CheckedAnswer:
        """Complete short file names, and remove references that aren't real."""
        missing: list[str] = []
        paths = self._files.paths() if REFERENCE.search(answer) else []

        def correct(match: re.Match[str]) -> str:
            path = _find(match["path"], paths)
            if path and self._has_lines(path, match["lines"]):
                return f"{path}:{match['lines']}"
            missing.append(match[0])
            return REMOVED

        text = REFERENCE.sub(correct, answer)
        return CheckedAnswer(text, tuple(missing))

    def _has_lines(self, path: str, lines: str) -> bool:
        try:
            count = len(self._files.read_lines(path))
        except ToolError:
            return False
        return all(1 <= int(number) <= count for number in re.findall(r"\d+", lines))


def find_references(answer: str) -> list[tuple[str, int]]:
    """List the files an answer points to, each with its first line."""
    return [
        (match["path"], int(re.findall(r"\d+", match["lines"])[0]))
        for match in REFERENCE.finditer(answer)
    ]


def _find(name: str, paths: list[str]) -> str | None:
    """Find a file by its path, or by a shorter ending that only it has."""
    name = name.replace("\\", "/").removeprefix("./")
    if name in paths:
        return name
    matches = [path for path in paths if path.endswith(f"/{name}")]
    return matches[0] if len(matches) == 1 else None
