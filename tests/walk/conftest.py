import io
from random import Random

import pytest
from fakes import FakeKeyboard, FakeModel, says
from rich.console import Console

from stepinto.pathfinder import PathFinder
from stepinto.references import ReferenceChecker
from stepinto.repo.files import RepoFiles
from stepinto.run_log import RunLog, new_log_path
from stepinto.terminal.screen import Screen
from stepinto.walk.explainer import Explainer
from stepinto.walk.function_reader import FunctionReader
from stepinto.walk.session import WalkSession

NOTES = '''\
def main(text, loud):
    """Save one note."""
    text = clean(text)
    print(text)
    if loud:
        shout(text)
    save(text)


def clean(text):
    return strip(text)


def strip(text):
    return text.strip()


def shout(text): ...


def save(text): ...


def unrelated(): ...


def other(): ...
'''


class SortedOptions(Random):
    """Keeps options in a fixed order, so the answer is always number 1."""

    def shuffle(self, items):
        pass


class Play:
    """Runs walks through a small repo with typed answers."""

    def __init__(self, write_repo):
        self._write_repo = write_repo
        self.model = None

    def __call__(self, *lines, code=NOTES, start="main", replies=None):
        files = RepoFiles(self._write_repo({"notes.py": code}))
        finder = PathFinder(files.root)
        console = Console(file=io.StringIO(), width=200, color_system=None)
        self.model = FakeModel(*(replies or [says("Because.")] * 20))
        reader = FunctionReader(finder, files)
        log = RunLog(new_log_path())
        explainer = Explainer(self.model, reader, ReferenceChecker(files), log)
        session = WalkSession(
            Screen(console, plain=True),
            FakeKeyboard(lines),
            finder,
            reader,
            explainer,
            SortedOptions(),
        )
        [function] = [f for f in finder.functions() if f.name == f"notes.{start}"]
        session.run(function)
        return console.file.getvalue()


@pytest.fixture
def play(write_repo):
    return Play(write_repo)
