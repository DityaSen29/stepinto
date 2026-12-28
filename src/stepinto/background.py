"""Read a slow stream without freezing the terminal."""

import time
from collections.abc import Iterable, Iterator
from queue import Empty, Queue
from threading import Event, Thread

# Short waits let Ctrl-C through. On Windows, one long wait would block it.
CHECK_EVERY_SECONDS = 0.1


class NoResponseError(Exception):
    """Nothing arrived within the time limit."""


class _Finished:
    """Marks the end of a stream, with the error that ended it, if any."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error


def read_in_background(
    stream: Iterable[str], time_limit_seconds: float
) -> Iterator[str]:
    """Yield from a stream, giving up if the gap between pieces is too long."""
    received: Queue[str | _Finished] = Queue()
    cancelled = Event()

    def read() -> None:
        try:
            for piece in stream:
                if cancelled.is_set():
                    return
                received.put(piece)
        except Exception as error:
            received.put(_Finished(error))
        else:
            received.put(_Finished())

    # A daemon thread can't keep StepInto open after the user quits.
    Thread(target=read, daemon=True).start()
    try:
        while True:
            item = _wait_for_next(received, time_limit_seconds)
            if isinstance(item, str):
                yield item
            elif item.error:
                raise item.error
            else:
                return
    finally:
        cancelled.set()


def _wait_for_next(
    received: "Queue[str | _Finished]", time_limit_seconds: float
) -> str | _Finished:
    deadline = time.monotonic() + time_limit_seconds
    while time.monotonic() < deadline:
        try:
            return received.get(timeout=CHECK_EVERY_SECONDS)
        except Empty:
            continue
    raise NoResponseError
