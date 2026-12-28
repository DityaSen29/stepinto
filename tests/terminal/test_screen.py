import io

import pytest
from rich.console import Console

from stepinto.terminal.screen import PANEL_WIDTH, PathEntry, Screen
from stepinto.terminal.theme import THEMES


def make_screen(*, width=80, plain=False, colors="truecolor", theme="dark"):
    console = Console(
        file=io.StringIO(),
        width=width,
        color_system=None if plain else colors,
        force_terminal=not plain,
        highlight=False,
        legacy_windows=False,
        _environ={},
    )
    return Screen(console, theme, plain=plain)


def output(screen):
    return screen.console.file.getvalue()


def test_welcome_panel_lines_up():
    screen = make_screen(colors=None)
    screen.welcome("notes-app · Python · 42 files", "gemini")
    lines = output(screen).splitlines()
    assert {len(line) for line in lines} == {PANEL_WIDTH}
    assert "StepInto" in output(screen)


def test_long_names_stay_inside_the_panel():
    screen = make_screen(colors=None)
    screen.welcome("a-very-long-name-" * 5, "gemini")
    assert {len(line) for line in output(screen).splitlines()} == {PANEL_WIDTH}


def test_narrow_terminal_drops_the_border():
    screen = make_screen(width=50, colors=None)
    screen.welcome("app", "gemini")
    assert "│" not in output(screen)
    assert "StepInto" in output(screen)


def test_plain_output_is_only_simple_characters():
    screen = make_screen(plain=True)
    screen.welcome("app · Python", "gemini")
    screen.success("Saved")
    screen.error("Broken")
    screen.reply("**Hi**")
    assert output(screen).isascii()
    assert "\x1b" not in output(screen)


def test_each_logo_step_uses_its_depth_color():
    screen = make_screen()
    screen.welcome("app", "gemini")
    assert "38;2;34;211;238" in output(screen)  # Cyan #22d3ee
    assert "38;2;167;139;250" in output(screen)  # Violet #a78bfa


def test_basic_theme_is_used_when_the_terminal_needs_it():
    assert make_screen(colors="standard", theme="dark").theme_name == "basic"


@pytest.mark.parametrize("theme", THEMES)
def test_every_theme_can_show_a_reply(theme):
    screen = make_screen(theme=theme)
    screen.reply("Use `x`:\n\n```python\nx = 1\n```\n\n- [a](http://b)")
    assert "x" in output(screen)


def test_reply_cannot_send_terminal_commands():
    screen = make_screen(colors=None, plain=True)
    screen.reply("\x1b]0;hacked\x07 hello")
    assert "\x1b" not in output(screen)


def test_plain_output_lists_each_activity():
    screen = make_screen(plain=True)
    with screen.working() as show_progress:
        show_progress("Reading\x1b notes.py")
    assert output(screen).strip() == "Reading notes.py"


def test_plain_output_says_how_long_a_wait_is():
    screen = make_screen(plain=True)
    with screen.working() as show_progress:
        show_progress("Trying again", wait_seconds=9)
    assert output(screen).strip() == "Trying again in 9 seconds"


def test_status_line_updates_in_a_terminal():
    screen = make_screen()
    with screen.working() as show_progress:
        show_progress("Reading notes.py")
    assert "Thinking" in output(screen)
    assert "Reading notes.py" in output(screen)
    assert "0s · Ctrl-C to stop" in output(screen)


def test_path_goes_one_level_deeper_for_each_function():
    screen = make_screen(colors=None)
    screen.path([PathEntry("main()", "a.py:1"), PathEntry("b()", "b.py:2")] * 2)
    lines = output(screen).splitlines()
    assert lines[0].startswith("  main()")
    assert lines[1].startswith("  └─▸ b()")
    assert lines[3].startswith("          └─▸ b()")
    assert lines[0].index("a.py:1") == lines[1].index("b.py:2")


def test_code_keeps_its_line_numbers():
    for plain in (False, True):
        screen = make_screen(plain=plain, colors=None)
        screen.code(["    if a:", "        b()\x1b[2J"], first_line=41)
        first, second = output(screen).splitlines()
        assert first.split() == ["41", "if", "a:"]
        assert second.split() == ["42", "b()[2J"]


def test_depth_colours_repeat_after_the_fourth():
    theme = THEMES["dark"]
    assert theme.depth_color(1) == theme.depth_color(5) == theme.accent
