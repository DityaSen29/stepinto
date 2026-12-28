"""StepInto's colours and symbols. The PRD explains the choices."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Theme:
    """A colour for each role. A colour never means two things."""

    depth: tuple[str, str, str, str]  # How far into the code you are.
    correct: str
    not_quite: str
    error: str
    quiet: str
    code_style: str

    @property
    def accent(self) -> str:
        return self.depth[0]

    def depth_color(self, depth: int) -> str:
        """Return the colour for a depth. They repeat after the last one."""
        return self.depth[(depth - 1) % len(self.depth)]


THEMES = {
    "dark": Theme(
        depth=("#22d3ee", "#60a5fa", "#a78bfa", "#f472b6"),
        correct="#4ade80",
        not_quite="#fbbf24",
        error="#f87171",
        quiet="#94a3b8",
        code_style="monokai",
    ),
    "light": Theme(
        depth=("#0e7490", "#1d4ed8", "#6d28d9", "#be185d"),
        correct="#15803d",
        not_quite="#b45309",
        error="#b91c1c",
        quiet="#64748b",
        code_style="friendly",
    ),
    "basic": Theme(
        depth=("cyan", "blue", "magenta", "bright_magenta"),
        correct="green",
        not_quite="yellow",
        error="red",
        quiet="dim",
        code_style="ansi_dark",
    ),
}
DEFAULT_THEME = "dark"


@dataclass(frozen=True)
class Symbols:
    prompt: str
    correct: str
    not_quite: str
    error: str
    separator: str
    step: str


FANCY_SYMBOLS = Symbols("›", "✓", "~", "✗", "·", "└─▸")
PLAIN_SYMBOLS = Symbols(">", "[ok]", "[~]", "[x]", "-", "`->")
