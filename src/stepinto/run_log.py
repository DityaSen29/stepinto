"""Keep a private record of what StepInto did, to help find problems."""

import json
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any

from stepinto import settings


def new_log_path() -> Path:
    started = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    return settings.user_folder() / "logs" / f"{started}.jsonl"


class RunLog:
    """One session's events, with one line of JSON for each."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def record(self, event: str, **details: Any) -> None:
        time = datetime.now().isoformat(timespec="milliseconds")
        line = json.dumps({"time": time, "event": event, **details})
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as file:
                file.write(line + "\n")
        except OSError:
            pass  # A full disk shouldn't stop the user from getting an answer.

    def record_crash(self, error: Exception) -> None:
        """Note where our own code broke, but not the message, which may be private."""
        place = traceback.extract_tb(error.__traceback__)[-1]
        self.record(
            "crash",
            kind=type(error).__name__,
            place=f"{Path(place.filename).name}:{place.lineno}",
        )
