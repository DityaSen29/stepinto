"""Start StepInto from the command line."""

import argparse
import io
import sys
from pathlib import Path

from stepinto import __version__
from stepinto.app import App
from stepinto.conversation import Conversation
from stepinto.explore import explore_mode
from stepinto.models.gemini import DEFAULT_MODEL, MODELS, GeminiModel
from stepinto.references import ReferenceChecker
from stepinto.repo.files import RepoFiles
from stepinto.repo_summary import summarize
from stepinto.run_log import RunLog, new_log_path
from stepinto.settings import Settings, create_key_file, find_api_key
from stepinto.terminal.keyboard import choose_keyboard
from stepinto.terminal.screen import Screen
from stepinto.terminal.theme import DEFAULT_THEME, THEMES
from stepinto.walk.walker import Walker


def main(arguments: list[str] | None = None) -> int:
    options = _read_options(arguments)
    settings = Settings.load()
    screen = _create_screen(settings, plain=options.plain)
    if not options.folder.is_dir():
        screen.error(f"{options.folder} isn't a folder.")
        return 2
    api_key = find_api_key()
    if api_key is None:
        _explain_missing_key(screen)
        return 1
    model_name = settings.model if settings.model in MODELS else DEFAULT_MODEL
    files = RepoFiles(options.folder)
    log = RunLog(new_log_path())
    keyboard = choose_keyboard(screen)
    app = App(
        screen=screen,
        keyboard=keyboard,
        settings=settings,
        conversation=Conversation(
            GeminiModel(api_key, model_name),
            explore_mode(files),
            ReferenceChecker(files),
            log,
        ),
        walker=Walker(screen, keyboard, files, log),
        connect=lambda name: GeminiModel(api_key, name),
        model_name=model_name,
        log=log,
    )
    app.run(str(summarize(files)))
    return 0


def _read_options(arguments: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="stepinto", description="Understand code one step at a time."
    )
    parser.add_argument(
        "folder",
        nargs="?",
        type=Path,
        default=Path(),
        help="the repo to open (default: the current folder)",
    )
    parser.add_argument(
        "--plain",
        action="store_true",
        help="no colours, borders or special symbols",
    )
    parser.add_argument(
        "--version", action="version", version=f"stepinto {__version__}"
    )
    return parser.parse_args(arguments)


def _create_screen(settings: Settings, *, plain: bool) -> Screen:
    # Some Windows terminals can't show every character. Show "?" over crashing.
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(errors="replace")
    encoding = (sys.stdout.encoding or "").lower().replace("-", "")
    is_limited = not sys.stdout.isatty() or encoding != "utf8"
    theme = settings.theme if settings.theme in tuple(THEMES) else DEFAULT_THEME
    return Screen(theme_name=theme, plain=plain or is_limited)


def _explain_missing_key(screen: Screen) -> None:
    path = create_key_file()
    screen.message("StepInto needs a free Gemini API key.")
    screen.blank_line()
    screen.table(
        [
            ("1", "Get a key: https://aistudio.google.com/apikey"),
            ("2", f"Paste it into this file: {path}"),
            ("3", "Save the file and run stepinto again"),
        ]
    )


if __name__ == "__main__":
    sys.exit(main())
