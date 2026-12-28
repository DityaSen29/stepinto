"""The four read-only tools the model can use to look around a repo."""

from collections import Counter

from stepinto.repo.files import MAX_FILES, RepoFiles, check_stays_inside
from stepinto.repo.git import describe_commit, recent_commits
from stepinto.tool import Parameter, Tool, ToolError

MAX_LISTED = 100
MAX_LINES = 200
MAX_LINE_LENGTH = 300
MAX_MATCHES = 40
# Stops one long file, such as a changelog, from hiding matches in the others.
MAX_MATCHES_PER_FILE = 8


class RepoTools:
    """What each tool does. `as_tools` describes them to the model."""

    def __init__(self, files: RepoFiles) -> None:
        self._files = files

    def as_tools(self) -> tuple[Tool, ...]:
        return (
            Tool(
                name="list_files",
                description="List the files in the repo or in one folder. "
                "Large folders are summarised, so list their subfolders next.",
                activity="Listing",
                parameters=(Parameter("folder", str, "Such as src. Empty for all."),),
                run=self.list_files,
            ),
            Tool(
                name="search",
                description="Find lines containing some exact text, ignoring case. "
                "It isn't a regular expression. Search for one name at a time.",
                activity="Searching for",
                parameters=(
                    Parameter("text", str, "The text to find.", is_required=True),
                    Parameter("folder", str, "Only look in this folder or file."),
                ),
                run=self.search,
            ),
            Tool(
                name="read_file",
                description="Read part of a file with line numbers, "
                f"up to {MAX_LINES} lines at a time.",
                activity="Reading",
                parameters=(
                    Parameter("path", str, "Such as src/app.py.", is_required=True),
                    Parameter("start_line", int, "The first line. Defaults to 1."),
                    Parameter("end_line", int, "The last line to read."),
                ),
                run=self.read_file,
            ),
            Tool(
                name="git_history",
                description="List recent commits, or describe one commit. "
                "Use it for questions about when or why something changed.",
                activity="Checking the history of",
                parameters=(
                    Parameter("path", str, "Only commits that changed this path."),
                    Parameter("commit", str, "A commit id to describe."),
                ),
                run=self.git_history,
            ),
        )

    def list_files(self, folder: str = "") -> str:
        paths = self._paths_in(folder)
        if len(paths) <= MAX_LISTED:
            return "\n".join(paths)
        return _summarize(paths, _clean(folder))

    def search(self, text: str, folder: str = "") -> str:
        if not text.strip():
            raise ToolError("text can't be empty.")
        found: list[str] = []
        for path in self._paths_in(folder):
            matches = self._matches(path, text.lower())
            found += matches[:MAX_MATCHES_PER_FILE]
            if len(matches) > MAX_MATCHES_PER_FILE:
                hidden = len(matches) - MAX_MATCHES_PER_FILE
                found.append(f"{path}: {hidden} more matches")
            if len(found) >= MAX_MATCHES:
                found.append("There are more matches. Search in one folder or file.")
                break
        return "\n".join(found) or f"Nothing contains {text!r}."

    def read_file(self, path: str, start_line: int = 1, end_line: int = 0) -> str:
        lines = self._files.read_lines(path)
        if not lines:
            return f"{path} is empty."
        start = max(start_line, 1)
        if start > len(lines):
            raise ToolError(f"{path} has only {len(lines)} lines.")
        last = min(end_line if end_line >= start else len(lines), len(lines))
        end = min(last, start + MAX_LINES - 1)
        numbered = [
            f"{number}: {_shorten(line)}"
            for number, line in enumerate(lines[start - 1 : end], start)
        ]
        header = f"{path}, lines {start} to {end} of {len(lines)}"
        return "\n".join([header, *numbered])

    def git_history(self, path: str = "", commit: str = "") -> str:
        if commit:
            return describe_commit(self._files.root, commit)
        check_stays_inside(path)
        return recent_commits(self._files.root, path)

    def _matches(self, path: str, lowered_text: str) -> list[str]:
        try:
            lines = self._files.read_lines(path)
        except ToolError:
            return []  # Images and other files that aren't text.
        return [
            f"{path}:{number}: {_shorten(line.strip())}"
            for number, line in enumerate(lines, 1)
            if lowered_text in line.lower()
        ]

    def _paths_in(self, folder: str) -> list[str]:
        """List the readable files in a folder, or just the file if it is one."""
        paths = self._files.paths()
        if wanted := _clean(folder):
            is_partial = len(paths) >= MAX_FILES
            paths = [
                path
                for path in paths
                if path == wanted or path.startswith(f"{wanted}/")
            ]
            if not paths:
                reason = " within the first files checked" if is_partial else ""
                raise ToolError(f"There are no readable files in {folder}{reason}.")
        return paths


def _clean(folder: str) -> str:
    folder = folder.replace("\\", "/").removeprefix("./").rstrip("/")
    return "" if folder == "." else folder


def _summarize(paths: list[str], folder: str) -> str:
    """Show one level of a large folder, counting the files further down."""
    skipped = len(folder) + 1 if folder else 0
    entries = Counter[str]()
    for path in paths:
        name, slash, _ = path[skipped:].partition("/")
        entries[path[:skipped] + name + slash] += 1
    lines = [
        f"{entry}  ({count} files)" if entry.endswith("/") else entry
        for entry, count in entries.items()
    ]
    hidden = len(lines) - MAX_LISTED
    more = [f"{hidden} more are not shown."] if hidden > 0 else []
    return "\n".join([*lines[:MAX_LISTED], *more])


def _shorten(line: str) -> str:
    if len(line) <= MAX_LINE_LENGTH:
        return line
    return f"{line[:MAX_LINE_LENGTH]}... (line cut short)"
