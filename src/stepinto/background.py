"""Wait for something slow without freezing the terminal."""

import time
from collections.abc import Callable
from queue import Empty, Queue
from threading import Thread
from typing import TypeVar

# Short waits let Ctrl-C through. On Windows, one long wait would block it.
CHECK_EVERY_SECONDS = 0.1

Result = TypeVar("Result")


class NoResponseError(Exception):
    """Nothing came back within the time limit."""


def call_in_background(
    function: Callable[[], Result], time_limit_seconds: float
) -> Result:
    """Return the function's result, or give up when time runs out."""
    outcome: Queue[tuple[Result | None, Exception | None]] = Queue()

    def call() -> None:
        try:
            outcome.put((function(), None))
        except Exception as error:
            outcome.put((None, error))

    # A daemon thread can't keep StepInto open after the user quits.
    Thread(target=call, daemon=True).start()
    result, error = _wait_for(outcome, time_limit_seconds)
    if error:
        raise error
    return result  # type: ignore[return-value]


def _wait_for(outcome: Queue, time_limit_seconds: float) -> tuple:
    deadline = time.monotonic() + time_limit_seconds
    while time.monotonic() < deadline:
        try:
            return outcome.get(timeout=CHECK_EVERY_SECONDS)
        except Empty:
            continue
    raise NoResponseError
