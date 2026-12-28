import pytest

from stepinto.terminal.text import complete_blocks, remove_control_characters


def test_joins_pieces_into_paragraphs():
    assert list(complete_blocks(["One ", "two.\n", "\nThr", "ee."])) == [
        "One two.",
        "Three.",
    ]


def test_keeps_code_with_blank_lines_together():
    code = "```python\na = 1\n\nb = 2\n```"
    assert list(complete_blocks([f"Look:\n\n{code}\n\nDone."])) == [
        "Look:",
        code,
        "Done.",
    ]


def test_keeps_indented_text_with_its_list_item():
    text = "1. First\n\n   More about it"
    assert list(complete_blocks([text])) == [text]


@pytest.mark.parametrize("size", [1, 3, 1000])
def test_result_does_not_depend_on_piece_size(size):
    text = "A\n\n```\nx\n\ny\n```\n\n- b\n- c\n"
    pieces = [text[i : i + size] for i in range(0, len(text), size)]
    assert list(complete_blocks(pieces)) == ["A", "```\nx\n\ny\n```", "- b\n- c"]


def test_blank_text_is_never_a_block():
    assert list(complete_blocks([])) == []
    assert list(complete_blocks(["\n\n", "Hi\n\n"])) == ["Hi"]


def test_removes_hidden_terminal_commands():
    assert remove_control_characters("a\x1b[2Jb\tc\nd\r") == "a[2Jb\tc\nd"
