import json
import threading

import pytest
from fakes import FakeModel, ignore_progress, says

from stepinto.models import request
from stepinto.models.base import LimitReachedError, ModelError, TemporaryError
from stepinto.models.request import MAX_TRIES, Request, RequestSender, TimeLimits
from stepinto.run_log import RunLog


class Clock:
    """Stands in for time, so waiting takes no time."""

    def __init__(self):
        self.now = 0.0
        self.waits = []

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.waits.append(seconds)
        self.now += seconds


@pytest.fixture
def clock(monkeypatch):
    clock = Clock()
    monkeypatch.setattr(request, "time", clock)
    return clock


@pytest.fixture
def sender(tmp_path, clock):
    def build(*replies, total=180, each=45):
        build.shown = []
        build.model = FakeModel(*replies)
        build.log = RunLog(tmp_path / "log.jsonl")
        return RequestSender(
            build.model,
            build.log,
            lambda activity, wait_seconds=0: build.shown.append(
                (activity, wait_seconds)
            ),
            TimeLimits(each, total),
        )

    return build


ASK = Request((), "")


def test_tries_again_after_a_brief_problem(sender, clock):
    busy = TemporaryError("Gemini is busy.")
    assert sender(busy, busy, says("ok")).send(ASK).text == "ok"
    assert clock.waits == [1, 2]
    assert sender.shown[0] == ("Gemini had a problem, trying again", 1)
    events = [json.loads(line) for line in sender.log.path.read_text().splitlines()]
    assert [event["event"] for event in events] == ["retry", "retry", "model"]


def test_gives_up_after_a_few_tries(sender):
    with pytest.raises(TemporaryError, match="busy"):
        sender(*[TemporaryError("Gemini is busy.")] * 10).send(ASK)
    assert len(sender.model.requests) == MAX_TRIES


def test_lasting_problems_are_not_retried(sender, clock):
    with pytest.raises(ModelError, match="bad key"):
        sender(ModelError("bad key"), says("ok")).send(ASK)
    assert clock.waits == []


def test_waits_as_long_as_a_free_limit_asks(sender, clock):
    limit = LimitReachedError("used up", 44)
    assert sender(limit, says("ok")).send(ASK).text == "ok"
    assert clock.waits == [44]
    assert sender.shown == [("Free limit reached, trying again", 44)]


@pytest.mark.parametrize("seconds", [None, 3600])
def test_does_not_wait_for_a_daily_limit(sender, clock, seconds):
    with pytest.raises(LimitReachedError):
        sender(LimitReachedError("used up", seconds)).send(ASK)
    assert clock.waits == []


def test_never_waits_past_the_total_time(sender, clock):
    with pytest.raises(LimitReachedError):
        sender(LimitReachedError("used up", 30), total=30).send(ASK)
    assert clock.waits == []


def test_total_time_covers_every_request(sender, clock):
    many = sender(says("one"), says("two"), total=180)
    many.send(ASK)
    clock.now = 181
    with pytest.raises(ModelError, match="Stopped after 180 seconds"):
        many.send(ASK)
    assert len(sender.model.requests) == 1


def test_a_silent_model_is_retried_then_reported(tmp_path, monkeypatch):
    release = threading.Event()

    class SilentModel:
        tries = 0

        def reply(self, steps, instructions, tools):
            self.tries += 1
            release.wait(10)

    monkeypatch.setattr(request.time, "sleep", lambda seconds: None)
    model = SilentModel()
    sender = RequestSender(
        model,
        RunLog(tmp_path / "log"),
        ignore_progress,
        TimeLimits(request_seconds=0.1, total_seconds=30),
    )
    with pytest.raises(TemporaryError, match="took too long"):
        sender.send(ASK)
    release.set()
    assert model.tries == MAX_TRIES
