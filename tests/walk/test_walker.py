import io

import pytest
from fakes import FakeKeyboard, FakeModel, says
from rich.console import Console

from stepinto.repo.files import RepoFiles
from stepinto.run_log import RunLog, new_log_path
from stepinto.terminal.screen import Screen
from stepinto.walk.walker import Walker

CODE = """\
class A:
    def go(self):
        helper()


class B:
    def go(self):
        helper()


def helper(): ...


def other(): ...
"""


@pytest.fixture
def start_walk(write_repo):
    def start(name, *lines, last_answer="", files=None):
        root = write_repo(files or {"app.py": CODE})
        console = Console(file=io.StringIO(), width=200, color_system=None)
        walker = Walker(
            Screen(console, plain=True),
            FakeKeyboard(lines),
            RepoFiles(root),
            RunLog(new_log_path()),
        )
        walker.walk(name, FakeModel(says("Because.")), last_answer)
        return console.file.getvalue()

    return start


def test_starts_from_a_name(start_walk):
    assert "walk - A.go() - step 1" in start_walk("A.go", "quit")


def test_asks_when_a_name_is_shared(start_walk):
    shown = start_walk("go", "7", "2", "quit")
    assert "Type a number from 1 to 2." in shown
    assert "walk - B.go() - step 1" in shown


def test_suggests_when_no_name_is_given(start_walk):
    shown = start_walk("", "1", "quit")
    assert "Where do you want to start?" in shown
    assert "go() - step 1" in shown


def test_suggests_from_the_last_answer(start_walk):
    shown = start_walk("", "1", "quit", last_answer="It starts in `app.py:7`.")
    assert "walk - B.go() - step 1" in shown


@pytest.mark.parametrize("line", ["", KeyboardInterrupt(), EOFError()])
def test_can_go_back_without_choosing(start_walk, line):
    assert "step 1" not in start_walk("", line)


def test_explains_why_a_walk_cannot_start(start_walk):
    assert "no function called nope" in start_walk("nope")
    assert "helper doesn't call another function" in start_walk("helper")
    shown = start_walk("", files={"app.py": "x = 1\n"})
    assert "No Python function here calls another" in shown
