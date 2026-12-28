"""The agent loop: ask the model, run the tools it wants, and repeat."""

import time
from collections.abc import Callable, Sequence

from stepinto.mode import Mode
from stepinto.models.base import (
    ChatModel,
    LimitReachedError,
    Message,
    Reply,
    Role,
    Step,
    ToolResult,
)
from stepinto.models.request import Request, send, text_of
from stepinto.run_log import RunLog
from stepinto.tool import Tool
from stepinto.toolbox import Toolbox

TIME_LIMIT_SECONDS = 60

# Free limits reset every minute. A longer wait means a daily limit was reached.
LONGEST_WAIT_SECONDS = 60
MAX_WAITS = 3

MAX_FINAL_TRIES = 3
NO_CALLS_LEFT = "Not run. You have no tool calls left, so answer in plain text."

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
                return text_of(reply)
            steps += [self._toolbox.use(call) for call in reply.tool_calls]
        return self._final_answer(steps)

    def _final_answer(self, steps: list[Step]) -> str:
        """Get an answer without tools. The model sometimes asks for one anyway."""
        steps.append(LAST_STEP)
        for _ in range(MAX_FINAL_TRIES):
            reply = self._ask_model(steps, ())
            steps += reply.steps
            if reply.text or not reply.tool_calls:
                break
            steps += [
                ToolResult(call, NO_CALLS_LEFT, is_error=True)
                for call in reply.tool_calls
            ]
        return text_of(reply)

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
        request = Request(steps, self._mode.instructions, tools)
        return send(request, self._model, self._log, TIME_LIMIT_SECONDS)
