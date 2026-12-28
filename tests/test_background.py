import threading
import time

import pytest

from stepinto.background import NoResponseError, call_in_background


def test_returns_the_result():
    assert call_in_background(lambda: "done", 5) == "done"


def test_passes_errors_through():
    def broken():
        raise ValueError("boom")

    with pytest.raises(ValueError, match="boom"):
        call_in_background(broken, 5)


def test_gives_up_when_nothing_comes_back():
    release = threading.Event()
    started = time.monotonic()
    with pytest.raises(NoResponseError):
        call_in_background(lambda: release.wait(10), 0.2)
    assert time.monotonic() - started < 5
    release.set()
