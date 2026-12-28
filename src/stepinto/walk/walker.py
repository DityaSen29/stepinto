"""Start walks: find the function, or suggest a few to choose from."""

from collections.abc import Sequence
from random import Random

from stepinto.models.base import ChatModel
from stepinto.pathfinder import Location, PathFinder
from stepinto.references import ReferenceChecker, find_references
from stepinto.repo.files import RepoFiles
from stepinto.run_log import RunLog
from stepinto.terminal.keyboard import Keyboard
from stepinto.terminal.screen import Screen
from stepinto.walk.explainer import Explainer
from stepinto.walk.function_reader import FunctionReader
from stepinto.walk.session import WalkSession
from stepinto.walk.starting_points import StartingPoints

MAX_MATCHES = 9


class Walker:
    def __init__(
        self, screen: Screen, keyboard: Keyboard, files: RepoFiles, log: RunLog
    ) -> None:
        self._screen = screen
        self._keyboard = keyboard
        self._files = files
        self._log = log

    def walk(self, name: str, model: ChatModel, last_answer: str) -> None:
        """Walk from the named function, or from one the user picks."""
        with self._screen.working() as show_progress:
            show_progress("Reading the code")
            # Read again each time, because the user may have edited the code.
            finder = PathFinder(self._files.root)
            points = StartingPoints(finder)
            if name:
                found = points.named(name)
            else:
                found = points.suggest(find_references(last_answer))
        reader = FunctionReader(finder, self._files)
        start = self._choose(name, found, points, reader)
        if start is None:
            return
        self._log.record("walk", start=start.name)
        references = ReferenceChecker(self._files)
        explainer = Explainer(model, reader, references, self._log)
        WalkSession(
            self._screen, self._keyboard, finder, reader, explainer, Random()
        ).run(start)

    def _choose(
        self,
        name: str,
        found: Sequence[Location],
        points: StartingPoints,
        reader: FunctionReader,
    ) -> Location | None:
        """Settle on one starting point, or say why there isn't one."""
        walkable = [function for function in found if points.has_steps(function)]
        if not found and name:
            self._screen.error(f"There's no function called {name} in this repo.")
            self._screen.hint("Type /walk to see some starting points.")
        elif not walkable:
            subject = f"{name} doesn't" if name else "No Python function here"
            verb = "call" if name else "calls"
            self._screen.message(f"{subject} {verb} another function in this repo.")
        elif name and len(walkable) == 1:
            return walkable[0]
        else:
            return self._pick(walkable[:MAX_MATCHES], reader)
        return None

    def _pick(
        self, functions: Sequence[Location], reader: FunctionReader
    ) -> Location | None:
        self._screen.message("Where do you want to start?")
        self._screen.blank_line()
        self._screen.table(
            (str(number), f"{reader.name(function)}  {reader.place(function)}")
            for number, function in enumerate(functions, start=1)
        )
        self._screen.blank_line()
        self._screen.hint("Type a number, or press Enter to go back.")
        self._screen.hint("You can also start anywhere with /walk and a name.")
        self._screen.blank_line()
        numbers = {str(number): item for number, item in enumerate(functions, start=1)}
        while True:
            try:
                answer = self._keyboard.read_line("walk").strip()
            except (EOFError, KeyboardInterrupt):
                return None
            if not answer:
                return None
            if answer in numbers:
                return numbers[answer]
            self._screen.hint(f"Type a number from 1 to {len(functions)}.")
