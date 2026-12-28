"""Run the tools the model asks for, within limits."""

import json
from collections.abc import Sequence

from stepinto.models.base import ToolCall, ToolResult
from stepinto.progress import ShowProgress
from stepinto.run_log import RunLog
from stepinto.tool import Tool, ToolError

MAX_CALLS = 15
MAX_RESULT_CHARACTERS = 16_000


class Toolbox:
    """The tools for one question, with a limit on how often they're used."""

    def __init__(
        self, tools: Sequence[Tool], log: RunLog, show_progress: ShowProgress
    ) -> None:
        self._tools = {tool.name: tool for tool in tools}
        self._log = log
        self._show_progress = show_progress
        self._calls_left = MAX_CALLS
        self._seen: set[str] = set()

    @property
    def available(self) -> tuple[Tool, ...]:
        """The tools the model may still use, or none once the limit is reached."""
        return tuple(self._tools.values()) if self._calls_left > 0 else ()

    def use(self, call: ToolCall) -> ToolResult:
        """Run one call. Problems go back to the model so it can recover."""
        try:
            text, is_error = self._run(call), False
        except ToolError as error:
            text, is_error = str(error), True
        self._log.record(
            "tool",
            name=call.name,
            arguments=dict(call.arguments),
            characters=len(text),
            error=text if is_error else None,
        )
        return ToolResult(call, text, is_error)

    def _run(self, call: ToolCall) -> str:
        if self._calls_left <= 0:
            raise ToolError("There are no tool calls left. Answer with what you have.")
        self._calls_left -= 1
        tool = self._tools.get(call.name)
        if tool is None:
            raise ToolError(f"There is no tool called {call.name}.")
        request = json.dumps([call.name, dict(call.arguments)], sort_keys=True)
        if request in self._seen:
            raise ToolError("You already did exactly this. Use that result.")
        self._seen.add(request)
        self._show_progress(_describe(tool, call))
        return _limit(tool.call(call.arguments))


def _describe(tool: Tool, call: ToolCall) -> str:
    """Say what is happening, such as "Reading src/app.py"."""
    # Models send arguments in any order, so follow the tool's own order.
    values = [call.arguments.get(parameter.name) for parameter in tool.parameters]
    subject = next((value for value in values if value), "the repo")
    return f"{tool.activity} {subject}"


def _limit(text: str) -> str:
    if len(text) <= MAX_RESULT_CHARACTERS:
        return text
    return f"{text[:MAX_RESULT_CHARACTERS]}\n(Cut short. Ask for a smaller part.)"
