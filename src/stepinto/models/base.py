"""What StepInto needs from any AI model."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import Enum
from typing import Any, Protocol

from stepinto.tool import Tool


class Role(Enum):
    USER = "user"
    MODEL = "model"


@dataclass(frozen=True)
class Message:
    role: Role
    text: str


@dataclass(frozen=True)
class Thought:
    """The model's private notes, sealed. It needs them back to carry on."""

    signature: str


@dataclass(frozen=True)
class ToolCall:
    """The model asking for a tool to be run."""

    id: str
    name: str
    arguments: Mapping[str, Any]


@dataclass(frozen=True)
class ToolResult:
    """What a tool found, or why it failed."""

    call: ToolCall
    text: str
    is_error: bool = False


Step = Message | Thought | ToolCall | ToolResult


@dataclass(frozen=True)
class Reply:
    """Everything the model sent back from one request."""

    steps: tuple[Step, ...]
    input_tokens: int = 0
    output_tokens: int = 0

    @property
    def text(self) -> str:
        messages = [step.text for step in self.steps if isinstance(step, Message)]
        return "\n\n".join(messages).strip()

    @property
    def tool_calls(self) -> list[ToolCall]:
        return [step for step in self.steps if isinstance(step, ToolCall)]


class ModelError(Exception):
    """The model couldn't answer. The message is written for the user."""


class TemporaryError(ModelError):
    """Something that may well work on another try."""


class LimitReachedError(ModelError):
    """The user's free limit is used up, perhaps only for a moment."""

    def __init__(self, message: str, retry_after_seconds: int | None) -> None:
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds


class ChatModel(Protocol):
    """Any model that can continue a conversation and ask for tools."""

    def reply(
        self, steps: Sequence[Step], instructions: str, tools: Sequence[Tool]
    ) -> Reply:
        """Return the model's next steps, or raise ModelError."""
        ...
