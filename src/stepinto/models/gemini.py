"""Connect to Google's Gemini models."""

from collections.abc import Iterator, Sequence
from math import ceil
from typing import Any

from google import genai

from stepinto.models.base import (
    LimitReachedError,
    Message,
    ModelError,
    Reply,
    Role,
    Step,
    TemporaryError,
    Thought,
    ToolCall,
    ToolResult,
)
from stepinto.tool import Tool

MODELS = ("gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3.8-flash")
DEFAULT_MODEL = MODELS[0]

MESSAGE_TYPES = {Role.USER: "user_input", Role.MODEL: "model_output"}
PARAMETER_TYPES = {str: "string", int: "integer"}

# The library would retry without telling the user, so RequestSender does it instead.
HTTP_OPTIONS = {"timeout": 60_000, "retry_options": {"attempts": 1}}

LIMIT_REACHED = 429
REQUEST_TIMEOUT = 408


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
            # The original stays attached for debugging.
            raise to_model_error(error) from error
        usage = interaction.usage
        return Reply(
            steps=tuple(_from_gemini(interaction.steps or [])),
            input_tokens=(usage and usage.total_input_tokens) or 0,
            output_tokens=(usage and usage.total_output_tokens) or 0,
        )


def to_model_error(error: Exception) -> ModelError:
    """Turn a library error into advice, and say if another try may help."""
    status = getattr(error, "status_code", None)
    # The library keeps its error classes private, so recognise them by name.
    kinds = {kind.__name__ for kind in type(error).__mro__}
    if status in (401, 403) or "API_KEY_INVALID" in str(error):
        return ModelError(
            "Gemini didn't accept your API key. Check it and start StepInto again."
        )
    if status == 404:
        return ModelError("That model isn't available. Pick another one with /model.")
    if status == LIMIT_REACHED:
        seconds = _seconds_to_wait(error)
        return LimitReachedError(
            f"This model's free limit is used up. Try again {_when(seconds)}, "
            "or switch with /model.",
            seconds,
        )
    if "APITimeoutError" in kinds or status == REQUEST_TIMEOUT:
        return TemporaryError(
            "Gemini took too long to answer. Try again, or switch with /model."
        )
    if "APIConnectionError" in kinds:
        return TemporaryError(
            "Couldn't reach Gemini. Check your internet connection and try again."
        )
    if "APIResponseValidationError" in kinds:
        return TemporaryError("Gemini sent a reply StepInto couldn't read. Try again.")
    if status is not None and status >= 500:
        return TemporaryError("Gemini is busy. Try again, or switch with /model.")
    if status is not None:
        return ModelError(f"Gemini couldn't handle that request (error {status}).")
    return ModelError(
        f"Something unexpected went wrong while asking Gemini ({type(error).__name__})."
    )


def _when(seconds: int | None) -> str:
    """Say roughly when a limit resets. Daily limits can take many hours."""
    if seconds is None:
        return "later"
    if seconds < 90:
        return f"in {seconds} seconds"
    minutes = ceil(seconds / 60)
    if minutes < 90:
        return f"in about {minutes} minutes"
    return f"in about {ceil(minutes / 60)} hours"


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
