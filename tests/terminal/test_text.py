from stepinto.terminal.text import remove_control_characters, shorten


def test_removes_hidden_terminal_commands():
    assert remove_control_characters("a\x1b[2Jb\tc\nd\r") == "a[2Jb\tc\nd"


def test_shortens_to_one_line():
    assert shorten("a\nb  \x1bc", 10) == "a b c"
    assert shorten("abcdefghij", 8) == "abcde..."
