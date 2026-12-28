"""How slow work tells the user what is happening."""

from typing import Protocol


class ShowProgress(Protocol):
    def __call__(self, activity: str, wait_seconds: int = 0) -> None:
        """Show an activity, counting down when we have to wait."""
        ...
