"""The animated line shown while StepInto waits."""

import time
from math import ceil

from rich.text import Text

from stepinto.terminal.text import shorten
from stepinto.terminal.theme import Theme

STEPS = "▂▄▆"  # One bar for each step in the logo.
FRAMES_PER_SECOND = 4
MAX_ACTIVITY_LENGTH = 50  # Leaves room for the rest of the line.
SHOW_ACTIVITY_SECONDS = 2


class ActivityLine:
    """Builds a new frame each time Rich draws it.

    Tools finish in a moment, so after showing one we go back to the main activity,
    which is what we're really waiting for.
    """

    def __init__(self, main_activity: str, theme: Theme) -> None:
        self._main_activity = main_activity
        self._theme = theme
        self._started = time.monotonic()
        self._activity = main_activity
        self._shown_until = self._started
        self._is_waiting = False

    def update(self, activity: str, wait_seconds: int = 0) -> None:
        self._activity = activity
        self._is_waiting = wait_seconds > 0
        duration = wait_seconds or SHOW_ACTIVITY_SECONDS
        self._shown_until = time.monotonic() + duration

    def __rich__(self) -> Text:
        now = time.monotonic()
        elapsed = now - self._started
        line = self._animation(elapsed)
        line.append(f"  {self._describe(now)}")
        line.append(f"  {int(elapsed)}s · Ctrl-C to stop", self._theme.quiet)
        return line

    def _animation(self, elapsed: float) -> Text:
        """Climb the steps one at a time, each in its own depth colour."""
        visible = int(elapsed * FRAMES_PER_SECOND) % (len(STEPS) + 1)
        line = Text()
        for depth, step in enumerate(STEPS, start=1):
            line.append(
                step if depth <= visible else " ", self._theme.depth_color(depth)
            )
        return line

    def _describe(self, now: float) -> str:
        seconds_left = self._shown_until - now
        if seconds_left <= 0:
            return self._main_activity
        activity = shorten(self._activity, MAX_ACTIVITY_LENGTH)
        if self._is_waiting:
            return f"{activity} in {ceil(seconds_left)}s"
        return activity
