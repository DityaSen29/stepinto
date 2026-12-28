import pytest

from stepinto.pathfinder import PathFinder

CODE = '''\
class Notes:
    def __init__(self, path): ...

    def add(self, text, *tags, pin=False, **more):
        """Save a note, keeping
        its tags.

        More detail.
        """
        save(text)

    @staticmethod
    def make(path): ...


def outer():
    def inner(): ...
    inner()


class Empty: ...


def start():
    Empty()
'''


@pytest.fixture
def finder(write_repo):
    return PathFinder(write_repo({"notes.py": CODE}))


@pytest.fixture
def outlines(finder):
    return {
        outline.label: outline for outline in map(finder.outline, finder.functions())
    }


def test_signatures_show_what_a_caller_passes(outlines):
    assert outlines["Notes"].signature == "Notes(path)"
    assert outlines["Notes.add"].signature == "Notes.add(text, *tags, pin, **more)"
    assert outlines["Notes.make"].signature == "Notes.make(path)"
    assert outlines["inner"].signature == "inner()"


def test_purpose_is_the_first_docstring_paragraph(outlines):
    assert outlines["Notes.add"].purpose == "Save a note, keeping its tags."
    assert outlines["outer"].purpose is None


def test_body_starts_after_the_docstring(outlines):
    assert (outlines["Notes.add"].body_line, outlines["Notes.add"].end_line) == (10, 10)


def test_class_without_init_has_an_outline_but_no_code(finder):
    [start] = [item for item in finder.functions() if item.name.endswith("start")]
    [call] = finder.calls_from(start)
    assert finder.outline(call.target).signature == "Empty()"
    assert not finder.has_code(call.target)
    assert finder.has_code(start)
