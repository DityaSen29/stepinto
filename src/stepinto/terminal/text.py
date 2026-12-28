"""Prepare text from outside StepInto for the terminal."""

import re
from collections.abc import Iterable, Iterator

# Hidden control characters could move the cursor or fake output.
CONTROL_CHARACTERS = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")
CODE_FENCE = re.compile(r"^\s*(```|~~~)", re.MULTILINE)

# A blank line followed by the start of an unindented line.
BLOCK_END = re.compile(r"\n[ \t]*\n(?=\S)")


def remove_control_characters(text: str) -> str:
    return CONTROL_CHARACTERS.sub("", text)


def complete_blocks(pieces: Iterable[str]) -> Iterator[str]:
    """Group streamed pieces into whole paragraphs, lists and code blocks.

    Printing whole blocks avoids redrawing, so scrolling back stays clean.
    """
    waiting = ""
    for piece in pieces:
        waiting += remove_control_characters(piece)
        while end := _first_block_end(waiting):
            if block := waiting[:end].strip():
                yield block
            waiting = waiting[end:]
    if block := waiting.strip():
        yield block


def _first_block_end(text: str) -> int | None:
    for match in BLOCK_END.finditer(text):
        is_inside_code = len(CODE_FENCE.findall(text[: match.start()])) % 2 == 1
        if not is_inside_code:
            return match.end()
    return None
