from stepinto import repo_summary
from stepinto.repo_summary import RepoSummary, summarize


def test_names_main_language_and_counts_files(tmp_path):
    for name in ("a.py", "b.py", "c.js", "README.md"):
        (tmp_path / name).touch()
    hidden = tmp_path / ".git"
    hidden.mkdir()
    (hidden / "ignored").touch()
    assert summarize(tmp_path) == RepoSummary(tmp_path.name, "Python", 4)


def test_empty_folder(tmp_path):
    assert str(summarize(tmp_path)) == f"{tmp_path.name} · 0 files"


def test_stops_counting_in_huge_folders(tmp_path, monkeypatch):
    monkeypatch.setattr(repo_summary, "MAX_FILES", 2)
    for number in range(5):
        (tmp_path / f"{number}.txt").touch()
    assert str(summarize(tmp_path)) == f"{tmp_path.name} · 2+ files"
