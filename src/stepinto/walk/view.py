"""Everything a walk shows."""

from stepinto.pathfinder import Call, Certainty, Location
from stepinto.terminal.screen import PathEntry, Screen
from stepinto.terminal.text import shorten
from stepinto.walk.function_reader import FunctionReader
from stepinto.walk.steps import Step
from stepinto.walk.walk import MAX_STEPS, Frame, Walk

LINES_BEFORE_CALL = 5
MAX_LINES_AT_END = 15
MAX_CALLS_LISTED = 5
MAX_CONDITION_LENGTH = 100
MAX_PURPOSE_LENGTH = 200


class WalkView:
    def __init__(self, screen: Screen, reader: FunctionReader) -> None:
        self._screen = screen
        self._reader = reader

    def question(self, walk: Walk, options: list[Location]) -> None:
        """Show where we are, without the current function's code."""
        frame = walk.current
        start = self._reader.name(walk.frames[0].function)
        step = f"step {walk.steps_taken + 1} of up to {MAX_STEPS}"
        self._screen.blank_line()
        self._screen.heading("walk", start, step)
        self._screen.blank_line()
        self._screen.path(
            PathEntry(
                self._reader.signature(item.function), self._reader.place(item.function)
            )
            for item in walk.frames
        )
        self._screen.blank_line()
        if purpose := self._reader.purpose(frame.function):
            self._screen.message(shorten(purpose, MAX_PURPOSE_LENGTH))
        order = "next" if frame.position else "first"
        self._screen.message(f"Reading from top to bottom, what does it call {order}?")
        self._screen.blank_line()
        self._screen.table(
            (str(number), self._reader.name(option))
            for number, option in enumerate(options, start=1)
        )

    def result(self, step: Step, guess: Location | None) -> None:
        destination = self._destination(step)
        self._screen.blank_line()
        if guess is None:
            self._screen.not_quite(f"Skipped. It goes to {destination}")
        elif guess == step.target:
            self._screen.success(f"Yes, {destination}")
        else:
            self._screen.not_quite(f"Not quite. It goes to {destination}")

    def step_code(self, frame: Frame, step: Step) -> None:
        """Show the call and the few lines before it, but nothing after it."""
        body_line, _ = self._reader.body_range(frame.function)
        first = max(body_line, step.call.line - LINES_BEFORE_CALL)
        self._code(frame, first, step.call.line)
        self._condition(step.call)
        self._passed(step.passed)

    def visible_step(self, step: Step) -> None:
        self._screen.blank_line()
        self._screen.message(f"The code above also calls {self._destination(step)}")
        self._condition(step.call)
        self._passed(step.passed)

    def end(self, frame: Frame) -> None:
        """Say that a function has no steps left."""
        name = self._reader.name(frame.function)
        self._screen.blank_line()
        if frame.contents.steps:
            self._screen.message(f"{name} has nothing new left to call in this repo.")
        else:
            self._screen.message(f"{name} doesn't call anything else in this repo.")
            first, last = self._reader.body_range(frame.function)
            self._code(frame, first, min(last, first + MAX_LINES_AT_END - 1))
        self._passed(frame.contents.passed_after)

    def _destination(self, step: Step) -> str:
        return f"{self._reader.name(step.target)}  {self._reader.place(step.target)}"

    def _code(self, frame: Frame, first: int, last: int) -> None:
        self._screen.blank_line()
        self._screen.code(self._reader.lines(frame.function, first, last), first)
        self._screen.blank_line()
        frame.last_line_shown = last

    def _condition(self, call: Call) -> None:
        if call.condition:
            condition = shorten(call.condition, MAX_CONDITION_LENGTH)
            self._screen.hint(f"This call only happens {condition}.")

    def _passed(self, calls: tuple[Call, ...]) -> None:
        """Be open about the calls that aren't steps."""
        library = _unique_texts(calls, Certainty.LIBRARY)
        if library:
            more = " and more" if len(library) > MAX_CALLS_LISTED else ""
            names = ", ".join(library[:MAX_CALLS_LISTED])
            self._screen.hint(f"Python and library calls on the way: {names}{more}")
        unknown = _unique_texts(calls, Certainty.UNKNOWN)
        if unknown:
            more = " and more" if len(unknown) > MAX_CALLS_LISTED else ""
            names = ", ".join(unknown[:MAX_CALLS_LISTED])
            self._screen.not_quite(
                f"Can't tell from reading the code where these go: {names}{more}"
            )


def _unique_texts(calls: tuple[Call, ...], certainty: Certainty) -> list[str]:
    texts = (_short_text(call) for call in calls if call.certainty is certainty)
    return list(dict.fromkeys(texts))


def _short_text(call: Call) -> str:
    """Shorten a chain such as `open(path).read()` to its last part."""
    is_simple = call.text.replace(".", "").isidentifier()
    return f"{call.text}()" if is_simple else f"...{call.text.rpartition('.')[2]}()"
