"""What StepInto needs from any AI model."""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from enum import Enum
from typing import Protocol


class Role(Enum):
    USER = "user"
    MODEL = "model"


@dataclass(frozen=True)
class Message:
    role: Role
    text: str


class ModelError(Exception):
    """The model couldn't answer. The message is written for the user."""


class ChatModel(Protocol):
    """Any model that can continue a conversation."""

    def stream_reply(
        self, messages: Sequence[Message], instructions: str
    ) -> Iterator[str]:
        """Yield the reply in pieces, or raise ModelError."""
        ...
