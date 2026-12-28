"""Print everything StepInto shows, in one consistent style."""

from collections.abc import Iterable, Iterator
from itertools import zip_longest

from rich.console import Console
from rich.markdown import Markdown
from rich.padding import Padding
from rich.panel import Panel
from rich.style import Style
from rich.table import Table
from rich.text import Text
from rich.theme import Theme as RichTheme

from stepinto import __version__
from stepinto.terminal.text import complete_blocks, remove_control_characters
from stepinto.terminal.theme import (
    DEFAULT_THEME,
    FANCY_SYMBOLS,
    PLAIN_SYMBOLS,
    THEMES,
    Theme,
)

LOGO_STEPS = ("██", "████", "██████")
PANEL_WIDTH = 60
INDENT = 2


class Screen:
    """The terminal, seen as a few kinds of message."""

    def __init__(
        self,
        console: Console | None = None,
        theme_name: str = DEFAULT_THEME,
        *,
        plain: bool = False,
    ) -> None:
        self.console = console or Console(
            highlight=False, color_system=None if plain else "auto"
        )
        self.is_plain = plain
        self.symbols = PLAIN_SYMBOLS if plain else FANCY_SYMBOLS
        self.set_theme(theme_name)

    @property
    def shows_full_color(self) -> bool:
        return self.console.color_system in ("256", "truecolor")

    @property
    def shows_color(self) -> bool:
        return not (self.is_plain or self.console.no_color)

    def set_theme(self, name: str) -> None:
        """Switch colours, using basic ones if the terminal needs them."""
        self.theme_name = name if self.shows_full_color else "basic"
        self.theme: Theme = THEMES[self.theme_name]
        self.console.push_theme(_markdown_theme(self.theme))

    def welcome(self, repo: str, model: str) -> None:
        """Show the opening panel."""
        details = [remove_control_characters(text) for text in (repo, model)]
        if self.is_plain:
            self.console.print(f"StepInto v{__version__}")
            self.console.print("Understand code one step at a time")
            for detail in details:
                self.console.print(Text(detail.replace("·", self.symbols.separator)))
        elif self.console.width < PANEL_WIDTH:
            self.console.print(self._welcome_content(details))
        else:
            self.console.print(
                Panel(
                    self._welcome_content(details),
                    width=PANEL_WIDTH,
                    padding=(1, 2),
                    border_style=self.theme.quiet,
                )
            )

    def _welcome_content(self, details: list[str]) -> Table:
        title = Text.assemble(
            ("StepInto", "bold"), (f"  v{__version__}", self.theme.quiet)
        )
        lines = [title, Text("Understand code one step at a time")]
        lines += [Text(detail, self.theme.quiet) for detail in details]
        logo = map(Text, LOGO_STEPS, self.theme.depth)
        grid = Table.grid(padding=(0, 4, 0, 0))
        for step, line in zip_longest(logo, lines, fillvalue=Text()):
            grid.add_row(step, line)
        return grid

    def message(self, text: str) -> None:
        self._print_indented(Text(text))

    def hint(self, text: str) -> None:
        self._print_indented(Text(text, self.theme.quiet))

    def success(self, text: str) -> None:
        self._print_indented(Text(f"{self.symbols.correct} {text}", self.theme.correct))

    def error(self, text: str) -> None:
        self._print_indented(Text(f"{self.symbols.error} {text}", self.theme.error))

    def table(self, rows: Iterable[tuple[str, str]]) -> None:
        """Show names beside their descriptions."""
        grid = Table.grid(padding=(0, 3, 0, 0))
        for name, description in rows:
            grid.add_row(Text(name, self.theme.accent), Text(description))
        self._print_indented(grid)

    def blank_line(self) -> None:
        self.console.print()

    def reply(self, pieces: Iterable[str]) -> None:
        """Show a reply block by block, with a status line while waiting."""
        blocks = complete_blocks(pieces)
        is_first = True
        while (block := self._wait_for(blocks)) is not None:
            if not is_first:
                self.blank_line()
            is_first = False
            if self.is_plain:
                self._print_indented(Text(block))
            else:
                markdown = Markdown(
                    block, code_theme=self.theme.code_style, hyperlinks=False
                )
                self._print_indented(markdown)

    def _wait_for(self, blocks: Iterator[str]) -> str | None:
        if self.is_plain or not self.console.is_terminal:
            return next(blocks, None)
        status = Text("Thinking  (Ctrl-C to stop)", self.theme.quiet)
        with self.console.status(status, spinner_style=self.theme.accent):
            return next(blocks, None)

    def _print_indented(self, content: Text | Table | Markdown) -> None:
        self.console.print(Padding(content, (0, INDENT)))


def _markdown_theme(theme: Theme) -> RichTheme:
    return RichTheme(
        {
            "markdown.code": Style.parse(theme.accent),
            "markdown.item.bullet": Style.parse(theme.accent),
            "markdown.item.number": Style.parse(theme.accent),
            "markdown.link_url": Style.parse(theme.quiet),
        }
    )
