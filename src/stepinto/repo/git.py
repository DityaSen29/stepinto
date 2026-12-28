"""Read a repo's git history without running anything the repo controls."""

import os
import re
import subprocess
from pathlib import Path

from stepinto.tool import ToolError

TIME_LIMIT_SECONDS = 10
MAX_COMMITS = 20
COMMIT_ID = re.compile(r"[0-9a-fA-F]{4,64}")

# A repo's own git settings can name programs for git to start. Turn those off.
SAFE_OPTIONS = (
    "--no-pager",
    "--literal-pathspecs",
    "-c",
    "core.fsmonitor=false",
    "-c",
    "log.showSignature=false",
)
SAFE_SHOW_OPTIONS = ("--no-ext-diff", "--no-textconv")
SAFE_ENVIRONMENT = {
    "GIT_NO_LAZY_FETCH": "1",  # Never download missing history.
    "GIT_OPTIONAL_LOCKS": "0",  # Never write to the repo.
    "GIT_TERMINAL_PROMPT": "0",
}


def recent_commits(root: Path, path: str = "") -> str:
    """List the latest commits that changed a path, newest first."""
    commits = _git(
        root,
        "log",
        f"--max-count={MAX_COMMITS}",
        "--date=short",
        "--format=%h  %ad  %an  %s",
        "--",
        path or ".",
    )
    return commits or "No commits changed that path."


def describe_commit(root: Path, commit: str) -> str:
    """Show one commit's message and the names of the files it changed.

    The changes themselves are left out, because they could include secrets.
    """
    if not COMMIT_ID.fullmatch(commit):
        raise ToolError("commit must be an id from the list of commits.")
    return _git(
        root,
        "show",
        *SAFE_SHOW_OPTIONS,
        "--stat",
        "--date=short",
        "--format=%h  %ad  %an%n%n%B",
        commit,
        "--",
        ".",
    )


def _git(root: Path, *arguments: str) -> str:
    try:
        run = subprocess.run(
            [_find_git(), *SAFE_OPTIONS, *arguments],
            cwd=root,
            env=os.environ | SAFE_ENVIRONMENT,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=TIME_LIMIT_SECONDS,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ToolError("Git didn't respond.") from error
    if run.returncode != 0:
        raise ToolError("This folder has no git history for that.")
    return run.stdout.strip()


def _find_git() -> Path:
    """Find git on the PATH ourselves.

    Windows looks in the current folder first, so a repo containing its own
    git.exe could otherwise get it to run.
    """
    name = "git.exe" if os.name == "nt" else "git"
    for folder in os.environ.get("PATH", "").split(os.pathsep):
        program = Path(folder, name)
        if program.is_absolute() and program.is_file():
            return program
    raise ToolError("Git isn't installed.")
