"""Remember a chat, and make sure its answers point to real code."""

from collections.abc import Callable

from stepinto.agent_loop import AgentLoop
from stepinto.mode import Mode
from stepinto.models.base import ChatModel, Message, ModelError, Role, Step
from stepinto.references import CheckedAnswer, ReferenceChecker
from stepinto.run_log import RunLog

CORRECTION = """\
These references don't exist: {missing}.
Write the answer again with correct references. Don't mention this correction."""


class Conversation:
    """The model remembers nothing, so every request sends all the messages."""

    def __init__(
        self, model: ChatModel, mode: Mode, references: ReferenceChecker, log: RunLog
    ) -> None:
        self.model = model
        self._mode = mode
        self._references = references
        self._log = log
        self._messages: list[Message] = []

    @property
    def messages(self) -> tuple[Message, ...]:
        return tuple(self._messages)

    def ask(self, question: str, show_progress: Callable[[str], None]) -> str:
        """Return an answer whose references are real, or raise ModelError."""
        self._log.record("question", text=question)
        asked = [*self._messages, Message(Role.USER, question)]
        loop = AgentLoop(self.model, self._mode, self._log, show_progress)
        try:
            answer = self._answer(asked, loop)
        except ModelError as error:
            # Only the cause's type, because its text could contain private details.
            cause = type(error.__cause__).__name__
            self._log.record("error", text=str(error), cause=cause)
            raise
        self._log.record("answer", text=answer.text, removed=answer.missing)
        # Tool results are left out. They're long, and can be looked up again.
        self._messages = [*asked, Message(Role.MODEL, answer.text)]
        return answer.text

    def _answer(self, asked: list[Message], loop: AgentLoop) -> CheckedAnswer:
        """Get an answer, giving the model one chance to fix its references."""
        steps: list[Step] = list(asked)
        checked = self._references.check(loop.run(steps))
        if not checked.missing:
            return checked
        self._log.record("correction", missing=checked.missing)
        request = CORRECTION.format(missing=", ".join(checked.missing))
        steps.append(Message(Role.USER, request))
        try:
            return self._references.check(loop.run(steps))
        except ModelError:
            return checked  # The first answer is still useful without them.
