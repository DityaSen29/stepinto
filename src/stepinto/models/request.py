"""Send requests to a model, with retries, time limits and log entries."""

import time
from collections.abc import Sequence
from dataclasses import dataclass

from stepinto.background import NoResponseError, call_in_background
from stepinto.models.base import (
    ChatModel,
    LimitReachedError,
    ModelError,
    Reply,
    Step,
    TemporaryError,
)
from stepinto.progress import ShowProgress
from stepinto.run_log import RunLog
from stepinto.tool import Tool

MAX_TRIES = 3


@dataclass(frozen=True)
class Request:
    steps: Sequence[Step]
    instructions: str
    tools: Sequence[Tool] = ()


@dataclass(frozen=True)
class TimeLimits:
    request_seconds: float
    total_seconds: float  # For every request, retry and wait together.


class RequestSender:
    """Sends the requests for one task. The clock starts when it is created."""

    def __init__(
        self,
        model: ChatModel,
        log: RunLog,
        show_progress: ShowProgress,
        limits: TimeLimits,
    ) -> None:
        self._model = model
        self._log = log
        self._show_progress = show_progress
        self._limits = limits
        self._deadline = time.monotonic() + limits.total_seconds

    def send(self, request: Request) -> Reply:
        """Return the model's reply, or raise ModelError."""
        for tries in range(1, MAX_TRIES + 1):
            try:
                return self._try_once(request)
            except TemporaryError as error:
                self._wait_or_raise(error, tries, seconds=2 ** (tries - 1))
            except LimitReachedError as error:
                self._wait_or_raise(error, tries, seconds=error.retry_after_seconds)
        raise AssertionError("The last try either returns or raises.")

    def _wait_or_raise(
        self, error: ModelError, tries: int, seconds: int | None
    ) -> None:
        """Wait before another try, or raise the error if there's no point."""
        if tries == MAX_TRIES or seconds is None or seconds >= self._seconds_left():
            raise error
        is_limit = isinstance(error, LimitReachedError)
        reason = "Free limit reached" if is_limit else "Gemini had a problem"
        self._log.record("retry", reason=str(error), seconds=seconds)
        self._show_progress(f"{reason}, trying again", wait_seconds=seconds)
        time.sleep(seconds)

    def _try_once(self, request: Request) -> Reply:
        seconds_left = self._seconds_left()
        if seconds_left <= 0:
            raise ModelError(
                f"Stopped after {self._limits.total_seconds:.0f} seconds without a "
                "full answer. Ask something smaller, or switch with /model."
            )
        started = time.monotonic()
        try:
            reply = call_in_background(
                lambda: self._model.reply(
                    request.steps, request.instructions, request.tools
                ),
                min(self._limits.request_seconds, seconds_left),
            )
        except NoResponseError as error:
            raise TemporaryError(
                "Gemini took too long to answer. Try again, or switch with /model."
            ) from error
        self._log.record(
            "model",
            seconds=round(time.monotonic() - started, 1),
            input_tokens=reply.input_tokens,
            output_tokens=reply.output_tokens,
        )
        return reply

    def _seconds_left(self) -> float:
        return self._deadline - time.monotonic()


def text_of(reply: Reply) -> str:
    if not reply.text:
        raise ModelError("The model sent an empty answer. Try asking again.")
    return reply.text
