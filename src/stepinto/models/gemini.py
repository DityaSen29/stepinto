"""Connect to Google's Gemini models."""

from collections.abc import Iterator, Sequence
from typing import Any

from google import genai

from stepinto.models.base import (
    LimitReachedError,
    Message,
    ModelError,
    Reply,
    Role,
    Step,
    Thought,
    ToolCall,
    ToolResult,
)
from stepinto.tool import Tool

MODELS = ("gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3.8-flash")
DEFAULT_MODEL = MODELS[0]

MESSAGE_TYPES = {Role.USER: "user_input", Role.MODEL: "model_output"}
PARAMETER_TYPES = {str: "string", int: "integer"}

# One retry covers a brief hiccup without leaving the user waiting. Limits (429) are
# left out, because the library would wait for up to a minute without saying so.
HTTP_OPTIONS = {
    "timeout": 60_000,
    "retry_options": {"attempts": 2, "http_status_codes": [408, 500, 502, 503, 504]},
}
LIMIT_REACHED = 429


class GeminiModel:
    """A Gemini model that remembers nothing between calls."""

    def __init__(self, api_key: str, name: str = DEFAULT_MODEL) -> None:
        self._client = genai.Client(api_key=api_key, http_options=HTTP_OPTIONS)
        self._name = name

    def reply(
        self, steps: Sequence[Step], instructions: str, tools: Sequence[Tool]
    ) -> Reply:
        """Return the model's next steps, or raise ModelError."""
        try:
            interaction = self._client.interactions.create(
                model=self._name,
                input=[_to_gemini(step) for step in steps],
                system_instruction=instructions,
                tools=[_describe(tool) for tool in tools],
                store=False,  # Don't keep the conversation on Google's servers.
            )
        except Exception as error:
            # The library has no public base class for its errors, so sort them
            # by status code. The original stays attached for debugging.
            if getattr(error, "status_code", None) == LIMIT_REACHED:
                wait = _seconds_to_wait(error)
                raise LimitReachedError(explain(error), wait) from error
            raise ModelError(explain(error)) from error
        usage = interaction.usage
        return Reply(
            steps=tuple(_from_gemini(interaction.steps or [])),
            input_tokens=(usage and usage.total_input_tokens) or 0,
            output_tokens=(usage and usage.total_output_tokens) or 0,
        )


def explain(error: Exception) -> str:
    """Turn a library error into advice the user can act on."""
    status = getattr(error, "status_code", None)
    if status in (401, 403) or "API_KEY_INVALID" in str(error):
        return "Gemini didn't accept your API key. Check it and start StepInto again."
    if status == 404:
        return "That model isn't available. Pick another one with /model."
    if status == LIMIT_REACHED:
        return (
            "Gemini's free limit is used up for now. "
            "Try again later, or switch with /model."
        )
    if status is not None and status >= 500:
        return "Gemini is busy. Try again, or switch with /model."
    if status is not None:
        return f"Gemini couldn't handle that request (error {status})."
    return "Couldn't reach Gemini. Check your internet connection and try again."


def _seconds_to_wait(error: Exception) -> int | None:
    """Read how long Google asks us to wait, if it says."""
    response = getattr(error, "response", None)
    seconds = response.headers.get("retry-after", "") if response else ""
    return int(seconds) if seconds.isdigit() else None


def _to_gemini(step: Step) -> dict[str, Any]:
    match step:
        case Message(role, text):
            content = [{"type": "text", "text": text}]
            return {"type": MESSAGE_TYPES[role], "content": content}
        case Thought(signature):
            return {"type": "thought", "signature": signature}
        case ToolCall(id, name, arguments):
            return {
                "type": "function_call",
                "id": id,
                "name": name,
                "arguments": dict(arguments),
            }
        case ToolResult(call, text, is_error):
            return {
                "type": "function_result",
                "call_id": call.id,
                "name": call.name,
                "result": text,
                "is_error": is_error,
            }


def _from_gemini(steps: Sequence[Any]) -> Iterator[Step]:
    """Convert the kinds of step we use, and ignore any others."""
    for step in steps:
        if step.type == "thought" and step.signature:
            yield Thought(step.signature)
        elif step.type == "function_call":
            yield ToolCall(step.id, step.name, step.arguments or {})
        elif step.type == "model_output":
            texts = [part.text for part in step.content or [] if part.type == "text"]
            yield Message(Role.MODEL, "".join(texts))


def _describe(tool: Tool) -> dict[str, Any]:
    properties = {
        parameter.name: {
            "type": PARAMETER_TYPES[parameter.type],
            "description": parameter.description,
        }
        for parameter in tool.parameters
    }
    required = [
        parameter.name for parameter in tool.parameters if parameter.is_required
    ]
    return {
        "type": "function",
        "name": tool.name,
        "description": tool.description,
        "parameters": {
            "type": "object",
            "properties": properties,
            "required": required,
        },
    }
