"""Find good places to start a walk."""

from collections.abc import Collection

from stepinto.pathfinder import Location, PathFinder
from stepinto.walk.steps import read_steps

MAX_SUGGESTIONS = 5


class StartingPoints:
    """The functions that a walk can start from."""

    def __init__(self, finder: PathFinder) -> None:
        self._finder = finder
        self._targets = {
            function: [
                step.target for step in read_steps(finder.calls_from(function)).steps
            ]
            for function in finder.functions()
        }

    def named(self, name: str) -> list[Location]:
        """Find functions by any ending of their name, such as `Notes.add`."""
        name = name.removesuffix("()")
        matches = [
            function
            for function in self._targets
            if name in (function.name, self._finder.outline(function).label)
        ]
        return matches or [
            function for function in self._targets if function.name.endswith(f".{name}")
        ]

    def has_steps(self, function: Location) -> bool:
        return bool(self._targets[function])

    def suggest(self, mentioned: Collection[tuple[str, int]] = ()) -> list[Location]:
        """Offer functions from the last answer, then the longest paths."""
        walkable = [function for function in self._targets if self.has_steps(function)]
        from_answer = [
            function
            for place in mentioned
            for function in walkable
            if self._contains(function, place)
        ]
        entries = sorted(filter(self._is_entry, walkable), key=self._reach)
        varied = {entry.path: entry for entry in entries}  # The longest in each file.
        longest_first = sorted(varied.values(), key=self._reach, reverse=True)
        unique = dict.fromkeys([*from_answer, *longest_first])
        return list(unique)[:MAX_SUGGESTIONS]

    def _is_entry(self, function: Location) -> bool:
        """Check that a path starts here, instead of passing through."""
        is_called = any(
            function in targets
            for caller, targets in self._targets.items()
            if caller != function
        )
        parts = function.name.split(".")
        is_private = any(part.startswith(("_", "<")) for part in parts)
        return not is_called and not is_private

    def _reach(self, function: Location) -> int:
        """Count the functions that can be reached from this one."""
        found = {function}
        waiting = [function]
        while waiting:
            for target in self._targets.get(waiting.pop(), []):
                if target not in found:
                    found.add(target)
                    waiting.append(target)
        return len(found)

    def _contains(self, function: Location, place: tuple[str, int]) -> bool:
        path, line = place
        end = self._finder.outline(function).end_line
        is_same_file = function.path.as_posix().endswith(f"/{path}")
        return is_same_file and function.line <= line <= end
