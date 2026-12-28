"""Keep track of where a walk is, like a debugger's call stack."""

from dataclasses import dataclass

from stepinto.pathfinder import Location, PathFinder
from stepinto.walk.steps import FunctionSteps, Step, read_steps

MAX_STEPS = 8


@dataclass
class Frame:
    """One function we are inside, and how far through it we are."""

    function: Location
    contents: FunctionSteps
    position: int = 0
    last_line_shown: int = 0

    @property
    def next_step(self) -> Step | None:
        steps = self.contents.steps
        return steps[self.position] if self.position < len(steps) else None


class Walk:
    """The functions entered so far. It ends when the first one is left."""

    def __init__(self, finder: PathFinder, start: Location) -> None:
        self._finder = finder
        self.frames: list[Frame] = []
        self.steps_taken = 0
        self._enter(start)

    @property
    def is_finished(self) -> bool:
        return not self.frames or self.steps_taken >= MAX_STEPS

    @property
    def current(self) -> Frame:
        return self.frames[-1]

    def over(self) -> None:
        """Move past the next step, staying in this function."""
        self.current.position += 1
        self.steps_taken += 1

    def into(self) -> None:
        """Enter the function that the next step calls."""
        step = self.current.next_step
        assert step is not None
        self.over()  # When we come back, we carry on after this call.
        self._enter(step.target)

    def out(self) -> None:
        """Go back to the function that called this one."""
        self.frames.pop()

    def _enter(self, function: Location) -> None:
        contents = read_steps(self._finder.calls_from(function))
        self.frames.append(Frame(function, contents))
