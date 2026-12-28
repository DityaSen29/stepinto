"""Prepare text from outside StepInto for the terminal."""

import re

# Hidden control characters could move the cursor or fake output.
CONTROL_CHARACTERS = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")


def remove_control_characters(text: str) -> str:
    return CONTROL_CHARACTERS.sub("", text)


def shorten(text: str, limit: int) -> str:
    """Fit text on one short line."""
    line = " ".join(remove_control_characters(text).split())
    return line if len(line) <= limit else f"{line[: limit - 3]}..."
