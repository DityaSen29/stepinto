"""Connect to Google's Gemini models."""

from collections.abc import Iterator, Sequence

from google import genai

from stepinto.models.base import Message, ModelError, Role

MODELS = ("gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3.8-flash")
DEFAULT_MODEL = MODELS[0]

STEP_TYPES = {Role.USER: "user_input", Role.MODEL: "model_output"}

# One retry covers a brief hiccup without leaving the user waiting.
HTTP_OPTIONS = {"timeout": 60_000, "retry_options": {"attempts": 2}}


class GeminiModel:
    """A Gemini model that remembers nothing between calls."""

    def __init__(self, api_key: str, name: str = DEFAULT_MODEL) -> None:
        self._client = genai.Client(api_key=api_key, http_options=HTTP_OPTIONS)
        self._name = name

    def stream_reply(
        self, messages: Sequence[Message], instructions: str
    ) -> Iterator[str]:
        """Yield the reply in pieces, or raise ModelError."""
        try:
            events = self._client.interactions.create(
                model=self._name,
                input=[_to_step(message) for message in messages],
                system_instruction=instructions,
                stream=True,
                store=False,  # Don't keep the conversation on Google's servers.
            )
            for event in events:
                if event.event_type == "error":
                    raise ModelError("Gemini stopped partway through. Try again.")
                if event.event_type == "step.delta" and event.delta.type == "text":
                    yield event.delta.text
        except ModelError:
            raise
        except Exception as error:
            # The library has no public base class for its errors, so sort them
            # by status code. The original stays attached for debugging.
            raise ModelError(explain(error)) from error


def explain(error: Exception) -> str:
    """Turn a library error into advice the user can act on."""
    status = getattr(error, "status_code", None)
    if status in (401, 403) or "API_KEY_INVALID" in str(error):
        return "Gemini didn't accept your API key. Check it and start StepInto again."
    if status == 404:
        return "That model isn't available. Pick another one with /model."
    if status == 429:
        return (
            "Gemini's free limit is used up for now. "
            "Wait a minute, or switch with /model."
        )
    if status is not None and status >= 500:
        return "Gemini is busy. Try again, or switch with /model."
    if status is not None:
        return f"Gemini couldn't handle that request (error {status})."
    return "Couldn't reach Gemini. Check your internet connection and try again."


def _to_step(message: Message) -> dict:
    return {
        "type": STEP_TYPES[message.role],
        "content": [{"type": "text", "text": message.text}],
    }
