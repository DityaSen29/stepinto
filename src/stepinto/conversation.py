"""Keep the messages in a chat and ask the model to continue it."""

from collections.abc import Iterator

from stepinto.background import NoResponseError, read_in_background
from stepinto.models.base import ChatModel, Message, ModelError, Role

TIME_LIMIT_SECONDS = 60

INSTRUCTIONS = """\
You are StepInto, a command-line tool that helps students understand code.
Be short, friendly and direct, like a patient senior developer.
Explain ideas instead of writing the user's code for them. Tiny examples are fine.
Answer general programming questions directly.
You can't open the user's repo or files yet. Only when a question is about their own
code, say so and ask them to paste it. Never guess what their code contains.
Write for a terminal: short paragraphs, no headings, no tables and no emoji."""


class Conversation:
    """The model remembers nothing, so every request sends all the messages."""

    def __init__(self, model: ChatModel) -> None:
        self.model = model
        self._messages: list[Message] = []

    @property
    def messages(self) -> tuple[Message, ...]:
        return tuple(self._messages)

    def ask(self, question: str) -> Iterator[str]:
        """Yield the reply in pieces, and remember it only if it finishes."""
        asked = [*self._messages, Message(Role.USER, question)]
        stream = self.model.stream_reply(asked, INSTRUCTIONS)
        pieces = []
        try:
            for piece in read_in_background(stream, TIME_LIMIT_SECONDS):
                pieces.append(piece)
                yield piece
        except NoResponseError as error:
            raise ModelError(
                "The model took too long to answer. Try again, or switch with /model."
            ) from error
        reply = "".join(pieces)
        if not reply.strip():
            raise ModelError("The model sent an empty answer. Try asking again.")
        self._messages = [*asked, Message(Role.MODEL, reply)]
