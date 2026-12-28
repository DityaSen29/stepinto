"""The agent loop: ask the model, run the tools it wants, and repeat."""

import time
from collections.abc import Callable, Sequence

from stepinto.background import NoResponseError, call_in_background
from stepinto.mode import Mode
from stepinto.models.base import (
    ChatModel,
    LimitReachedError,
    Message,
    ModelError,
    Reply,
    Role,
    Step,
)
from stepinto.run_log import RunLog
from stepinto.tool import Tool
from stepinto.toolbox import Toolbox

TIME_LIMIT_SECONDS = 60

# Free limits reset every minute. A longer wait means a daily limit was reached.
LONGEST_WAIT_SECONDS = 60
MAX_WAITS = 3

LAST_STEP = Message(
    Role.USER,
    "You have no tool calls left. Answer my question now in plain text with what you "
    "found, and say what you couldn't check.",
)


class AgentLoop:
    """The work on one question."""

    def __init__(
        self,
        model: ChatModel,
        mode: Mode,
        log: RunLog,
        show_progress: Callable[[str], None],
    ) -> None:
        self._model = model
        self._mode = mode
        self._log = log
        self._show_progress = show_progress
        self._toolbox = Toolbox(mode.tools, log, show_progress)

    def run(self, steps: list[Step]) -> str:
        """Let the model use tools until it answers, adding to the steps."""
        while tools := self._toolbox.available:
            reply = self._ask_model(steps, tools)
            steps += reply.steps
            if not reply.tool_calls:
                return _text_of(reply)
            steps += [self._toolbox.use(call) for call in reply.tool_calls]
        steps.append(LAST_STEP)
        reply = self._ask_model(steps, ())
        steps += reply.steps
        return _text_of(reply)

    def _ask_model(self, steps: Sequence[Step], tools: Sequence[Tool]) -> Reply:
        """Send one request, waiting first if a free limit was reached."""
        for _ in range(MAX_WAITS):
            try:
                return self._send(steps, tools)
            except LimitReachedError as error:
                seconds = error.retry_after_seconds
                if seconds is None or seconds > LONGEST_WAIT_SECONDS:
                    raise
                self._log.record("wait", seconds=seconds)
                self._show_progress(f"Free limit reached, waiting {seconds} seconds")
                time.sleep(seconds)
                self._show_progress("Thinking")
        return self._send(steps, tools)

    def _send(self, steps: Sequence[Step], tools: Sequence[Tool]) -> Reply:
        started = time.monotonic()
        try:
            reply = call_in_background(
                lambda: self._model.reply(steps, self._mode.instructions, tools),
                TIME_LIMIT_SECONDS,
            )
        except NoResponseError as error:
            raise ModelError(
                "The model took too long to answer. Try again, or switch with /model."
            ) from error
        self._log.record(
            "model",
            seconds=round(time.monotonic() - started, 1),
            input_tokens=reply.input_tokens,
            output_tokens=reply.output_tokens,
        )
        return reply


def _text_of(reply: Reply) -> str:
    if not reply.text:
        raise ModelError("The model sent an empty answer. Try asking again.")
    return reply.text
