"""The chat loop: read a line, then run a command or ask the model."""

from collections.abc import Callable, Collection
from dataclasses import dataclass
from difflib import get_close_matches

from stepinto.conversation import Conversation
from stepinto.models.base import ChatModel, ModelError
from stepinto.models.gemini import MODELS
from stepinto.run_log import RunLog
from stepinto.settings import Settings
from stepinto.terminal.keyboard import Keyboard
from stepinto.terminal.screen import Screen
from stepinto.terminal.theme import THEMES
from stepinto.walk.walker import Walker

PRIVACY_NOTICE = (
    "Your questions, and the parts of this repo needed to answer them, go to "
    "Google's Gemini. On the free tier, Google may use them to improve its "
    "products, so open public repos only."
)


@dataclass(frozen=True)
class Command:
    run: Callable[[str], None]
    usage: str
    description: str


class App:
    """One StepInto session."""

    def __init__(
        self,
        screen: Screen,
        keyboard: Keyboard,
        settings: Settings,
        conversation: Conversation,
        walker: Walker,
        connect: Callable[[str], ChatModel],
        model_name: str,
        log: RunLog,
    ) -> None:
        self._screen = screen
        self._keyboard = keyboard
        self._settings = settings
        self._connect = connect
        self._model_name = model_name
        self._conversation = conversation
        self._walker = walker
        self._log = log
        self._last_answer = ""
        self._is_running = False
        self._commands = {
            "/walk": Command(self._walk, "/walk [name]", "Step through real code"),
            "/help": Command(self._show_help, "/help", "Show this list"),
            "/model": Command(
                self._change_model, "/model [name]", "See or change the AI model"
            ),
            "/theme": Command(
                self._change_theme, "/theme [name]", "See or change the colours"
            ),
            "/exit": Command(self._exit, "/exit", "Leave StepInto"),
        }

    def run(self, repo: str) -> None:
        """Welcome the user, then answer until they leave."""
        self._screen.welcome(repo, self._model_name)
        self._screen.message("Ask about this repo, or type /walk to step through it.")
        self._show_privacy_notice_once()
        self._is_running = True
        while self._is_running:
            self._screen.blank_line()
            try:
                line = self._keyboard.read_line("explore").strip()
            except (EOFError, KeyboardInterrupt):
                break
            self._handle_safely(line)
        self._screen.hint("See you next time.")

    def _show_privacy_notice_once(self) -> None:
        if self._settings.has_seen_repo_privacy_notice:
            return
        self._screen.blank_line()
        self._screen.message(PRIVACY_NOTICE)
        self._settings.has_seen_repo_privacy_notice = True
        self._save_settings()

    def _handle_safely(self, line: str) -> None:
        """Keep the session open if there's a bug in StepInto."""
        try:
            self._handle(line)
        except Exception as error:
            self._log.record_crash(error)
            self._screen.error("Something broke inside StepInto. You can carry on.")
            self._screen.hint(f"Details are in {self._log.path}")

    def _handle(self, line: str) -> None:
        if line.startswith("/"):
            self._run_command(line)
        elif line:
            self._answer(line)

    def _answer(self, question: str) -> None:
        self._screen.blank_line()
        try:
            with self._screen.working() as show_progress:
                answer = self._conversation.ask(question, show_progress)
            self._last_answer = answer
            self._screen.reply(answer)
        except ModelError as error:
            self._screen.error(str(error))
        except KeyboardInterrupt:
            self._screen.hint("Stopped. That question won't be remembered.")

    # Commands

    def _walk(self, name: str) -> None:
        self._screen.blank_line()
        try:
            self._walker.walk(name, self._conversation.model, self._last_answer)
        except KeyboardInterrupt:
            self._screen.hint("Stopped.")

    def _run_command(self, line: str) -> None:
        name, _, argument = line.partition(" ")
        command = self._commands.get(name.lower())
        if command:
            command.run(argument.strip())
            return
        similar = get_close_matches(name.lower(), self._commands, n=1)
        suggestion = similar[0] if similar else "/help"
        self._screen.error(f"There's no {name} command. Try {suggestion}.")

    def _show_help(self, _argument: str) -> None:
        self._screen.table(
            (command.usage, command.description) for command in self._commands.values()
        )
        self._screen.hint("Ctrl-C stops an answer, or leaves when nothing is running.")

    def _change_model(self, name: str) -> None:
        if not self._is_choice(name, MODELS, self._model_name, "/model"):
            return
        self._conversation.model = self._connect(name)
        self._model_name = self._settings.model = name
        self._save_settings()
        self._screen.success(f"Now using {name}. Your conversation is kept.")

    def _change_theme(self, name: str) -> None:
        if not self._is_choice(name, THEMES, self._screen.theme_name, "/theme"):
            return
        self._screen.set_theme(name)
        self._settings.theme = name
        self._save_settings()
        if self._screen.theme_name == name:
            self._screen.success(f"Now using the {name} theme.")
        else:
            self._screen.message("This terminal only supports the basic theme.")

    def _is_choice(
        self, name: str, choices: Collection[str], current: str, command: str
    ) -> bool:
        """Check a name, showing the choices when it's missing or wrong."""
        if name in choices:
            return True
        if name:
            self._screen.error(f"There's no option called {name}.")
        self._screen.table(
            (choice, "in use" if choice == current else "") for choice in choices
        )
        self._screen.hint(f"Type {command} and a name to switch.")
        return False

    def _exit(self, _argument: str) -> None:
        self._is_running = False

    def _save_settings(self) -> None:
        try:
            self._settings.save()
        except OSError:
            self._screen.error("Couldn't save your settings for next time.")
