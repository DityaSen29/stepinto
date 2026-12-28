import io

import pytest
from fakes import FakeKeyboard, says
from rich.console import Console

from stepinto.app import App
from stepinto.conversation import Conversation
from stepinto.explore import explore_mode
from stepinto.models.base import ModelError
from stepinto.references import ReferenceChecker
from stepinto.repo.files import RepoFiles
from stepinto.run_log import RunLog, new_log_path
from stepinto.settings import Settings
from stepinto.terminal.screen import Screen
from stepinto.walk.walker import Walker


class EchoModel:
    def __init__(self, name):
        self.name = name

    def reply(self, steps, instructions, tools):
        question = steps[-1].text
        if question == "fail":
            raise ModelError("Gemini is busy.")
        return says(f"{self.name} heard {question} after {len(steps) - 1} messages")


@pytest.fixture
def chat(tmp_path):
    """Run a session with the given lines and return what was shown."""
    files = RepoFiles(tmp_path)

    def run(*lines, settings=None):
        console = Console(file=io.StringIO(), width=200, color_system=None)
        screen = Screen(console, plain=True)
        keyboard = FakeKeyboard(lines)
        log = RunLog(new_log_path())
        app = App(
            screen=screen,
            keyboard=keyboard,
            settings=settings or Settings(has_seen_repo_privacy_notice=True),
            conversation=Conversation(
                EchoModel("first"),
                explore_mode(files),
                ReferenceChecker(files),
                log,
            ),
            walker=Walker(screen, keyboard, files, log),
            connect=EchoModel,
            model_name="first",
            log=log,
        )
        app.run("app")
        return console.file.getvalue()

    return run


def test_answers_questions_and_keeps_history(chat):
    shown = chat("one", "two")
    assert "first heard one after 0 messages" in shown
    assert "first heard two after 2 messages" in shown


def test_blank_lines_are_ignored(chat):
    assert "heard" not in chat("", "   ")


def test_exit_stops_the_session(chat):
    assert "heard" not in chat("/exit", "one")


def test_ctrl_c_at_the_prompt_leaves(chat):
    shown = chat(KeyboardInterrupt(), "one")
    assert "heard" not in shown
    assert "See you next time" in shown


def test_chat_continues_after_an_error(chat):
    shown = chat("fail", "one")
    assert "[x] Gemini is busy." in shown
    assert "heard one after 0 messages" in shown


def test_ctrl_c_during_an_answer_returns_to_the_prompt(chat, monkeypatch):
    ask = Conversation.ask
    interruptions = iter([KeyboardInterrupt()])

    def interrupted_once(self, question, show_progress):
        if error := next(interruptions, None):
            raise error
        return ask(self, question, show_progress)

    monkeypatch.setattr(Conversation, "ask", interrupted_once)
    shown = chat("one", "two")
    assert "Stopped." in shown
    assert "heard two after 0 messages" in shown


def test_help_lists_commands(chat):
    shown = chat("/help")
    for name in ("/help", "/model", "/theme", "/exit"):
        assert name in shown


def test_mistyped_command_gets_a_suggestion(chat):
    assert "Try /theme." in chat("/thme")
    assert "Try /help." in chat("/zzzzzz")


def test_model_change_keeps_history_and_is_saved(chat):
    shown = chat("one", "/model gemini-3.8-flash", "two")
    assert "gemini-3.8-flash heard two after 2 messages" in shown
    assert Settings.load().model == "gemini-3.8-flash"


def test_unknown_model_shows_choices(chat):
    shown = chat("/model nope")
    assert "no option called nope" in shown
    assert "gemini-3.5-flash-lite" in shown
    assert Settings.load().model is None


def test_theme_change_is_saved(chat):
    assert "only supports the basic theme" in chat("/theme light")
    assert Settings.load().theme == "light"


def test_privacy_notice_appears_only_once(chat):
    settings = Settings()
    assert "Google may use them" in chat(settings=settings)
    assert "Google may use them" not in chat(settings=Settings.load())


def test_session_survives_unsaved_settings(chat, monkeypatch):
    def fail(self):
        raise OSError("disk full")

    monkeypatch.setattr(Settings, "save", fail)
    shown = chat("/theme light", "one")
    assert "Couldn't save your settings" in shown
    assert "heard one" in shown


def test_walk_returns_to_explore(chat, write_repo):
    write_repo({"app.py": "def a():\n    b()\n\n\ndef b(): ...\ndef c(): ...\n"})
    shown = chat("/walk a", "quit", "one")
    assert "Walk stopped." in shown
    assert "heard one after 0 messages" in shown


def test_a_bug_does_not_end_the_session(chat, monkeypatch, private_user_folder):
    def broken(self, name, model, last_answer):
        raise KeyError("something private")

    monkeypatch.setattr(Walker, "walk", broken)
    shown = chat("/walk", "one")
    assert "Something broke inside StepInto." in shown
    assert "heard one" in shown
    [log] = (private_user_folder / "logs").iterdir()
    text = log.read_text()
    assert '"kind": "KeyError"' in text
    assert "test_app.py:" in text
    assert "private" not in text
