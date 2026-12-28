"""Get a function's name, place and code in the form Walk shows them."""

from stepinto.pathfinder import Location, PathFinder
from stepinto.repo.files import RepoFiles
from stepinto.tool import ToolError


class FunctionReader:
    def __init__(self, finder: PathFinder, files: RepoFiles) -> None:
        self._finder = finder
        self._files = files

    def name(self, function: Location) -> str:
        return f"{self._finder.outline(function).label}()"

    def signature(self, function: Location) -> str:
        return self._finder.outline(function).signature

    def purpose(self, function: Location) -> str | None:
        return self._finder.outline(function).purpose

    def place(self, function: Location) -> str:
        return f"{self._path(function)}:{function.line}"

    def body_range(self, function: Location) -> tuple[int, int]:
        """Return the first and last line of the code, without the docstring."""
        outline = self._finder.outline(function)
        return outline.body_line, outline.end_line

    def whole(self, function: Location) -> list[str]:
        return self.lines(
            function, function.line, self._finder.outline(function).end_line
        )

    def lines(self, function: Location, first: int, last: int) -> list[str]:
        """Read through RepoFiles, so private files stay private here too."""
        try:
            return self._files.read_lines(self._path(function))[first - 1 : last]
        except ToolError as error:
            return [f"# {error}"]

    def _path(self, function: Location) -> str:
        return function.path.relative_to(self._files.root).as_posix()
