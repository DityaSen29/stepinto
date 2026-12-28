"""Choose the functions offered as possible next steps."""

from collections.abc import Iterable
from random import Random

from stepinto.pathfinder import Call, Certainty, Location, PathFinder

OPTION_COUNT = 3


def choose_options(
    finder: PathFinder, function: Location, answer: Location, random: Random
) -> list[Location]:
    """Mix the answer with wrong options, using nearby functions when possible.

    A wrong option must be a function that this one never calls. Otherwise, someone
    thinking of a different branch could be right and be told they aren't.
    """
    calls = finder.calls_from(function)
    used_labels = {finder.outline(answer).label, finder.outline(function).label}
    used_labels |= {finder.outline(call.target).label for call in calls if call.target}
    possible_names = _names_of_unknown_calls(calls)
    nearby_files = {answer.path, function.path}

    # Functions inside other functions are out of reach, so they'd be easy to rule out.
    candidates = [item for item in finder.functions() if "<locals>" not in item.name]
    random.shuffle(candidates)
    candidates.sort(key=lambda candidate: candidate.path not in nearby_files)

    options = [answer]
    for candidate in candidates:
        if len(options) == OPTION_COUNT:
            break
        label = finder.outline(candidate).label
        short_name = label.rpartition(".")[2]
        if (
            label not in used_labels
            and short_name not in possible_names
            and not short_name.startswith("__")
        ):
            used_labels.add(label)
            options.append(candidate)
    random.shuffle(options)
    return options


def _names_of_unknown_calls(calls: Iterable[Call]) -> set[str]:
    """An unknown call to `x.save` could reach any function named `save`."""
    return {
        call.text.rpartition(".")[2]
        for call in calls
        if call.certainty is Certainty.UNKNOWN
    }
