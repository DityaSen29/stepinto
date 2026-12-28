"""A pytest plugin that records which functions really call each other.

It runs inside another repo's test suite, so it can't import StepInto.
"""

import json
import os
import sys
from pathlib import Path
from types import FrameType

SOURCE_FOLDER = os.environ["RECORD_SOURCE_FOLDER"]
OUTPUT_FILE = os.environ["RECORD_OUTPUT_FILE"]

# Each entry is (caller file, caller name, line, called file, called name).
_seen: set[tuple[str, str, int, str, str]] = set()


def _record(frame: FrameType, event: str, _argument: object) -> None:
    caller = frame.f_back
    if event != "call" or caller is None:
        return
    called_code, caller_code = frame.f_code, caller.f_code
    if called_code.co_filename.startswith(SOURCE_FOLDER) and (
        caller_code.co_filename.startswith(SOURCE_FOLDER)
    ):
        _seen.add(
            (
                caller_code.co_filename,
                caller_code.co_qualname,
                caller.f_lineno,
                called_code.co_filename,
                called_code.co_qualname,
            )
        )


def pytest_sessionstart() -> None:
    sys.setprofile(_record)


def pytest_sessionfinish() -> None:
    sys.setprofile(None)
    Path(OUTPUT_FILE).write_text(json.dumps(sorted(_seen)), encoding="utf-8")
