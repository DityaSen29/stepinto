"""The agent loop: ask the model, run the tools it wants, and repeat."""

from collections.abc import Sequence

from stepinto.mode import Mode
from stepinto.models.base import (
    ChatModel,
    Message,
    Reply,
    Role,
    Step,
    ToolResult,
)
from stepinto.models.request import Request, RequestSender, TimeLimits, text_of
from stepinto.progress import ShowProgress
from stepinto.run_log import RunLog
from stepinto.tool import Tool
from stepinto.toolbox import Toolbox

LIMITS = TimeLimits(request_seconds=45, total_seconds=180)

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
        show_progress: ShowProgress,
    ) -> None:
        self._mode = mode
        self._sender = RequestSender(model, log, show_progress, LIMITS)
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
        return self._sender.send(Request(steps, self._mode.instructions, tools))
