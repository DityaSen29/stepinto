import pytest

from stepinto.repo import tools
from stepinto.repo.files import RepoFiles
from stepinto.repo.tools import RepoTools
from stepinto.tool import ToolError


@pytest.fixture
def tools_for(write_repo):
    return lambda contents: RepoTools(RepoFiles(write_repo(contents)))


def test_lists_a_small_repo_in_full(tools_for):
    repo = tools_for({"a.py": "", "src/b.py": ""})
    assert repo.list_files() == "a.py\nsrc/b.py"
    assert repo.list_files("./src/") == "src/b.py"


def test_summarises_a_large_folder(tools_for, monkeypatch):
    monkeypatch.setattr(tools, "MAX_LISTED", 2)
    repo = tools_for({"src/a.py": "", "src/x/b.py": "", "src/x/c.py": ""})
    assert repo.list_files() == "src/  (3 files)"
    assert repo.list_files("src") == "src/a.py\nsrc/x/  (2 files)"


def test_unknown_folder_is_an_error(tools_for):
    with pytest.raises(ToolError, match="no readable files in nope"):
        tools_for({"a.py": ""}).list_files("nope")


def test_search_ignores_case_and_gives_line_numbers(tools_for):
    repo = tools_for({"a.py": "x\n  Save_File()\n", "b/c.py": "save_file"})
    assert repo.search("save_file") == "a.py:2: Save_File()\nb/c.py:1: save_file"
    assert repo.search("save_file", "b") == "b/c.py:1: save_file"
    assert repo.search("save_file", "a.py") == "a.py:2: Save_File()"
    assert repo.search("(") == "a.py:2: Save_File()"
    assert repo.search("nope") == "Nothing contains 'nope'."


def test_one_file_cannot_hide_the_others(tools_for):
    found = tools_for({"a.md": "word\n" * 50, "b.py": "word"}).search("word")
    assert "a.md: 42 more matches" in found
    assert "b.py:1: word" in found


def test_search_says_when_it_stops_early(tools_for, monkeypatch):
    monkeypatch.setattr(tools, "MAX_MATCHES", 2)
    repo = tools_for({f"{number}.py": "word" for number in range(5)})
    assert repo.search("word").endswith("Search in one folder or file.")


def test_reads_part_of_a_file(tools_for, monkeypatch):
    repo = tools_for({"a.py": "one\ntwo\nthree\nfour"})
    assert repo.read_file("a.py", 2, 3) == "a.py, lines 2 to 3 of 4\n2: two\n3: three"
    monkeypatch.setattr(tools, "MAX_LINES", 2)
    assert repo.read_file("a.py").startswith("a.py, lines 1 to 2 of 4")
    with pytest.raises(ToolError, match="only 4 lines"):
        repo.read_file("a.py", 9)


def test_cuts_very_long_lines(tools_for):
    shown = tools_for({"a.js": "x" * 5000}).read_file("a.js")
    assert len(shown) < 400
    assert "line cut short" in shown
