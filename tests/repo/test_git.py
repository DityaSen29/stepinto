import subprocess

import pytest

from stepinto.repo import git
from stepinto.repo.files import RepoFiles
from stepinto.repo.tools import RepoTools
from stepinto.tool import ToolError


def run_git(folder, *arguments):
    identity = ["-c", "user.name=Ada", "-c", "user.email=ada@example.com"]
    command = ["git", "-C", str(folder), *identity, *arguments]
    subprocess.run(command, check=True, capture_output=True)


@pytest.fixture
def repo(write_repo):
    """A repo with one commit for a.py, then one for .env and b/c.py."""
    root = write_repo({"a.py": "1"})
    run_git(root, "init")
    run_git(root, "add", ".")
    run_git(root, "commit", "-m", "Add a")
    write_repo({".env": "PASSWORD=hunter2", "b/c.py": "2"})
    run_git(root, "add", ".")
    run_git(root, "commit", "-m", "Add c")
    return root


def test_lists_commits_newest_first(repo):
    commits = git.recent_commits(repo).splitlines()
    assert [line.split("  ")[2:] for line in commits] == [
        ["Ada", "Add c"],
        ["Ada", "Add a"],
    ]
    assert git.recent_commits(repo, "a.py").endswith("Add a")
    assert "No commits" in git.recent_commits(repo, "nope.py")


def test_describes_a_commit_without_its_contents(repo):
    commit = git.recent_commits(repo).split()[0]
    shown = git.describe_commit(repo, commit)
    assert "Add c" in shown
    assert "b/c.py" in shown
    assert "hunter2" not in shown
    assert "ada@example.com" not in shown


@pytest.mark.parametrize("commit", ["--output=x", "HEAD", "abc; ls", ""])
def test_only_accepts_commit_ids(repo, commit):
    with pytest.raises(ToolError, match="must be an id"):
        git.describe_commit(repo, commit)


def test_only_shows_the_opened_folder(repo):
    tools = RepoTools(RepoFiles(repo / "b"))
    assert "Add a" not in tools.git_history()
    with pytest.raises(ToolError, match="inside the repo"):
        tools.git_history("../a.py")


def test_never_runs_a_program_named_in_the_repos_settings(repo):
    marker = repo / "it-ran"
    program = f"touch '{marker.as_posix()}' #"
    for setting in ("core.fsmonitor", "diff.external", "diff.evil.textconv"):
        run_git(repo, "config", setting, program)
    (repo / ".gitattributes").write_text("*.py diff=evil")
    git.describe_commit(repo, git.recent_commits(repo).split()[0])
    assert not marker.exists()


def test_never_uses_a_git_program_from_the_current_folder(tmp_path, monkeypatch):
    for name in ("git", "git.exe"):
        (tmp_path / name).touch()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PATH", ".")
    with pytest.raises(ToolError, match="isn't installed"):
        git.recent_commits(tmp_path)


def test_folder_without_history(tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    with pytest.raises(ToolError, match="no git history"):
        git.recent_commits(tmp_path)
