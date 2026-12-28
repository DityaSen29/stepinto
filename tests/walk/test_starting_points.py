import pytest

from stepinto.pathfinder import PathFinder
from stepinto.walk.starting_points import StartingPoints

APP = """\
from store import Store


def main():
    run()


def run():
    Store().save()


def short():
    leaf()


def _private():
    run()


def leaf(): ...
"""
STORE = """\
class Store:
    def save(self):
        self.write()

    def write(self): ...

    def copy(self):
        self.save()
"""


@pytest.fixture
def points(write_repo):
    return StartingPoints(PathFinder(write_repo({"app.py": APP, "store.py": STORE})))


def names(functions):
    return [function.name for function in functions]


def test_suggests_the_longest_path_in_each_file(points):
    assert names(points.suggest()) == ["app.main", "store.Store.copy"]


def test_functions_from_the_last_answer_come_first(points):
    assert names(points.suggest([("app.py", 13)]))[0] == "app.short"
    in_order = points.suggest([("app.py", 13), ("app.py", 5)])
    assert names(in_order)[:2] == ["app.short", "app.main"]
    assert names(points.suggest([("other.py", 13)]))[0] == "app.main"


@pytest.mark.parametrize("name", ["Store.save", "save", "save()", "store.Store.save"])
def test_finds_a_function_by_any_ending(points, name):
    assert names(points.named(name)) == ["store.Store.save"]


def test_part_of_a_word_is_not_a_match(points):
    assert points.named("ave") == []
    assert points.named("") == []
