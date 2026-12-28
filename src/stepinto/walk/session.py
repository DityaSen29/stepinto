"""Run one walk with the user: ask, reveal, explain and move."""

from random import Random

from stepinto.models.base import LimitReachedError, ModelError
from stepinto.pathfinder import Location, PathFinder
from stepinto.terminal.keyboard import Keyboard
from stepinto.terminal.screen import Screen
from stepinto.walk.explainer import Explainer
from stepinto.walk.function_reader import FunctionReader
from stepinto.walk.options import choose_options
from stepinto.walk.steps import Step
from stepinto.walk.view import WalkView
from stepinto.walk.walk import MAX_STEPS, Walk


class WalkStopped(Exception):  # noqa: N818
    """The user chose to leave the walk."""


class WalkSession:
    """One walk, from its starting function to its last step."""

    def __init__(
        self,
        screen: Screen,
        keyboard: Keyboard,
        finder: PathFinder,
        reader: FunctionReader,
        explainer: Explainer,
        random: Random,
    ) -> None:
        self._screen = screen
        self._keyboard = keyboard
        self._finder = finder
        self._reader = reader
        self._view = WalkView(screen, reader)
        self._explainer: Explainer | None = explainer
        self._random = random
        self._guesses = 0
        self._right_guesses = 0

    def run(self, start: Location) -> None:
        walk = Walk(self._finder, start)
        try:
            while not walk.is_finished:
                self._take_turn(walk)
        except WalkStopped:
            self._screen.hint(f"Walk stopped. {self._score()}")
            return
        self._screen.blank_line()
        self._screen.success(f"Walk finished. {self._score()}")

    def _take_turn(self, walk: Walk) -> None:
        """Take one step, or go back when this function has none left."""
        step = walk.current.next_step
        if step is None:
            self._view.end(walk.current)
            walk.out()
        elif step.call.line <= walk.current.last_line_shown:
            # Asking would be silly, because the answer is already on the screen.
            self._view.visible_step(step)
            self._move(walk, step)
        else:
            self._guess(walk, step)

    def _guess(self, walk: Walk, step: Step) -> None:
        function = walk.current.function
        options = choose_options(self._finder, function, step.target, self._random)
        self._view.question(walk, options)
        numbers = [str(number) for number in range(1, len(options) + 1)]
        answer = self._ask(walk, [*numbers, "skip", *_ways_out(walk)])
        if answer == "out":
            walk.out()
            return
        guess = None if answer == "skip" else options[int(answer) - 1]
        if guess:
            self._guesses += 1
            self._right_guesses += guess == step.target
        self._view.result(step, guess)
        self._view.step_code(walk.current, step)
        self._explain(function, step)
        self._move(walk, step)

    def _explain(self, caller: Location, step: Step) -> None:
        """Add the model's explanation. The walk carries on without it."""
        if self._explainer is None:
            return
        try:
            with self._screen.working() as show_progress:
                explanation = self._explainer.explain(caller, step, show_progress)
        except KeyboardInterrupt:
            self._screen.hint("Explanation skipped.")
        except LimitReachedError as error:
            # It often resets within a minute, so the next step tries again.
            self._screen.not_quite(f"{error} You can keep walking without it.")
        except ModelError as error:
            self._explainer = None
            self._screen.error(str(error))
            self._screen.message("You can keep walking without explanations.")
        else:
            self._screen.reply(explanation)

    def _move(self, walk: Walk, step: Step) -> None:
        """Let the user choose where to go after seeing a step."""
        if walk.steps_taken + 1 == MAX_STEPS:
            walk.over()  # This was the last step, so there's nothing to choose.
            return
        into = ["into"] if self._finder.has_code(step.target) else []
        match self._ask(walk, [*into, "over", *_ways_out(walk)]):
            case "into":
                walk.into()
            case "over":
                walk.over()
            case "out":
                walk.over()
                walk.out()

    def _ask(self, walk: Walk, choices: list[str]) -> str:
        """Read one of the choices, repeating until there is a valid one."""
        choices = [*choices, "quit"]
        self._screen.blank_line()
        self._screen.choices(choices)
        self._screen.blank_line()
        while True:
            try:
                line = self._keyboard.read_line("walk", depth=len(walk.frames))
            except (EOFError, KeyboardInterrupt):
                raise WalkStopped from None
            answer = line.strip().lower()
            if answer == "quit":
                raise WalkStopped
            if answer in choices:
                return answer
            self._screen.hint("Type one of these:")
            self._screen.choices(choices)

    def _score(self) -> str:
        if not self._guesses:
            return "You didn't make any guesses."
        return f"You guessed {self._right_guesses} of {self._guesses} right."


def _ways_out(walk: Walk) -> list[str]:
    return ["out"] if len(walk.frames) > 1 else []
