from prompt_toolkit.application import create_app_session
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput

from stepinto.terminal.keyboard import (
    InteractiveKeyboard,
    PipedKeyboard,
    choose_keyboard,
)
from stepinto.terminal.screen import Screen


def test_reads_typed_line_in_every_theme():
    with (
        create_pipe_input() as typed,
        create_app_session(input=typed, output=DummyOutput()),
    ):
        screen = Screen()
        keyboard = InteractiveKeyboard(screen)
        for theme in ("dark", "light", "basic"):
            screen.set_theme(theme)
            typed.send_text("hello\r")
            assert keyboard.read_line("explore") == "hello"


def test_uses_piped_input_when_there_is_no_terminal():
    assert isinstance(choose_keyboard(Screen()), PipedKeyboard)
