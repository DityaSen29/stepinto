import os
import subprocess

import pytest

from stepinto.repo import files
from stepinto.repo.files import RepoFiles
from stepinto.tool import ToolError


def test_lists_useful_files_in_order(write_repo):
    names = (
        "b.py",
        "a.py",
        "src/c.py",
        ".github/workflows/test.yml",
        ".git/config",
        ".venv/lib.py",
        "node_modules/x.js",
        ".env",
    )
    paths = RepoFiles(write_repo(dict.fromkeys(names, ""))).paths()
    assert paths == ["a.py", "b.py", ".github/workflows/test.yml", "src/c.py"]


@pytest.mark.parametrize(
    "name",
    [
        ".env",
        ".env.local",
        "prod.env",
        ".ENV",
        "config/id_rsa",
        "server.pem",
        "credentials.json",
        ".git/config",
        ".aws/credentials",
    ],
)
def test_private_files_are_neither_listed_nor_read(write_repo, name):
    repo = RepoFiles(write_repo({name: "SECRET=1"}))
    assert repo.paths() == []
    with pytest.raises(ToolError, match="private"):
        repo.read_lines(name)


def test_example_settings_can_be_read(write_repo):
    repo = RepoFiles(write_repo({".env.example": "KEY="}))
    assert repo.read_lines(".env.example") == ["KEY="]


@pytest.mark.parametrize("name", [".env.", ".env ", ".env::$DATA", "src/../.env"])
def test_other_spellings_cannot_reach_a_private_file(write_repo, name):
    """Windows treats most of these as the same file as .env."""
    repo = RepoFiles(write_repo({".env": "SECRET=1", "src/a.py": ""}))
    with pytest.raises(ToolError):
        repo.read_lines(name)


@pytest.mark.parametrize(
    "path",
    [
        "../outside.txt",
        "a/../../outside.txt",
        "..\\outside.txt",
        "/etc/passwd",
        "C:/Windows/win.ini",
        "C:win.ini",
        "//server/share/file",
        "\\\\server\\share\\file",
    ],
)
def test_paths_that_leave_the_repo_are_rejected(write_repo, path):
    root = write_repo({"repo/a.py": "", "outside.txt": "SECRET"})
    with pytest.raises(ToolError, match="inside the repo"):
        RepoFiles(root / "repo").read_lines(path)


@pytest.mark.parametrize("target", ["outside.txt", "repo/.env"])
def test_links_cannot_reach_hidden_files(write_repo, target):
    root = write_repo({"repo/a.py": "", "outside.txt": "S", "repo/.env": "S"})
    try:
        os.symlink(root / target, root / "repo/link.txt")
    except OSError:
        pytest.skip("this Windows account can't create links")
    repo = RepoFiles(root / "repo")
    assert repo.paths() == ["a.py"]
    with pytest.raises(ToolError, match="private"):
        repo.read_lines("link.txt")


@pytest.mark.skipif(os.name != "nt", reason="junctions only exist on Windows")
def test_windows_folder_links_are_not_followed(write_repo):
    root = write_repo({"repo/a.py": "", "outside/b.txt": "SECRET"})
    for name, target in (("out", root / "outside"), ("loop", root / "repo")):
        command = ["cmd", "/c", "mklink", "/J", str(root / "repo" / name), str(target)]
        subprocess.run(command, check=True, capture_output=True)
    repo = RepoFiles(root / "repo")
    assert repo.paths() == ["a.py"]
    with pytest.raises(ToolError, match="private"):
        repo.read_lines("out/b.txt")


@pytest.mark.parametrize("path", ["nope.py", "src", "", "a\0b"])
def test_missing_files_are_an_error(write_repo, path):
    repo = RepoFiles(write_repo({"src/a.py": ""}))
    with pytest.raises(ToolError):
        repo.read_lines(path)


def test_line_numbers_match_an_editor(tmp_path):
    content = "\ufeffone\r\ntwo\x0cstill two\u2028\r\n\r\nfour\n"
    (tmp_path / "a.txt").write_bytes(content.encode())
    lines = RepoFiles(tmp_path).read_lines("a.txt")
    assert lines == ["one", "two\x0cstill two\u2028", "", "four"]


def test_empty_file_has_no_lines(write_repo):
    assert RepoFiles(write_repo({"a.py": ""})).read_lines("a.py") == []


def test_binary_and_huge_files_are_rejected(tmp_path, monkeypatch):
    monkeypatch.setattr(files, "MAX_FILE_BYTES", 10)
    (tmp_path / "image.png").write_bytes(b"\x89\0")
    (tmp_path / "huge.txt").write_text("x" * 11)
    repo = RepoFiles(tmp_path)
    with pytest.raises(ToolError, match="isn't a text file"):
        repo.read_lines("image.png")
    with pytest.raises(ToolError, match="too large"):
        repo.read_lines("huge.txt")
