from stepinto import repo_summary
from stepinto.repo import files
from stepinto.repo.files import RepoFiles
from stepinto.repo_summary import RepoSummary, summarize


def test_names_main_language_and_counts_files(write_repo):
    names = ("a.py", "b.py", "c.js", "README.md", ".git/ignored")
    root = write_repo(dict.fromkeys(names, ""))
    assert summarize(RepoFiles(root)) == RepoSummary(root.name, "Python", 4)


def test_empty_folder(tmp_path):
    assert str(summarize(RepoFiles(tmp_path))) == f"{tmp_path.name} · 0 files"


def test_stops_counting_in_huge_folders(write_repo, monkeypatch):
    monkeypatch.setattr(files, "MAX_FILES", 2)
    monkeypatch.setattr(repo_summary, "MAX_FILES", 2)
    root = write_repo({f"{number}.txt": "" for number in range(5)})
    assert str(summarize(RepoFiles(root))) == f"{root.name} · 2+ files"
