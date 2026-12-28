import pytest

from stepinto.terminal import activity
from stepinto.terminal.activity import ActivityLine
from stepinto.terminal.theme import THEMES


@pytest.fixture
def line(monkeypatch):
    """A line that can be drawn at any moment."""
    now = 0.0
    monkeypatch.setattr(activity.time, "monotonic", lambda: now)
    animated = ActivityLine("Thinking", THEMES["dark"])

    def at(seconds):
        nonlocal now
        now = seconds
        return animated.__rich__().plain

    at.update = animated.update
    return at


def test_climbs_the_steps_and_starts_again(line):
    frames = [line(quarter / 4)[:3] for quarter in range(5)]
    assert frames == ["   ", "▂  ", "▂▄ ", "▂▄▆", "   "]


def test_counts_the_seconds(line):
    assert line(0).endswith("Thinking  0s · Ctrl-C to stop")
    assert line(12.9).endswith("Thinking  12s · Ctrl-C to stop")


def test_returns_to_the_main_activity_after_a_tool(line):
    line.update("Reading notes.py")
    assert "Reading notes.py" in line(1)
    assert "Thinking" in line(3)


def test_counts_down_while_waiting(line):
    line.update("Free limit reached, trying again", wait_seconds=44)
    assert "trying again in 44s" in line(0)
    assert "trying again in 1s" in line(43.9)
    assert "Thinking" in line(45)


def test_long_or_unsafe_activities_stay_on_one_line(line):
    line.update("Reading \x1b[2J" + "a" * 200)
    assert "\x1b" not in line(1)
    assert len(line(1)) < 80
