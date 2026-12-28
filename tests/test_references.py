import pytest

from stepinto.references import REMOVED, ReferenceChecker
from stepinto.repo.files import RepoFiles


@pytest.fixture
def check(write_repo):
    contents = {
        "src/notes.py": "1\n2\n3\n",
        "src/a/util.py": "1",
        "src/b/util.py": "1",
        ".env": "SECRET=1",
    }
    return ReferenceChecker(RepoFiles(write_repo(contents))).check


@pytest.mark.parametrize(
    "answer",
    [
        "See src/notes.py:3.",
        "See `src/notes.py:1-3` and (src/notes.py:2,3).",
        "See src/notes.py:1, 2-3.",
        "See src/notes.py:1, 30 functions use it.",
        "No references at all.",
        "It listens on 127.0.0.1:8000 and http://example.com:443/x at 10:30.",
        "Python:3 and std::vector are not files.",
    ],
)
def test_real_references_and_other_text_are_kept(check, answer):
    checked = check(answer)
    assert checked.text == answer
    assert checked.missing == ()


@pytest.mark.parametrize(
    "reference",
    [
        "src/notes.py:4",
        "src/notes.py:0",
        "src/notes.py:2-9",
        "src/notes.py:1,9",
        "src/notes.py:1, 2-9",
        "src/nope.py:1",
        "util.py:1",  # Two files have this name.
        ".env:1",
        "../notes.py:1",
    ],
)
def test_references_that_are_not_real_are_removed(check, reference):
    checked = check(f"More (see {reference}).")
    assert checked.text == f"More (see {REMOVED})."
    assert checked.missing == (reference,)


@pytest.mark.parametrize("name", ["notes.py", "./src/notes.py", "src\\notes.py"])
def test_short_names_are_completed(check, name):
    assert check(f"{name}:2").text == "src/notes.py:2"
