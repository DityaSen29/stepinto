import threading
import time

import pytest

from stepinto.background import NoResponseError, read_in_background


def test_passes_pieces_through_in_order():
    assert list(read_in_background(["a", "b"], 5)) == ["a", "b"]


def test_passes_errors_through():
    def broken():
        yield "a"
        raise ValueError("boom")

    stream = read_in_background(broken(), 5)
    assert next(stream) == "a"
    with pytest.raises(ValueError, match="boom"):
        next(stream)


def test_gives_up_when_nothing_arrives():
    release = threading.Event()

    def silent():
        release.wait(10)
        yield "too late"

    started = time.monotonic()
    with pytest.raises(NoResponseError):
        next(read_in_background(silent(), 0.2))
    assert time.monotonic() - started < 5
    release.set()


def test_stops_reading_after_the_user_leaves():
    produced = []
    may_continue = threading.Event()

    def endless():
        for number in range(1000):
            produced.append(number)
            yield str(number)
            may_continue.wait(5)

    stream = read_in_background(endless(), 5)
    next(stream)
    stream.close()
    may_continue.set()
    time.sleep(0.2)
    assert len(produced) <= 2
