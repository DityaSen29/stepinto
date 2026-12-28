from random import Random

import pytest

from stepinto.pathfinder import PathFinder
from stepinto.walk.options import OPTION_COUNT, choose_options

CODE = """\
def start(unknown, ready):
    if ready:
        first()
    else:
        second()
    unknown.save()


def first(): ...
def second(): ...
def save(): ...
def near():
    def nested(): ...
def __getattr__(name): ...
"""


@pytest.fixture
def options(write_repo):
    finder = PathFinder(
        write_repo({"main.py": CODE, "far.py": "def far(): ...\ndef distant(): ..."})
    )
    functions = {finder.outline(item).label: item for item in finder.functions()}

    def choose(seed):
        chosen = choose_options(
            finder, functions["start"], functions["first"], Random(seed)
        )
        return [finder.outline(item).label for item in chosen]

    return choose


@pytest.mark.parametrize("seed", range(20))
def test_only_one_option_can_be_right(options, seed):
    labels = options(seed)
    assert len(labels) == OPTION_COUNT
    assert "first" in labels
    # Another branch, a possible target of an unknown call, Python's own hooks and
    # functions that can't be reached from here.
    assert not {"start", "second", "save", "__getattr__", "nested"} & set(labels)


def test_nearby_functions_come_first(options):
    assert all("near" in options(seed) for seed in range(20))


def test_the_answer_moves_around(options):
    assert {options(seed).index("first") for seed in range(20)} == {0, 1, 2}
