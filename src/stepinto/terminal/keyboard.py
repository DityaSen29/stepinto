"""Read what the user types."""

import sys
from typing import Protocol

from prompt_toolkit import PromptSession
from prompt_toolkit.output import ColorDepth
from prompt_toolkit.styles import Style

from stepinto.terminal.screen import Screen

# prompt_toolkit has its own names for the terminal's basic colours.
BASIC_COLORS = {
    "cyan": "ansicyan",
    "blue": "ansiblue",
    "magenta": "ansimagenta",
    "bright_magenta": "ansibrightmagenta",
}


class Keyboard(Protocol):
    def read_line(self, mode: str, depth: int = 1) -> str:
        """Return one line, or raise EOFError when there is no more input.

        The prompt's colour shows how deep into the code we are.
        """
        ...


class InteractiveKeyboard:
    """Typing in a real terminal, with editing and history."""

    def __init__(self, screen: Screen) -> None:
        self._screen = screen
        self._session: PromptSession[str] = PromptSession()

    def read_line(self, mode: str, depth: int = 1) -> str:
        color = self._screen.theme.depth_color(depth)
        style = Style.from_dict({"prompt": BASIC_COLORS.get(color, color)})
        return self._session.prompt(
            [("class:prompt", _prompt_text(mode, self._screen))],
            style=style,
            color_depth=None if self._screen.shows_color else ColorDepth.DEPTH_1_BIT,
        )


class PipedKeyboard:
    """Input sent from a file or another program."""

    def __init__(self, screen: Screen) -> None:
        self._screen = screen

    def read_line(self, mode: str, depth: int = 1) -> str:
        line = input(_prompt_text(mode, self._screen))
        self._screen.blank_line()
        return line


def choose_keyboard(screen: Screen) -> Keyboard:
    if sys.stdin.isatty() and sys.stdout.isatty():
        return InteractiveKeyboard(screen)
    return PipedKeyboard(screen)


def _prompt_text(mode: str, screen: Screen) -> str:
    return f"{mode} {screen.symbols.prompt} "
