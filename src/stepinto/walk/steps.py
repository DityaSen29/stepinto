"""Turn a function's calls into the steps of a walk."""

from collections.abc import Iterable
from dataclasses import dataclass

from stepinto.pathfinder import Call, Certainty, Location


@dataclass(frozen=True)
class Step:
    """The first call to another function in the repo."""

    call: Call
    target: Location
    passed: tuple[Call, ...]  # Library and unknown calls just before this one.


@dataclass(frozen=True)
class FunctionSteps:
    steps: tuple[Step, ...]
    passed_after: tuple[Call, ...]  # The same, after the last step.


def read_steps(calls: Iterable[Call]) -> FunctionSteps:
    """Keep one step for each function, because guessing it twice is dull."""
    steps: list[Step] = []
    passed: list[Call] = []
    seen: set[Location] = set()
    for call in calls:
        if call.certainty is not Certainty.CERTAIN or call.target is None:
            passed.append(call)
        elif call.target not in seen:
            seen.add(call.target)
            steps.append(Step(call, call.target, tuple(passed)))
            passed = []
    return FunctionSteps(tuple(steps), tuple(passed))
